"""Views for wards, room categories, rooms, and beds."""

from django.apps import apps
from django.db.models import Count, Q
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsHospitalAdminOrSuperAdmin, IsReceptionistOrAdmin
from accounts.utils import log_audit_event
from .models import Bed, Room, RoomBedStatus, RoomCategory, Ward
from .serializers import BedSerializer, RoomCategorySerializer, RoomSerializer, WardSerializer


class IsStaffClinicalOrOperationalReadOnly(permissions.BasePermission):
    """Allow Receptionist, Hospital Admin, Super Admin, and Doctors to read ward/bed status; block Patients."""

    message = 'Room and bed management is restricted to hospital staff.'

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (user.is_super_admin or user.is_hospital_admin or user.is_receptionist or user.is_doctor or user.is_nurse)
        )


class RoomCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = RoomCategorySerializer
    queryset = RoomCategory.objects.all()

    def get_permissions(self):
        if self.action in {'list', 'retrieve'}:
            return [IsStaffClinicalOrOperationalReadOnly()]
        return [IsHospitalAdminOrSuperAdmin()]


class WardViewSet(viewsets.ModelViewSet):
    serializer_class = WardSerializer

    def get_permissions(self):
        if self.action in {'list', 'retrieve'}:
            return [IsStaffClinicalOrOperationalReadOnly()]
        return [IsHospitalAdminOrSuperAdmin()]

    def get_queryset(self):
        qs = Ward.objects.select_related('department').all()
        dept = self.request.query_params.get('department')
        active = self.request.query_params.get('is_active')
        if dept:
            qs = qs.filter(department_id=dept)
        if active in {'true', 'false'}:
            qs = qs.filter(is_active=(active == 'true'))
        return qs

    def perform_create(self, serializer):
        ward = serializer.save()
        log_audit_event(request=self.request, action='WARD_CREATED', resource_type='Ward', resource_id=str(ward.id))


class RoomViewSet(viewsets.ModelViewSet):
    serializer_class = RoomSerializer

    def get_permissions(self):
        if self.action in {'list', 'retrieve'}:
            return [IsStaffClinicalOrOperationalReadOnly()]
        return [IsHospitalAdminOrSuperAdmin()]

    def get_queryset(self):
        qs = Room.objects.select_related('ward', 'ward__department', 'category').all()
        ward = self.request.query_params.get('ward')
        room_status = self.request.query_params.get('status')
        if ward:
            qs = qs.filter(ward_id=ward)
        if room_status:
            qs = qs.filter(status=room_status)
        return qs


class BedViewSet(viewsets.ModelViewSet):
    serializer_class = BedSerializer

    def get_permissions(self):
        if self.action in {'list', 'retrieve'}:
            return [IsStaffClinicalOrOperationalReadOnly()]
        if self.action == 'set_status':
            return [IsReceptionistOrAdmin()]
        return [IsHospitalAdminOrSuperAdmin()]

    def get_queryset(self):
        qs = Bed.objects.select_related('room', 'room__ward', 'room__ward__department', 'room__category').all()
        ward = self.request.query_params.get('ward')
        room = self.request.query_params.get('room')
        bed_status = self.request.query_params.get('status')
        search = (self.request.query_params.get('search') or '').strip()

        if ward:
            qs = qs.filter(room__ward_id=ward)
        if room:
            qs = qs.filter(room_id=room)
        if bed_status:
            qs = qs.filter(status=bed_status)
        if search:
            qs = qs.filter(
                Q(bed_identifier__icontains=search)
                | Q(room__room_number__icontains=search)
                | Q(room__ward__name__icontains=search)
            )
        return qs

    def perform_create(self, serializer):
        bed = serializer.save()
        bed.room.sync_status()

    def perform_update(self, serializer):
        bed = serializer.save()
        bed.room.sync_status()

    @action(detail=True, methods=['post'], url_path='set-status')
    def set_status(self, request, pk=None):
        """Allow Receptionist/Admin to toggle AVAILABLE / RESERVED / MAINTENANCE on non-occupied beds."""
        bed = self.get_object()
        next_status = request.data.get('status')
        if next_status not in {RoomBedStatus.AVAILABLE, RoomBedStatus.RESERVED, RoomBedStatus.MAINTENANCE}:
            return Response(
                {'detail': 'Allowed manual statuses are AVAILABLE, RESERVED, or MAINTENANCE. OCCUPIED is managed exclusively by Admission.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if apps.is_installed('admissions'):
            Admission = apps.get_model('admissions', 'Admission')
            if Admission.objects.filter(bed=bed, status='ACTIVE').exists():
                return Response(
                    {'detail': 'Cannot change status of a bed with an active inpatient admission. Discharge the patient first.'},
                    status=status.HTTP_409_CONFLICT,
                )

        if bed.status == RoomBedStatus.OCCUPIED:
            return Response(
                {'detail': 'Cannot manually clear an occupied bed.'},
                status=status.HTTP_409_CONFLICT,
            )

        bed.status = next_status
        bed.save(update_fields=['status', 'updated_at'])
        bed.room.sync_status()
        log_audit_event(
            request=request,
            action='BED_STATUS_CHANGED',
            resource_type='Bed',
            resource_id=str(bed.id),
            details={'bed_identifier': bed.bed_identifier, 'status': next_status},
        )
        return Response(BedSerializer(bed).data)


class WardAvailabilitySummaryView(APIView):
    """Summary counts for the visual room and bed availability dashboard."""

    permission_classes = [IsStaffClinicalOrOperationalReadOnly]

    def get(self, request):
        beds = Bed.objects.filter(is_active=True)
        totals = beds.aggregate(
            total=Count('id'),
            available=Count('id', filter=Q(status=RoomBedStatus.AVAILABLE)),
            occupied=Count('id', filter=Q(status=RoomBedStatus.OCCUPIED)),
            reserved=Count('id', filter=Q(status=RoomBedStatus.RESERVED)),
            maintenance=Count('id', filter=Q(status=RoomBedStatus.MAINTENANCE)),
        )
        wards = Ward.objects.filter(is_active=True).annotate(
            total_beds=Count('rooms__beds', filter=Q(rooms__beds__is_active=True), distinct=True),
            available_beds=Count(
                'rooms__beds',
                filter=Q(rooms__beds__is_active=True, rooms__beds__status=RoomBedStatus.AVAILABLE),
                distinct=True,
            ),
            occupied_beds=Count(
                'rooms__beds',
                filter=Q(rooms__beds__is_active=True, rooms__beds__status=RoomBedStatus.OCCUPIED),
                distinct=True,
            ),
            reserved_beds=Count(
                'rooms__beds',
                filter=Q(rooms__beds__is_active=True, rooms__beds__status=RoomBedStatus.RESERVED),
                distinct=True,
            ),
            maintenance_beds=Count(
                'rooms__beds',
                filter=Q(rooms__beds__is_active=True, rooms__beds__status=RoomBedStatus.MAINTENANCE),
                distinct=True,
            ),
        ).values('id', 'name', 'code', 'floor', 'total_beds', 'available_beds', 'occupied_beds', 'reserved_beds', 'maintenance_beds')

        return Response({'totals': totals, 'wards': list(wards)})
