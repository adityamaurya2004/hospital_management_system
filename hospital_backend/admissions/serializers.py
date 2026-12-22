"""Serializers, PDF generators, and transactional helpers for admissions and discharges."""

import math
from decimal import Decimal
from django.apps import apps
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from accounts.models import HospitalSettings
from config.pdf import render_hospital_pdf
from notifications.models import EmailNotification
from notifications.services import enqueue_email
from wards.models import Bed, RoomBedStatus
from .models import Admission, Discharge


class ConflictError(Exception):
    """Raised on bed double-allocation or unpaid discharge clearance conflict."""


def generate_admission_receipt_pdf(admission: Admission) -> str:
    admit_local = timezone.localtime(admission.admission_datetime)
    hospital = HospitalSettings.get_solo()
    return render_hospital_pdf(
        subfolder='admissions',
        filename=f'{admission.admission_number}.pdf',
        document_title='INPATIENT ADMISSION RECEIPT',
        document_subtitle=f'Admission Reference: {admission.admission_number}',
        metadata_rows=[
            ('Patient Name', admission.patient.full_name),
            ('Patient ID (UHID)', admission.patient.uhid),
            ('Admission Number', admission.admission_number),
            ('Admission Date/Time', admit_local.strftime('%d %b %Y, %I:%M %p')),
            ('Department', admission.department.name),
            ('Attending Doctor', f'Dr. {admission.attending_doctor.user.full_name}'),
        ],
        sections=[
            {
                'heading': 'Ward & Bed Allocation',
                'type': 'kv',
                'rows': [
                    ('Ward', f'{admission.ward.name} ({admission.ward.code})'),
                    ('Room', f'{admission.room.room_number} ({admission.room.room_type})'),
                    ('Bed Identifier', admission.bed.bed_identifier),
                    ('Admission Fee', f'{hospital.currency_symbol} {admission.admission_fee:.2f}'),
                    ('Admission Reason', admission.admission_reason),
                    ('Admitted By', admission.admitted_by.full_name),
                ],
            }
        ],
    )


def generate_discharge_summary_pdf(discharge: Discharge) -> str:
    admission = discharge.admission
    admit_local = timezone.localtime(admission.admission_datetime)
    dis_dt = discharge.discharge_datetime or timezone.now()
    dis_local = timezone.localtime(dis_dt)
    hospital = HospitalSettings.get_solo()

    billing_rows = [('Billing Clearance', 'Cleared' if discharge.billing_cleared else 'Pending / Admin Override')]
    if apps.is_installed('billing'):
        Invoice = apps.get_model('billing', 'Invoice')
        inv = Invoice.objects.filter(admission=admission).order_by('-created_at').first()
        if inv:
            billing_rows = [
                ('Final Invoice Number', inv.invoice_number),
                ('Total Bill Amount', f'{hospital.currency_symbol} {inv.total_amount:.2f}'),
                ('Amount Paid', f'{hospital.currency_symbol} {inv.paid_amount:.2f}'),
                ('Balance Due', f'{hospital.currency_symbol} {inv.balance_due:.2f}'),
                ('Payment Status', inv.get_status_display()),
                ('Billing Clearance', 'Cleared' if discharge.billing_cleared else f'Override: {discharge.clearance_override_reason}'),
            ]

    return render_hospital_pdf(
        subfolder='discharges',
        filename=f'{discharge.discharge_number}.pdf',
        document_title='HOSPITAL DISCHARGE SUMMARY & DOCUMENT',
        document_subtitle=f'Discharge Reference: {discharge.discharge_number}',
        metadata_rows=[
            ('Patient Name', admission.patient.full_name),
            ('Patient ID (UHID)', admission.patient.uhid),
            ('Admission No', admission.admission_number),
            ('Discharge No', discharge.discharge_number),
            ('Admission Date', admit_local.strftime('%d %b %Y, %I:%M %p')),
            ('Discharge Date', dis_local.strftime('%d %b %Y, %I:%M %p')),
        ],
        sections=[
            {
                'heading': 'Clinical & Ward Details',
                'type': 'kv',
                'rows': [
                    ('Department', admission.department.name),
                    ('Attending Doctor', f'Dr. {admission.attending_doctor.user.full_name}'),
                    ('Ward / Room / Bed', f'{admission.ward.name} / {admission.room.room_number} / {admission.bed.bed_identifier}'),
                    ('Reason for Admission', admission.admission_reason),
                    ('Summary Status', discharge.get_discharge_summary_status_display()),
                    ('Clinical Discharge Summary', discharge.discharge_summary_text or 'Pending detailed physician summary.'),
                    ('Discharge Remarks', discharge.discharge_remarks or '—'),
                ],
            },
            {
                'heading': 'Billing Summary',
                'type': 'kv',
                'rows': billing_rows,
            },
        ],
    )


