"""Serializers for patient self-registration, staff registration, search, and self-profile."""

import secrets
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework import serializers

from accounts.models import CustomUser, OTPVerification, validate_ten_digit_mobile
from accounts.utils import create_otp_for_user
from notifications.models import EmailNotification
from notifications.services import enqueue_email
from .models import PatientProfile

User = get_user_model()


def _require_ten_digit_phone(value: str, label: str = 'Mobile number') -> str:
    try:
        normalized = validate_ten_digit_mobile(value)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(exc.messages)
    if not normalized:
        raise serializers.ValidationError(f'{label} is required and must be 10 digits.')
    return normalized


def _validate_dob_not_future(value):
    if value and value > timezone.localdate():
        raise serializers.ValidationError('Date of birth cannot be in the future.')
    return value


class DuplicatePatientError(Exception):
    """Raised when email or mobile already belongs to an existing patient/user."""


def _send_patient_welcome_email(
    patient: PatientProfile,
    user: CustomUser,
    *,
    is_self_registered: bool,
    otp_code: str = '',
):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    if is_self_registered:
        action_label = 'Verify Your Email (Optional Link)'
        action_url = f'{settings.FRONTEND_URL}/verify-email?uid={uid}&token={token}'
        intro = (
            'Welcome to our Hospital Management System. Your patient profile has been created. '
            'Enter the 6-digit OTP below to verify your email address (valid for 10 minutes).'
        )
        heading = 'Patient Registration & Email Verification OTP'
        subject = f'Your 6-Digit Verification OTP & Patient ID ({patient.uhid})'
        details = [
            ('Email Verification OTP (6 Digits)', otp_code or '—'),
            ('OTP Valid For', '10 minutes'),
            ('Patient ID (UHID)', patient.uhid),
            ('Registered Email', patient.email),
            ('Registered Mobile', patient.mobile_number),
            (action_label, action_url),
        ]
    else:
        action_label = 'Set Your Patient Portal Password'
        action_url = f'{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}'
        intro = (
            'Your patient profile has been registered at the hospital desk. '
            'Please use the link below to set your password and access the Patient Portal.'
        )
        heading = 'Patient Registration Confirmation'
        subject = f'Welcome! Your Patient ID is {patient.uhid}'
        details = [
            ('Patient ID (UHID)', patient.uhid),
            ('Registered Email', patient.email),
            ('Registered Mobile', patient.mobile_number),
            (action_label, action_url),
        ]

    return enqueue_email(
        recipient_email=patient.email,
        recipient_name=patient.full_name,
        patient=patient,
        reference_number=patient.uhid,
        event_type=EmailNotification.EventType.PATIENT_WELCOME,
        subject=subject,
        heading=heading,
        intro=intro,
        details=details,
        footer_note='Do not share your 6-digit OTP with anyone. Keep your Patient ID (UHID) handy for visits and reports.',
        sync=True if is_self_registered else None,
    )


class PatientSelfRegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    date_of_birth = serializers.DateField()
    gender = serializers.ChoiceField(choices=PatientProfile.Gender.choices)
    mobile_number = serializers.CharField(max_length=15)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    address = serializers.CharField()
    city = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    state = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    postal_code = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    emergency_contact_name = serializers.CharField(max_length=150)
    emergency_contact_phone = serializers.CharField(max_length=15)
    emergency_contact_relation = serializers.CharField(max_length=60, required=False, allow_blank=True, default='')
    blood_group = serializers.ChoiceField(
        choices=PatientProfile.BloodGroup.choices,
        required=False,
        allow_blank=True,
        default='',
    )

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate_mobile_number(self, value):
        return _require_ten_digit_phone(value, 'Mobile number')

    def validate_emergency_contact_phone(self, value):
        return _require_ten_digit_phone(value, 'Emergency contact phone')

    def validate_date_of_birth(self, value):
        return _validate_dob_not_future(value)

    def validate_email(self, value):
        return value.strip().lower()

    def validate_date_of_birth(self, value):
        return _validate_dob_not_future(value)

    def create(self, validated_data):
        email = validated_data['email']
        mobile = validated_data['mobile_number']

        if (
            User.objects.filter(email__iexact=email).exists()
            or User.objects.filter(mobile_number=mobile).exists()
            or PatientProfile.objects.filter(email__iexact=email).exists()
            or PatientProfile.objects.filter(mobile_number=mobile).exists()
        ):
            raise DuplicatePatientError('An account with this email or mobile number already exists. Please log in instead.')

        password = validated_data.pop('password')
        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                password=password,
                full_name=validated_data['full_name'],
                mobile_number=mobile,
                primary_role=CustomUser.PrimaryRole.PATIENT,
                clinical_role=CustomUser.ClinicalRole.NONE,
                is_verified=False,
            )
            patient = PatientProfile.objects.create(
                user=user,
                registered_by=user,
                **validated_data,
            )
        otp_code = create_otp_for_user(
            user,
            purpose=OTPVerification.Purpose.VERIFY_ACCOUNT,
            ttl_minutes=10,
        )
        notif = _send_patient_welcome_email(
            patient,
            user,
            is_self_registered=True,
            otp_code=otp_code,
        )
        patient._welcome_notification = notif
        return patient


