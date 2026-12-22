"""Views for patient self-registration, duplicate detection, receptionist CRUD, and self-profile."""

from django.apps import apps
from django.db import transaction
from django.db.models import Q
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import OTPVerification, normalize_mobile_number
from accounts.permissions import (
    IsHospitalAdminOrSuperAdmin,
    IsPatient,
    IsPatientRecordOwner,
    IsReceptionistOrAdmin,
)
from accounts.utils import log_audit_event
from .models import PatientProfile
from .serializers import (
    DuplicatePatientError,
    PatientProfileSerializer,
    PatientSelfProfileSerializer,
    PatientSelfRegisterSerializer,
)


class PatientSelfRegisterView(APIView):
    """Public patient registration endpoint preventing duplicate patient creation."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PatientSelfRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            patient = serializer.save()
        except DuplicatePatientError as exc:
            return Response(
                {'detail': str(exc), 'existing_account': True},
                status=status.HTTP_409_CONFLICT,
            )

        from notifications.models import EmailNotification

        email_notif = getattr(patient, '_welcome_notification', None)
        otp_email_sent = bool(email_notif and email_notif.status == EmailNotification.Status.SENT)
        log_audit_event(
            request=request,
            actor=patient.user,
            action='PATIENT_SELF_REGISTERED',
            resource_type='PatientProfile',
            resource_id=str(patient.id),
            patient_uhid=patient.uhid,
            details={'otp_email_sent': otp_email_sent},
        )
        return Response(
            {
                'detail': (
                    'Registration successful. Your 6-digit verification OTP and Patient ID have been sent to your email.'
                    if otp_email_sent
                    else 'Registration created, but sending the 6-digit OTP email failed. Please click Resend OTP.'
                ),
                'uhid': patient.uhid,
                'verification_required': True,
                'otp_email_sent': otp_email_sent,
                'email_error': '' if otp_email_sent else (getattr(email_notif, 'last_error', '') or 'Mail server dispatch failed.'),
                'patient': PatientSelfProfileSerializer(patient).data,
            },
            status=status.HTTP_201_CREATED,
        )


class PatientSelfProfileView(APIView):
    """Patient-only endpoint to view and update permitted personal profile fields."""

    permission_classes = [IsPatient]

    def get(self, request):
        patient = PatientProfile.objects.select_related('user').filter(user=request.user, is_deleted=False).first()
        if not patient:
            return Response({'detail': 'Patient profile not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(PatientSelfProfileSerializer(patient).data)

    def patch(self, request):
        patient = PatientProfile.objects.select_related('user').filter(user=request.user, is_deleted=False).first()
        if not patient:
            return Response({'detail': 'Patient profile not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = PatientSelfProfileSerializer(patient, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_audit_event(
            request=request,
            action='PATIENT_SELF_PROFILE_UPDATED',
            resource_type='PatientProfile',
            resource_id=str(patient.id),
            patient_uhid=patient.uhid,
        )
        return Response(serializer.data)


class PatientViewSet(viewsets.ModelViewSet):
    """
    Role-scoped Patient management:
    - Receptionist / Hospital Admin / Super Admin: register, search, view, and update patients.
    - Hospital Admin / Super Admin: delete (soft-archive & deactivate) patients with historical record retention.
    - Doctor: view only assigned patients.
    - Patient: strictly blocked from browsing other patients (can access only own record if queried, or /me/).
    """

    serializer_class = PatientProfileSerializer

    def get_permissions(self):
        if self.action in {'create', 'update', 'partial_update', 'check_duplicate'}:
            return [IsReceptionistOrAdmin()]
        if self.action == 'destroy':
            return [IsHospitalAdminOrSuperAdmin()]
        return [permissions.IsAuthenticated(), IsPatientRecordOwner()]

    def get_queryset(self):
        user = self.request.user
        qs = PatientProfile.objects.select_related('user').filter(is_deleted=False)

        if user.is_patient:
            qs = qs.filter(user=user)
        elif user.is_doctor:
            # Assigned patients via appointments, admissions, or medical records
            q_filter = Q(id__isnull=True)
            if apps.is_installed('appointments'):
                Appointment = apps.get_model('appointments', 'Appointment')
                appt_patient_ids = Appointment.objects.filter(doctor__user=user).values_list('patient_id', flat=True)
                q_filter |= Q(id__in=appt_patient_ids)
            if apps.is_installed('admissions'):
                Admission = apps.get_model('admissions', 'Admission')
                adm_patient_ids = Admission.objects.filter(attending_doctor__user=user).values_list('patient_id', flat=True)
                q_filter |= Q(id__in=adm_patient_ids)
            if apps.is_installed('medical_records'):
                MedicalRecord = apps.get_model('medical_records', 'MedicalRecord')
                mr_patient_ids = MedicalRecord.objects.filter(doctor__user=user).values_list('patient_id', flat=True)
                q_filter |= Q(id__in=mr_patient_ids)
            qs = qs.filter(q_filter).distinct()
        elif not (user.is_super_admin or user.is_hospital_admin or user.is_receptionist):
            return PatientProfile.objects.none()

        search = (self.request.query_params.get('search') or '').strip()
        uhid = (self.request.query_params.get('uhid') or '').strip()
        mobile = normalize_mobile_number(self.request.query_params.get('mobile'))

        if uhid:
            qs = qs.filter(uhid__iexact=uhid)
        if mobile:
            qs = qs.filter(mobile_number__icontains=mobile)
        if search:
            norm_search = normalize_mobile_number(search) or search
            qs = qs.filter(
                Q(uhid__icontains=search)
                | Q(full_name__icontains=search)
                | Q(mobile_number__icontains=norm_search)
                | Q(email__icontains=search)
            )
        return qs

    def perform_create(self, serializer):
        patient = serializer.save()
        log_audit_event(
            request=self.request,
            action='PATIENT_REGISTERED_BY_STAFF',
            resource_type='PatientProfile',
            resource_id=str(patient.id),
            patient_uhid=patient.uhid,
        )

    def perform_update(self, serializer):
        patient = serializer.save()
        log_audit_event(
            request=self.request,
            action='PATIENT_UPDATED',
            resource_type='PatientProfile',
            resource_id=str(patient.id),
            patient_uhid=patient.uhid,
        )

    def perform_destroy(self, instance):
        actor = self.request.user
        if not (actor.is_super_admin or actor.is_hospital_admin):
            raise PermissionDenied('Only Hospital Admin or Super Admin can delete patient profiles.')
        from .services import hard_delete_patient_record

        deleted_meta = hard_delete_patient_record(instance)
        log_audit_event(
            request=self.request,
            action='PATIENT_DELETED_BY_ADMIN',
            resource_type='PatientProfile',
            resource_id=deleted_meta['patient_id'],
            patient_uhid=deleted_meta['patient_uhid'],
            details={
                'deleted_by_role': actor.effective_role,
                'deleted_from_database': True,
                'user_deleted': deleted_meta['user_deleted'],
            },
        )

    @action(detail=False, methods=['get'], url_path='check-duplicate')
    def check_duplicate(self, request):
        """Allow Receptionist/Admin to detect existing patient before creating duplicates."""
        mobile = normalize_mobile_number(request.query_params.get('mobile'))
        email = (request.query_params.get('email') or '').strip().lower()
        uhid = (request.query_params.get('uhid') or '').strip()
        if not mobile and not email and not uhid:
            return Response({'exists': False, 'matches': []})

        q = Q()
        if mobile:
            q |= Q(mobile_number=mobile)
        if email:
            q |= Q(email__iexact=email)
        if uhid:
            q |= Q(uhid__iexact=uhid)
        matches = PatientProfile.objects.filter(q, is_deleted=False)[:5]
        return Response({
            'exists': matches.exists(),
            'matches': PatientProfileSerializer(matches, many=True).data,
        })
