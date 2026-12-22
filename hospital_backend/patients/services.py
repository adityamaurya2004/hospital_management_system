"""Service helpers for safe patient lifecycle operations."""

from django.db import transaction
from rest_framework.exceptions import ValidationError


def hard_delete_patient_record(patient) -> dict:
    """
    Permanently delete a non-admitted PatientProfile and its patient CustomUser
    from the database while preserving real billing ledgers (Invoice, Payment,
    PaymentReceipt, Refund) and AuditLog entries on the server.
    """
    if patient.is_currently_admitted:
        raise ValidationError({'detail': 'Cannot delete a patient with an active admission. Discharge the patient first.'})

    from accounts.models import CustomUser, OTPVerification
    from admissions.models import Admission, Discharge
    from appointments.models import Appointment
    from billing.models import Invoice, Payment
    from laboratory.models import LabReport, LabTestRequest
    from medical_records.models import MedicalRecord, MedicalRecordAudit, Prescription
    from notifications.models import EmailNotification
    from pharmacy.models import PharmacyDispense

    with transaction.atomic():
        patient_uhid = patient.uhid
        patient_name = patient.full_name
        user = patient.user

        # Preserve all real hospital bills, payments, receipts, and refunds on the server
        # while snapshotting the patient's identity before removing the PatientProfile row.
        Invoice.objects.filter(patient=patient).update(
            patient_uhid_snapshot=patient_uhid,
            patient_name_snapshot=patient_name,
            patient=None,
            admission=None,
            appointment=None,
        )
        Payment.objects.filter(patient=patient).update(
            patient_uhid_snapshot=patient_uhid,
            patient_name_snapshot=patient_name,
            patient=None,
        )
        EmailNotification.objects.filter(patient=patient).update(patient=None)

        # Delete patient clinical and operational records in safe FK dependency order.
        PharmacyDispense.objects.filter(patient=patient).delete()
        Prescription.objects.filter(patient=patient).delete()
        MedicalRecordAudit.objects.filter(medical_record__patient=patient).delete()
        MedicalRecord.objects.filter(patient=patient).delete()
        LabReport.objects.filter(lab_request__patient=patient).delete()
        LabTestRequest.objects.filter(patient=patient).delete()
        Appointment.objects.filter(patient=patient).delete()
        Discharge.objects.filter(admission__patient=patient).delete()
        Admission.objects.filter(patient=patient).delete()

        patient_id_str = str(patient.id)
        patient.delete()

        user_deleted = False
        if (
            user is not None
            and user.primary_role == CustomUser.PrimaryRole.PATIENT
            and not user.is_employee
            and not user.is_super_admin
            and not user.is_hospital_admin
        ):
            OTPVerification._base_manager.filter(user=user).delete()
            user.delete()
            user_deleted = True

    return {
        'patient_id': patient_id_str,
        'patient_uhid': patient_uhid,
        'user_deleted': user_deleted,
    }
