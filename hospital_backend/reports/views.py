"""Operational daily, monthly, and yearly reports with CSV and PDF export."""

import csv
from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import HospitalSettings
from accounts.permissions import IsHospitalAdminOrSuperAdmin
from accounts.utils import log_audit_event
from admissions.models import Admission, Discharge
from appointments.models import Appointment
from billing.models import HospitalExpense, Invoice, Payment, Refund
from config.pdf import render_hospital_pdf, serve_private_pdf
from patients.models import PatientProfile
from wards.models import Bed, RoomBedStatus


def _period_bounds(period: str, ref_date: date) -> tuple[date, date, str]:
    if period == 'daily':
        return ref_date, ref_date, f'Daily Report ({ref_date.isoformat()})'
    if period == 'yearly':
        start = date(ref_date.year, 1, 1)
        end = date(ref_date.year, 12, 31)
        return start, end, f'Yearly Report ({ref_date.year})'
    # monthly default
    last_day = monthrange(ref_date.year, ref_date.month)[1]
    start = date(ref_date.year, ref_date.month, 1)
    end = date(ref_date.year, ref_date.month, last_day)
    return start, end, f'Monthly Report ({ref_date:%B %Y})'


def compute_operational_report(period: str, ref_date: date, include_expenses: bool) -> dict:
    start_date, end_date, label = _period_bounds(period, ref_date)

    admissions_count = Admission.objects.filter(
        admission_datetime__date__gte=start_date,
        admission_datetime__date__lte=end_date,
    ).count()
    discharges_count = Discharge.objects.filter(
        discharge_datetime__date__gte=start_date,
        discharge_datetime__date__lte=end_date,
    ).count()
    new_patients_count = PatientProfile.objects.filter(
        is_deleted=False,
        created_at__date__gte=start_date,
        created_at__date__lte=end_date,
    ).count()

    appts_qs = Appointment.objects.filter(appointment_date__gte=start_date, appointment_date__lte=end_date)
    appt_counts = appts_qs.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status=Appointment.Status.PENDING)),
        confirmed=Count('id', filter=Q(status=Appointment.Status.CONFIRMED)),
        completed=Count('id', filter=Q(status=Appointment.Status.COMPLETED)),
        cancelled=Count('id', filter=Q(status=Appointment.Status.CANCELLED)),
        no_show=Count('id', filter=Q(status=Appointment.Status.NO_SHOW)),
    )

    beds = Bed.objects.filter(is_active=True).aggregate(
        total=Count('id'),
        occupied=Count('id', filter=Q(status=RoomBedStatus.OCCUPIED)),
        available=Count('id', filter=Q(status=RoomBedStatus.AVAILABLE)),
    )
    total_beds = beds['total'] or 0
    occupancy_pct = round((beds['occupied'] / total_beds) * 100, 1) if total_beds else 0.0

    billed_total = (
        Invoice.objects.filter(created_at__date__gte=start_date, created_at__date__lte=end_date)
        .exclude(status=Invoice.Status.CANCELLED)
        .aggregate(total=Sum('total_amount'))['total']
        or Decimal('0.00')
    )
    collected_total = (
        Payment.objects.filter(
            status__in=[Payment.Status.VERIFIED, Payment.Status.REFUNDED],
            payment_date__date__gte=start_date,
            payment_date__date__lte=end_date,
        ).aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )
    refunds_total = (
        Refund.objects.filter(processed_at__date__gte=start_date, processed_at__date__lte=end_date)
        .aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )

    result = {
        'period': period,
        'label': label,
        'start_date': start_date.isoformat(),
        'end_date': end_date.isoformat(),
        'new_patients_registered': new_patients_count,
        'admissions_count': admissions_count,
        'discharges_count': discharges_count,
        'appointments': appt_counts,
        'bed_occupancy': {
            'total_beds': total_beds,
            'occupied_beds': beds['occupied'] or 0,
            'available_beds': beds['available'] or 0,
            'occupancy_percent': occupancy_pct,
        },
        'financial': {
            'billed_amount': float(billed_total),
            'collected_revenue': float(collected_total),
            'refunds_amount': float(refunds_total),
            'net_collection': float(collected_total - refunds_total),
        },
    }

    if include_expenses:
        expenses_total = (
            HospitalExpense.objects.filter(expense_date__gte=start_date, expense_date__lte=end_date)
            .aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )
        result['financial']['expenses_amount'] = float(expenses_total)
        result['financial']['net_surplus'] = float((collected_total - refunds_total) - expenses_total)

    return result


