"""Core user, role, hospital configuration, OTP, rate-limit, and audit models."""

import re
import uuid
from decimal import Decimal
from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone


TEN_DIGIT_MOBILE_REGEX = r'^\d{10}$'
ten_digit_mobile_validator = RegexValidator(
    TEN_DIGIT_MOBILE_REGEX,
    'Mobile number must be exactly 10 digits (maximum 10 digits allowed).',
)


def normalize_mobile_number(mobile: str | None) -> str | None:
    """Normalize phone/mobile strings by stripping spaces, dashes, and parentheses."""
    if not mobile:
        return None
    cleaned = re.sub(r'[\s\-().]+', '', str(mobile).strip())
    return cleaned or None


def validate_ten_digit_mobile(mobile: str | None) -> str | None:
    """Normalize and require strictly 10 numeric digits when provided."""
    normalized = normalize_mobile_number(mobile)
    if not normalized:
        return None
    if not re.fullmatch(TEN_DIGIT_MOBILE_REGEX, normalized):
        raise ValidationError('Mobile number must be exactly 10 digits (maximum 10 digits allowed).')
    return normalized


class TimeStampedModel(models.Model):
    """Abstract base model providing created/updated timestamps."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class CustomUserManager(BaseUserManager):
    """Manager for CustomUser supporting email and mobile-number authentication."""

    def create_user(self, email: str, password: str | None = None, **extra_fields):
        if not email:
            raise ValueError('Users must have an email address.')
        email = self.normalize_email(email).lower()
        mobile = normalize_mobile_number(extra_fields.pop('mobile_number', None))
        extra_fields.setdefault('is_active', True)

        if not extra_fields.get('primary_role') and extra_fields.get('clinical_role', CustomUser.ClinicalRole.NONE) == CustomUser.ClinicalRole.NONE:
            extra_fields['primary_role'] = CustomUser.PrimaryRole.PATIENT

        if extra_fields.get('primary_role') == CustomUser.PrimaryRole.SUPER_ADMIN:
            extra_fields['is_staff'] = True
            extra_fields['is_superuser'] = True
            extra_fields.setdefault('is_verified', True)
        else:
            extra_fields['is_superuser'] = False

        user = self.model(email=email, mobile_number=mobile, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.full_clean()
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        if not password:
            raise ValueError('Super Admin must have a password.')
        extra_fields['primary_role'] = CustomUser.PrimaryRole.SUPER_ADMIN
        extra_fields['clinical_role'] = CustomUser.ClinicalRole.NONE
        extra_fields['is_staff'] = True
        extra_fields['is_superuser'] = True
        extra_fields['is_verified'] = True
        extra_fields['is_active'] = True
        return self.create_user(email=email, password=password, **extra_fields)


class CustomUser(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    """
    System user model enforcing the four primary roles (Super Admin, Hospital Admin,
    Receptionist, Patient) alongside authorized clinical staff designations.
    """

    class PrimaryRole(models.TextChoices):
        SUPER_ADMIN = 'SUPER_ADMIN', 'Super Admin'
        HOSPITAL_ADMIN = 'HOSPITAL_ADMIN', 'Hospital Admin'
        RECEPTIONIST = 'RECEPTIONIST', 'Receptionist'
        PATIENT = 'PATIENT', 'Patient'

    class ClinicalRole(models.TextChoices):
        NONE = 'NONE', 'None'
        DOCTOR = 'DOCTOR', 'Doctor'
        NURSE = 'NURSE', 'Nurse'
        LAB_TECHNICIAN = 'LAB_TECHNICIAN', 'Lab Technician'
        PHARMACIST = 'PHARMACIST', 'Pharmacist'
        HR = 'HR', 'HR Manager'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, db_index=True)
    mobile_number = models.CharField(
        max_length=10,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        validators=[ten_digit_mobile_validator],
    )
    full_name = models.CharField(max_length=150)

    primary_role = models.CharField(
        max_length=20,
        choices=PrimaryRole.choices,
        null=True,
        blank=True,
        db_index=True,
    )
    clinical_role = models.CharField(
        max_length=20,
        choices=ClinicalRole.choices,
        default=ClinicalRole.NONE,
        db_index=True,
    )
    employee_id = models.CharField(max_length=20, unique=True, null=True, blank=True, db_index=True)
    salutation = models.CharField(max_length=15, blank=True, default='')
    # Controlled strictly by Super Admin to grant a Hospital Admin receptionist account management
    can_manage_receptionists = models.BooleanField(default=False)

    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)
    is_staff = models.BooleanField(default=False)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_users',
    )
    updated_by = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_users',
    )
    deactivated_by = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='deactivated_users',
    )

    objects = CustomUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['primary_role', 'is_active']),
            models.Index(fields=['clinical_role', 'is_active']),
        ]

    def clean(self):
        super().clean()
        if self.email:
            self.email = self.email.strip().lower()
        self.mobile_number = validate_ten_digit_mobile(self.mobile_number)

        if self.primary_role == self.PrimaryRole.PATIENT and self.clinical_role != self.ClinicalRole.NONE:
            raise ValidationError('A Patient account cannot hold a clinical staff role.')

        if not self.primary_role and self.clinical_role == self.ClinicalRole.NONE:
            raise ValidationError('User must have either a primary system role or a clinical staff role.')

        if self.primary_role != self.PrimaryRole.HOSPITAL_ADMIN and self.can_manage_receptionists:
            self.can_manage_receptionists = False

        if self.primary_role == self.PrimaryRole.SUPER_ADMIN:
            self.is_superuser = True
            self.is_staff = True
        else:
            self.is_superuser = False

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        self.mobile_number = validate_ten_digit_mobile(self.mobile_number)
        if self.is_employee and not self.employee_id:
            self.employee_id = self._generate_next_employee_id()
        if not self.is_active and self.deactivated_at is None:
            self.deactivated_at = timezone.now()
        elif self.is_active:
            self.deactivated_at = None
        super().save(*args, **kwargs)

    @classmethod
    def _generate_next_employee_id(cls) -> str:
        """Generate sequential 5-digit unique Employee IDs starting at 10001 (never reused)."""
        last_user_id = (
            cls.objects.filter(employee_id__regex=r'^\d{5}$')
            .order_by('-employee_id')
            .values_list('employee_id', flat=True)
            .first()
        )
        max_num = int(last_user_id) if last_user_id else 10000
        for prev_id, new_id in HRReplacementHistory.objects.values_list('previous_hr_employee_id', 'new_hr_employee_id'):
            for val in (prev_id, new_id):
                if val and val.isdigit() and len(val) == 5:
                    max_num = max(max_num, int(val))
        next_num = max_num + 1
        candidate = f'{next_num:05d}'
        while cls.objects.filter(employee_id=candidate).exists():
            next_num += 1
            candidate = f'{next_num:05d}'
        return candidate

    @property
    def effective_role(self) -> str:
        return self.primary_role or self.clinical_role

    @property
    def is_employee(self) -> bool:
        return self.effective_role in {
            self.PrimaryRole.RECEPTIONIST,
            self.ClinicalRole.DOCTOR,
            self.ClinicalRole.NURSE,
            self.ClinicalRole.LAB_TECHNICIAN,
            self.ClinicalRole.PHARMACIST,
            self.ClinicalRole.HR,
        }

    @property
    def is_admin_portal_user(self) -> bool:
        return self.primary_role in {
            self.PrimaryRole.SUPER_ADMIN,
            self.PrimaryRole.HOSPITAL_ADMIN,
        }

    @property
    def is_super_admin(self) -> bool:
        return self.primary_role == self.PrimaryRole.SUPER_ADMIN

    @property
    def is_hospital_admin(self) -> bool:
        return self.primary_role == self.PrimaryRole.HOSPITAL_ADMIN

    @property
    def is_receptionist(self) -> bool:
        return self.primary_role == self.PrimaryRole.RECEPTIONIST

    @property
    def is_patient(self) -> bool:
        return self.primary_role == self.PrimaryRole.PATIENT

    @property
    def is_doctor(self) -> bool:
        return self.clinical_role == self.ClinicalRole.DOCTOR

    @property
    def is_nurse(self) -> bool:
        return self.clinical_role == self.ClinicalRole.NURSE

    @property
    def is_lab_technician(self) -> bool:
        return self.clinical_role == self.ClinicalRole.LAB_TECHNICIAN

    @property
    def is_pharmacist(self) -> bool:
        return self.clinical_role == self.ClinicalRole.PHARMACIST

    @property
    def is_hr(self) -> bool:
        return self.clinical_role == self.ClinicalRole.HR

    def __str__(self) -> str:
        return f'{self.full_name} <{self.email}> ({self.effective_role})'


class HospitalSettings(TimeStampedModel):
    """Singleton configuration table managed exclusively by Super Admin."""

    singleton_key = models.PositiveSmallIntegerField(default=1, unique=True, editable=False)
    hospital_name = models.CharField(max_length=200, default='Arogya Care Multi-Specialty Hospital')
    tagline = models.CharField(max_length=255, default='Compassionate Care, Clinical Excellence')
    established_year = models.PositiveIntegerField(
        default=2012,
        validators=[MinValueValidator(1850), MaxValueValidator(2100)],
    )
    about_us = models.TextField(
        blank=True,
        default=(
            'Arogya Care Multi-Specialty Hospital has been serving patients since 2012 with dedicated '
            '24x7 critical care ICUs, modern modular operation theatres, well-ventilated general and private wards, '
            'accredited diagnostic laboratories, and an experienced multi-specialty team of physicians and surgeons.'
        ),
    )
    logo = models.ImageField(upload_to='hospital_branding/', null=True, blank=True)
    email = models.EmailField(default='care@arogyahms.local')
    website = models.URLField(blank=True, default='')
    address = models.TextField(default='100 Healthcare Avenue, Medical District')
    city = models.CharField(max_length=100, default='Bengaluru')
    state = models.CharField(max_length=100, default='Karnataka')
    postal_code = models.CharField(max_length=20, default='560001')
    country = models.CharField(max_length=80, default='India')

    # Official hospital contact placeholders configurable by Super Admin
    whatsapp_number = models.CharField(
        max_length=40,
        default=settings.DEFAULT_HOSPITAL_WHATSAPP_NUMBER,
    )
    calling_number = models.CharField(
        max_length=40,
        default=settings.DEFAULT_HOSPITAL_CALLING_NUMBER,
    )
    emergency_number = models.CharField(max_length=40, blank=True, default='108')

    currency_code = models.CharField(max_length=10, default='INR')
    currency_symbol = models.CharField(max_length=8, default='Rs.')
    tax_rate_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('50.00'))],
    )
    appointment_cancel_hours = models.PositiveIntegerField(default=2)
    require_billing_clearance_for_discharge = models.BooleanField(default=True)

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_hospital_settings',
    )

    class Meta:
        verbose_name = 'Hospital Settings'
        verbose_name_plural = 'Hospital Settings'

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(
            singleton_key=1,
            defaults={
                'whatsapp_number': settings.DEFAULT_HOSPITAL_WHATSAPP_NUMBER,
                'calling_number': settings.DEFAULT_HOSPITAL_CALLING_NUMBER,
            },
        )
        return obj

    def __str__(self) -> str:
        return self.hospital_name


class ActiveOTPManager(models.Manager):
    """Automatically deletes invalid (expired, consumed, or exhausted) OTP rows on query."""

    def get_queryset(self):
        try:
            from django.db.models import Q
            super().get_queryset().filter(
                Q(expires_at__lte=timezone.now()) | Q(is_used=True) | Q(attempts__gte=5)
            ).delete()
        except Exception:
            # Safe before initial migrations or if table does not exist yet
            pass
        return super().get_queryset()


class OTPVerification(TimeStampedModel):
    """Stores salted + PBKDF2-hashed short-lived OTP codes for login and verification."""

    class Purpose(models.TextChoices):
        LOGIN = 'LOGIN', 'Mobile/Email Login OTP'
        VERIFY_ACCOUNT = 'VERIFY_ACCOUNT', 'Account Verification OTP'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='otps')
    purpose = models.CharField(max_length=20, choices=Purpose.choices, default=Purpose.LOGIN)
    code_salt = models.CharField(max_length=64, blank=True, default='')
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)

    objects = ActiveOTPManager()

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'purpose', 'is_used']),
        ]

    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at


class LoginAttempt(models.Model):
    """Tracks failed login attempts by identifier and IP for brute-force protection."""

    identifier = models.CharField(max_length=255, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    failed_count = models.PositiveIntegerField(default=0)
    first_failed_at = models.DateTimeField(default=timezone.now)
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['identifier', 'ip_address'], name='unique_login_attempt_identifier_ip'),
        ]


class AuditLog(models.Model):
    """Append-only system and clinical audit log for security compliance."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
    )
    actor_email = models.CharField(max_length=255, blank=True, default='anonymous')
    actor_role = models.CharField(max_length=40, blank=True, default='ANONYMOUS')
    action = models.CharField(max_length=60, db_index=True)
    resource_type = models.CharField(max_length=80, db_index=True)
    resource_id = models.CharField(max_length=80, blank=True, default='', db_index=True)
    patient_uhid = models.CharField(max_length=32, blank=True, default='', db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True, default='')
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['action', 'created_at']),
            models.Index(fields=['resource_type', 'resource_id']),
        ]

    def __str__(self) -> str:
        return f'[{self.created_at:%Y-%m-%d %H:%M}] {self.actor_email} -> {self.action} ({self.resource_type})'


class HRReplacementHistory(TimeStampedModel):
    """Immutable audit log of HR resignations/deactivations and newly appointed HR replacements."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    previous_hr = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='hr_departures',
    )
    previous_hr_employee_id = models.CharField(max_length=20, blank=True, default='')
    previous_hr_name = models.CharField(max_length=150, blank=True, default='')
    previous_hr_designation = models.CharField(max_length=120, blank=True, default='HR Manager')
    last_working_date = models.DateField(null=True, blank=True)

    new_hr = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='hr_appointments',
    )
    new_hr_employee_id = models.CharField(max_length=20)
    new_hr_name = models.CharField(max_length=150)
    appointment_date = models.DateField(default=timezone.localdate)
    replaced_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='executed_hr_replacements',
    )
    reason = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        prev = f'{self.previous_hr_employee_id} ({self.previous_hr_name})' if self.previous_hr_employee_id else 'Initial HR'
        return f'{prev} -> {self.new_hr_employee_id} ({self.new_hr_name})'
