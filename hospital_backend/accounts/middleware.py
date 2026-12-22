"""Session inactivity auto-logout and private no-cache security middleware."""

import time
from django.conf import settings
from django.contrib.auth import logout
from django.http import JsonResponse

from .utils import log_audit_event


def is_user_idle_exempt(user) -> bool:
    """
    Receptionist, Doctor, and Nurse remain active during shifts without idle timeout
    (though tab/browser close still logs them out automatically).
    """
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if user.is_receptionist or user.is_doctor or user.is_nurse:
        return True
    staff_profile = getattr(user, 'staff_profile', None)
    if staff_profile is not None and user.primary_role is None and staff_profile.staff_category == 'NURSE':
        return True
    return False


class InactivityAndNoCacheMiddleware:
    """
    Enforces server-side idle session timeout for non-exempt roles and prevents
    browser caching of protected API/authenticated responses after logout.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if user and user.is_authenticated:
            if not user.is_active:
                log_audit_event(
                    request=request,
                    actor=user,
                    action='SESSION_REVOKED_INACTIVE',
                    resource_type='Auth',
                    resource_id=str(user.id),
                )
                logout(request)
                if request.path.startswith('/api/'):
                    resp = JsonResponse(
                        {
                            'detail': 'This account is inactive. Access has been revoked.',
                            'code': 'ACCOUNT_INACTIVE',
                        },
                        status=401,
                    )
                    self._apply_security_headers(request, resp, force_no_store=True)
                    return resp

            now_ts = int(time.time())
            idle_limit = int(getattr(settings, 'SESSION_IDLE_TIMEOUT_SECONDS', 900))
            last_ts = request.session.get('last_activity_ts')

            if not is_user_idle_exempt(user):
                if last_ts is not None and (now_ts - int(last_ts)) > idle_limit:
                    log_audit_event(
                        request=request,
                        actor=user,
                        action='SESSION_EXPIRED_INACTIVITY',
                        resource_type='Auth',
                        resource_id=str(user.id),
                        details={'idle_seconds': now_ts - int(last_ts)},
                    )
                    logout(request)
                    if request.path.startswith('/api/'):
                        resp = JsonResponse(
                            {
                                'detail': 'Session expired automatically due to inactivity. Please sign in again.',
                                'code': 'SESSION_TIMEOUT',
                            },
                            status=401,
                        )
                        self._apply_security_headers(request, resp, force_no_store=True)
                        return resp

            if request.headers.get('X-Passive-Check') != '1':
                request.session['last_activity_ts'] = now_ts

        response = self.get_response(request)
        force_no_store = bool(
            request.path.startswith('/api/')
            or (getattr(request, 'user', None) and request.user.is_authenticated)
        )
        self._apply_security_headers(request, response, force_no_store=force_no_store)
        return response

    @staticmethod
    def _apply_security_headers(request, response, *, force_no_store: bool) -> None:
        response.setdefault('X-Content-Type-Options', 'nosniff')
        response.setdefault('X-Frame-Options', 'DENY')
        response.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        response.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=(), usb=()')
        response.setdefault('Cross-Origin-Opener-Policy', 'same-origin')
        response.setdefault('X-Permitted-Cross-Domain-Policies', 'none')
        if request.path.startswith('/api/'):
            response.setdefault(
                'Content-Security-Policy',
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
        if force_no_store:
            response['Cache-Control'] = 'no-store, no-cache, must-revalidate, private'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'