class OperationalReportView(APIView):
    """Generate daily, monthly, and yearly hospital reports (Hospital Admin & Super Admin)."""

    permission_classes = [IsHospitalAdminOrSuperAdmin]

    def get(self, request):
        period = request.query_params.get('period', 'monthly').lower()
        if period not in {'daily', 'monthly', 'yearly'}:
            return Response({'detail': 'period must be daily, monthly, or yearly.'}, status=status.HTTP_400_BAD_REQUEST)

        date_str = request.query_params.get('date')
        if date_str:
            try:
                ref_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                return Response({'detail': 'Invalid date format. Use YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)
        else:
            ref_date = timezone.localdate()

        data = compute_operational_report(period, ref_date, include_expenses=request.user.is_super_admin)
        return Response(data)


class OperationalReportExportView(APIView):
    """Export daily/monthly/yearly report as PDF or CSV."""

    permission_classes = [IsHospitalAdminOrSuperAdmin]

    def get(self, request):
        period = request.query_params.get('period', 'monthly').lower()
        if period not in {'daily', 'monthly', 'yearly'}:
            period = 'monthly'
        fmt = request.query_params.get('export_format', 'pdf').lower()
        date_str = request.query_params.get('date')
        try:
            ref_date = datetime.strptime(date_str, '%Y-%m-%d').date() if date_str else timezone.localdate()
        except ValueError:
            ref_date = timezone.localdate()

        data = compute_operational_report(period, ref_date, include_expenses=request.user.is_super_admin)
        hospital = HospitalSettings.get_solo()
        sym = hospital.currency_symbol

        rows = [
            ('Period', f"{data['label']} ({data['start_date']} to {data['end_date']})"),
            ('New Patients Registered', str(data['new_patients_registered'])),
            ('Total Admissions', str(data['admissions_count'])),
            ('Total Discharges', str(data['discharges_count'])),
            ('Total Appointments', str(data['appointments']['total'])),
            ('Completed Appointments', str(data['appointments']['completed'])),
            ('Cancelled / No-Show', f"{data['appointments']['cancelled']} / {data['appointments']['no_show']}"),
            ('Current Bed Occupancy', f"{data['bed_occupancy']['occupied_beds']}/{data['bed_occupancy']['total_beds']} ({data['bed_occupancy']['occupancy_percent']}%)"),
            ('Total Billed', f"{sym} {data['financial']['billed_amount']:.2f}"),
            ('Collected Revenue', f"{sym} {data['financial']['collected_revenue']:.2f}"),
            ('Refunds Processed', f"{sym} {data['financial']['refunds_amount']:.2f}"),
            ('Net Collection', f"{sym} {data['financial']['net_collection']:.2f}"),
        ]
        if 'expenses_amount' in data['financial']:
            rows.append(('Hospital Expenses', f"{sym} {data['financial']['expenses_amount']:.2f}"))
            rows.append(('Net Surplus', f"{sym} {data['financial']['net_surplus']:.2f}"))

        log_audit_event(
            request=request,
            action='OPERATIONAL_REPORT_EXPORTED',
            resource_type='Report',
            details={'period': period, 'format': fmt, 'date': ref_date.isoformat()},
        )

        if fmt == 'csv':
            def _safe_csv_cell(val) -> str:
                text = str(val if val is not None else '')
                if text and text[0] in ('=', '+', '-', '@', '\t', '\r'):
                    return f"'{text}"
                return text

            response = HttpResponse(content_type='text/csv; charset=utf-8')
            response['Content-Disposition'] = f'attachment; filename="hms_{period}_report_{ref_date.isoformat()}.csv"'
            response['X-Content-Type-Options'] = 'nosniff'
            response['Cache-Control'] = 'no-store, private'
            writer = csv.writer(response)
            writer.writerow(['Metric', 'Value'])
            for k, v in rows:
                writer.writerow([_safe_csv_cell(k), _safe_csv_cell(v)])
            return response

        pdf_rel = render_hospital_pdf(
            subfolder='operational_reports',
            filename=f'hms_{period}_{ref_date.isoformat()}.pdf',
            document_title='HOSPITAL OPERATIONAL & FINANCIAL REPORT',
            document_subtitle=data['label'],
            metadata_rows=[
                ('Generated By', request.user.full_name),
                ('Role', request.user.effective_role),
                ('Start Date', data['start_date']),
                ('End Date', data['end_date']),
            ],
            sections=[{'heading': 'Operational & Financial Metrics', 'type': 'kv', 'rows': rows}],
        )
        return serve_private_pdf(pdf_rel, f'hms_{period}_report_{ref_date.isoformat()}.pdf')
