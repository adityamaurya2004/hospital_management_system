"""Laboratory test catalog, doctor test requests, and verified private lab report models."""

import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from accounts.models import TimeStampedModel
from admissions.models import Admission, _next_sequence_code
from doctors.models import DoctorProfile
from medical_records.models import MedicalRecord
from patients.models import PatientProfile


class LaboratoryTest(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    test_code = models.CharField(max_length=30, unique=True, db_index=True)
    name = models.CharField(max_length=150, db_index=True)
    category = models.CharField(max_length=80, default='Pathology')
    sample_type = models.CharField(max_length=80, default='Blood')
    normal_range = models.CharField(max_length=150, blank=True, default='')
    unit = models.CharField(max_length=40, blank=True, default='')
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    turnaround_hours = models.PositiveSmallIntegerField(default=24)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ['name']

    def save(self, *args, **kwargs):
        if self.test_code:
            self.test_code = self.test_code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.name} ({self.test_code})'


class LabTestRequest(TimeStampedModel):
    class Priority(models.TextChoices):
        ROUTINE = 'ROUTINE', 'Routine'
        URGENT = 'URGENT', 'Urgent'
        STAT = 'STAT', 'STAT (Immediate)'

    class Status(models.TextChoices):
        REQUESTED = 'REQUESTED', 'Requested'
        SAMPLE_COLLECTED = 'SAMPLE_COLLECTED', 'Sample Collected'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        RESULT_RECORDED = 'RESULT_RECORDED', 'Result Recorded'
        VERIFIED = 'VERIFIED', 'Verified'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    patient = models.ForeignKey(PatientProfile, on_delete=models.PROTECT, related_name='lab_requests')
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.PROTECT, related_name='lab_requests')
    doctor_employee_id = models.CharField(max_length=30, blank=True, default='', db_index=True)
    medical_record = models.ForeignKey(
        MedicalRecord,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lab_requests',
    )
    admission = models.ForeignKey(
        Admission,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lab_requests',
    )
    test = models.ForeignKey(LaboratoryTest, on_delete=models.PROTECT, related_name='requests')
    assigned_technician = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_lab_requests',
    )
    priority = models.CharField(max_length=15, choices=Priority.choices, default=Priority.ROUTINE)
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    clinical_notes = models.TextField(blank=True, default='')
    requested_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-requested_at']
        indexes = [
            models.Index(fields=['patient', 'status']),
            models.Index(fields=['status', 'requested_at']),
        ]

    def save(self, *args, **kwargs):
        if not self.request_number:
            self.request_number = _next_sequence_code(LabTestRequest, 'request_number', 'LAB')
        if self.doctor_id and not self.doctor_employee_id:
            self.doctor_employee_id = self.doctor.user.employee_id or self.doctor.employee_code or ''
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.request_number} - {self.test.name} ({self.patient.uhid})'


class LabReport(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    report_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    lab_request = models.OneToOneField(LabTestRequest, on_delete=models.PROTECT, related_name='report')
    result_value = models.TextField()
    reference_range = models.CharField(max_length=150, blank=True, default='')
    result_notes = models.TextField(blank=True, default='')
    is_abnormal = models.BooleanField(default=False)

    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='recorded_lab_reports',
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_lab_reports',
    )
    verified_at = models.DateTimeField(null=True, blank=True)

    uploaded_file_path = models.CharField(max_length=500, blank=True, default='')
    generated_pdf_path = models.CharField(max_length=500, blank=True, default='')

    class Meta:
        ordering = ['-recorded_at']

    def save(self, *args, **kwargs):
        if not self.report_number:
            self.report_number = _next_sequence_code(LabReport, 'report_number', 'LREP')
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.report_number} - {self.lab_request.request_number}'
