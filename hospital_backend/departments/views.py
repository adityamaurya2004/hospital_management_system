"""Views for hospital departments."""

from django.db.models import Count, Q
from rest_framework import permissions, viewsets
from accounts.permissions import IsHospitalAdminOrSuperAdmin
from accounts.utils import log_audit_event
from .models import Department
from .serializers import DepartmentSerializer


class DepartmentViewSet(viewsets.ModelViewSet):
    """
    - Public/Patients/Staff can list active departments (for appointment booking & WhatsApp requests).
    - Only Hospital Admin or Super Admin can create, update, or deactivate departments.
    """

    serializer_class = DepartmentSerializer

    def get_permissions(self):
        if self.action in {'list', 'retrieve'}:
            return [permissions.AllowAny()]
        return [IsHospitalAdminOrSuperAdmin()]

    def get_queryset(self):
        qs = Department.objects.annotate(
            _active_doctors_count=Count(
                'doctors',
                filter=Q(doctors__is_available=True, doctors__user__is_active=True),
                distinct=True,
            )
        ).order_by('name')

        user = self.request.user
        is_admin = bool(user and user.is_authenticated and (user.is_super_admin or user.is_hospital_admin))
        if not is_admin:
            qs = qs.filter(is_active=True)
        elif self.request.query_params.get('is_active') in {'true', 'false'}:
            qs = qs.filter(is_active=(self.request.query_params.get('is_active') == 'true'))

        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(code__icontains=search))
        return qs

    def perform_create(self, serializer):
        dept = serializer.save()
        log_audit_event(
            request=self.request,
            action='DEPARTMENT_CREATED',
            resource_type='Department',
            resource_id=str(dept.id),
            details={'name': dept.name, 'code': dept.code},
        )

    def perform_update(self, serializer):
        dept = serializer.save()
        log_audit_event(
            request=self.request,
            action='DEPARTMENT_UPDATED',
            resource_type='Department',
            resource_id=str(dept.id),
            details={'name': dept.name, 'is_active': dept.is_active},
        )
