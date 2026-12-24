"""Authentication, CSRF, OTP, password reset, and self-profile API views."""

import time
from django.conf import settings
from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.tokens import default_token_generator
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import HospitalSettings, OTPVerification
from .serializers import (
    ChangePasswordSerializer,
    EmailVerificationConfirmSerializer,
    LoginSerializer,
    OTPRequestSerializer,
    OTPVerifySerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PublicHospitalConfigSerializer,
    SelfProfileUpdateSerializer,
    UserSummarySerializer,
)
from .utils import (
    check_login_rate_limit,
    clear_login_rate_limit,
    create_otp_for_user,
    find_user_by_employee_id,
    find_user_by_identifier,
    get_client_ip,
    log_audit_event,
    record_failed_login,
    send_system_email,
    verify_otp_for_user,
)

User = get_user_model()


def _enforce_login_portal(request, user, login_portal: str):
    """Ensure users sign in on their designated portal (Patient, Employee, or Admin)."""
    portal = (login_portal or 'ANY').upper()
    if portal == 'ANY':
        return None

    redirect_payload = None
    if portal == 'PATIENT':
        if user.is_employee:
            redirect_payload = {
                'detail': 'Employees cannot sign in from Patient Login. Redirecting to the Employee Login page; sign in with your Employee ID and password.',
                'code': 'REDIRECT_EMPLOYEE_LOGIN',
                'redirect_to': '/employee-login',
            }
        elif user.is_admin_portal_user:
            redirect_payload = {
                'detail': 'Hospital Admins and Super Admins must sign in on the Admin Login page.',
                'code': 'REDIRECT_ADMIN_LOGIN',
                'redirect_to': '/admin-login',
            }
    elif portal == 'EMPLOYEE':
        if user.is_admin_portal_user:
            redirect_payload = {
                'detail': 'Administrators must sign in on the Admin Login page.',
                'code': 'REDIRECT_ADMIN_LOGIN',
                'redirect_to': '/admin-login',
            }
        elif not user.is_employee:
            redirect_payload = {
                'detail': 'Patients must sign in on the Patient Login page.',
                'code': 'REDIRECT_PATIENT_LOGIN',
                'redirect_to': '/login',
            }
    elif portal == 'ADMIN':
        if user.is_employee:
            redirect_payload = {
                'detail': 'Staff and doctors must sign in on the Employee Login page using Employee ID and password.',
                'code': 'REDIRECT_EMPLOYEE_LOGIN',
                'redirect_to': '/employee-login',
            }
        elif not user.is_admin_portal_user:
            redirect_payload = {
                'detail': 'Patients must sign in on the Patient Login page.',
                'code': 'REDIRECT_PATIENT_LOGIN',
                'redirect_to': '/login',
            }

    if redirect_payload:
        log_audit_event(
            request=request,
            actor=user,
            action='LOGIN_PORTAL_REDIRECT',
            resource_type='Auth',
            resource_id=str(user.id),
            details={'attempted_portal': portal, 'redirect_to': redirect_payload['redirect_to']},
        )
        return Response(redirect_payload, status=status.HTTP_403_FORBIDDEN)
    return None


