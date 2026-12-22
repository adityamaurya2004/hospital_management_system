"""Clinical medical records, immutable audit trail, and prescription models."""

import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone

from accounts.models import TimeStampedModel
from admissions.models import Admission, _next_sequence_code
from appointments.models import Appointment
from doctors.models import DoctorProfile
from patients.models import PatientProfile


class MedicalRecord(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    record_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    patient = models.ForeignKey(PatientProfile, on_delete=models.PROTECT, related_name='medical_records')
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.PROTECT, related_name='medical_records')
    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='medical_records',
    )
    admission = models.ForeignKey(
        Admission,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='medical_records',
    )

    visit_date = models.DateTimeField(default=timezone.now, db_index=True)
    symptoms = models.TextField()
    vital_signs = models.JSONField(default=dict, blank=True)
    diagnosis = models.TextField()
    treatment_plan = models.TextField()
    consultation_notes = models.TextField(blank=True, default='')
    follow_up_date = models.DateField(null=True, blank=True)
    is_finalized = models.BooleanField(default=False)

    class Meta:
        ordering = ['-visit_date']
        indexes = [
            models.Index(fields=['patient', 'visit_date']),
        ]

    def save(self, *args, **kwargs):
        if not self.record_number:
            self.record_number = _next_sequence_code(MedicalRecord, 'record_number', 'MR')
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.record_number} - {self.patient.uhid}'


class MedicalRecordAudit(models.Model):
    """Immutable clinical audit trail tracking creation, edits, and authorized viewing."""

    class Action(models.TextChoices):
        CREATED = 'CREATED', 'Created'
        UPDATED = 'UPDATED', 'Updated'
        VIEWED = 'VIEWED', 'Viewed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    medical_record = models.ForeignKey(MedicalRecord, on_delete=models.PROTECT, related_name='audit_trail')
    action = models.CharField(max_length=20, choices=Action.choices)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    changed_by_role = models.CharField(max_length=30, blank=True, default='')
    snapshot = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class Prescription(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    prescription_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    medical_record = models.ForeignKey(MedicalRecord, on_delete=models.PROTECT, related_name='prescriptions')
    patient = models.ForeignKey(PatientProfile, on_delete=models.PROTECT, related_name='prescriptions')
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.PROTECT, related_name='prescriptions')
    instructions = models.TextField(blank=True, default='')
    issued_at = models.DateTimeField(default=timezone.now)
    pdf_path = models.CharField(max_length=500, blank=True, default='')

    class Meta:
        ordering = ['-issued_at']

    def save(self, *args, **kwargs):
        if not self.prescription_number:
            self.prescription_number = _next_sequence_code(Prescription, 'prescription_number', 'RX')
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.prescription_number} - {self.patient.uhid}'


class PrescriptionMedicine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name='medicines')
    medicine = models.ForeignKey(
        'pharmacy.Medicine',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='prescription_items',
    )
    medicine_name = models.CharField(max_length=150)
    dosage = models.CharField(max_length=80)
    frequency = models.CharField(max_length=80)
    duration_days = models.PositiveSmallIntegerField(default=5)
    quantity = models.PositiveSmallIntegerField(default=10)
    instructions = models.CharField(max_length=255, blank=True, default='')

    class Meta:
        ordering = ['id']
