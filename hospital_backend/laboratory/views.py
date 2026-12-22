"""Views for laboratory catalog, doctor requests, technician workflow, and private report PDFs."""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from accounts.permissions import IsDoctor, IsLabTechnician, IsPatientRecordOwner
from accounts.utils import log_audit_event
from config.pdf import serve_private_pdf
from notifications.models import EmailNotification
from notifications.services import enqueue_email
from .models import LabReport, LabTestRequest, LaboratoryTest
from .serializers import (
    AssignTechnicianSerializer,
    LabReportSerializer,
    LabTestRequestSerializer,
    LaboratoryTestSerializer,
    RecordLabResultSerializer,
    generate_lab_report_pdf,
)


def _dispatch_verified_report_emails(request, report: LabReport, *, include_doctor: bool = True) -> tuple[bool, bool, str]:
    """Ensure lab PDF exists and send it synchronously from server to Patient (and optionally Doctor)."""
    req = report.lab_request
    doc_emp_id = req.doctor_employee_id or req.doctor.user.employee_id or req.doctor.employee_code or ''
    if not report.generated_pdf_path:
        report.generated_pdf_path = generate_lab_report_pdf(report)
        report.save(update_fields=['generated_pdf_path', 'updated_at'])

    common_details = [
        ('Report Number', report.report_number),
        ('Request Number', req.request_number),
        ('Patient', f'{req.patient.full_name} ({req.patient.uhid})'),
        ('Referring Doctor', f'Dr. {req.doctor.user.full_name}'),
        ('Doctor Employee ID', doc_emp_id or '—'),
        ('Test Name', f'{req.test.name} ({req.test.test_code})'),
        ('Result', report.result_value),
        ('Flag', 'ABNORMAL' if report.is_abnormal else 'Normal'),
        ('Verified By', (report.verified_by.full_name if report.verified_by else request.user.full_name)),
    ]

    p_notif = enqueue_email(
        recipient_email=req.patient.email,
        recipient_name=req.patient.full_name,
        patient=req.patient,
        reference_number=report.report_number,
        event_type=EmailNotification.EventType.LAB_REPORT_READY,
        subject=f'Laboratory Report Ready - {report.report_number}',
        heading='Diagnostic Laboratory Report Verified',
        intro='Your verified laboratory test report is ready. Please find the official PDF attached or download it securely from your Patient Portal.',
        details=common_details,
        attachment_path=report.generated_pdf_path,
        attachment_filename=f'{report.report_number}.pdf',
        sync=True,
    )
    patient_sent = p_notif.status == EmailNotification.Status.SENT
    err_msg = '' if patient_sent else (p_notif.last_error or 'Failed to deliver lab report email to patient.')

    doctor_sent = False
    doctor_user = req.doctor.user
    patient_email = (req.patient.email or '').strip().lower()
    doctor_email = (doctor_user.email or '').strip().lower()
    if include_doctor and doctor_email and doctor_email != patient_email:
        d_notif = enqueue_email(
            recipient_email=doctor_email,
            recipient_name=f'Dr. {doctor_user.full_name}',
            authorized_doctor=req.doctor,
            patient_uhid_ref=req.patient.uhid,
            reference_number=report.report_number,
            event_type=EmailNotification.EventType.LAB_REPORT_READY,
            subject=f'Patient Lab Report Ready ({req.patient.uhid}) - {report.report_number}',
            heading=f'Laboratory Report Ready for Patient {req.patient.uhid}',
            intro=f'The laboratory test requested under Employee ID {doc_emp_id or "N/A"} is complete and verified. The PDF report is attached for clinical review.',
            details=common_details,
            attachment_path=report.generated_pdf_path,
            attachment_filename=f'{report.report_number}.pdf',
            sync=True,
        )
        doctor_sent = d_notif.status == EmailNotification.Status.SENT

    return patient_sent, doctor_sent, err_msg


