"""Serializers for authentication, OTP, password management, and self-service profile."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .middleware import is_user_idle_exempt
from .models import validate_ten_digit_mobile
from .utils import get_header_motivational_message, get_user_designation

User = get_user_model()


class UserSummarySerializer(serializers.ModelSerializer):
    """Read-only safe representation of the authenticated user."""

    effective_role = serializers.ReadOnlyField()
    designation = serializers.SerializerMethodField()
    motivational_message = serializers.SerializerMethodField()
    idle_exempt = serializers.SerializerMethodField()
    idle_timeout_seconds = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id',
            'email',
            'employee_id',
            'salutation',
            'mobile_number',
            'full_name',
            'primary_role',
            'clinical_role',
            'effective_role',
            'designation',
            'motivational_message',
            'idle_exempt',
            'idle_timeout_seconds',
            'can_manage_receptionists',
            'is_verified',
            'is_active',
            'last_login',
            'created_at',
        ]
        read_only_fields = fields

    def get_designation(self, obj) -> str:
        return get_user_designation(obj)

    def get_motivational_message(self, obj) -> str | None:
        return get_header_motivational_message(obj)

    def get_idle_exempt(self, obj) -> bool:
        return is_user_idle_exempt(obj)

    def get_idle_timeout_seconds(self, obj) -> int:
        return int(getattr(settings, 'SESSION_IDLE_TIMEOUT_SECONDS', 900))


class SelfProfileUpdateSerializer(serializers.ModelSerializer):
    """Allows authenticated users to update only safe self-profile fields."""

    class Meta:
        model = User
        fields = ['full_name', 'mobile_number']

    def validate_mobile_number(self, value):
        try:
            normalized = validate_ten_digit_mobile(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        if not normalized:
            return None
        qs = User.objects.filter(mobile_number=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('This mobile number is already registered with another account.')
        return normalized


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=255)
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})
    login_portal = serializers.ChoiceField(
        choices=['ANY', 'PATIENT', 'EMPLOYEE', 'ADMIN'],
        default='ANY',
        required=False,
    )


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        user = self.context['request'].user
        validate_password(value, user=user)
        return value


class OTPRequestSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=255)
    purpose = serializers.ChoiceField(
        choices=['LOGIN', 'VERIFY_ACCOUNT'],
        default='LOGIN',
    )


class OTPVerifySerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=255)
    code = serializers.CharField(min_length=6, max_length=6)
    purpose = serializers.ChoiceField(
        choices=['LOGIN', 'VERIFY_ACCOUNT'],
        default='LOGIN',
    )
    login_portal = serializers.ChoiceField(
        choices=['ANY', 'PATIENT'],
        default='ANY',
        required=False,
    )


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class EmailVerificationConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
