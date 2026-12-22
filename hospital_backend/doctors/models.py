"""Doctor profile, weekly schedule, and leave models."""

import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from accounts.models import CustomUser, TimeStampedModel
from departments.models import Department


class DoctorProfile(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='doctor_profile',
    )
    employee_code = models.CharField(max_length=30, unique=True, blank=True)
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='doctors',
    )
    specialization = models.CharField(max_length=150)
    qualification = models.CharField(max_length=150, default='MBBS, MD')
    registration_number = models.CharField(max_length=80, unique=True)
    experience_years = models.PositiveSmallIntegerField(default=0)
    consultation_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('500.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    is_available = models.BooleanField(default=True, db_index=True)
    bio = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['user__full_name']

    def clean(self):
        super().clean()
        if self.user_id and self.user.clinical_role != CustomUser.ClinicalRole.DOCTOR:
            raise ValidationError('DoctorProfile can only be linked to a user with clinical_role=DOCTOR.')

    def save(self, *args, **kwargs):
        if not self.employee_code:
            prefix = f'DOC-{timezone.localdate():%y}'
            count = DoctorProfile.objects.count() + 1
            candidate = f'{prefix}-{count:04d}'
            while DoctorProfile.objects.filter(employee_code=candidate).exists():
                count += 1
                candidate = f'{prefix}-{count:04d}'
            self.employee_code = candidate
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'Dr. {self.user.full_name} ({self.department.code})'


class DoctorSchedule(TimeStampedModel):
    class Weekday(models.IntegerChoices):
        MONDAY = 0, 'Monday'
        TUESDAY = 1, 'Tuesday'
        WEDNESDAY = 2, 'Wednesday'
        THURSDAY = 3, 'Thursday'
        FRIDAY = 4, 'Friday'
        SATURDAY = 5, 'Saturday'
        SUNDAY = 6, 'Sunday'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='schedules')
    day_of_week = models.PositiveSmallIntegerField(
        choices=Weekday.choices,
        validators=[MinValueValidator(0), MaxValueValidator(6)],
    )
    start_time = models.TimeField()
    end_time = models.TimeField()
    slot_duration_minutes = models.PositiveSmallIntegerField(
        default=20,
        validators=[MinValueValidator(5), MaxValueValidator(180)],
    )
    max_patients_per_slot = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(20)],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['day_of_week', 'start_time']
        constraints = [
            models.UniqueConstraint(
                fields=['doctor', 'day_of_week', 'start_time'],
                name='unique_doctor_schedule_start',
            )
        ]

    def clean(self):
        super().clean()
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError('Schedule start_time must be earlier than end_time.')

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class DoctorLeave(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='leaves')
    leave_date = models.DateField(db_index=True)
    reason = models.CharField(max_length=255, blank=True, default='')

    class Meta:
        ordering = ['leave_date']
        constraints = [
            models.UniqueConstraint(fields=['doctor', 'leave_date'], name='unique_doctor_leave_date'),
        ]


def get_doctor_available_slots(doctor: DoctorProfile, target_date) -> list[dict]:
    """Compute concrete appointment slots and remaining capacity for a doctor on a given date."""
    if not doctor.is_available or not doctor.user.is_active:
        return []

    if DoctorLeave.objects.filter(doctor=doctor, leave_date=target_date).exists():
        return []

    schedules = doctor.schedules.filter(day_of_week=target_date.weekday(), is_active=True).order_by('start_time')
    if not schedules.exists():
        return []

    booked_map: dict = {}
    if apps.is_installed('appointments'):
        Appointment = apps.get_model('appointments', 'Appointment')
        active_appts = Appointment.objects.filter(
            doctor=doctor,
            appointment_date=target_date,
            status__in=['PENDING', 'CONFIRMED'],
        ).values('start_time').annotate(total=models.Count('id'))
        booked_map = {row['start_time']: row['total'] for row in active_appts}

    now_local = timezone.localtime()
    today_local = now_local.date()
    current_time_local = now_local.time()

    slots = []
    for sched in schedules:
        cursor = datetime.combine(target_date, sched.start_time)
        limit_dt = datetime.combine(target_date, sched.end_time)
        step = timedelta(minutes=sched.slot_duration_minutes)

        while cursor + step <= limit_dt:
            slot_start = cursor.time()
            slot_end = (cursor + step).time()
            cursor += step

            if target_date < today_local:
                continue
            if target_date == today_local and slot_start <= current_time_local:
                continue

            booked = booked_map.get(slot_start, 0)
            remaining = max(0, sched.max_patients_per_slot - booked)
            slots.append({
                'start_time': slot_start.strftime('%H:%M'),
                'end_time': slot_end.strftime('%H:%M'),
                'max_capacity': sched.max_patients_per_slot,
                'booked_count': booked,
                'remaining_capacity': remaining,
                'is_available': remaining > 0,
            })
    return slots
