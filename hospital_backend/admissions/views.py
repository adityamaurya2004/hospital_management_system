"""Views for inpatient admission, bed release, discharge summary, and PDF receipts."""

import math
from decimal import Decimal
from django.apps import apps
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from accounts.models import HospitalSettings
from accounts.permissions import IsDoctor, IsPatientRecordOwner, IsReceptionistOrAdmin
from accounts.utils import log_audit_event
from config.pdf import serve_private_pdf
from notifications.models import EmailNotification
from notifications.services import enqueue_email
from wards.models import Bed, RoomBedStatus
from .models import Admission, Discharge
from .serializers import (
    AdmissionSerializer,
    ConflictError,
    DoctorDischargeSummarySerializer,
    PerformDischargeSerializer,
    generate_admission_receipt_pdf,
    generate_discharge_summary_pdf,
)


class AdmissionViewSet(viewsets.ModelViewSet):
    """
    - Receptionist / Hospital Admin / Super Admin: create admissions, view all, process discharge.
    - Doctor: view assigned admissions & prepare clinical discharge summaries.
    - Patient: view own admission history & download own admission/discharge PDFs only.
    """

    serializer_class = AdmissionSerializer
    http_method_names = ['get', 'post', 'head', 'options']

    def get_permissions(self):
        if self.action in {'create', 'discharge'}:
            return [IsReceptionistOrAdmin()]
        if self.action == 'prepare_discharge_summary':
            return [IsDoctor()]
        return [permissions.IsAuthenticated(), IsPatientRecordOwner()]

    def get_queryset(self):
        user = self.request.user
        qs = Admission.objects.select_related(
            'patient',
            'department',
            'attending_doctor__user',
            'ward',
            'room',
            'room__category',
            'bed',
            'admitted_by',
            'discharge',
        )
        if user.is_patient:
            qs = qs.filter(patient__user=user)
        elif user.is_doctor:
            qs = qs.filter(Q(attending_doctor__user=user) | Q(department__doctors__user=user)).distinct()
        elif user.is_nurse:
            qs = qs.filter(status=Admission.Status.ACTIVE)
        elif not (user.is_super_admin or user.is_hospital_admin or user.is_receptionist):
            return Admission.objects.none()

        adm_status = self.request.query_params.get('status')
        patient_id = self.request.query_params.get('patient')
        uhid = (self.request.query_params.get('uhid') or '').strip()
        search = (self.request.query_params.get('search') or '').strip()

        if adm_status:
            qs = qs.filter(status=adm_status)
        if patient_id:
            qs = qs.filter(patient_id=patient_id)
        if uhid:
            qs = qs.filter(patient__uhid__iexact=uhid)
        if search:
            qs = qs.filter(
                Q(admission_number__icontains=search)
                | Q(patient__uhid__icontains=search)
                | Q(patient__full_name__icontains=search)
                | Q(patient__mobile_number__icontains=search)
                | Q(bed__bed_identifier__icontains=search)
            )
        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            admission = serializer.save()
        except ConflictError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_409_CONFLICT)

        log_audit_event(
            request=request,
            action='PATIENT_ADMITTED',
            resource_type='Admission',
            resource_id=str(admission.id),
            patient_uhid=admission.patient.uhid,
            details={'admission_number': admission.admission_number, 'bed': admission.bed.bed_identifier},
        )
        return Response(AdmissionSerializer(admission).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def discharge(self, request, pk=None):
        """Process patient discharge, verify billing clearance, release bed, and send PDF summary."""
        admission = self.get_object()
        if admission.status != Admission.Status.ACTIVE:
            return Response({'detail': 'Only an ACTIVE admission can be discharged.'}, status=status.HTTP_409_CONFLICT)

        serializer = PerformDischargeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        discharge_dt = data['discharge_datetime']

        if discharge_dt < admission.admission_datetime:
            return Response(
                {'detail': 'Discharge date and time cannot be earlier than admission date and time.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        hospital = HospitalSettings.get_solo()
        final_bill_pdf = ''

        with transaction.atomic():
            billing_cleared = True
            if apps.is_installed('billing'):
                from billing.services import finalize_admission_stay_charges
                invoice = finalize_admission_stay_charges(admission, discharge_dt, actor=request.user)
                if hospital.require_billing_clearance_for_discharge and invoice.balance_due > Decimal('0.00'):
                    override_reason = (data.get('clearance_override_reason') or '').strip()
                    if not override_reason or not (request.user.is_super_admin or request.user.is_hospital_admin):
                        return Response(
                            {
                                'detail': (
                                    f'Billing clearance required before discharge. '
                                    f'Invoice {invoice.invoice_number} has pending balance of {invoice.balance_due:.2f}.'
                                ),
                                'invoice_number': invoice.invoice_number,
                                'balance_due': str(invoice.balance_due),
                            },
                            status=status.HTTP_409_CONFLICT,
                        )
                    billing_cleared = False
                final_bill_pdf = invoice.pdf_path

            discharge_obj, _ = Discharge.objects.get_or_create(admission=admission)
            discharge_obj.discharge_datetime = discharge_dt
            discharge_obj.discharged_by = request.user
            discharge_obj.discharge_remarks = data.get('discharge_remarks', '')
            if data.get('discharge_summary_status'):
                discharge_obj.discharge_summary_status = data['discharge_summary_status']
            elif not discharge_obj.discharge_summary_text:
                discharge_obj.discharge_summary_status = Discharge.SummaryStatus.PENDING
            discharge_obj.billing_cleared = billing_cleared
            discharge_obj.clearance_override_reason = data.get('clearance_override_reason', '')

            admission.status = Admission.Status.DISCHARGED
            admission.save(update_fields=['status', 'updated_at'])

            # Release bed automatically back to AVAILABLE
            Bed.objects.filter(pk=admission.bed_id).update(status=RoomBedStatus.AVAILABLE, updated_at=timezone.now())
            admission.room.refresh_from_db()
            admission.room.sync_status()

            pdf_rel = generate_discharge_summary_pdf(discharge_obj)
            discharge_obj.summary_pdf_path = pdf_rel
            discharge_obj.save()

        enqueue_email(
            recipient_email=admission.patient.email,
            recipient_name=admission.patient.full_name,
            patient=admission.patient,
            reference_number=discharge_obj.discharge_number,
            event_type=EmailNotification.EventType.DISCHARGE_SUMMARY,
            subject=f'Discharge Summary - {discharge_obj.discharge_number}',
            heading='Patient Discharge Notification',
            intro='Your hospital discharge has been completed. Please find your official Discharge Summary attached.',
            details=[
                ('Discharge Number', discharge_obj.discharge_number),
                ('Admission Number', admission.admission_number),
                ('Discharged On', timezone.localtime(discharge_dt).strftime('%d %b %Y, %I:%M %p')),
                ('Summary Status', discharge_obj.get_discharge_summary_status_display()),
                ('Bed Released', admission.bed.bed_identifier),
            ],
            attachment_path=pdf_rel,
            attachment_filename=f'{discharge_obj.discharge_number}_Summary.pdf',
        )
        if final_bill_pdf and apps.is_installed('billing'):
            enqueue_email(
                recipient_email=admission.patient.email,
                recipient_name=admission.patient.full_name,
                patient=admission.patient,
                reference_number=admission.admission_number,
                event_type=EmailNotification.EventType.DISCHARGE_SUMMARY,
                subject=f'Final Hospital Bill - {admission.admission_number}',
                heading='Final Inpatient Billing Statement',
                intro='Attached is your final billing statement corresponding to your recent admission.',
                details=[('Admission Number', admission.admission_number)],
                attachment_path=final_bill_pdf,
                attachment_filename=f'{admission.admission_number}_Final_Bill.pdf',
            )

        log_audit_event(
            request=request,
            action='PATIENT_DISCHARGED',
            resource_type='Discharge',
            resource_id=str(discharge_obj.id),
            patient_uhid=admission.patient.uhid,
            details={
                'admission_number': admission.admission_number,
                'bed_released': admission.bed.bed_identifier,
                'billing_cleared': billing_cleared,
            },
        )
        admission.refresh_from_db()
        return Response(AdmissionSerializer(admission).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='prepare-discharge-summary')
    def prepare_discharge_summary(self, request, pk=None):
        """Doctor-only clinical endpoint to author or finalize the medical discharge summary."""
        admission = self.get_object()
        serializer = DoctorDischargeSummarySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        doctor_profile = getattr(request.user, 'doctor_profile', None)
        if not doctor_profile:
            raise PermissionDenied('Doctor profile required.')

        discharge_obj, _ = Discharge.objects.get_or_create(admission=admission)
        discharge_obj.discharge_summary_text = serializer.validated_data['discharge_summary_text']
        discharge_obj.discharge_summary_status = serializer.validated_data['discharge_summary_status']
        discharge_obj.prepared_by_doctor = doctor_profile
        discharge_obj.summary_pdf_path = generate_discharge_summary_pdf(discharge_obj)
        discharge_obj.save()

        log_audit_event(
            request=request,
            action='DISCHARGE_SUMMARY_PREPARED',
            resource_type='Discharge',
            resource_id=str(discharge_obj.id),
            patient_uhid=admission.patient.uhid,
        )
        admission.refresh_from_db()
        return Response(AdmissionSerializer(admission).data)

    @action(detail=True, methods=['get'])
    def receipt(self, request, pk=None):
        admission = self.get_object()
        if not admission.receipt_pdf_path:
            admission.receipt_pdf_path = generate_admission_receipt_pdf(admission)
            admission.save(update_fields=['receipt_pdf_path'])
        return serve_private_pdf(admission.receipt_pdf_path, f'{admission.admission_number}_Admission_Receipt.pdf')

    @action(detail=True, methods=['get'], url_path='discharge-document')
    def discharge_document(self, request, pk=None):
        admission = self.get_object()
        discharge = getattr(admission, 'discharge', None)
        if not discharge or admission.status != Admission.Status.DISCHARGED:
            return Response({'detail': 'Discharge document is not yet generated for this admission.'}, status=status.HTTP_404_NOT_FOUND)
        if not discharge.summary_pdf_path:
            discharge.summary_pdf_path = generate_discharge_summary_pdf(discharge)
            discharge.save(update_fields=['summary_pdf_path'])
        return serve_private_pdf(discharge.summary_pdf_path, f'{discharge.discharge_number}_Discharge_Summary.pdf')
