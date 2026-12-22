"""Serializers for hospital staff profiles."""

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from accounts.models import CustomUser
from .models import StaffProfile

User = get_user_model()


class StaffProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='user.full_name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    employee_id = serializers.CharField(source='user.employee_id', read_only=True)
    mobile_number = serializers.CharField(source='user.mobile_number', read_only=True)
    effective_role = serializers.CharField(source='user.effective_role', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)

    class Meta:
        model = StaffProfile
        fields = [
            'id',
            'user',
            'full_name',
            'email',
            'employee_id',
            'mobile_number',
            'effective_role',
            'employee_code',
            'staff_category',
            'department',
            'department_name',
            'designation',
            'shift',
            'joining_date',
            'phone_extension',
            'notes',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'employee_code', 'created_at', 'updated_at']

    def validate_user(self, value):
        if value.primary_role == CustomUser.PrimaryRole.PATIENT:
            raise serializers.ValidationError('Patient users cannot be assigned a staff profile.')
        return value

    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)
