"""Administration, HR governance, hospital settings, audit log, and clinical banner views."""

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AuditLog, HospitalSettings, HRReplacementHistory
from .permissions import CanManageUsers, IsHospitalAdminOrSuperAdmin, IsSuperAdmin
from .serializers import (
    AuditLogSerializer,
    HospitalSettingsSerializer,
    HRCreateAndReplaceSerializer,
    HRReplacementHistorySerializer,
    PublicHospitalConfigSerializer,
    ResetEmployeePasswordSerializer,
    UserManagementSerializer,
)
from .utils import (
    get_header_motivational_message,
    get_user_designation,
    log_audit_event,
)

User = get_user_model()


class MotivationalBannerView(APIView):
    """Authenticated endpoint returning role-specific header motivational message for Doctor/Nurse."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(
            {
                'role': request.user.effective_role,
                'designation': get_user_designation(request.user),
                'message': get_header_motivational_message(request.user),
            }
        )


class PublicHospitalConfigView(APIView):
    """Public read-only hospital contact & policy config."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response(PublicHospitalConfigSerializer(HospitalSettings.get_solo()).data)


class HospitalSettingsView(APIView):
    """Super-Admin-only view for managing complete hospital settings."""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        return Response(HospitalSettingsSerializer(HospitalSettings.get_solo()).data)

    def patch(self, request):
        instance = HospitalSettings.get_solo()
        serializer = HospitalSettingsSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(updated_by=request.user)
        log_audit_event(
            request=request,
            action='HOSPITAL_SETTINGS_UPDATED',
            resource_type='HospitalSettings',
            resource_id=str(instance.id),
            details={'updated_fields': list(serializer.validated_data.keys())},
        )
        return Response(serializer.data)