@method_decorator(ensure_csrf_cookie, name='dispatch')
class CsrfCookieView(APIView):
    """Issues CSRF cookie for the browser client."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({'detail': 'CSRF cookie initialized.', 'csrfToken': get_token(request)})


class LoginView(APIView):
    """Authenticate user by email, mobile number, or Employee ID with rate limiting."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        identifier = serializer.validated_data['identifier'].strip()
        password = serializer.validated_data['password']
        login_portal = serializer.validated_data.get('login_portal', 'ANY')
        ip_address = get_client_ip(request)

        if login_portal == 'EMPLOYEE' and '@' in identifier:
            return Response(
                {'detail': 'Please enter your Employee ID (not email address) and password.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        is_locked, retry_after = check_login_rate_limit(identifier, ip_address)
        if is_locked:
            log_audit_event(
                request=request,
                action='LOGIN_BLOCKED_RATE_LIMIT',
                resource_type='Auth',
                details={'identifier': identifier, 'retry_after_seconds': retry_after},
            )
            return Response(
                {
                    'detail': f'Too many failed login attempts. Please try again in {retry_after} seconds.',
                    'retry_after': retry_after,
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={'Retry-After': str(retry_after)},
            )

        if login_portal == 'EMPLOYEE':
            user = find_user_by_employee_id(identifier)
        else:
            user = find_user_by_identifier(identifier)
            if user is None and login_portal == 'PATIENT':
                user = find_user_by_employee_id(identifier)

        if user is None or not user.check_password(password):
            locked_now, lock_seconds = record_failed_login(identifier, ip_address)
            log_audit_event(
                request=request,
                actor=user,
                action='LOGIN_FAILED',
                resource_type='Auth',
                details={'identifier': identifier, 'login_portal': login_portal},
            )
            if locked_now:
                return Response(
                    {
                        'detail': f'Too many failed login attempts. Account temporarily locked for {lock_seconds} seconds.',
                        'retry_after': lock_seconds,
                    },
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                    headers={'Retry-After': str(lock_seconds)},
                )
            msg = (
                'Invalid Employee ID or password.'
                if login_portal == 'EMPLOYEE'
                else 'Invalid email/mobile number or password.'
            )
            return Response({'detail': msg}, status=status.HTTP_401_UNAUTHORIZED)

        if not user.is_active:
            log_audit_event(
                request=request,
                actor=user,
                action='LOGIN_DENIED_INACTIVE',
                resource_type='Auth',
                resource_id=str(user.id),
            )
            return Response(
                {'detail': 'This account has been deactivated. Please contact Hospital Administration.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        portal_error = _enforce_login_portal(request, user, login_portal)
        if portal_error is not None:
            return portal_error

        clear_login_rate_limit(identifier, ip_address)
        login(request, user)
        request.session.cycle_key()
        request.session['last_activity_ts'] = int(time.time())
        user.last_login_ip = ip_address
        user.save(update_fields=['last_login_ip'])

        log_audit_event(
            request=request,
            actor=user,
            action='LOGIN_SUCCESS',
            resource_type='Auth',
            resource_id=str(user.id),
        )

        return Response(
            {
                'user': UserSummarySerializer(user).data,
                'hospital': PublicHospitalConfigSerializer(HospitalSettings.get_solo()).data,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """Terminates the active authenticated session."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        log_audit_event(
            request=request,
            actor=request.user,
            action='LOGOUT',
            resource_type='Auth',
            resource_id=str(request.user.id),
        )
        logout(request)
        response = Response({'detail': 'Logged out successfully.'}, status=status.HTTP_200_OK)
        response.delete_cookie(settings.SESSION_COOKIE_NAME, samesite=settings.SESSION_COOKIE_SAMESITE)
        response.delete_cookie('hms_session_active', samesite='Lax')
        return response


class CurrentUserView(APIView):
    """Retrieve or update permitted personal details for the signed-in user."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(
            {
                'user': UserSummarySerializer(request.user).data,
                'hospital': PublicHospitalConfigSerializer(HospitalSettings.get_solo()).data,
            }
        )

    def patch(self, request):
        serializer = SelfProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_audit_event(
            request=request,
            action='SELF_PROFILE_UPDATED',
            resource_type='CustomUser',
            resource_id=str(request.user.id),
        )
        return Response({'user': UserSummarySerializer(request.user).data})


class ChangePasswordView(APIView):
    """Allows authenticated users to change their password safely."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data['current_password']):
            return Response({'current_password': ['Current password is incorrect.']}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password', 'updated_at'])
        update_session_auth_hash(request, user)
        log_audit_event(
            request=request,
            action='PASSWORD_CHANGED',
            resource_type='CustomUser',
            resource_id=str(user.id),
        )
        return Response({'detail': 'Password updated successfully.'})


class OTPRequestView(APIView):
    """Issues a short-lived salted/hashed OTP for login or account verification."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        identifier = serializer.validated_data['identifier'].strip()
        purpose = serializer.validated_data['purpose']
        ip_address = get_client_ip(request)
        rate_key = f'otp:{identifier}'

        is_locked, retry_after = check_login_rate_limit(rate_key, ip_address)
        if is_locked:
            return Response(
                {'detail': f'Too many OTP requests. Try again in {retry_after} seconds.', 'retry_after': retry_after},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={'Retry-After': str(retry_after)},
            )

        locked_after, lock_seconds = record_failed_login(
            rate_key,
            ip_address,
            max_attempts=settings.OTP_RATE_LIMIT_ATTEMPTS,
            window_seconds=settings.OTP_RATE_LIMIT_WINDOW_SECONDS,
        )
        if locked_after:
            return Response(
                {'detail': f'Too many OTP requests. Try again in {lock_seconds} seconds.', 'retry_after': lock_seconds},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={'Retry-After': str(lock_seconds)},
            )

        user = find_user_by_identifier(identifier)
        if user and user.is_active:
            code = create_otp_for_user(user, purpose=purpose, ttl_minutes=10)
            hospital = HospitalSettings.get_solo()
            subject = f'{hospital.hospital_name} - Your 6-Digit Verification OTP'
            body = (
                f'Hello {user.full_name},\n\n'
                f'Your 6-digit verification OTP is: {code}\n'
                f'This OTP is valid for 10 minutes and is deleted automatically once expired or verified. Do not share it with anyone.\n\n'
                f'Regards,\n{hospital.hospital_name}\n'
                f'Contact: {hospital.calling_number} | {hospital.email}'
            )
            sent_ok = send_system_email(to_email=user.email, subject=subject, text_body=body)
            log_audit_event(
                request=request,
                actor=user,
                action='OTP_ISSUED' if sent_ok else 'OTP_EMAIL_FAILED',
                resource_type='OTPVerification',
                resource_id=str(user.id),
                details={'purpose': purpose, 'email_sent': sent_ok},
            )
            if not sent_ok:
                return Response(
                    {'detail': 'Unable to dispatch OTP email due to a mail server timeout or connection error. Please retry.'},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )

        return Response(
            {'detail': 'If a matching active account exists, a 6-digit verification code has been sent to the registered email.'},
            status=status.HTTP_200_OK,
        )


class OTPVerifyView(APIView):
    """Verifies a 6-digit OTP and optionally starts an authenticated session."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        identifier = serializer.validated_data['identifier'].strip()
        code = serializer.validated_data['code']
        purpose = serializer.validated_data['purpose']
        login_portal = serializer.validated_data.get('login_portal', 'ANY')
        ip_address = get_client_ip(request)

        is_locked, retry_after = check_login_rate_limit(f'otp-verify:{identifier}', ip_address)
        if is_locked:
            locked_user = find_user_by_identifier(identifier)
            if locked_user:
                OTPVerification._base_manager.filter(user=locked_user, purpose=purpose).delete()
            return Response(
                {'detail': f'Too many invalid OTP attempts. Try again in {retry_after} seconds.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={'Retry-After': str(retry_after)},
            )

        user = find_user_by_identifier(identifier)
        if not user or not user.is_active:
            record_failed_login(f'otp-verify:{identifier}', ip_address)
            return Response({'detail': 'Invalid identifier or verification code.'}, status=status.HTTP_400_BAD_REQUEST)

        ok, message = verify_otp_for_user(user, purpose=purpose, code=code)
        if not ok:
            record_failed_login(f'otp-verify:{identifier}', ip_address)
            log_audit_event(
                request=request,
                actor=user,
                action='OTP_VERIFY_FAILED',
                resource_type='OTPVerification',
                resource_id=str(user.id),
            )
            return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)

        clear_login_rate_limit(f'otp-verify:{identifier}', ip_address)
        if not user.is_verified:
            user.is_verified = True
            user.save(update_fields=['is_verified', 'updated_at'])

        if purpose == OTPVerification.Purpose.LOGIN:
            portal_error = _enforce_login_portal(request, user, login_portal)
            if portal_error is not None:
                return portal_error
            login(request, user)
            request.session.cycle_key()
            request.session['last_activity_ts'] = int(time.time())
            user.last_login_ip = ip_address
            user.save(update_fields=['last_login_ip'])
            log_audit_event(
                request=request,
                actor=user,
                action='LOGIN_OTP_SUCCESS',
                resource_type='Auth',
                resource_id=str(user.id),
            )
            return Response(
                {
                    'detail': 'Authenticated successfully via OTP.',
                    'user': UserSummarySerializer(user).data,
                    'hospital': PublicHospitalConfigSerializer(HospitalSettings.get_solo()).data,
                }
            )

        log_audit_event(
            request=request,
            actor=user,
            action='ACCOUNT_VERIFIED_OTP',
            resource_type='CustomUser',
            resource_id=str(user.id),
        )
        return Response({'detail': 'Account verified successfully.'})


class PasswordResetRequestView(APIView):
    """Generates a time-limited reset token and sends instructions via email."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email'].strip().lower()
        ip_address = get_client_ip(request)
        rate_key = f'pwreset:{email}'

        is_locked, retry_after = check_login_rate_limit(rate_key, ip_address)
        if is_locked:
            return Response(
                {'detail': f'Too many password reset requests. Try again in {retry_after} seconds.', 'retry_after': retry_after},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={'Retry-After': str(retry_after)},
            )

        locked_after, lock_seconds = record_failed_login(
            rate_key,
            ip_address,
            max_attempts=settings.OTP_RATE_LIMIT_ATTEMPTS,
            window_seconds=settings.OTP_RATE_LIMIT_WINDOW_SECONDS,
        )
        if locked_after:
            return Response(
                {'detail': f'Too many password reset requests. Try again in {lock_seconds} seconds.', 'retry_after': lock_seconds},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={'Retry-After': str(lock_seconds)},
            )

        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            reset_link = f'{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}'
            hospital = HospitalSettings.get_solo()
            subject = f'{hospital.hospital_name} - Password Reset Request'
            body = (
                f'Hello {user.full_name},\n\n'
                f'We received a request to reset your password.\n'
                f'Reset your password using the link below:\n{reset_link}\n\n'
                f'If you did not request this change, please ignore this email.\n\n'
                f'{hospital.hospital_name}\n{hospital.calling_number}'
            )
            send_system_email(to_email=user.email, subject=subject, text_body=body)
            log_audit_event(
                request=request,
                actor=user,
                action='PASSWORD_RESET_REQUESTED',
                resource_type='CustomUser',
                resource_id=str(user.id),
            )
        return Response(
            {'detail': 'If an account with that email exists, password reset instructions have been sent.'},
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(APIView):
    """Validates uid + token and sets the new password."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            uid = force_str(urlsafe_base64_decode(serializer.validated_data['uid']))
            user = User.objects.get(pk=uid, is_active=True)
        except (ValueError, TypeError, OverflowError, User.DoesNotExist):
            return Response({'detail': 'Invalid password reset link.'}, status=status.HTTP_400_BAD_REQUEST)

        if not default_token_generator.check_token(user, serializer.validated_data['token']):
            return Response({'detail': 'Invalid or expired password reset token.'}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password', 'updated_at'])
        log_audit_event(
            request=request,
            actor=user,
            action='PASSWORD_RESET_CONFIRMED',
            resource_type='CustomUser',
            resource_id=str(user.id),
        )
        return Response({'detail': 'Password has been reset successfully. You can now log in.'})


class EmailVerificationConfirmView(APIView):
    """Confirms a user's email verification link."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = EmailVerificationConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            uid = force_str(urlsafe_base64_decode(serializer.validated_data['uid']))
            user = User.objects.get(pk=uid, is_active=True)
        except (ValueError, TypeError, OverflowError, User.DoesNotExist):
            return Response({'detail': 'Invalid verification link.'}, status=status.HTTP_400_BAD_REQUEST)

        if not default_token_generator.check_token(user, serializer.validated_data['token']):
            return Response({'detail': 'Invalid or expired verification token.'}, status=status.HTTP_400_BAD_REQUEST)

        if not user.is_verified:
            user.is_verified = True
            user.save(update_fields=['is_verified', 'updated_at'])
            log_audit_event(
                request=request,
                actor=user,
                action='EMAIL_VERIFIED',
                resource_type='CustomUser',
                resource_id=str(user.id),
            )
        return Response({'detail': 'Email address verified successfully.'})
