"""Public exports for accounts API views split across authentication and admin modules."""

from .views_admin import (
    AuditLogViewSet,
    HospitalSettingsView,
    HRManagementViewSet,
    MotivationalBannerView,
    PublicHospitalConfigView,
    UserManagementViewSet,
)
from .views_auth import (
    ChangePasswordView,
    CsrfCookieView,
    CurrentUserView,
    EmailVerificationConfirmView,
    LoginView,
    LogoutView,
    OTPRequestView,
    OTPVerifyView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    _enforce_login_portal,
)

__all__ = [
    'AuditLogViewSet',
    'ChangePasswordView',
    'CsrfCookieView',
    'CurrentUserView',
    'EmailVerificationConfirmView',
    'HospitalSettingsView',
    'HRManagementViewSet',
    'LoginView',
    'LogoutView',
    'MotivationalBannerView',
    'OTPRequestView',
    'OTPVerifyView',
    'PasswordResetConfirmView',
    'PasswordResetRequestView',
    'PublicHospitalConfigView',
    'UserManagementViewSet',
    '_enforce_login_portal',
]
