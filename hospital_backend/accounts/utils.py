"""Security, rate-limiting, OTP, file validation, and audit logging utilities."""

import ipaddress
import logging
import os
import re
import secrets
import time
from datetime import timedelta
from io import BytesIO
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from .models import AuditLog, LoginAttempt, OTPVerification, normalize_mobile_number

logger = logging.getLogger(__name__)


def _parse_ip(candidate: str | None) -> str | None:
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate.strip()))[:45]
    except ValueError:
        return None


def get_client_ip(request) -> str | None:
    """Extract and validate client IP without trusting spoofable headers by default."""
    if request is None:
        return None
    if getattr(settings, 'TRUST_X_FORWARDED_FOR', False):
        xff = request.META.get('HTTP_X_FORWARDED_FOR')
        if xff:
            parsed = _parse_ip(xff.split(',')[0])
            if parsed:
                return parsed
    return _parse_ip(request.META.get('REMOTE_ADDR'))


def get_user_agent(request) -> str:
    if request is None:
        return ''
    return str(request.META.get('HTTP_USER_AGENT', ''))[:300]


def log_audit_event(
    *,
    request=None,
    actor=None,
    action: str,
    resource_type: str,
    resource_id: str = '',
    patient_uhid: str = '',
    details: dict | None = None,
) -> AuditLog:
    """Write an immutable audit log entry."""
    resolved_actor = actor
    if resolved_actor is None and request is not None and getattr(request, 'user', None) and request.user.is_authenticated:
        resolved_actor = request.user

    actor_email = getattr(resolved_actor, 'email', '') if resolved_actor else 'anonymous'
    actor_role = getattr(resolved_actor, 'effective_role', 'ANONYMOUS') if resolved_actor else 'ANONYMOUS'

    return AuditLog.objects.create(
        actor=resolved_actor,
        actor_email=actor_email,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id or ''),
        patient_uhid=str(patient_uhid or ''),
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        details=details or {},
    )


def find_user_by_identifier(identifier: str):
    """Find a user by email address or normalized mobile number."""
    User = get_user_model()
    raw = (identifier or '').strip()
    if not raw:
        return None

    if '@' in raw:
        return User.objects.filter(email__iexact=raw).first()

    normalized = normalize_mobile_number(raw)
    if not normalized:
        return None
    user = User.objects.filter(mobile_number=normalized).first()
    if not user and re.fullmatch(r'\+?91\d{10}', normalized):
        user = User.objects.filter(mobile_number=normalized[-10:]).first()
    return user


def find_user_by_employee_id(employee_id: str):
    """Find an employee user by 5-digit employee_id or Doctor/Staff employee_code."""
    User = get_user_model()
    raw = (employee_id or '').strip()
    if not raw or '@' in raw:
        return None
    return (
        User.objects.filter(employee_id__iexact=raw).first()
        or User.objects.filter(doctor_profile__employee_code__iexact=raw).first()
        or User.objects.filter(staff_profile__employee_code__iexact=raw).first()
    )


def check_login_rate_limit(identifier: str, ip_address: str | None) -> tuple[bool, int]:
    """
    Check if identifier+IP is currently locked out due to failed login attempts.
    Returns (is_locked, retry_after_seconds).
    """
    key = (identifier or '').strip().lower()
    attempt = LoginAttempt.objects.filter(identifier=key, ip_address=ip_address).first()
    if not attempt or not attempt.locked_until:
        return False, 0

    now = timezone.now()
    if now < attempt.locked_until:
        remaining = max(1, int((attempt.locked_until - now).total_seconds()))
        return True, remaining

    # Lock window expired; reset attempt state
    attempt.failed_count = 0
    attempt.locked_until = None
    attempt.first_failed_at = now
    attempt.save(update_fields=['failed_count', 'locked_until', 'first_failed_at', 'updated_at'])
    return False, 0


