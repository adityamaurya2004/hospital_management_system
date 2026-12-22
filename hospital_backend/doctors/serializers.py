"""Serializers for doctor profiles, schedules, leaves, and slot availability."""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from accounts.models import CustomUser, validate_ten_digit_mobile
from .models import DoctorLeave, DoctorProfile, DoctorSchedule

User = get_user_model()


class DoctorScheduleSerializer(serializers.ModelSerializer):
    day_name = serializers.CharField(source='get_day_of_week_display', read_only=True)

    class Meta:
        model = DoctorSchedule
        fields = [
            'id',
            'doctor',
            'day_of_week',
            'day_name',
            'start_time',
            'end_time',
            'slot_duration_minutes',
            'max_patients_per_slot',
            'is_active',
        ]
        read_only_fields = ['id', 'day_name']

    def validate(self, attrs):
        start = attrs.get('start_time', getattr(self.instance, 'start_time', None))
        end = attrs.get('end_time', getattr(self.instance, 'end_time', None))
        if start and end and start >= end:
            raise serializers.ValidationError('Start time must be earlier than end time.')
        return attrs


class DoctorLeaveSerializer(serializers.ModelSerializer):
    class Meta:
        model = DoctorLeave
        fields = ['id', 'doctor', 'leave_date', 'reason', 'created_at']
        read_only_fields = ['id', 'created_at']


class PublicDoctorSerializer(serializers.ModelSerializer):
    """Safe doctor directory payload for patients, public WhatsApp modal, and receptionists."""

    full_name = serializers.CharField(source='user.full_name', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    department_code = serializers.CharField(source='department.code', read_only=True)
    schedules = DoctorScheduleSerializer(many=True, read_only=True)

    class Meta:
        model = DoctorProfile
        fields = [
            'id',
            'full_name',
            'department',
            'department_name',
            'department_code',
            'specialization',
            'qualification',
            'experience_years',
            'consultation_fee',
            'is_available',
            'bio',
            'schedules',
        ]
        read_only_fields = fields


class DoctorProfileSerializer(serializers.ModelSerializer):
    """Full doctor profile serializer for Hospital Admin, Super Admin, and Doctor self-view."""

    full_name = serializers.CharField(source='user.full_name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    employee_id = serializers.CharField(source='user.employee_id', read_only=True)
    mobile_number = serializers.CharField(source='user.mobile_number', read_only=True)
    user_is_active = serializers.BooleanField(source='user.is_active', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    schedules = DoctorScheduleSerializer(many=True, read_only=True)

    # Optional inline user creation fields (Super Admin only when user not supplied)
    user_email = serializers.EmailField(write_only=True, required=False)
    user_full_name = serializers.CharField(write_only=True, required=False)
    user_mobile_number = serializers.CharField(write_only=True, required=False, allow_blank=True)
    user_password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = DoctorProfile
        fields = [
            'id',
            'user',
            'full_name',
            'email',
            'employee_id',
            'mobile_number',
            'user_is_active',
            'employee_code',
            'department',
            'department_name',
            'specialization',
            'qualification',
            'registration_number',
            'experience_years',
            'consultation_fee',
            'is_available',
            'bio',
            'schedules',
            'created_at',
            'updated_at',
            'user_email',
            'user_full_name',
            'user_mobile_number',
            'user_password',
        ]
        read_only_fields = ['id', 'employee_code', 'created_at', 'updated_at']
        extra_kwargs = {'user': {'required': False}}

    def validate(self, attrs):
        request = self.context['request']
        if self.instance is None:
            has_user = attrs.get('user') is not None
            has_inline_user = bool(attrs.get('user_email'))
            if not has_user and not has_inline_user:
                raise serializers.ValidationError('Provide either an existing Doctor user ID or new user_email, user_full_name, and user_password.')
            if has_inline_user:
                if not (request.user.is_super_admin or request.user.is_hr):
                    raise serializers.ValidationError('Only HR or Super Admin can create new doctor login accounts.')
                if not attrs.get('user_full_name') or not attrs.get('user_password'):
                    raise serializers.ValidationError('user_full_name and user_password are required to create a new doctor user.')
                validate_password(attrs['user_password'])
                if User.objects.filter(email__iexact=attrs['user_email'].strip()).exists():
                    raise serializers.ValidationError({'user_email': 'A user with this email already exists.'})
                try:
                    mobile = validate_ten_digit_mobile(attrs.get('user_mobile_number'))
                except DjangoValidationError as exc:
                    raise serializers.ValidationError({'user_mobile_number': exc.messages})
                attrs['user_mobile_number'] = mobile or ''
                if mobile and User.objects.filter(mobile_number=mobile).exists():
                    raise serializers.ValidationError({'user_mobile_number': 'A user with this mobile number already exists.'})
            elif attrs['user'].clinical_role != CustomUser.ClinicalRole.DOCTOR:
                raise serializers.ValidationError({'user': 'Selected user must have clinical_role=DOCTOR.'})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user_email = validated_data.pop('user_email', None)
        user_full_name = validated_data.pop('user_full_name', None)
        user_mobile = validated_data.pop('user_mobile_number', None) or None
        user_password = validated_data.pop('user_password', None)

        if user_email:
            actor = self.context['request'].user
            user = User.objects.create_user(
                email=user_email,
                password=user_password,
                full_name=user_full_name,
                mobile_number=user_mobile,
                primary_role=None,
                clinical_role=CustomUser.ClinicalRole.DOCTOR,
                is_verified=True,
                created_by=actor,
                updated_by=actor,
            )
            validated_data['user'] = user

        try:
            return super().create(validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)
