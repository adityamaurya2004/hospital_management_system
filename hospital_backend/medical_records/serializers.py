"""Serializers and PDF generator for clinical medical records and prescriptions."""

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from config.pdf import render_hospital_pdf
from notifications.models import EmailNotification
from notifications.services import enqueue_email
from .models import MedicalRecord, MedicalRecordAudit, Prescription, PrescriptionMedicine


def generate_medical_record_pdf(record: MedicalRecord) -> str:
    vitals_text = ', '.join(
        f'{k.upper()}: {v}' for k, v in (record.vital_signs or {}).items() if v
    ) or 'Not recorded'
    rx_rows = [
        [
            rx.prescription_number,
            ', '.join(f'{m.medicine_name} ({m.dosage}, {m.frequency})' for m in rx.medicines.all()) or '—',
            timezone.localtime(rx.issued_at).strftime('%d %b %Y'),
        ]
        for rx in record.prescriptions.prefetch_related('medicines').all()
    ]
    return render_hospital_pdf(
        subfolder='medical_records',
        filename=f'{record.record_number}.pdf',
        document_title='CLINICAL CONSULTATION & MEDICAL REPORT',
        document_subtitle=f'Record No: {record.record_number}',
        metadata_rows=[
            ('Patient Name', record.patient.full_name),
            ('Patient ID (UHID)', record.patient.uhid),
            ('Doctor', f'Dr. {record.doctor.user.full_name}'),
            ('Department', record.doctor.department.name),
            ('Visit Date', timezone.localtime(record.visit_date).strftime('%d %b %Y, %I:%M %p')),
            ('Vitals', vitals_text),
        ],
        sections=[
            {
                'heading': 'Clinical Assessment',
                'type': 'kv',
                'rows': [
                    ('Symptoms', record.symptoms),
                    ('Diagnosis', record.diagnosis),
                    ('Treatment Plan', record.treatment_plan),
                    ('Consultation Notes', record.consultation_notes or '—'),
                ],
            },
            {
                'heading': 'Linked Prescriptions',
                'type': 'table',
                'headers': ['Prescription No', 'Medications', 'Issued'],
                'rows': rx_rows or [['—', 'No prescriptions attached', '—']],
            },
        ],
    )


def generate_prescription_pdf(prescription: Prescription) -> str:
    rows = [
        [
            med.medicine_name,
            med.dosage,
            med.frequency,
            f'{med.duration_days} day(s)',
            str(med.quantity),
            med.instructions or '—',
        ]
        for med in prescription.medicines.all()
    ]
    return render_hospital_pdf(
        subfolder='prescriptions',
        filename=f'{prescription.prescription_number}.pdf',
        document_title='MEDICAL PRESCRIPTION',
        document_subtitle=f'Prescription No: {prescription.prescription_number}',
        metadata_rows=[
            ('Patient Name', prescription.patient.full_name),
            ('Patient ID (UHID)', prescription.patient.uhid),
            ('Prescribing Doctor', f'Dr. {prescription.doctor.user.full_name}'),
            ('Department', prescription.doctor.department.name),
            ('Date Issued', timezone.localtime(prescription.issued_at).strftime('%d %b %Y, %I:%M %p')),
            ('Diagnosis', prescription.medical_record.diagnosis),
        ],
        sections=[
            {
                'heading': 'Prescribed Medications',
                'type': 'table',
                'headers': ['Medicine', 'Dosage', 'Frequency', 'Duration', 'Qty', 'Notes'],
                'rows': rows or [['No medications listed', '—', '—', '—', '—', '—']],
            },
            {
                'heading': 'Clinical Instructions',
                'type': 'text',
                'body': prescription.instructions or prescription.medical_record.treatment_plan,
            },
        ],
    )


class MedicalRecordAuditSerializer(serializers.ModelSerializer):
    changed_by_email = serializers.CharField(source='changed_by.email', read_only=True)

    class Meta:
        model = MedicalRecordAudit
        fields = ['id', 'action', 'changed_by', 'changed_by_email', 'changed_by_role', 'snapshot', 'created_at']
        read_only_fields = fields


class PrescriptionMedicineSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrescriptionMedicine
        fields = [
            'id',
            'medicine',
            'medicine_name',
            'dosage',
            'frequency',
            'duration_days',
            'quantity',
            'instructions',
        ]
        read_only_fields = ['id']


class PrescriptionSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source='patient.uhid', read_only=True)
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)
    doctor_name = serializers.CharField(source='doctor.user.full_name', read_only=True)
    department_name = serializers.CharField(source='doctor.department.name', read_only=True)
    diagnosis = serializers.CharField(source='medical_record.diagnosis', read_only=True)
    medicines = PrescriptionMedicineSerializer(many=True)

    class Meta:
        model = Prescription
        fields = [
            'id',
            'prescription_number',
            'medical_record',
            'patient',
            'patient_uhid',
            'patient_name',
            'doctor',
            'doctor_name',
            'department_name',
            'diagnosis',
            'instructions',
            'issued_at',
            'medicines',
            'created_at',
        ]
        read_only_fields = ['id', 'prescription_number', 'patient', 'doctor', 'issued_at', 'created_at']

    def validate_medicines(self, value):
        if not value:
            raise serializers.ValidationError('Include at least one medicine in a prescription.')
        return value

    def create(self, validated_data):
        medicines_data = validated_data.pop('medicines')
        request = self.context['request']
        doctor_profile = getattr(request.user, 'doctor_profile', None)
        if not doctor_profile:
            raise serializers.ValidationError('Only an authorized doctor can issue prescriptions.')

        medical_record = validated_data['medical_record']
        with transaction.atomic():
            prescription = Prescription.objects.create(
                medical_record=medical_record,
                patient=medical_record.patient,
                doctor=doctor_profile,
                instructions=validated_data.get('instructions', ''),
            )
            for med in medicines_data:
                med_obj = med.get('medicine')
                med_name = med.get('medicine_name') or (med_obj.name if med_obj else '')
                PrescriptionMedicine.objects.create(
                    prescription=prescription,
                    medicine=med_obj,
                    medicine_name=med_name,
                    dosage=med['dosage'],
                    frequency=med['frequency'],
                    duration_days=med.get('duration_days', 5),
                    quantity=med.get('quantity', 10),
                    instructions=med.get('instructions', ''),
                )
            pdf_rel = generate_prescription_pdf(prescription)
            prescription.pdf_path = pdf_rel
            prescription.save(update_fields=['pdf_path'])

        enqueue_email(
            recipient_email=prescription.patient.email,
            recipient_name=prescription.patient.full_name,
            patient=prescription.patient,
            reference_number=prescription.prescription_number,
            event_type=EmailNotification.EventType.PRESCRIPTION_ISSUED,
            subject=f'New Prescription Issued - {prescription.prescription_number}',
            heading='Prescription & Consultation Summary',
            intro='Your doctor has issued a new prescription. Please review the attached PDF document or access it from your Patient Portal.',
            details=[
                ('Prescription No', prescription.prescription_number),
                ('Doctor', f'Dr. {doctor_profile.user.full_name}'),
                ('Department', doctor_profile.department.name),
                ('Medications Count', str(len(medicines_data))),
            ],
            attachment_path=pdf_rel,
            attachment_filename=f'{prescription.prescription_number}.pdf',
        )
        return prescription


class MedicalRecordSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source='patient.uhid', read_only=True)
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)
    doctor_name = serializers.CharField(source='doctor.user.full_name', read_only=True)
    department_name = serializers.CharField(source='doctor.department.name', read_only=True)
    prescriptions = PrescriptionSerializer(many=True, read_only=True)
    audit_trail = MedicalRecordAuditSerializer(many=True, read_only=True)

    class Meta:
        model = MedicalRecord
        fields = [
            'id',
            'record_number',
            'patient',
            'patient_uhid',
            'patient_name',
            'doctor',
            'doctor_name',
            'department_name',
            'appointment',
            'admission',
            'visit_date',
            'symptoms',
            'vital_signs',
            'diagnosis',
            'treatment_plan',
            'consultation_notes',
            'follow_up_date',
            'is_finalized',
            'prescriptions',
            'audit_trail',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'record_number', 'doctor', 'prescriptions', 'audit_trail', 'created_at', 'updated_at']

    def _snapshot(self, record: MedicalRecord) -> dict:
        return {
            'symptoms': record.symptoms,
            'vital_signs': record.vital_signs,
            'diagnosis': record.diagnosis,
            'treatment_plan': record.treatment_plan,
            'consultation_notes': record.consultation_notes,
            'is_finalized': record.is_finalized,
        }

    def create(self, validated_data):
        request = self.context['request']
        doctor_profile = getattr(request.user, 'doctor_profile', None)
        if not doctor_profile:
            raise serializers.ValidationError('Doctor profile is required to record clinical notes.')

        with transaction.atomic():
            record = MedicalRecord.objects.create(doctor=doctor_profile, **validated_data)
            MedicalRecordAudit.objects.create(
                medical_record=record,
                action=MedicalRecordAudit.Action.CREATED,
                changed_by=request.user,
                changed_by_role=request.user.effective_role,
                snapshot=self._snapshot(record),
            )
            if record.appointment and record.appointment.status in {'PENDING', 'CONFIRMED'}:
                record.appointment.status = 'COMPLETED'
                record.appointment.save(update_fields=['status', 'updated_at'])
        return record

    def update(self, instance, validated_data):
        request = self.context['request']
        with transaction.atomic():
            for attr, val in validated_data.items():
                setattr(instance, attr, val)
            instance.save()
            MedicalRecordAudit.objects.create(
                medical_record=instance,
                action=MedicalRecordAudit.Action.UPDATED,
                changed_by=request.user,
                changed_by_role=request.user.effective_role,
                snapshot=self._snapshot(instance),
            )
        return instance