def record_failed_login(
    identifier: str,
    ip_address: str | None,
    max_attempts: int | None = None,
    window_seconds: int | None = None,
) -> tuple[bool, int]:
    """Increment rate-limited counter and enforce temporary lockout when threshold is exceeded."""
    key = (identifier or '').strip().lower()
    now = timezone.now()
    window = timedelta(seconds=window_seconds or settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)
    limit = max_attempts or settings.LOGIN_RATE_LIMIT_ATTEMPTS

    with transaction.atomic():
        attempt, created = LoginAttempt.objects.get_or_create(
            identifier=key,
            ip_address=ip_address,
            defaults={'failed_count': 1, 'first_failed_at': now},
        )
        if not created:
            if now - attempt.first_failed_at > window:
                attempt.failed_count = 1
                attempt.first_failed_at = now
                attempt.locked_until = None
            else:
                attempt.failed_count += 1

            if attempt.failed_count >= limit:
                attempt.locked_until = now + window
            attempt.save()

        if attempt.locked_until and now < attempt.locked_until:
            return True, max(1, int((attempt.locked_until - now).total_seconds()))
    return False, 0


def clear_login_rate_limit(identifier: str, ip_address: str | None) -> None:
    key = (identifier or '').strip().lower()
    LoginAttempt.objects.filter(identifier=key, ip_address=ip_address).delete()


def purge_expired_otps() -> int:
    """Automatically delete all expired, used, or attempt-exhausted OTP records."""
    from django.db.models import Q
    deleted, _ = OTPVerification._base_manager.filter(
        Q(expires_at__lte=timezone.now()) | Q(is_used=True) | Q(attempts__gte=5)
    ).delete()
    return deleted


def create_otp_for_user(user, purpose: str, ttl_minutes: int = 10) -> str:
    """
    Purge invalid OTPs, replace prior OTPs for same user/purpose, and store a
    6-digit OTP salted with a unique cryptographic random salt + PBKDF2 hash.
    """
    purge_expired_otps()
    OTPVerification._base_manager.filter(user=user, purpose=purpose).delete()
    raw_code = f'{secrets.randbelow(1_000_000):06d}'
    salt = secrets.token_hex(16)
    salted_hash = make_password(f'{salt}:{raw_code}')
    OTPVerification.objects.create(
        user=user,
        purpose=purpose,
        code_salt=salt,
        code_hash=salted_hash,
        expires_at=timezone.now() + timedelta(minutes=ttl_minutes),
    )
    return raw_code


def verify_otp_for_user(user, purpose: str, code: str, max_attempts: int = 5) -> tuple[bool, str]:
    """
    Validate an OTP code against the active salted + hashed OTP record.
    Expired, exhausted, and consumed OTPs are deleted automatically from DB.
    """
    purge_expired_otps()
    otp = (
        OTPVerification.objects.filter(user=user, purpose=purpose, is_used=False)
        .order_by('-created_at')
        .first()
    )
    if not otp:
        return False, 'Verification code has expired or does not exist. Please request a new code.'
    if otp.is_expired():
        otp.delete()
        return False, 'Verification code has expired and was deleted. Please request a new code.'
    if otp.attempts >= max_attempts:
        otp.delete()
        return False, 'Maximum OTP verification attempts exceeded. Please request a new code.'

    clean_code = (code or '').strip()
    candidate = f'{otp.code_salt}:{clean_code}' if otp.code_salt else clean_code
    if not check_password(candidate, otp.code_hash):
        otp.attempts += 1
        if otp.attempts >= max_attempts:
            otp.delete()
            return False, 'Maximum OTP verification attempts exceeded. Please request a new code.'
        otp.save(update_fields=['attempts', 'updated_at'])
        return False, 'Invalid verification code.'

    otp.delete()
    return True, 'Verified.'


