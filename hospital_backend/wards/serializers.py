"""Serializers for wards, room categories, rooms, and beds."""

from django.apps import apps
from rest_framework import serializers
from .models import Bed, Room, RoomCategory, Ward


class RoomCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = RoomCategory
        fields = [
            'id',
            'name',
            'daily_room_charge',
            'daily_bed_charge',
            'description',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class WardSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)
    total_beds = serializers.SerializerMethodField()
    available_beds = serializers.SerializerMethodField()
    occupied_beds = serializers.SerializerMethodField()

    class Meta:
        model = Ward
        fields = [
            'id',
            'name',
            'code',
            'department',
            'department_name',
            'floor',
            'gender_policy',
            'is_active',
            'total_beds',
            'available_beds',
            'occupied_beds',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'total_beds', 'available_beds', 'occupied_beds', 'created_at', 'updated_at']

    def get_total_beds(self, obj) -> int:
        return Bed.objects.filter(room__ward=obj, is_active=True).count()

    def get_available_beds(self, obj) -> int:
        return Bed.objects.filter(room__ward=obj, is_active=True, status='AVAILABLE').count()

    def get_occupied_beds(self, obj) -> int:
        return Bed.objects.filter(room__ward=obj, is_active=True, status='OCCUPIED').count()


class RoomSerializer(serializers.ModelSerializer):
    ward_name = serializers.CharField(source='ward.name', read_only=True)
    ward_code = serializers.CharField(source='ward.code', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    daily_room_charge = serializers.DecimalField(
        source='category.daily_room_charge',
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )
    daily_bed_charge = serializers.DecimalField(
        source='category.daily_bed_charge',
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )
    bed_count = serializers.SerializerMethodField()
    available_bed_count = serializers.SerializerMethodField()

    class Meta:
        model = Room
        fields = [
            'id',
            'ward',
            'ward_name',
            'ward_code',
            'category',
            'category_name',
            'daily_room_charge',
            'daily_bed_charge',
            'room_number',
            'room_type',
            'status',
            'is_active',
            'bed_count',
            'available_bed_count',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'bed_count', 'available_bed_count', 'created_at', 'updated_at']

    def get_bed_count(self, obj) -> int:
        return obj.beds.filter(is_active=True).count()

    def get_available_bed_count(self, obj) -> int:
        return obj.beds.filter(is_active=True, status='AVAILABLE').count()


class BedSerializer(serializers.ModelSerializer):
    room_number = serializers.CharField(source='room.room_number', read_only=True)
    room_type = serializers.CharField(source='room.room_type', read_only=True)
    room_status = serializers.CharField(source='room.status', read_only=True)
    ward_id = serializers.UUIDField(source='room.ward_id', read_only=True)
    ward_name = serializers.CharField(source='room.ward.name', read_only=True)
    ward_code = serializers.CharField(source='room.ward.code', read_only=True)
    department_name = serializers.CharField(source='room.ward.department.name', read_only=True)
    category_name = serializers.CharField(source='room.category.name', read_only=True)
    daily_room_charge = serializers.DecimalField(
        source='room.category.daily_room_charge',
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )
    daily_bed_charge = serializers.DecimalField(
        source='room.category.daily_bed_charge',
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )
    current_admission = serializers.SerializerMethodField()

    class Meta:
        model = Bed
        fields = [
            'id',
            'room',
            'room_number',
            'room_type',
            'room_status',
            'ward_id',
            'ward_name',
            'ward_code',
            'department_name',
            'category_name',
            'daily_room_charge',
            'daily_bed_charge',
            'bed_number',
            'bed_identifier',
            'status',
            'is_active',
            'current_admission',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'current_admission', 'created_at', 'updated_at']

    def get_current_admission(self, obj):
        if not apps.is_installed('admissions'):
            return None
        Admission = apps.get_model('admissions', 'Admission')
        active = (
            Admission.objects.select_related('patient', 'attending_doctor__user')
            .filter(bed=obj, status='ACTIVE')
            .first()
        )
        if active:
            return {
                'admission_id': str(active.id),
                'admission_number': active.admission_number,
                'patient_id': str(active.patient_id),
                'patient_uhid': active.patient.uhid,
                'patient_name': active.patient.full_name,
                'attending_doctor': active.attending_doctor.user.full_name,
                'admission_datetime': active.admission_datetime.isoformat(),
                'discharge_status': 'ACTIVE_INPATIENT',
            }
        last_admission = (
            Admission.objects.select_related('patient')
            .filter(bed=obj)
            .order_by('-admission_datetime')
            .first()
        )
        if last_admission:
            return {
                'admission_id': str(last_admission.id),
                'admission_number': last_admission.admission_number,
                'patient_uhid': last_admission.patient.uhid,
                'patient_name': last_admission.patient.full_name,
                'admission_datetime': last_admission.admission_datetime.isoformat(),
                'discharge_status': last_admission.status,
            }
        return None
