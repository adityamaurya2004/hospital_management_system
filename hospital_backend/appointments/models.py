"""Appointment model with status lifecycle and slot validation."""

import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone

from accounts.models import TimeStampedModel
from admissions.models import _next_sequence_code
from departments.models import Department
from doctors.models import DoctorProfile
from patients.models import PatientProfile


class Appointment(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'
        NO_SHOW = 'NO_SHOW', 'No Show'

    class BookingSource(models.TextChoices):
        PATIENT_PORTAL = 'PATIENT_PORTAL', 'Patient Portal'
        RECEPTION = 'RECEPTION', 'Reception Desk'
        WHATSAPP_REQUEST = 'WHATSAPP_REQUEST', 'WhatsApp Request'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    appointment_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    patient = models.ForeignKey(PatientProfile, on_delete=models.PROTECT, related_name='appointments')
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='appointments')
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.PROTECT, related_name='appointments')

    appointment_date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    booking_source = models.CharField(
        max_length=25,
        choices=BookingSource.choices,
        default=BookingSource.PATIENT_PORTAL,
    )
    reason = models.TextField(blank=True, default='')
    notes = models.TextField(blank=True, default='')

    cancellation_reason = models.CharField(max_length=255, blank=True, default='')
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cancelled_appointments',
    )
    rescheduled_from = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='rescheduled_children',
    )
    reminder_sent = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_appointments',
    )

    class Meta:
        ordering = ['-appointment_date', '-start_time']
        indexes = [
            models.Index(fields=['doctor', 'appointment_date', 'status']),
            models.Index(fields=['patient', 'appointment_date']),
        ]

    def save(self, *args, **kwargs):
        if not self.appointment_number:
            self.appointment_number = _next_sequence_code(Appointment, 'appointment_number', 'APT')
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.appointment_number} - {self.patient.uhid} ({self.appointment_date} {self.start_time:%H:%M})'
