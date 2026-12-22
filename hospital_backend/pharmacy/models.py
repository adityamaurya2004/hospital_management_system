"""Pharmacy inventory and prescription dispensing models."""

import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from accounts.models import TimeStampedModel
from admissions.models import _next_sequence_code
from patients.models import PatientProfile


class Medicine(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30, unique=True, db_index=True)
    name = models.CharField(max_length=150, db_index=True)
    generic_name = models.CharField(max_length=150, blank=True, default='')
    category = models.CharField(max_length=80, blank=True, default='General')
    unit = models.CharField(max_length=30, default='Tablet')
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    stock_quantity = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=20)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ['name']

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.name} ({self.code})'


class PharmacyDispense(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dispense_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    prescription = models.ForeignKey(
        'medical_records.Prescription',
        on_delete=models.PROTECT,
        related_name='dispenses',
    )
    patient = models.ForeignKey(
        PatientProfile,
        on_delete=models.PROTECT,
        related_name='pharmacy_dispenses',
    )
    dispensed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='pharmacy_dispenses',
    )
    items = models.JSONField(default=list)
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    notes = models.TextField(blank=True, default='')
    dispensed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-dispensed_at']

    def save(self, *args, **kwargs):
        if not self.dispense_number:
            self.dispense_number = _next_sequence_code(PharmacyDispense, 'dispense_number', 'PHM')
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.dispense_number} - {self.patient.uhid}'
