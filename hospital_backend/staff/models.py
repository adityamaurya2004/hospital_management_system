"""Staff profile model for hospital operational and clinical support staff."""

import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from accounts.models import CustomUser, TimeStampedModel
from departments.models import Department


class StaffProfile(TimeStampedModel):
    class Category(models.TextChoices):
        HOSPITAL_ADMIN = 'HOSPITAL_ADMIN', 'Hospital Admin'
        RECEPTIONIST = 'RECEPTIONIST', 'Receptionist'
        LAB_TECHNICIAN = 'LAB_TECHNICIAN', 'Lab Technician'
        PHARMACIST = 'PHARMACIST', 'Pharmacist'
        NURSE = 'NURSE', 'Nurse'
        HR = 'HR', 'HR Manager'
        SUPPORT = 'SUPPORT', 'Support Staff'

    class Shift(models.TextChoices):
        MORNING = 'MORNING', 'Morning (07:00 - 15:00)'
        EVENING = 'EVENING', 'Evening (15:00 - 23:00)'
        NIGHT = 'NIGHT', 'Night (23:00 - 07:00)'
        ROTATIONAL = 'ROTATIONAL', 'Rotational'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='staff_profile',
    )
    employee_code = models.CharField(max_length=30, unique=True, blank=True)
    staff_category = models.CharField(max_length=25, choices=Category.choices, db_index=True)
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='staff_members',
    )
    designation = models.CharField(max_length=120)
    shift = models.CharField(max_length=20, choices=Shift.choices, default=Shift.MORNING)
    joining_date = models.DateField(default=timezone.localdate)
    leaving_date = models.DateField(null=True, blank=True)
    phone_extension = models.CharField(max_length=30, blank=True, default='')
    notes = models.TextField(blank=True, default='')
    created_by_employee_id = models.CharField(max_length=20, blank=True, default='')
    updated_by_employee_id = models.CharField(max_length=20, blank=True, default='')
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ['user__full_name']

    def clean(self):
        super().clean()
        if self.user_id and self.user.primary_role == CustomUser.PrimaryRole.PATIENT:
            raise ValidationError('A Patient account cannot have a StaffProfile.')

    def save(self, *args, **kwargs):
        if not self.employee_code:
            prefix = f'STF-{timezone.localdate():%y}'
            count = StaffProfile.objects.count() + 1
            candidate = f'{prefix}-{count:04d}'
            while StaffProfile.objects.filter(employee_code=candidate).exists():
                count += 1
                candidate = f'{prefix}-{count:04d}'
            self.employee_code = candidate
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.employee_code} - {self.user.full_name} ({self.staff_category})'
