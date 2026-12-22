"""Patient profile model with unique UHID generation and soft-deletion retention."""

import uuid
from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, transaction
from django.utils import timezone

from accounts.models import (
    TimeStampedModel,
    ten_digit_mobile_validator,
    validate_ten_digit_mobile,
)


def generate_unique_uhid() -> str:
    """Generate a unique Hospital UHID like HMS-2026-000001."""
    year = timezone.localdate().year
    prefix = f'HMS-{year}-'
    last_uhid = (
        PatientProfile.objects.filter(uhid__startswith=prefix)
        .order_by('-uhid')
        .values_list('uhid', flat=True)
        .first()
    )
    next_seq = 1
    if last_uhid:
        try:
            next_seq = int(last_uhid.split('-')[-1]) + 1
        except (ValueError, IndexError):
            next_seq = PatientProfile.objects.count() + 1

    candidate = f'{prefix}{next_seq:06d}'
    while PatientProfile.objects.filter(uhid=candidate).exists():
        next_seq += 1
        candidate = f'{prefix}{next_seq:06d}'
    return candidate


class PatientProfile(TimeStampedModel):
    class Gender(models.TextChoices):
        MALE = 'MALE', 'Male'
        FEMALE = 'FEMALE', 'Female'
        OTHER = 'OTHER', 'Other'

    class BloodGroup(models.TextChoices):
        A_POS = 'A+', 'A+'
        A_NEG = 'A-', 'A-'
        B_POS = 'B+', 'B+'
        B_NEG = 'B-', 'B-'
        AB_POS = 'AB+', 'AB+'
        AB_NEG = 'AB-', 'AB-'
        O_POS = 'O+', 'O+'
        O_NEG = 'O-', 'O-'
        UNKNOWN = 'UNKNOWN', 'Unknown'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='patient_profile',
    )
    uhid = models.CharField(max_length=24, unique=True, blank=True, db_index=True)
    full_name = models.CharField(max_length=150, db_index=True)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=10, choices=Gender.choices)
    mobile_number = models.CharField(
        max_length=10,
        unique=True,
        db_index=True,
        validators=[ten_digit_mobile_validator],
    )
    email = models.EmailField(unique=True, db_index=True)

    address = models.TextField()
    city = models.CharField(max_length=100, blank=True, default='')
    state = models.CharField(max_length=100, blank=True, default='')
    postal_code = models.CharField(max_length=20, blank=True, default='')

    emergency_contact_name = models.CharField(max_length=150)
    emergency_contact_phone = models.CharField(
        max_length=10,
        validators=[ten_digit_mobile_validator],
    )
    emergency_contact_relation = models.CharField(max_length=60, blank=True, default='')

    blood_group = models.CharField(
        max_length=10,
        choices=BloodGroup.choices,
        blank=True,
        default='',
    )
    allergies = models.TextField(blank=True, default='')
    chronic_conditions = models.TextField(blank=True, default='')

    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='registered_patients',
    )
    is_deleted = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['full_name', 'mobile_number']),
        ]

    @property
    def is_currently_admitted(self) -> bool:
        if not apps.is_installed('admissions'):
            return False
        Admission = apps.get_model('admissions', 'Admission')
        return Admission.objects.filter(patient=self, status='ACTIVE').exists()

    def clean(self):
        super().clean()
        if self.date_of_birth and self.date_of_birth > timezone.localdate():
            raise ValidationError({'date_of_birth': 'Date of birth cannot be in the future.'})

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        self.mobile_number = validate_ten_digit_mobile(self.mobile_number) or ''
        self.emergency_contact_phone = validate_ten_digit_mobile(self.emergency_contact_phone) or ''
        if not self.uhid:
            self.uhid = generate_unique_uhid()
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.uhid} - {self.full_name}'