def validate_uploaded_file(file_obj, allowed_extensions: set[str], max_bytes: int | None = None) -> None:
    """Validate uploaded file size, extension, and binary header integrity."""
    if file_obj is None:
        return

    if not getattr(file_obj, 'size', 0):
        raise ValidationError('Uploaded file cannot be empty.')

    limit = max_bytes or settings.MAX_UPLOAD_SIZE_BYTES
    if file_obj.size > limit:
        raise ValidationError(f'File size exceeds maximum allowed limit of {limit // (1024 * 1024)} MB.')

    safe_name = os.path.basename(file_obj.name or '')
    _, ext = os.path.splitext(safe_name)
    ext = ext.lower()
    if ext not in allowed_extensions:
        allowed_str = ', '.join(sorted(allowed_extensions))
        raise ValidationError(f'Unsupported file type "{ext}". Allowed extensions: {allowed_str}.')

    pos = file_obj.tell()
    try:
        file_obj.seek(0)
        head = file_obj.read(16)
        if ext == '.pdf':
            if not head.startswith(b'%PDF-'):
                raise ValidationError('Uploaded file is not a valid PDF document.')
        elif ext in {'.png', '.jpg', '.jpeg', '.webp'}:
            file_obj.seek(0)
            data = file_obj.read()
            try:
                img = Image.open(BytesIO(data))
                img.verify()
            except (UnidentifiedImageError, Exception) as exc:
                raise ValidationError('Uploaded file is not a valid image.') from exc
        else:
            raise ValidationError(f'Unsupported file format "{ext}".')
    finally:
        file_obj.seek(pos)


def send_system_email(*, to_email: str, subject: str, text_body: str, html_body: str = '') -> bool:
    """Send a transactional system email safely via configured Django mailer."""
    if not to_email:
        return False
    try:
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[to_email],
        )
        if html_body:
            msg.alternatives = []
            msg.attach_alternative(html_body, 'text/html')
        for attempt_idx in range(2):
            try:
                msg.send(fail_silently=False)
                return True
            except (TimeoutError, OSError):
                if attempt_idx == 1:
                    raise
                time.sleep(1)
        return True
    except Exception:
        logger.exception('Failed to send system email to %s', to_email)
        return False


DOCTOR_MOTIVATIONAL_MESSAGE = (
    'For a true doctor, the white coat is not just a uniform\u2014'
    'it is a pledge that service to humanity comes above all else.'
)
NURSE_MOTIVATIONAL_MESSAGE = (
    'Selfless service to humanity (\u0ab8\u0ac7\u0ab5\u0abe \u0aaa\u0ab0\u0aae\u0acb \u0aa7\u0ab0\u0acd\u0aae) and saving lives.'
)


def get_user_designation(user) -> str:
    """Resolve human-readable designation for the authenticated user without leaking sensitive fields."""
    if not user or not getattr(user, 'is_authenticated', False):
        return ''
    doctor_profile = getattr(user, 'doctor_profile', None)
    if doctor_profile:
        return doctor_profile.specialization or 'Doctor'
    staff_profile = getattr(user, 'staff_profile', None)
    if staff_profile:
        return staff_profile.designation or staff_profile.get_staff_category_display()
    if user.clinical_role and user.clinical_role != 'NONE':
        return user.get_clinical_role_display()
    return user.get_primary_role_display() if user.primary_role else ''


def get_header_motivational_message(user) -> str | None:
    """
    Return the role-specific dashboard header motivational message strictly for
    authenticated Doctor or Nurse accounts; return None for all other roles.
    """
    if not user or not getattr(user, 'is_authenticated', False) or not user.is_active:
        return None
    if user.primary_role in {'SUPER_ADMIN', 'HOSPITAL_ADMIN', 'RECEPTIONIST', 'PATIENT'}:
        return None
    if user.is_doctor or getattr(user, 'doctor_profile', None) is not None:
        return DOCTOR_MOTIVATIONAL_MESSAGE
    staff_profile = getattr(user, 'staff_profile', None)
    if user.is_nurse or (
        staff_profile is not None
        and (
            staff_profile.staff_category == 'NURSE'
            or 'nurse' in (staff_profile.designation or '').lower()
        )
    ):
        return NURSE_MOTIVATIONAL_MESSAGE
    return None

