"""Role-tailored dashboard overview APIs with strict data isolation."""

from datetime import timedelta
from decimal import Decimal
from django.db.models import Count, F, Q, Sum
from django.utils import timezone
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import AuditLog, CustomUser
from admissions.models import Admission, Discharge
from appointments.models import Appointment
from billing.models import HospitalExpense, Invoice, Payment, Refund
from departments.models import Department
from doctors.models import DoctorProfile
from laboratory.models import LabTestRequest
from medical_records.models import MedicalRecord, Prescription
from patients.models import PatientProfile
from pharmacy.models import Medicine, PharmacyDispense
from staff.models import StaffProfile
from wards.models import Bed, RoomBedStatus


def _bed_summary() -> dict:
    return Bed.objects.filter(is_active=True).aggregate(
        total=Count('id'),
        available=Count('id', filter=Q(status=RoomBedStatus.AVAILABLE)),
        occupied=Count('id', filter=Q(status=RoomBedStatus.OCCUPIED)),
        reserved=Count('id', filter=Q(status=RoomBedStatus.RESERVED)),
        maintenance=Count('id', filter=Q(status=RoomBedStatus.MAINTENANCE)),
    )


def _monthly_finance_series(include_expenses: bool = False) -> list[dict]:
    today = timezone.localdate()
    series = []
    # Last 6 calendar months
    year = today.year
    month = today.month
    months = []
    for _ in range(6):
        months.append((year, month))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    months.reverse()

    for yr, mo in months:
        label = f'{yr}-{mo:02d}'
        income = (
            Payment.objects.filter(
                status__in=[Payment.Status.VERIFIED, Payment.Status.REFUNDED],
                payment_date__year=yr,
                payment_date__month=mo,
            ).aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )
        entry = {'month': label, 'income': float(income)}
        if include_expenses:
            expense = (
                HospitalExpense.objects.filter(
                    expense_date__year=yr,
                    expense_date__month=mo,
                ).aggregate(total=Sum('amount'))['total']
                or Decimal('0.00')
            )
            entry['expenses'] = float(expense)
        series.append(entry)
    return series