def _verify_and_notify_report(request, report: LabReport) -> tuple[bool, bool, str]:
    """Verify a lab report atomically and email its PDF to both patient and requesting doctor."""
    req = report.lab_request
    doc_emp_id = req.doctor_employee_id or req.doctor.user.employee_id or req.doctor.employee_code or ''
    with transaction.atomic():
        report.verified_by = request.user
        report.verified_at = timezone.now()
        req.status = LabTestRequest.Status.VERIFIED
        req.save(update_fields=['status', 'updated_at'])
        report.generated_pdf_path = generate_lab_report_pdf(report)
        report.save(update_fields=['verified_by', 'verified_at', 'generated_pdf_path', 'updated_at'])

    patient_sent, doctor_sent, err_msg = _dispatch_verified_report_emails(request, report, include_doctor=True)

    log_audit_event(
        request=request,
        action='LAB_REPORT_VERIFIED',
        resource_type='LabReport',
        resource_id=str(report.id),
        patient_uhid=req.patient.uhid,
        details={
            'doctor_employee_id': doc_emp_id,
            'patient_email_sent': patient_sent,
            'doctor_email_sent': doctor_sent,
        },
    )
    return patient_sent, doctor_sent, err_msg


class IsLabCatalogPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.is_super_admin or user.is_hospital_admin or user.is_lab_technician:
            return True
        if request.method in permissions.SAFE_METHODS and user.is_doctor:
            return True
        return False


class LaboratoryTestViewSet(viewsets.ModelViewSet):
    serializer_class = LaboratoryTestSerializer
    permission_classes = [IsLabCatalogPermission]

    def get_queryset(self):
        qs = LaboratoryTest.objects.all()
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(test_code__icontains=search) | Q(category__icontains=search))
        return qs


