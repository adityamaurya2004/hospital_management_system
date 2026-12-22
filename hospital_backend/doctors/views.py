"""Views for doctor directory, profile management, schedules, leaves, and available slots."""

from datetime import datetime
from django.db.models import Q
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsDoctor, IsHROrAdmin, IsHospitalAdminOrSuperAdmin
from accounts.utils import log_audit_event
from .models import DoctorLeave, DoctorProfile, DoctorSchedule, get_doctor_available_slots
from .serializers import (
    DoctorLeaveSerializer,
    DoctorProfileSerializer,
    DoctorScheduleSerializer,
    PublicDoctorSerializer,
)


class DoctorProfileViewSet(viewsets.ModelViewSet):
    """
    - Public/Patients/Receptionists: read-only safe doctor directory + available appointment slots.
    - Hospital Admin & Super Admin: manage doctor profiles and availability.
    """

    def get_permissions(self):
        if self.action in {'list', 'retrieve', 'available_slots'}:
            return [permissions.AllowAny()]
        return [IsHROrAdmin()]

    def get_serializer_class(self):
        user = self.request.user
        if user and user.is_authenticated and (user.is_super_admin or user.is_hospital_admin or user.is_hr or user.is_doctor):
            return DoctorProfileSerializer
        return PublicDoctorSerializer

    def get_queryset(self):
        qs = DoctorProfile.objects.select_related('user', 'department').prefetch_related('schedules')
        user = self.request.user
        is_admin = bool(user and user.is_authenticated and (user.is_super_admin or user.is_hospital_admin or user.is_hr))
        if not is_admin:
            qs = qs.filter(user__is_active=True)

        department_id = self.request.query_params.get('department')
        available = self.request.query_params.get('is_available')
        search = (self.request.query_params.get('search') or '').strip()

        if department_id:
            qs = qs.filter(department_id=department_id)
        if available in {'true', 'false'}:
            qs = qs.filter(is_available=(available == 'true'))
        if search:
            qs = qs.filter(
                Q(user__full_name__icontains=search)
                | Q(specialization__icontains=search)
                | Q(department__name__icontains=search)
            )
        return qs

    def perform_create(self, serializer):
        doc = serializer.save()
        log_audit_event(
            request=self.request,
            action='DOCTOR_PROFILE_CREATED',
            resource_type='DoctorProfile',
            resource_id=str(doc.id),
            details={'employee_code': doc.employee_code, 'department': doc.department.code},
        )

    def perform_update(self, serializer):
        doc = serializer.save()
        log_audit_event(
            request=self.request,
            action='DOCTOR_PROFILE_UPDATED',
            resource_type='DoctorProfile',
            resource_id=str(doc.id),
            details={'is_available': doc.is_available},
        )

    @action(detail=True, methods=['get'], url_path='available-slots')
    def available_slots(self, request, pk=None):
        doctor = self.get_object()
        date_str = request.query_params.get('date')
        if not date_str:
            return Response({'detail': 'Query parameter "date" (YYYY-MM-DD) is required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            return Response({'detail': 'Invalid date format. Use YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)

        slots = get_doctor_available_slots(doctor, target_date)
        return Response({
            'doctor_id': str(doctor.id),
            'doctor_name': doctor.user.full_name,
            'date': date_str,
            'slots': slots,
        })


class DoctorSelfProfileView(APIView):
    """Allows an authenticated Doctor to view and toggle their own availability."""

    permission_classes = [IsDoctor]

    def get(self, request):
        profile = DoctorProfile.objects.select_related('user', 'department').prefetch_related('schedules').filter(user=request.user).first()
        if not profile:
            return Response({'detail': 'Doctor profile not configured for this account.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(DoctorProfileSerializer(profile).data)

    def patch(self, request):
        profile = DoctorProfile.objects.filter(user=request.user).first()
        if not profile:
            return Response({'detail': 'Doctor profile not configured for this account.'}, status=status.HTTP_404_NOT_FOUND)
        allowed = {}
        if 'is_available' in request.data:
            allowed['is_available'] = request.data['is_available']
        if 'bio' in request.data:
            allowed['bio'] = request.data['bio']
        serializer = DoctorProfileSerializer(profile, data=allowed, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class DoctorScheduleViewSet(viewsets.ModelViewSet):
    """Manage weekly schedules (Hospital Admin / Super Admin, or Doctor for own schedule)."""

    serializer_class = DoctorScheduleSerializer

    def get_permissions(self):
        if self.action in {'list', 'retrieve'}:
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = DoctorSchedule.objects.select_related('doctor', 'doctor__user').all()
        doctor_id = self.request.query_params.get('doctor')
        if doctor_id:
            qs = qs.filter(doctor_id=doctor_id)
        return qs

    def _assert_can_mutate(self, doctor_id):
        user = self.request.user
        if user.is_super_admin or user.is_hospital_admin:
            return
        if user.is_doctor:
            profile = getattr(user, 'doctor_profile', None)
            if profile and str(profile.id) == str(doctor_id):
                return
        raise PermissionDenied('You do not have permission to modify this doctor schedule.')

    def perform_create(self, serializer):
        self._assert_can_mutate(serializer.validated_data['doctor'].id)
        serializer.save()

    def perform_update(self, serializer):
        self._assert_can_mutate(serializer.instance.doctor_id)
        serializer.save()

    def perform_destroy(self, instance):
        self._assert_can_mutate(instance.doctor_id)
        instance.delete()


class DoctorLeaveViewSet(viewsets.ModelViewSet):
    """Manage doctor leave dates."""

    serializer_class = DoctorLeaveSerializer

    def get_permissions(self):
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = DoctorLeave.objects.select_related('doctor', 'doctor__user').all()
        if user.is_doctor:
            qs = qs.filter(doctor__user=user)
        doctor_id = self.request.query_params.get('doctor')
        if doctor_id and (user.is_super_admin or user.is_hospital_admin or user.is_receptionist):
            qs = qs.filter(doctor_id=doctor_id)
        return qs

    def _assert_can_mutate(self, doctor_id):
        user = self.request.user
        if user.is_super_admin or user.is_hospital_admin:
            return
        if user.is_doctor and getattr(user, 'doctor_profile', None) and str(user.doctor_profile.id) == str(doctor_id):
            return
        raise PermissionDenied('Only Hospital Admin, Super Admin, or the Doctor themselves can manage leave dates.')

    def perform_create(self, serializer):
        self._assert_can_mutate(serializer.validated_data['doctor'].id)
        serializer.save()

    def perform_destroy(self, instance):
        self._assert_can_mutate(instance.doctor_id)
        instance.delete()
