"""Role-based and object-level permission classes for HMS."""

from rest_framework.permissions import BasePermission, SAFE_METHODS
from .models import CustomUser


class IsSuperAdmin(BasePermission):
    message = 'Only Super Admin is authorized to perform this action.'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.primary_role == CustomUser.PrimaryRole.SUPER_ADMIN)


class IsHospitalAdmin(BasePermission):
    message = 'Only Hospital Admin is authorized to perform this action.'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.primary_role == CustomUser.PrimaryRole.HOSPITAL_ADMIN)


class IsHospitalAdminOrSuperAdmin(BasePermission):
    message = 'Hospital Admin or Super Admin authorization required.'

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.primary_role in {
                CustomUser.PrimaryRole.SUPER_ADMIN,
                CustomUser.PrimaryRole.HOSPITAL_ADMIN,
            }
        )


class IsReceptionist(BasePermission):
    message = 'Only Receptionist is authorized to perform this action.'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.primary_role == CustomUser.PrimaryRole.RECEPTIONIST)


class IsReceptionistOrAdmin(BasePermission):
    message = 'Receptionist, Hospital Admin, or Super Admin authorization required.'

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.primary_role in {
                CustomUser.PrimaryRole.SUPER_ADMIN,
                CustomUser.PrimaryRole.HOSPITAL_ADMIN,
                CustomUser.PrimaryRole.RECEPTIONIST,
            }
        )


class IsPatient(BasePermission):
    message = 'Only Patient accounts can access this resource.'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.primary_role == CustomUser.PrimaryRole.PATIENT)


class IsDoctor(BasePermission):
    message = 'Only authorized Doctors can perform this clinical action.'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.clinical_role == CustomUser.ClinicalRole.DOCTOR)


class IsLabTechnician(BasePermission):
    message = 'Only authorized Laboratory Technicians can perform this action.'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.clinical_role == CustomUser.ClinicalRole.LAB_TECHNICIAN)


class IsPharmacist(BasePermission):
    message = 'Only authorized Pharmacists can perform this action.'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.clinical_role == CustomUser.ClinicalRole.PHARMACIST)


class IsHR(BasePermission):
    message = 'Only authorized HR personnel can perform this action.'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.is_hr)


class IsHROrAdmin(BasePermission):
    message = 'HR, Hospital Admin, or Super Admin authorization required.'

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (user.is_super_admin or user.is_hospital_admin or user.is_hr)
        )


class CanManageUsers(BasePermission):
    """
    - Super Admin: full user & role management (creates Hospital Admins & oversees all accounts).
    - HR: creates & manages Employee accounts (Doctor, Nurse, Receptionist, Lab Tech, Pharmacist).
    - Hospital Admin with `can_manage_receptionists=True`: manages Receptionist accounts only
      (use `/api/accounts/hr-management/` for Hospital Admin's HR appointment & replacement).
    """

    message = 'You do not have permission to manage user accounts.'

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.is_super_admin or user.is_hr:
            return True
        if user.is_hospital_admin and user.can_manage_receptionists:
            return True
        return False

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.is_super_admin:
            return True
        if request.method == 'DELETE':
            return False
        if user.is_hr:
            # HR can manage hospital employees only — never Super Admin, Hospital Admin, HR, or Patient
            return obj.is_employee and not obj.is_hr and not obj.is_admin_portal_user and not obj.is_patient
        if user.is_hospital_admin and user.can_manage_receptionists:
            return obj.primary_role == CustomUser.PrimaryRole.RECEPTIONIST and obj.clinical_role == CustomUser.ClinicalRole.NONE
        return False


class IsPatientRecordOwner(BasePermission):
    """
    Object-level privacy check ensuring a Patient can never access another patient's record.
    Non-patient roles must be separately permitted by view-level permissions.
    """

    message = 'Access denied: you may only access your own medical and billing records.'

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if not user.is_patient:
            return True

        # Support User, PatientProfile, or Patient-linked models
        if isinstance(obj, CustomUser):
            return obj.id == user.id
        if hasattr(obj, 'user_id') and obj.user_id is not None:
            return obj.user_id == user.id
        patient = getattr(obj, 'patient', None)
        if patient is not None:
            return patient.user_id == user.id
        lab_req = getattr(obj, 'lab_request', None)
        if lab_req is not None and getattr(lab_req, 'patient', None) is not None:
            return lab_req.patient.user_id == user.id
        invoice = getattr(obj, 'invoice', None)
        if invoice is not None and getattr(invoice, 'patient', None) is not None:
            return invoice.patient.user_id == user.id
        payment = getattr(obj, 'payment', None)
        if payment is not None and getattr(payment, 'patient', None) is not None:
            return payment.patient.user_id == user.id
        return False


class ReadOnlyForSuperAdminWriteForDoctor(BasePermission):
    """
    Clinical record rule:
    - Doctors can read & write clinical records.
    - Super Admin can read clinical records (logged via audit trail), never mutate them.
    - Patients can read ONLY their own records (enforced via queryset + IsPatientRecordOwner).
    """

    message = 'Only authorized medical professionals can create or modify clinical records.'

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.is_doctor:
            return True
        if request.method in SAFE_METHODS and (user.is_super_admin or user.is_patient):
            return True
        return False
