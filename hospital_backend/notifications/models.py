"""Persistent email notification log and background dispatch queue."""

import uuid
from django.db import models
from accounts.models import TimeStampedModel


class EmailNotification(TimeStampedModel):
    class EventType(models.TextChoices):
        PATIENT_WELCOME = 'PATIENT_WELCOME', 'Patient Welcome & Registration'
        APPOINTMENT_REQUEST = 'APPOINTMENT_REQUEST', 'Appointment Request Received'
        APPOINTMENT_CONFIRMED = 'APPOINTMENT_CONFIRMED', 'Appointment Confirmed'
        APPOINTMENT_CANCELLED = 'APPOINTMENT_CANCELLED', 'Appointment Cancelled'
        APPOINTMENT_RESCHEDULED = 'APPOINTMENT_RESCHEDULED', 'Appointment Rescheduled'
        APPOINTMENT_REMINDER = 'APPOINTMENT_REMINDER', 'Appointment Reminder'
        LAB_REPORT_READY = 'LAB_REPORT_READY', 'Laboratory Report Ready'
        PRESCRIPTION_ISSUED = 'PRESCRIPTION_ISSUED', 'Prescription Issued'
        ADMISSION_CONFIRMED = 'ADMISSION_CONFIRMED', 'Admission Confirmation'
        DISCHARGE_SUMMARY = 'DISCHARGE_SUMMARY', 'Discharge Summary & Final Bill'
        PAYMENT_RECEIPT = 'PAYMENT_RECEIPT', 'Payment Successful & Receipt'
        PAYMENT_REMINDER = 'PAYMENT_REMINDER', 'Pending Payment Reminder'
        REFUND_CONFIRMATION = 'REFUND_CONFIRMATION', 'Refund Confirmation'
        OTHER = 'OTHER', 'Other Notification'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        SENT = 'SENT', 'Sent'
        FAILED = 'FAILED', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient_email = models.EmailField(db_index=True)
    patient = models.ForeignKey(
        'patients.PatientProfile',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='email_notifications',
    )
    patient_uhid = models.CharField(max_length=32, blank=True, default='', db_index=True)
    reference_number = models.CharField(max_length=60, blank=True, default='', db_index=True)
    event_type = models.CharField(max_length=40, choices=EventType.choices, default=EventType.OTHER, db_index=True)
    subject = models.CharField(max_length=255)
    body_text = models.TextField()
    body_html = models.TextField(blank=True, default='')
    attachment_path = models.CharField(max_length=500, blank=True, default='')
    attachment_filename = models.CharField(max_length=255, blank=True, default='')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.TextField(blank=True, default='')
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['event_type', 'created_at']),
        ]

    def __str__(self) -> str:
        return f'[{self.status}] {self.event_type} -> {self.recipient_email}'