class DashboardOverviewView(APIView):
    """Returns strictly role-appropriate summary analytics for the authenticated user."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        today = timezone.localdate()

        if user.is_patient:
            patient = getattr(user, 'patient_profile', None)
            if not patient:
                return Response({'role': 'PATIENT', 'summary': {}})
            upcoming_appts = Appointment.objects.filter(
                patient=patient,
                appointment_date__gte=today,
                status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
            ).count()
            total_appts = Appointment.objects.filter(patient=patient).count()
            pending_invs = Invoice.objects.filter(
                patient=patient,
                status__in=[Invoice.Status.PENDING, Invoice.Status.PARTIAL],
            )
            pending_balance = pending_invs.aggregate(total=Sum('balance_due'))['total'] or Decimal('0.00')
            return Response({
                'role': 'PATIENT',
                'summary': {
                    'uhid': patient.uhid,
                    'is_admitted': patient.is_currently_admitted,
                    'upcoming_appointments': upcoming_appts,
                    'total_appointments': total_appts,
                    'medical_records_count': MedicalRecord.objects.filter(patient=patient).count(),
                    'prescriptions_count': Prescription.objects.filter(patient=patient).count(),
                    'verified_lab_reports_count': LabTestRequest.objects.filter(
                        patient=patient,
                        status=LabTestRequest.Status.VERIFIED,
                    ).count(),
                    'pending_invoices_count': pending_invs.count(),
                    'pending_balance_due': float(pending_balance),
                },
            })

        if user.is_doctor:
            doc = getattr(user, 'doctor_profile', None)
            if not doc:
                return Response({'role': 'DOCTOR', 'summary': {}})
            today_appts = Appointment.objects.select_related('patient').filter(
                doctor=doc,
                appointment_date=today,
            ).order_by('start_time')
            return Response({
                'role': 'DOCTOR',
                'summary': {
                    'today_appointments_count': today_appts.count(),
                    'assigned_inpatients_count': Admission.objects.filter(
                        attending_doctor=doc,
                        status=Admission.Status.ACTIVE,
                    ).count(),
                    'pending_lab_reviews_count': LabTestRequest.objects.filter(
                        doctor=doc,
                        status=LabTestRequest.Status.RESULT_RECORDED,
                    ).count(),
                    'medical_records_authored': MedicalRecord.objects.filter(doctor=doc).count(),
                },
                'today_appointments': [
                    {
                        'id': str(a.id),
                        'appointment_number': a.appointment_number,
                        'patient_name': a.patient.full_name,
                        'patient_uhid': a.patient.uhid,
                        'start_time': a.start_time.strftime('%H:%M'),
                        'status': a.status,
                    }
                    for a in today_appts[:10]
                ],
            })

        if user.is_lab_technician:
            return Response({
                'role': 'LAB_TECHNICIAN',
                'summary': {
                    'requested': LabTestRequest.objects.filter(status=LabTestRequest.Status.REQUESTED).count(),
                    'in_progress': LabTestRequest.objects.filter(
                        status__in=[LabTestRequest.Status.SAMPLE_COLLECTED, LabTestRequest.Status.IN_PROGRESS]
                    ).count(),
                    'awaiting_verification': LabTestRequest.objects.filter(status=LabTestRequest.Status.RESULT_RECORDED).count(),
                    'verified_today': LabTestRequest.objects.filter(
                        status=LabTestRequest.Status.VERIFIED,
                        report__verified_at__date=today,
                    ).count(),
                },
            })

        if user.is_pharmacist:
            return Response({
                'role': 'PHARMACIST',
                'summary': {
                    'active_medicines': Medicine.objects.filter(is_active=True).count(),
                    'low_stock_medicines': Medicine.objects.filter(
                        is_active=True,
                        stock_quantity__lte=F('reorder_level'),
                    ).count(),
                    'dispenses_today': PharmacyDispense.objects.filter(dispensed_at__date=today).count(),
                },
            })

        if user.is_hr:
            emp_users = CustomUser.objects.filter(
                Q(primary_role=CustomUser.PrimaryRole.RECEPTIONIST)
                | Q(
                    clinical_role__in=[
                        CustomUser.ClinicalRole.DOCTOR,
                        CustomUser.ClinicalRole.NURSE,
                        CustomUser.ClinicalRole.LAB_TECHNICIAN,
                        CustomUser.ClinicalRole.PHARMACIST,
                    ]
                )
            )
            return Response({
                'role': 'HR',
                'summary': {
                    'total_employees': emp_users.count(),
                    'active_employees': emp_users.filter(is_active=True).count(),
                    'deactivated_employees': emp_users.filter(is_active=False).count(),
                    'doctors': emp_users.filter(clinical_role=CustomUser.ClinicalRole.DOCTOR, is_active=True).count(),
                    'nurses': emp_users.filter(clinical_role=CustomUser.ClinicalRole.NURSE, is_active=True).count(),
                    'receptionists': emp_users.filter(primary_role=CustomUser.PrimaryRole.RECEPTIONIST, is_active=True).count(),
                    'lab_technicians': emp_users.filter(clinical_role=CustomUser.ClinicalRole.LAB_TECHNICIAN, is_active=True).count(),
                    'pharmacists': emp_users.filter(clinical_role=CustomUser.ClinicalRole.PHARMACIST, is_active=True).count(),
                },
            })

        if user.is_nurse:
            return Response({
                'role': 'NURSE',
                'beds': _bed_summary(),
                'summary': {
                    'active_inpatients': Admission.objects.filter(status=Admission.Status.ACTIVE).count(),
                    'admissions_today': Admission.objects.filter(admission_datetime__date=today).count(),
                    'discharges_today': Discharge.objects.filter(discharge_datetime__date=today).count(),
                },
            })

        if user.is_receptionist:
            recent_appts = Appointment.objects.select_related('patient', 'doctor__user', 'department').filter(
                status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED]
            ).order_by('appointment_date', 'start_time')[:8]
            return Response({
                'role': 'RECEPTIONIST',
                'beds': _bed_summary(),
                'summary': {
                    'active_admissions': Admission.objects.filter(status=Admission.Status.ACTIVE).count(),
                    'pending_appointments': Appointment.objects.filter(status=Appointment.Status.PENDING).count(),
                    'confirmed_today': Appointment.objects.filter(
                        appointment_date=today,
                        status=Appointment.Status.CONFIRMED,
                    ).count(),
                    'registrations_today': PatientProfile.objects.filter(
                        is_deleted=False,
                        created_at__date=today,
                    ).count(),
                },
                'upcoming_appointments': [
                    {
                        'id': str(a.id),
                        'appointment_number': a.appointment_number,
                        'patient_uhid': a.patient.uhid,
                        'patient_name': a.patient.full_name,
                        'doctor_name': a.doctor.user.full_name,
                        'department_name': a.department.name,
                        'appointment_date': a.appointment_date.isoformat(),
                        'start_time': a.start_time.strftime('%H:%M'),
                        'status': a.status,
                        'booking_source': a.booking_source,
                    }
                    for a in recent_appts
                ],
            })

        # Hospital Admin or Super Admin
        total_collected = (
            Payment.objects.filter(status__in=[Payment.Status.VERIFIED, Payment.Status.REFUNDED]).aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )
        total_refunds = Refund.objects.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
        pending_receivables = (
            Invoice.objects.filter(status__in=[Invoice.Status.PENDING, Invoice.Status.PARTIAL]).aggregate(total=Sum('balance_due'))['total']
            or Decimal('0.00')
        )

        payload = {
            'role': user.effective_role,
            'beds': _bed_summary(),
            'summary': {
                'registered_patients': PatientProfile.objects.filter(is_deleted=False).count(),
                'departments': Department.objects.filter(is_active=True).count(),
                'active_doctors': DoctorProfile.objects.filter(user__is_active=True).count(),
                'staff_count': StaffProfile.objects.filter(is_active=True).count(),
                'active_admissions': Admission.objects.filter(status=Admission.Status.ACTIVE).count(),
                'admissions_today': Admission.objects.filter(admission_datetime__date=today).count(),
                'discharges_today': Discharge.objects.filter(discharge_datetime__date=today).count(),
                'appointments_today': Appointment.objects.filter(appointment_date=today).count(),
                'pending_appointments': Appointment.objects.filter(status=Appointment.Status.PENDING).count(),
            },
            'finance': {
                'total_collected': float(total_collected),
                'total_refunds': float(total_refunds),
                'net_revenue': float(total_collected - total_refunds),
                'pending_receivables': float(pending_receivables),
                'monthly_series': _monthly_finance_series(include_expenses=user.is_super_admin),
            },
        }

        if user.is_super_admin:
            total_expenses = HospitalExpense.objects.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
            payload['finance']['total_expenses'] = float(total_expenses)
            payload['finance']['net_balance'] = float((total_collected - total_refunds) - total_expenses)
            payload['users_breakdown'] = {
                'total_users': CustomUser.objects.count(),
                'super_admins': CustomUser.objects.filter(primary_role=CustomUser.PrimaryRole.SUPER_ADMIN).count(),
                'hospital_admins': CustomUser.objects.filter(primary_role=CustomUser.PrimaryRole.HOSPITAL_ADMIN).count(),
                'hr_accounts': CustomUser.objects.filter(clinical_role=CustomUser.ClinicalRole.HR).count(),
                'receptionists': CustomUser.objects.filter(primary_role=CustomUser.PrimaryRole.RECEPTIONIST).count(),
                'doctors': CustomUser.objects.filter(clinical_role=CustomUser.ClinicalRole.DOCTOR).count(),
                'lab_technicians': CustomUser.objects.filter(clinical_role=CustomUser.ClinicalRole.LAB_TECHNICIAN).count(),
                'pharmacists': CustomUser.objects.filter(clinical_role=CustomUser.ClinicalRole.PHARMACIST).count(),
                'patients': CustomUser.objects.filter(primary_role=CustomUser.PrimaryRole.PATIENT).count(),
            }
            payload['recent_audit_logs'] = [
                {
                    'id': str(log.id),
                    'actor_email': log.actor_email,
                    'actor_role': log.actor_role,
                    'action': log.action,
                    'resource_type': log.resource_type,
                    'patient_uhid': log.patient_uhid,
                    'created_at': log.created_at.isoformat(),
                }
                for log in AuditLog.objects.all()[:10]
            ]

        return Response(payload)
