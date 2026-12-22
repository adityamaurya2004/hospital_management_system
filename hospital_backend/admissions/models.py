"""Admission and Discharge models with database-level double-allocation protection."""

import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from accounts.models import TimeStampedModel
from departments.models import Department
from doctors.models import DoctorProfile
from patients.models import PatientProfile
from wards.models import Bed, Room, Ward


def _next_sequence_code(model_cls, field_name: str, prefix_code: str) -> str:
    year = timezone.localdate().year
    prefix = f'{prefix_code}-{year}-'
    last_val = (
        model_cls.objects.filter(**{f'{field_name}__startswith': prefix})
        .order_by(f'-{field_name}')
        .values_list(field_name, flat=True)
        .first()
    )
    seq = 1
    if last_val:
        try:
            seq = int(last_val.split('-')[-1]) + 1
        except (ValueError, IndexError):
            seq = model_cls.objects.count() + 1
    candidate = f'{prefix}{seq:06d}'
    while model_cls.objects.filter(**{field_name: candidate}).exists():
        seq += 1
        candidate = f'{prefix}{seq:06d}'
    return candidate


class Admission(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active Inpatient'
        DISCHARGED = 'DISCHARGED', 'Discharged'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    admission_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    patient = models.ForeignKey(PatientProfile, on_delete=models.PROTECT, related_name='admissions')
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='admissions')
    attending_doctor = models.ForeignKey(DoctorProfile, on_delete=models.PROTECT, related_name='admissions')
    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name='admissions')
    room = models.ForeignKey(Room, on_delete=models.PROTECT, related_name='admissions')
    bed = models.ForeignKey(Bed, on_delete=models.PROTECT, related_name='admissions')
    admitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='admitted_patients',
    )

    admission_datetime = models.DateTimeField(default=timezone.now, db_index=True)
    admission_reason = models.TextField()
    admission_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('500.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    receipt_pdf_path = models.CharField(max_length=500, blank=True, default='')

    class Meta:
        ordering = ['-admission_datetime']
        constraints = [
            models.UniqueConstraint(
                fields=['bed'],
                condition=Q(status='ACTIVE'),
                name='unique_active_admission_per_bed',
            ),
            models.UniqueConstraint(
                fields=['patient'],
                condition=Q(status='ACTIVE'),
                name='unique_active_admission_per_patient',
            ),
        ]
        indexes = [
            models.Index(fields=['patient', 'status']),
            models.Index(fields=['status', 'admission_datetime']),
        ]

    def save(self, *args, **kwargs):
        if not self.admission_number:
            self.admission_number = _next_sequence_code(Admission, 'admission_number', 'ADM')
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.admission_number} - {self.patient.uhid} ({self.status})'


class Discharge(TimeStampedModel):
    class SummaryStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending Clinical Summary'
        PREPARED = 'PREPARED', 'Prepared by Doctor'
        FINALIZED = 'FINALIZED', 'Finalized'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    discharge_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    admission = models.OneToOneField(Admission, on_delete=models.PROTECT, related_name='discharge')
    discharge_datetime = models.DateTimeField(null=True, blank=True, db_index=True)
    discharged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='discharges_processed',
    )
    prepared_by_doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='prepared_discharges',
    )

    discharge_summary_status = models.CharField(
        max_length=20,
        choices=SummaryStatus.choices,
        default=SummaryStatus.PENDING,
    )
    discharge_summary_text = models.TextField(blank=True, default='')
    discharge_remarks = models.TextField(blank=True, default='')

    billing_cleared = models.BooleanField(default=False)
    clearance_override_reason = models.TextField(blank=True, default='')
    summary_pdf_path = models.CharField(max_length=500, blank=True, default='')

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.discharge_number:
            self.discharge_number = _next_sequence_code(Discharge, 'discharge_number', 'DIS')
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.discharge_number} - {self.admission.admission_number}'
