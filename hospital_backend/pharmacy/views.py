"""Views for pharmacy inventory and dispensing (restricted from Patients/Receptionists)."""

from django.db.models import Q
from rest_framework import permissions, viewsets
from accounts.utils import log_audit_event
from .models import Medicine, PharmacyDispense
from .serializers import MedicineSerializer, PharmacyDispenseSerializer


class IsPharmacyReaderOrManager(permissions.BasePermission):
    message = 'Pharmacy inventory is restricted to authorized hospital staff.'

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.is_pharmacist or user.is_hospital_admin or user.is_super_admin:
            return True
        if request.method in permissions.SAFE_METHODS and user.is_doctor:
            return True
        return False


class IsPharmacyManager(permissions.BasePermission):
    message = 'Only Pharmacists, Hospital Admin, or Super Admin can dispense or manage pharmacy stock.'

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (user.is_pharmacist or user.is_hospital_admin or user.is_super_admin)
        )


class MedicineViewSet(viewsets.ModelViewSet):
    serializer_class = MedicineSerializer
    permission_classes = [IsPharmacyReaderOrManager]

    def get_queryset(self):
        qs = Medicine.objects.all()
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(code__icontains=search) | Q(generic_name__icontains=search))
        return qs


class PharmacyDispenseViewSet(viewsets.ModelViewSet):
    serializer_class = PharmacyDispenseSerializer
    permission_classes = [IsPharmacyManager]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        return PharmacyDispense.objects.select_related('patient', 'prescription', 'dispensed_by').all()

    def perform_create(self, serializer):
        dispense = serializer.save()
        log_audit_event(
            request=self.request,
            action='PHARMACY_DISPENSED',
            resource_type='PharmacyDispense',
            resource_id=str(dispense.id),
            patient_uhid=dispense.patient.uhid,
            details={'total_amount': str(dispense.total_amount)},
        )
