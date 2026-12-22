"""Views for clinical medical records and prescriptions with strict role & audit enforcement."""

from django.db.models import Q
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.permissions import IsPatientRecordOwner, ReadOnlyForSuperAdminWriteForDoctor
from accounts.utils import log_audit_event
from config.pdf import serve_private_pdf
from notifications.models import EmailNotification
from notifications.services import enqueue_email
from .models import MedicalRecord, MedicalRecordAudit, Prescription
from .serializers import (
    MedicalRecordSerializer,
    PrescriptionSerializer,
    generate_medical_record_pdf,
    generate_prescription_pdf,
)


class MedicalRecordViewSet(viewsets.ModelViewSet):
    """
    - Doctors: create, update, and view medical records.
    - Super Admin: read-only with mandatory clinical audit logging.
    - Patients: read-only for their own records only.
    - Receptionists & Hospital Admins: strictly denied (403 Forbidden).
    """

    serializer_class = MedicalRecordSerializer
    permission_classes = [ReadOnlyForSuperAdminWriteForDoctor, IsPatientRecordOwner]
    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_permissions(self):
        if self.action in {'pdf', 'send_email'}:
            return [permissions.IsAuthenticated(), IsPatientRecordOwner()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        qs = MedicalRecord.objects.select_related(
            'patient',
            'doctor',
            'doctor__user',
            'doctor__department',
            'appointment',
            'admission',
        ).prefetch_related('prescriptions__medicines', 'audit_trail__changed_by')

        if user.is_patient:
            qs = qs.filter(patient__user=user)
        elif user.is_doctor:
            # Doctors can view records they authored or for patients assigned to them
            qs = qs.filter(
                Q(doctor__user=user)
                | Q(patient__appointments__doctor__user=user)
                | Q(patient__admissions__attending_doctor__user=user)
            ).distinct()
        elif not user.is_super_admin:
            return MedicalRecord.objects.none()

        patient_id = self.request.query_params.get('patient')
        uhid = (self.request.query_params.get('uhid') or '').strip()
        if patient_id:
            qs = qs.filter(patient_id=patient_id)
        if uhid:
            qs = qs.filter(patient__uhid__iexact=uhid)
        return qs

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        if request.user.is_super_admin or request.user.is_doctor:
            MedicalRecordAudit.objects.create(
                medical_record=instance,
                action=MedicalRecordAudit.Action.VIEWED,
                changed_by=request.user,
                changed_by_role=request.user.effective_role,
                snapshot={'viewed_by': request.user.email},
            )
            log_audit_event(
                request=request,
                action='VIEW_MEDICAL_RECORD',
                resource_type='MedicalRecord',
                resource_id=str(instance.id),
                patient_uhid=instance.patient.uhid,
            )
        return super().retrieve(request, *args, **kwargs)

    def perform_create(self, serializer):
        record = serializer.save()
        log_audit_event(
            request=self.request,
            action='MEDICAL_RECORD_CREATED',
            resource_type='MedicalRecord',
            resource_id=str(record.id),
            patient_uhid=record.patient.uhid,
        )

    def perform_update(self, serializer):
        record = serializer.save()
        log_audit_event(
            request=self.request,
            action='MEDICAL_RECORD_UPDATED',
            resource_type='MedicalRecord',
            resource_id=str(record.id),
            patient_uhid=record.patient.uhid,
        )

    @action(detail=True, methods=['get'])
    def pdf(self, request, pk=None):
        record = self.get_object()
        pdf_path = generate_medical_record_pdf(record)
        return serve_private_pdf(pdf_path, f'{record.record_number}.pdf')

    @action(detail=True, methods=['post'], url_path='send-email')
    def send_email(self, request, pk=None):
        record = self.get_object()
        pdf_path = generate_medical_record_pdf(record)
        notif = enqueue_email(
            recipient_email=record.patient.email,
            recipient_name=record.patient.full_name,
            patient=record.patient,
            reference_number=record.record_number,
            event_type=EmailNotification.EventType.OTHER,
            subject=f'Medical Consultation Report - {record.record_number}',
            heading='Medical Consultation Report',
            intro='Please find attached your official medical consultation report PDF from the hospital server.',
            details=[
                ('Record Number', record.record_number),
                ('Doctor', f'Dr. {record.doctor.user.full_name}'),
                ('Department', record.doctor.department.name),
                ('Diagnosis', record.diagnosis),
            ],
            attachment_path=pdf_path,
            attachment_filename=f'{record.record_number}.pdf',
            sync=True,
        )
        log_audit_event(
            request=request,
            action='MEDICAL_REPORT_EMAILED_FROM_SERVER',
            resource_type='MedicalRecord',
            resource_id=str(record.id),
            patient_uhid=record.patient.uhid,
            details={'email_sent': notif.status == EmailNotification.Status.SENT},
        )
        if notif.status != EmailNotification.Status.SENT:
            return Response(
                {'detail': f'Server failed to send medical report email: {notif.last_error or "SMTP error"}'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({'detail': f'Medical report {record.record_number} sent from server to {record.patient.email}.'})


class IsPrescriptionAccessPermission(permissions.BasePermission):
    message = 'Not authorized to access prescriptions.'

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.is_doctor:
            return True
        if request.method in permissions.SAFE_METHODS and (
            user.is_super_admin or user.is_patient or user.is_pharmacist
        ):
            return True
        return False


class PrescriptionViewSet(viewsets.ModelViewSet):
    serializer_class = PrescriptionSerializer
    permission_classes = [IsPrescriptionAccessPermission, IsPatientRecordOwner]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_permissions(self):
        if self.action == 'send_email':
            return [permissions.IsAuthenticated(), IsPatientRecordOwner()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        qs = Prescription.objects.select_related(
            'patient',
            'doctor__user',
            'doctor__department',
            'medical_record',
        ).prefetch_related('medicines')

        if user.is_patient:
            qs = qs.filter(patient__user=user)
        elif user.is_doctor:
            qs = qs.filter(
                Q(doctor__user=user)
                | Q(patient__appointments__doctor__user=user)
                | Q(patient__admissions__attending_doctor__user=user)
            ).distinct()
        elif not (user.is_super_admin or user.is_pharmacist):
            return Prescription.objects.none()

        patient_id = self.request.query_params.get('patient')
        if patient_id:
            qs = qs.filter(patient_id=patient_id)
        return qs

    def perform_create(self, serializer):
        rx = serializer.save()
        log_audit_event(
            request=self.request,
            action='PRESCRIPTION_ISSUED',
            resource_type='Prescription',
            resource_id=str(rx.id),
            patient_uhid=rx.patient.uhid,
            details={'prescription_number': rx.prescription_number},
        )

    @action(detail=True, methods=['get'])
    def pdf(self, request, pk=None):
        rx = self.get_object()
        if not rx.pdf_path:
            rx.pdf_path = generate_prescription_pdf(rx)
            rx.save(update_fields=['pdf_path'])
        return serve_private_pdf(rx.pdf_path, f'{rx.prescription_number}.pdf')

    @action(detail=True, methods=['post'], url_path='send-email')
    def send_email(self, request, pk=None):
        rx = self.get_object()
        if not rx.pdf_path:
            rx.pdf_path = generate_prescription_pdf(rx)
            rx.save(update_fields=['pdf_path'])
        notif = enqueue_email(
            recipient_email=rx.patient.email,
            recipient_name=rx.patient.full_name,
            patient=rx.patient,
            reference_number=rx.prescription_number,
            event_type=EmailNotification.EventType.PRESCRIPTION_ISSUED,
            subject=f'Prescription Copy - {rx.prescription_number}',
            heading='Medical Prescription Copy',
            intro='Please find attached your official hospital prescription PDF.',
            details=[
                ('Prescription No', rx.prescription_number),
                ('Doctor', f'Dr. {rx.doctor.user.full_name}'),
                ('Department', rx.doctor.department.name),
            ],
            attachment_path=rx.pdf_path,
            attachment_filename=f'{rx.prescription_number}.pdf',
            sync=True,
        )
        log_audit_event(
            request=request,
            action='PRESCRIPTION_EMAILED_FROM_SERVER',
            resource_type='Prescription',
            resource_id=str(rx.id),
            patient_uhid=rx.patient.uhid,
            details={'email_sent': notif.status == EmailNotification.Status.SENT},
        )
        if notif.status != EmailNotification.Status.SENT:
            return Response(
                {'detail': f'Server failed to send prescription email: {notif.last_error or "SMTP error"}'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({'detail': f'Prescription {rx.prescription_number} sent from server to {rx.patient.email}.'})
