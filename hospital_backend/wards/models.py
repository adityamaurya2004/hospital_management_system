"""Ward, room category, room, and bed allocation models."""

import uuid
from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

from accounts.models import TimeStampedModel
from departments.models import Department


class RoomBedStatus(models.TextChoices):
    AVAILABLE = 'AVAILABLE', 'Available'
    OCCUPIED = 'OCCUPIED', 'Occupied'
    RESERVED = 'RESERVED', 'Reserved'
    MAINTENANCE = 'MAINTENANCE', 'Maintenance'


class RoomCategory(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80, unique=True)
    daily_room_charge = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('1000.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    daily_bed_charge = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('500.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    description = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['daily_room_charge', 'name']
        verbose_name_plural = 'Room Categories'

    def __str__(self) -> str:
        return f'{self.name} (Room: {self.daily_room_charge}, Bed: {self.daily_bed_charge})'


class Ward(TimeStampedModel):
    class GenderPolicy(models.TextChoices):
        ANY = 'ANY', 'All / General'
        MALE = 'MALE', 'Male Ward'
        FEMALE = 'FEMALE', 'Female Ward'
        PEDIATRIC = 'PEDIATRIC', 'Pediatric Ward'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=20, unique=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='wards')
    floor = models.CharField(max_length=50, blank=True, default='')
    gender_policy = models.CharField(max_length=15, choices=GenderPolicy.choices, default=GenderPolicy.ANY)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ['name']

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.name} ({self.code})'


class Room(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name='rooms')
    category = models.ForeignKey(RoomCategory, on_delete=models.PROTECT, related_name='rooms')
    room_number = models.CharField(max_length=30)
    room_type = models.CharField(max_length=80, help_text='e.g. Single Suite, Double Sharing, 6-Bed General, ICU Bay')
    status = models.CharField(
        max_length=20,
        choices=RoomBedStatus.choices,
        default=RoomBedStatus.AVAILABLE,
        db_index=True,
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ['ward__name', 'room_number']
        constraints = [
            models.UniqueConstraint(fields=['ward', 'room_number'], name='unique_room_per_ward'),
        ]

    def sync_status(self):
        """Synchronize room status from its active beds unless room is under manual maintenance."""
        if self.status == RoomBedStatus.MAINTENANCE:
            return
        active_beds = self.beds.filter(is_active=True)
        if not active_beds.exists():
            return
        statuses = set(active_beds.values_list('status', flat=True))
        if RoomBedStatus.AVAILABLE in statuses:
            next_status = RoomBedStatus.AVAILABLE
        elif RoomBedStatus.RESERVED in statuses:
            next_status = RoomBedStatus.RESERVED
        elif RoomBedStatus.OCCUPIED in statuses:
            next_status = RoomBedStatus.OCCUPIED
        else:
            next_status = RoomBedStatus.MAINTENANCE
        if self.status != next_status:
            self.status = next_status
            self.save(update_fields=['status', 'updated_at'])

    def __str__(self) -> str:
        return f'{self.ward.code} - Room {self.room_number}'


class Bed(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    room = models.ForeignKey(Room, on_delete=models.PROTECT, related_name='beds')
    bed_number = models.CharField(max_length=20)
    bed_identifier = models.CharField(max_length=60, unique=True, blank=True, db_index=True)
    status = models.CharField(
        max_length=20,
        choices=RoomBedStatus.choices,
        default=RoomBedStatus.AVAILABLE,
        db_index=True,
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ['room__ward__name', 'room__room_number', 'bed_number']
        constraints = [
            models.UniqueConstraint(fields=['room', 'bed_number'], name='unique_bed_per_room'),
        ]

    def save(self, *args, **kwargs):
        if not self.bed_identifier and self.room_id:
            self.bed_identifier = f'{self.room.ward.code}-{self.room.room_number}-{self.bed_number}'.upper()
        elif self.bed_identifier:
            self.bed_identifier = self.bed_identifier.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.bed_identifier} ({self.status})'
