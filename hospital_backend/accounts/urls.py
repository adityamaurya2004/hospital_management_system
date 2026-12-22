"""URL routes for accounts app."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AuditLogViewSet,
    ChangePasswordView,
    CsrfCookieView,
    CurrentUserView,
    EmailVerificationConfirmView,
    HospitalSettingsView,
    HRManagementViewSet,
    LoginView,
    LogoutView,
    MotivationalBannerView,
    OTPRequestView,
    OTPVerifyView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    PublicHospitalConfigView,
    UserManagementViewSet,
)

router = DefaultRouter()
router.register(r'users', UserManagementViewSet, basename='user-management')
router.register(r'hr-management', HRManagementViewSet, basename='hr-management')
router.register(r'audit-logs', AuditLogViewSet, basename='audit-logs')

urlpatterns = [
    path('csrf/', CsrfCookieView.as_view(), name='accounts-csrf'),
    path('login/', LoginView.as_view(), name='accounts-login'),
    path('logout/', LogoutView.as_view(), name='accounts-logout'),
    path('me/', CurrentUserView.as_view(), name='accounts-me'),
    path('motivational-banner/', MotivationalBannerView.as_view(), name='accounts-motivational-banner'),
    path('change-password/', ChangePasswordView.as_view(), name='accounts-change-password'),
    path('otp/request/', OTPRequestView.as_view(), name='accounts-otp-request'),
    path('otp/verify/', OTPVerifyView.as_view(), name='accounts-otp-verify'),
    path('password-reset/request/', PasswordResetRequestView.as_view(), name='accounts-password-reset-request'),
    path('password-reset/confirm/', PasswordResetConfirmView.as_view(), name='accounts-password-reset-confirm'),
    path('verify-email/', EmailVerificationConfirmView.as_view(), name='accounts-verify-email'),
    path('public-config/', PublicHospitalConfigView.as_view(), name='accounts-public-config'),
    path('hospital-settings/', HospitalSettingsView.as_view(), name='accounts-hospital-settings'),
    path('', include(router.urls)),
]