class UserManagementViewSet(viewsets.ModelViewSet):
    """
    Role-restricted user management:
    - Super Admin manages all users, roles, activation/deactivation, and permissions.
    - Authorized Hospital Admin (can_manage_receptionists=True) manages Receptionist accounts only.
    - HR manages non-admin staff & doctors.
    """

    serializer_class = UserManagementSerializer
    permission_classes = [CanManageUsers]

    def get_queryset(self):
        user = self.request.user
        qs = (
            User.objects.select_related('staff_profile__department', 'doctor_profile__department', 'created_by')
            .all()
            .order_by('-created_at')
        )
        if user.is_hr:
            qs = qs.filter(
                Q(primary_role=User.PrimaryRole.RECEPTIONIST, clinical_role=User.ClinicalRole.NONE)
                | Q(
                    primary_role__isnull=True,
                    clinical_role__in=[
                        User.ClinicalRole.DOCTOR,
                        User.ClinicalRole.NURSE,
                        User.ClinicalRole.LAB_TECHNICIAN,
                        User.ClinicalRole.PHARMACIST,
                    ],
                )
            )
        elif not user.is_super_admin:
            qs = qs.filter(
                primary_role=User.PrimaryRole.RECEPTIONIST,
                clinical_role=User.ClinicalRole.NONE,
            )

        primary_role = self.request.query_params.get('primary_role')
        clinical_role = self.request.query_params.get('clinical_role')
        is_active = self.request.query_params.get('is_active')
        search = (self.request.query_params.get('search') or '').strip()

        if primary_role:
            qs = qs.filter(primary_role=primary_role)
        if clinical_role:
            qs = qs.filter(clinical_role=clinical_role)
        if is_active in {'true', 'false'}:
            qs = qs.filter(is_active=(is_active == 'true'))
        if search:
            qs = qs.filter(
                Q(full_name__icontains=search)
                | Q(email__icontains=search)
                | Q(mobile_number__icontains=search)
            )
        return qs

    def perform_create(self, serializer):
        created_user = serializer.save()
        log_audit_event(
            request=self.request,
            action='USER_CREATED',
            resource_type='CustomUser',
            resource_id=str(created_user.id),
            details={'effective_role': created_user.effective_role, 'email': created_user.email},
        )

    def perform_update(self, serializer):
        prev_role = serializer.instance.effective_role
        updated_user = serializer.save()
        action_name = 'USER_ROLE_CHANGED' if prev_role != updated_user.effective_role else 'USER_UPDATED'
        log_audit_event(
            request=self.request,
            action=action_name,
            resource_type='CustomUser',
            resource_id=str(updated_user.id),
            details={
                'previous_role': prev_role,
                'new_role': updated_user.effective_role,
                'is_active': updated_user.is_active,
            },
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if not request.user.is_super_admin:
            return Response(
                {'detail': 'Only Super Admin can delete user accounts.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if instance.pk == request.user.pk:
            return Response(
                {'detail': 'You cannot delete your own active Super Admin account.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            target_id = str(instance.id)
            target_email = instance.email
            instance.delete()
            log_audit_event(
                request=request,
                action='USER_DELETED',
                resource_type='CustomUser',
                resource_id=target_id,
                details={'email': target_email},
            )
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception:
            instance.is_active = False
            instance.save(update_fields=['is_active', 'deactivated_at', 'updated_at'])
            log_audit_event(
                request=request,
                action='USER_DEACTIVATED_RETENTION',
                resource_type='CustomUser',
                resource_id=str(instance.id),
                details={'reason': 'Linked medical/financial records retained'},
            )
            return Response(
                {'detail': 'Account has linked historical medical/financial records and was deactivated instead of permanently deleted.'},
                status=status.HTTP_200_OK,
            )

    @action(detail=True, methods=['post'])
    def deactivate(self, request, pk=None):
        instance = self.get_object()
        if instance.pk == request.user.pk:
            return Response({'detail': 'Cannot deactivate your own account.'}, status=status.HTTP_400_BAD_REQUEST)
        instance.is_active = False
        instance.deactivated_by = request.user
        instance.updated_by = request.user
        instance.save(update_fields=['is_active', 'deactivated_at', 'deactivated_by', 'updated_by', 'updated_at'])
        staff_profile = getattr(instance, 'staff_profile', None)
        if staff_profile:
            staff_profile.is_active = False
            staff_profile.save(update_fields=['is_active', 'updated_at'])
        log_audit_event(
            request=request,
            action='USER_DEACTIVATED',
            resource_type='CustomUser',
            resource_id=str(instance.id),
        )
        return Response(UserManagementSerializer(instance).data)

    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        instance = self.get_object()
        instance.is_active = True
        instance.updated_by = request.user
        instance.save(update_fields=['is_active', 'deactivated_at', 'updated_by', 'updated_at'])
        staff_profile = getattr(instance, 'staff_profile', None)
        if staff_profile:
            staff_profile.is_active = True
            staff_profile.save(update_fields=['is_active', 'updated_at'])
        log_audit_event(
            request=request,
            action='USER_ACTIVATED',
            resource_type='CustomUser',
            resource_id=str(instance.id),
        )
        return Response(UserManagementSerializer(instance).data)

    @action(detail=True, methods=['post'], url_path='reset-password')
    def reset_password(self, request, pk=None):
        instance = self.get_object()
        serializer = ResetEmployeePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance.set_password(serializer.validated_data['new_password'])
        instance.updated_by = request.user
        instance.save(update_fields=['password', 'updated_by', 'updated_at'])
        log_audit_event(
            request=request,
            action='USER_PASSWORD_RESET_BY_ADMIN_OR_HR',
            resource_type='CustomUser',
            resource_id=str(instance.id),
            details={'target_employee_id': instance.employee_id or '', 'target_email': instance.email},
        )
        return Response({'detail': f'Password updated for {instance.full_name}.'})


class HRManagementViewSet(viewsets.ViewSet):
    """Hospital Admin & Super Admin HR lifecycle management and audit history."""

    permission_classes = [IsHospitalAdminOrSuperAdmin]

    def list(self, request):
        hr_users = (
            User.objects.select_related('staff_profile__department', 'created_by', 'deactivated_by')
            .filter(clinical_role=User.ClinicalRole.HR)
            .order_by('-created_at')
        )
        history = HRReplacementHistory.objects.select_related('previous_hr', 'new_hr', 'replaced_by').all()
        return Response(
            {
                'hr_accounts': UserManagementSerializer(hr_users, many=True).data,
                'replacement_history': HRReplacementHistorySerializer(history, many=True).data,
            }
        )

    def create(self, request):
        serializer = HRCreateAndReplaceSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        new_hr, history = serializer.save()
        log_audit_event(
            request=request,
            action='HR_APPOINTED' if not history.previous_hr_id else 'HR_REPLACED',
            resource_type='CustomUser',
            resource_id=str(new_hr.id),
            details={
                'new_hr_employee_id': new_hr.employee_id,
                'previous_hr_employee_id': history.previous_hr_employee_id,
                'reason': history.reason,
            },
        )
        return Response(
            {
                'hr_account': UserManagementSerializer(new_hr).data,
                'history_record': HRReplacementHistorySerializer(history).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['post'])
    def deactivate(self, request, pk=None):
        hr_user = User.objects.filter(pk=pk, clinical_role=User.ClinicalRole.HR).first()
        if not hr_user:
            return Response({'detail': 'HR account not found.'}, status=status.HTTP_404_NOT_FOUND)
        hr_user.is_active = False
        hr_user.deactivated_by = request.user
        hr_user.updated_by = request.user
        hr_user.save(update_fields=['is_active', 'deactivated_at', 'deactivated_by', 'updated_by', 'updated_at'])
        staff_profile = getattr(hr_user, 'staff_profile', None)
        if staff_profile:
            staff_profile.is_active = False
            if not staff_profile.leaving_date:
                staff_profile.leaving_date = timezone.localdate()
            staff_profile.save(update_fields=['is_active', 'leaving_date', 'updated_at'])
        log_audit_event(
            request=request,
            action='HR_DEACTIVATED',
            resource_type='CustomUser',
            resource_id=str(hr_user.id),
            details={'hr_employee_id': hr_user.employee_id, 'reason': (request.data.get('reason') or '').strip()},
        )
        return Response(UserManagementSerializer(hr_user).data)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Super-Admin-only immutable audit log viewer."""

    serializer_class = AuditLogSerializer
    permission_classes = [IsSuperAdmin]

    def get_queryset(self):
        qs = AuditLog.objects.select_related('actor').all()
        action_filter = self.request.query_params.get('action')
        resource_type = self.request.query_params.get('resource_type')
        patient_uhid = self.request.query_params.get('patient_uhid')
        actor_email = self.request.query_params.get('actor_email')

        if action_filter:
            qs = qs.filter(action__icontains=action_filter)
        if resource_type:
            qs = qs.filter(resource_type__icontains=resource_type)
        if patient_uhid:
            qs = qs.filter(patient_uhid__iexact=patient_uhid.strip())
        if actor_email:
            qs = qs.filter(actor_email__icontains=actor_email.strip())
        return qs