class PatientProfileSerializer(serializers.ModelSerializer):
    """Full patient serializer for Receptionist, Doctors, Admins, and Staff registration."""

    is_currently_admitted = serializers.ReadOnlyField()
    active_admission = serializers.SerializerMethodField()
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = PatientProfile
        fields = [
            'id',
            'user',
            'uhid',
            'full_name',
            'date_of_birth',
            'gender',
            'mobile_number',
            'email',
            'address',
            'city',
            'state',
            'postal_code',
            'emergency_contact_name',
            'emergency_contact_phone',
            'emergency_contact_relation',
            'blood_group',
            'allergies',
            'chronic_conditions',
            'is_currently_admitted',
            'active_admission',
            'is_deleted',
            'created_at',
            'updated_at',
            'password',
        ]
        read_only_fields = ['id', 'user', 'uhid', 'is_currently_admitted', 'active_admission', 'is_deleted', 'created_at', 'updated_at']

    def get_active_admission(self, obj):
        from django.apps import apps
        if not apps.is_installed('admissions'):
            return None
        Admission = apps.get_model('admissions', 'Admission')
        active = Admission.objects.select_related('ward', 'room', 'bed', 'attending_doctor__user').filter(
            patient=obj, status='ACTIVE'
        ).first()
        if not active:
            return None
        return {
            'id': str(active.id),
            'admission_number': active.admission_number,
            'ward_name': active.ward.name,
            'room_number': active.room.room_number,
            'bed_identifier': active.bed.bed_identifier,
            'attending_doctor': active.attending_doctor.user.full_name,
            'admission_datetime': active.admission_datetime.isoformat(),
        }

    def validate_email(self, value):
        clean = value.strip().lower()
        qs = PatientProfile.objects.filter(email__iexact=clean)
        uqs = User.objects.filter(email__iexact=clean)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
            uqs = uqs.exclude(pk=self.instance.user_id)
        if qs.exists() or uqs.exists():
            raise serializers.ValidationError('A patient or user with this email already exists.')
        return clean

    def validate_mobile_number(self, value):
        normalized = _require_ten_digit_phone(value, 'Mobile number')
        qs = PatientProfile.objects.filter(mobile_number=normalized)
        uqs = User.objects.filter(mobile_number=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
            uqs = uqs.exclude(pk=self.instance.user_id)
        if qs.exists() or uqs.exists():
            raise serializers.ValidationError('A patient or user with this mobile number already exists.')
        return normalized

    def validate_emergency_contact_phone(self, value):
        return _require_ten_digit_phone(value, 'Emergency contact phone')

    def validate_date_of_birth(self, value):
        return _validate_dob_not_future(value)

    @transaction.atomic
    def create(self, validated_data):
        raw_password = validated_data.pop('password', '') or f'Hms!{secrets.token_urlsafe(10)}9'
        if validated_data.get('password'):
            validate_password(raw_password)
        request = self.context['request']
        user = User.objects.create_user(
            email=validated_data['email'],
            password=raw_password,
            full_name=validated_data['full_name'],
            mobile_number=validated_data['mobile_number'],
            primary_role=CustomUser.PrimaryRole.PATIENT,
            clinical_role=CustomUser.ClinicalRole.NONE,
            is_verified=True,
        )
        patient = PatientProfile.objects.create(
            user=user,
            registered_by=request.user,
            **validated_data,
        )
        _send_patient_welcome_email(patient, user, is_self_registered=False)
        return patient

    @transaction.atomic
    def update(self, instance, validated_data):
        validated_data.pop('password', None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        # Keep linked CustomUser contact fields aligned
        user = instance.user
        user.full_name = instance.full_name
        user.email = instance.email
        user.mobile_number = instance.mobile_number
        user.save(update_fields=['full_name', 'email', 'mobile_number', 'updated_at'])
        return instance


class PatientSelfProfileSerializer(serializers.ModelSerializer):
    """Permitted profile view and update fields for the logged-in patient."""

    is_currently_admitted = serializers.ReadOnlyField()
    is_verified = serializers.BooleanField(source='user.is_verified', read_only=True)

    class Meta:
        model = PatientProfile
        fields = [
            'id',
            'uhid',
            'full_name',
            'date_of_birth',
            'gender',
            'mobile_number',
            'email',
            'address',
            'city',
            'state',
            'postal_code',
            'emergency_contact_name',
            'emergency_contact_phone',
            'emergency_contact_relation',
            'blood_group',
            'allergies',
            'is_currently_admitted',
            'is_verified',
            'created_at',
        ]
        read_only_fields = ['id', 'uhid', 'date_of_birth', 'gender', 'email', 'is_currently_admitted', 'is_verified', 'created_at']

    def validate_mobile_number(self, value):
        normalized = _require_ten_digit_phone(value, 'Mobile number')
        if PatientProfile.objects.filter(mobile_number=normalized).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError('This mobile number is already associated with another patient.')
        if User.objects.filter(mobile_number=normalized).exclude(pk=self.instance.user_id).exists():
            raise serializers.ValidationError('This mobile number is already associated with another account.')
        return normalized

    def validate_emergency_contact_phone(self, value):
        return _require_ten_digit_phone(value, 'Emergency contact phone')

    def validate_date_of_birth(self, value):
        return _validate_dob_not_future(value)

    @transaction.atomic
    def update(self, instance, validated_data):
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        user = instance.user
        user.full_name = instance.full_name
        user.mobile_number = instance.mobile_number
        user.save(update_fields=['full_name', 'mobile_number', 'updated_at'])
        return instance