class DischargeSerializer(serializers.ModelSerializer):
    discharged_by_name = serializers.CharField(source='discharged_by.full_name', read_only=True)
    prepared_by_doctor_name = serializers.CharField(source='prepared_by_doctor.user.full_name', read_only=True)

    class Meta:
        model = Discharge
        fields = [
            'id',
            'discharge_number',
            'admission',
            'discharge_datetime',
            'discharged_by',
            'discharged_by_name',
            'prepared_by_doctor',
            'prepared_by_doctor_name',
            'discharge_summary_status',
            'discharge_summary_text',
            'discharge_remarks',
            'billing_cleared',
            'clearance_override_reason',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields


class AdmissionSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source='patient.uhid', read_only=True)
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)
    patient_mobile = serializers.CharField(source='patient.mobile_number', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    attending_doctor_name = serializers.CharField(source='attending_doctor.user.full_name', read_only=True)
    ward_name = serializers.CharField(source='ward.name', read_only=True)
    room_number = serializers.CharField(source='room.room_number', read_only=True)
    room_type = serializers.CharField(source='room.room_type', read_only=True)
    bed_identifier = serializers.CharField(source='bed.bed_identifier', read_only=True)
    admitted_by_name = serializers.CharField(source='admitted_by.full_name', read_only=True)
    discharge = DischargeSerializer(read_only=True)

    class Meta:
        model = Admission
        fields = [
            'id',
            'admission_number',
            'patient',
            'patient_uhid',
            'patient_name',
            'patient_mobile',
            'department',
            'department_name',
            'attending_doctor',
            'attending_doctor_name',
            'ward',
            'ward_name',
            'room',
            'room_number',
            'room_type',
            'bed',
            'bed_identifier',
            'admitted_by',
            'admitted_by_name',
            'admission_datetime',
            'admission_reason',
            'admission_fee',
            'status',
            'discharge',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'admission_number', 'admitted_by', 'status', 'discharge', 'created_at', 'updated_at']
        validators = []

    def validate(self, attrs):
        ward = attrs.get('ward')
        room = attrs.get('room')
        bed = attrs.get('bed')
        patient = attrs.get('patient')
        doctor = attrs.get('attending_doctor')

        if patient and patient.is_deleted:
            raise serializers.ValidationError({'patient': 'Archived patients cannot be admitted.'})

        if room and ward and room.ward_id != ward.id:
            raise serializers.ValidationError({'room': 'Selected room does not belong to the chosen ward.'})
        if bed and room and bed.room_id != room.id:
            raise serializers.ValidationError({'bed': 'Selected bed does not belong to the chosen room.'})

        if ward and not ward.is_active:
            raise serializers.ValidationError({'ward': 'Selected ward is inactive.'})
        if room and (not room.is_active or room.status == RoomBedStatus.MAINTENANCE):
            raise serializers.ValidationError({'room': 'Selected room is inactive or under maintenance.'})
        if bed and not bed.is_active:
            raise serializers.ValidationError({'bed': 'Selected bed is inactive.'})
        if doctor and not doctor.user.is_active:
            raise serializers.ValidationError({'attending_doctor': 'Selected attending doctor account is inactive.'})

        return attrs

    def create(self, validated_data):
        request = self.context['request']
        patient = validated_data['patient']
        bed = validated_data['bed']
        room = validated_data['room']

        with transaction.atomic():
            if Admission.objects.filter(patient=patient, status=Admission.Status.ACTIVE).exists():
                raise ConflictError(f'Patient {patient.uhid} already has an active admission.')

            # Atomic bed lock & transition (prevents race conditions / double allocation)
            updated_rows = Bed.objects.filter(
                pk=bed.pk,
                status=RoomBedStatus.AVAILABLE,
                is_active=True,
            ).update(status=RoomBedStatus.OCCUPIED, updated_at=timezone.now())

            if updated_rows != 1:
                raise ConflictError(f'Bed {bed.bed_identifier} is not available for admission.')

            try:
                admission = Admission.objects.create(
                    admitted_by=request.user,
                    status=Admission.Status.ACTIVE,
                    **validated_data,
                )
            except IntegrityError as exc:
                raise ConflictError('Bed or patient is already actively admitted.') from exc

            room.refresh_from_db()
            room.sync_status()

            if apps.is_installed('billing'):
                from billing.services import ensure_admission_invoice_and_fee
                ensure_admission_invoice_and_fee(admission, actor=request.user)

            pdf_rel_path = generate_admission_receipt_pdf(admission)
            admission.receipt_pdf_path = pdf_rel_path
            admission.save(update_fields=['receipt_pdf_path'])

        hospital = HospitalSettings.get_solo()
        enqueue_email(
            recipient_email=patient.email,
            recipient_name=patient.full_name,
            patient=patient,
            reference_number=admission.admission_number,
            event_type=EmailNotification.EventType.ADMISSION_CONFIRMED,
            subject=f'Admission Confirmed - {admission.admission_number}',
            heading='Inpatient Admission Confirmation',
            intro='Your hospital admission has been completed. Details of your ward, bed allocation, and attending physician are listed below.',
            details=[
                ('Admission Number', admission.admission_number),
                ('Department', admission.department.name),
                ('Attending Doctor', f'Dr. {admission.attending_doctor.user.full_name}'),
                ('Ward / Room / Bed', f'{admission.ward.name} / {admission.room.room_number} / {admission.bed.bed_identifier}'),
                ('Admission Date', timezone.localtime(admission.admission_datetime).strftime('%d %b %Y, %I:%M %p')),
                ('Hospital Helpline', hospital.calling_number),
            ],
            attachment_path=pdf_rel_path,
            attachment_filename=f'{admission.admission_number}_Receipt.pdf',
        )
        return admission


class PerformDischargeSerializer(serializers.Serializer):
    discharge_datetime = serializers.DateTimeField(default=timezone.now)
    discharge_remarks = serializers.CharField(required=False, allow_blank=True, default='')
    discharge_summary_status = serializers.ChoiceField(
        choices=Discharge.SummaryStatus.choices,
        required=False,
    )
    clearance_override_reason = serializers.CharField(required=False, allow_blank=True, default='')


class DoctorDischargeSummarySerializer(serializers.Serializer):
    discharge_summary_text = serializers.CharField()
    discharge_summary_status = serializers.ChoiceField(
        choices=[Discharge.SummaryStatus.PREPARED, Discharge.SummaryStatus.FINALIZED],
        default=Discharge.SummaryStatus.FINALIZED,
    )