class LabTestRequestViewSet(viewsets.ModelViewSet):
    """
    - Doctor: create requests, view requests for assigned/own patients.
    - Lab Technician: view lab requests, update sample status, record results.
    - Hospital Admin / Super Admin: view requests and assign technicians.
    - Patient: read-only view of their own lab test requests.
    """

    serializer_class = LabTestRequestSerializer
    http_method_names = ['get', 'post', 'head', 'options']

    def get_permissions(self):
        if self.action == 'create':
            return [IsDoctor()]
        if self.action in {'update_status', 'record_result'}:
            return [IsLabTechnician()]
        return [permissions.IsAuthenticated(), IsPatientRecordOwner()]

    def get_queryset(self):
        user = self.request.user
        qs = LabTestRequest.objects.select_related(
            'patient',
            'doctor__user',
            'test',
            'assigned_technician',
            'report',
            'report__recorded_by',
            'report__verified_by',
        )
        if user.is_patient:
            qs = qs.filter(patient__user=user)
        elif user.is_doctor:
            qs = qs.filter(Q(doctor__user=user) | Q(patient__appointments__doctor__user=user) | Q(patient__admissions__attending_doctor__user=user)).distinct()
        elif not (user.is_lab_technician or user.is_super_admin or user.is_hospital_admin):
            return LabTestRequest.objects.none()

        req_status = self.request.query_params.get('status')
        priority = self.request.query_params.get('priority')
        patient_id = self.request.query_params.get('patient')
        if req_status:
            qs = qs.filter(status=req_status)
        if priority:
            qs = qs.filter(priority=priority)
        if patient_id:
            qs = qs.filter(patient_id=patient_id)
        return qs

    def perform_create(self, serializer):
        req = serializer.save()
        log_audit_event(
            request=self.request,
            action='LAB_TEST_REQUESTED',
            resource_type='LabTestRequest',
            resource_id=str(req.id),
            patient_uhid=req.patient.uhid,
            details={
                'test': req.test.test_code,
                'priority': req.priority,
                'doctor_employee_id': req.doctor_employee_id,
            },
        )

    @action(detail=True, methods=['post'])
    def assign(self, request, pk=None):
        user = request.user
        if not (user.is_lab_technician or user.is_hospital_admin or user.is_super_admin):
            raise PermissionDenied('Only Lab Technician, Hospital Admin, or Super Admin can assign lab technicians.')
        lab_req = self.get_object()
        serializer = AssignTechnicianSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lab_req.assigned_technician = serializer.validated_data['technician_id']
        lab_req.save(update_fields=['assigned_technician', 'updated_at'])
        log_audit_event(
            request=request,
            action='LAB_TECHNICIAN_ASSIGNED',
            resource_type='LabTestRequest',
            resource_id=str(lab_req.id),
            patient_uhid=lab_req.patient.uhid,
            details={'technician': lab_req.assigned_technician.email},
        )
        return Response(LabTestRequestSerializer(lab_req).data)

    @action(detail=True, methods=['post'], url_path='update-status')
    def update_status(self, request, pk=None):
        lab_req = self.get_object()
        new_status = request.data.get('status')
        if new_status not in {LabTestRequest.Status.SAMPLE_COLLECTED, LabTestRequest.Status.IN_PROGRESS}:
            return Response(
                {'detail': 'Technician status update accepts SAMPLE_COLLECTED or IN_PROGRESS.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        lab_req.status = new_status
        if not lab_req.assigned_technician:
            lab_req.assigned_technician = request.user
        lab_req.save(update_fields=['status', 'assigned_technician', 'updated_at'])
        return Response(LabTestRequestSerializer(lab_req).data)

    @action(
        detail=True,
        methods=['post'],
        url_path='record-result',
        parser_classes=[MultiPartParser, FormParser, JSONParser],
    )
    def record_result(self, request, pk=None):
        lab_req = self.get_object()
        if lab_req.status == LabTestRequest.Status.CANCELLED:
            return Response({'detail': 'Cancelled test requests cannot record results.'}, status=status.HTTP_409_CONFLICT)

        serializer = RecordLabResultSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        with transaction.atomic():
            uploaded_rel = ''
            if data.get('uploaded_file'):
                uploaded_rel = serializer.save_uploaded_file(data['uploaded_file'], lab_req.request_number)

            report, _ = LabReport.objects.update_or_create(
                lab_request=lab_req,
                defaults={
                    'result_value': data['result_value'],
                    'reference_range': data.get('reference_range') or lab_req.test.normal_range,
                    'result_notes': data.get('result_notes', ''),
                    'is_abnormal': data.get('is_abnormal', False),
                    'recorded_by': request.user,
                    'recorded_at': timezone.now(),
                    'uploaded_file_path': uploaded_rel or getattr(getattr(lab_req, 'report', None), 'uploaded_file_path', ''),
                },
            )
            lab_req.status = LabTestRequest.Status.RESULT_RECORDED
            if not lab_req.assigned_technician:
                lab_req.assigned_technician = request.user
            lab_req.save(update_fields=['status', 'assigned_technician', 'updated_at'])

            report.generated_pdf_path = generate_lab_report_pdf(report)
            report.save(update_fields=['generated_pdf_path'])

        log_audit_event(
            request=request,
            action='LAB_RESULT_RECORDED',
            resource_type='LabReport',
            resource_id=str(report.id),
            patient_uhid=lab_req.patient.uhid,
        )
        email_meta = None
        if data.get('verify_and_send'):
            p_sent, d_sent, _ = _verify_and_notify_report(request, report)
            email_meta = {'patient_email_sent': p_sent, 'doctor_email_sent': d_sent}
        payload = LabReportSerializer(report).data
        if email_meta is not None:
            payload.update(email_meta)
        return Response(payload, status=status.HTTP_200_OK)


class IsLabReportAccessPermission(permissions.BasePermission):
    message = 'Not authorized to access private laboratory reports.'

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if view.action == 'verify':
            return user.is_lab_technician or user.is_doctor
        return user.is_patient or user.is_doctor or user.is_lab_technician or user.is_super_admin


class LabReportViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Private Laboratory Reports:
    - Lab Technician / Doctor: verify reports (triggers PDF generation + email notification).
    - Patient: view & download ONLY their own VERIFIED lab reports.
    - Super Admin: read/download with audit log.
    """

    serializer_class = LabReportSerializer
    permission_classes = [IsLabReportAccessPermission, IsPatientRecordOwner]

    def get_queryset(self):
        user = self.request.user
        qs = LabReport.objects.select_related(
            'lab_request',
            'lab_request__patient',
            'lab_request__doctor__user',
            'lab_request__doctor__department',
            'lab_request__test',
            'recorded_by',
            'verified_by',
        )
        if user.is_patient:
            qs = qs.filter(
                lab_request__patient__user=user,
                lab_request__status=LabTestRequest.Status.VERIFIED,
            )
        elif user.is_doctor:
            qs = qs.filter(
                Q(lab_request__doctor__user=user)
                | Q(lab_request__patient__appointments__doctor__user=user)
                | Q(lab_request__patient__admissions__attending_doctor__user=user)
            ).distinct()
        elif not (user.is_lab_technician or user.is_super_admin):
            return LabReport.objects.none()
        return qs

    @action(detail=True, methods=['post'])
    def verify(self, request, pk=None):
        report = self.get_object()
        p_sent, d_sent, _ = _verify_and_notify_report(request, report)
        payload = LabReportSerializer(report).data
        payload['patient_email_sent'] = p_sent
        payload['doctor_email_sent'] = d_sent
        return Response(payload)

    @action(detail=True, methods=['post'], url_path='send-email')
    def send_email(self, request, pk=None):
        report = self.get_object()
        if request.user.is_patient and report.lab_request.status != LabTestRequest.Status.VERIFIED:
            raise PermissionDenied('Report is awaiting clinical verification.')
        patient_only = bool(request.data.get('patient_only', False)) or request.user.is_patient
        p_sent, d_sent, err_msg = _dispatch_verified_report_emails(
            request,
            report,
            include_doctor=not patient_only,
        )
        log_audit_event(
            request=request,
            action='LAB_REPORT_EMAILED_FROM_SERVER',
            resource_type='LabReport',
            resource_id=str(report.id),
            patient_uhid=report.lab_request.patient.uhid,
            details={'patient_email_sent': p_sent, 'doctor_email_sent': d_sent},
        )
        if not p_sent:
            return Response(
                {
                    'detail': f'Server failed to deliver lab report email: {err_msg}',
                    'patient_email_sent': False,
                    'doctor_email_sent': d_sent,
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(
            {
                'detail': f'Lab report {report.report_number} sent from server to {report.lab_request.patient.email}.',
                'patient_email_sent': True,
                'doctor_email_sent': d_sent,
                'recipient_email': report.lab_request.patient.email,
            }
        )

    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        report = self.get_object()
        if request.user.is_patient and report.lab_request.status != LabTestRequest.Status.VERIFIED:
            raise PermissionDenied('Report is awaiting clinical verification.')
        if not report.generated_pdf_path:
            report.generated_pdf_path = generate_lab_report_pdf(report)
            report.save(update_fields=['generated_pdf_path'])
        log_audit_event(
            request=request,
            action='LAB_REPORT_DOWNLOADED',
            resource_type='LabReport',
            resource_id=str(report.id),
            patient_uhid=report.lab_request.patient.uhid,
        )
        return serve_private_pdf(report.generated_pdf_path, f'{report.report_number}.pdf')

    @action(detail=True, methods=['get'], url_path='download-attachment')
    def download_attachment(self, request, pk=None):
        report = self.get_object()
        if not report.uploaded_file_path:
            return Response({'detail': 'No uploaded file attached to this report.'}, status=status.HTTP_404_NOT_FOUND)
        from pathlib import Path
        ext = Path(report.uploaded_file_path).suffix.lower()
        safe_ext = ext if ext in {'.pdf', '.png', '.jpg', '.jpeg'} else ''
        log_audit_event(
            request=request,
            action='LAB_REPORT_ATTACHMENT_DOWNLOADED',
            resource_type='LabReport',
            resource_id=str(report.id),
            patient_uhid=report.lab_request.patient.uhid,
        )
        return serve_private_pdf(report.uploaded_file_path, f'{report.report_number}_attachment{safe_ext}')
