"""Views for staff profiles (restricted to Hospital Admin & Super Admin)."""

from django.db.models import Q
from rest_framework import permissions, viewsets
from rest_framework.exceptions import PermissionDenied

from accounts.models import CustomUser
from accounts.permissions import IsHROrAdmin
from accounts.utils import log_audit_event
from .models import StaffProfile
from .serializers import StaffProfileSerializer


class StaffProfileViewSet(viewsets.ModelViewSet):
    serializer_class = StaffProfileSerializer
    permission_classes = [IsHROrAdmin]

    def get_queryset(self):
        user = self.request.user
        qs = StaffProfile.objects.select_related('user', 'department').all()
        if user.is_hr:
            qs = qs.exclude(
                user__primary_role__in=[
                    CustomUser.PrimaryRole.SUPER_ADMIN,
                    CustomUser.PrimaryRole.HOSPITAL_ADMIN,
                ]
            )
        elif not user.is_super_admin:
            qs = qs.exclude(user__primary_role=CustomUser.PrimaryRole.SUPER_ADMIN)

        category = self.request.query_params.get('staff_category')
        department_id = self.request.query_params.get('department')
        search = (self.request.query_params.get('search') or '').strip()

        if category:
            qs = qs.filter(staff_category=category)
        if department_id:
            qs = qs.filter(department_id=department_id)
        if search:
            qs = qs.filter(
                Q(user__full_name__icontains=search)
                | Q(employee_code__icontains=search)
                | Q(designation__icontains=search)
            )
        return qs

    def perform_create(self, serializer):
        actor = self.request.user
        target_user = serializer.validated_data['user']
        if actor.is_hr:
            if not target_user.is_employee or target_user.is_hr:
                raise PermissionDenied('HR can only create staff profiles for hospital employees.')
        elif not actor.is_super_admin:
            allowed_ha = (
                target_user.is_hr
                or (actor.can_manage_receptionists and target_user.primary_role == CustomUser.PrimaryRole.RECEPTIONIST)
            )
            if not allowed_ha:
                raise PermissionDenied('Only HR, Super Admin, or authorized Hospital Admin can create this staff profile.')
        staff = serializer.save(
            created_by_employee_id=actor.employee_id or '',
            updated_by_employee_id=actor.employee_id or '',
        )
        log_audit_event(
            request=self.request,
            action='STAFF_PROFILE_CREATED',
            resource_type='StaffProfile',
            resource_id=str(staff.id),
            details={'employee_code': staff.employee_code, 'category': staff.staff_category},
        )

    def perform_update(self, serializer):
        actor = self.request.user
        target_user = serializer.instance.user
        if not actor.is_super_admin and target_user.is_admin_portal_user:
            raise PermissionDenied('Cannot modify Admin staff records.')
        if actor.is_hr and target_user.is_hr and target_user.pk != actor.pk:
            raise PermissionDenied('HR cannot modify another HR account.')
        staff = serializer.save(updated_by_employee_id=actor.employee_id or '')
        log_audit_event(
            request=self.request,
            action='STAFF_PROFILE_UPDATED',
            resource_type='StaffProfile',
            resource_id=str(staff.id),
        )

    def perform_destroy(self, instance):
        if not self.request.user.is_super_admin:
            raise PermissionDenied('Only Super Admin can delete staff profiles.')
        instance.is_active = False
        instance.save(update_fields=['is_active', 'updated_at'])
