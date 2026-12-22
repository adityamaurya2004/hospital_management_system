"""Serializers and PDF generator for laboratory catalog, requests, and reports."""

import os
from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from accounts.models import CustomUser
from accounts.utils import validate_uploaded_file
from config.pdf import get_private_storage_path, render_hospital_pdf
from patients.models import PatientProfile
from .models import LabReport, LabTestRequest, LaboratoryTest


def generate_lab_report_pdf(report: LabReport) -> str:
    req = report.lab_request
    doc_emp_id = req.doctor_employee_id or req.doctor.user.employee_id or req.doctor.employee_code or '—'
    return render_hospital_pdf(
        subfolder='lab_reports',
        filename=f'{report.report_number}.pdf',
        document_title='DIAGNOSTIC LABORATORY REPORT',
        document_subtitle=f'Report No: {report.report_number} | Request No: {req.request_number}',
        metadata_rows=[
            ('Patient Name', req.patient.full_name),
            ('Patient ID (UHID)', req.patient.uhid),
            ('Referring Doctor', f'Dr. {req.doctor.user.full_name}'),
            ('Doctor Employee ID', doc_emp_id),
            ('Department', req.doctor.department.name),
            ('Test Name', f'{req.test.name} ({req.test.test_code})'),
            ('Sample Type', req.test.sample_type),
            ('Recorded At', timezone.localtime(report.recorded_at).strftime('%d %b %Y, %I:%M %p')),
            ('Verified By', report.verified_by.full_name if report.verified_by else 'Pending Verification'),
        ],
        sections=[
            {
                'heading': 'Test Findings',
                'type': 'table',
                'headers': ['Parameter / Test', 'Observed Result', 'Unit', 'Reference Range', 'Flag'],
                'rows': [[
                    req.test.name,
                    report.result_value,
                    req.test.unit or '—',
                    report.reference_range or req.test.normal_range or '—',
                    'ABNORMAL' if report.is_abnormal else 'NORMAL',
                ]],
            },
            {
                'heading': 'Technician / Clinical Remarks',
                'type': 'text',
                'body': report.result_notes or req.clinical_notes or 'No additional remarks.',
            },
        ],
    )


class LaboratoryTestSerializer(serializers.ModelSerializer):
    class Meta:
        model = LaboratoryTest
        fields = [
            'id',
            'test_code',
            'name',
            'category',
            'sample_type',
            'normal_range',
            'unit',
            'price',
            'turnaround_hours',
            'is_active',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class LabReportSerializer(serializers.ModelSerializer):
    request_number = serializers.CharField(source='lab_request.request_number', read_only=True)
    patient_uhid = serializers.CharField(source='lab_request.patient.uhid', read_only=True)
    patient_name = serializers.CharField(source='lab_request.patient.full_name', read_only=True)
    patient_email = serializers.EmailField(source='lab_request.patient.email', read_only=True)
    doctor_name = serializers.CharField(source='lab_request.doctor.user.full_name', read_only=True)
    doctor_employee_id = serializers.SerializerMethodField()
    doctor_email = serializers.EmailField(source='lab_request.doctor.user.email', read_only=True)
    test_name = serializers.CharField(source='lab_request.test.name', read_only=True)
    test_code = serializers.CharField(source='lab_request.test.test_code', read_only=True)
    unit = serializers.CharField(source='lab_request.test.unit', read_only=True)
    request_status = serializers.CharField(source='lab_request.status', read_only=True)
    recorded_by_name = serializers.CharField(source='recorded_by.full_name', read_only=True)
    verified_by_name = serializers.CharField(source='verified_by.full_name', read_only=True)
    has_uploaded_file = serializers.SerializerMethodField()

    class Meta:
        model = LabReport
        fields = [
            'id',
            'report_number',
            'lab_request',
            'request_number',
            'patient_uhid',
            'patient_name',
            'patient_email',
            'doctor_name',
            'doctor_employee_id',
            'doctor_email',
            'test_name',
            'test_code',
            'unit',
            'request_status',
            'result_value',
            'reference_range',
            'result_notes',
            'is_abnormal',
            'recorded_by',
            'recorded_by_name',
            'recorded_at',
            'verified_by',
            'verified_by_name',
            'verified_at',
            'has_uploaded_file',
            'created_at',
        ]
        read_only_fields = fields

    def get_doctor_employee_id(self, obj) -> str:
        req = obj.lab_request
        return req.doctor_employee_id or req.doctor.user.employee_id or req.doctor.employee_code or ''

    def get_has_uploaded_file(self, obj) -> bool:
        return bool(obj.uploaded_file_path)


class LabTestRequestSerializer(serializers.ModelSerializer):
    patient = serializers.PrimaryKeyRelatedField(
        queryset=PatientProfile.objects.filter(is_deleted=False),
        required=False,
        allow_null=True,
    )
    patient_uhid = serializers.CharField(required=False, allow_blank=False, trim_whitespace=True)
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)
    patient_email = serializers.EmailField(source='patient.email', read_only=True)
    doctor_name = serializers.CharField(source='doctor.user.full_name', read_only=True)
    doctor_employee_id = serializers.SerializerMethodField()
    doctor_email = serializers.EmailField(source='doctor.user.email', read_only=True)
    test_name = serializers.CharField(source='test.name', read_only=True)
    test_code = serializers.CharField(source='test.test_code', read_only=True)
    test_price = serializers.DecimalField(source='test.price', max_digits=10, decimal_places=2, read_only=True)
    assigned_technician_name = serializers.CharField(source='assigned_technician.full_name', read_only=True)
    report = LabReportSerializer(read_only=True)

    class Meta:
        model = LabTestRequest
        fields = [
            'id',
            'request_number',
            'patient',
            'patient_uhid',
            'patient_name',
            'patient_email',
            'doctor',
            'doctor_name',
            'doctor_employee_id',
            'doctor_email',
            'medical_record',
            'admission',
            'test',
            'test_name',
            'test_code',
            'test_price',
            'assigned_technician',
            'assigned_technician_name',
            'priority',
            'status',
            'clinical_notes',
            'requested_at',
            'report',
            'created_at',
        ]
        read_only_fields = [
            'id',
            'request_number',
            'doctor',
            'doctor_employee_id',
            'assigned_technician',
            'status',
            'requested_at',
            'report',
            'created_at',
        ]

    def get_doctor_employee_id(self, obj) -> str:
        return obj.doctor_employee_id or obj.doctor.user.employee_id or obj.doctor.employee_code or ''

    def validate(self, attrs):
        patient = attrs.get('patient')
        raw_uhid = (attrs.pop('patient_uhid', None) or '').strip()

        if raw_uhid:
            found_patient = PatientProfile.objects.filter(uhid__iexact=raw_uhid, is_deleted=False).first()
            if not found_patient:
                raise serializers.ValidationError({'patient_uhid': f'No active patient found with Patient ID "{raw_uhid}".'})
            if patient and patient.pk != found_patient.pk:
                raise serializers.ValidationError({'patient_uhid': 'Patient ID (UHID) does not match the selected patient.'})
            patient = found_patient

        if not patient:
            raise serializers.ValidationError({'patient_uhid': 'Patient ID (UHID) is mandatory to request a laboratory test.'})

        attrs['patient'] = patient
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['patient_uhid'] = instance.patient.uhid
        return data

    def create(self, validated_data):
        request = self.context['request']
        doctor_profile = getattr(request.user, 'doctor_profile', None)
        if not doctor_profile:
            raise serializers.ValidationError('Only an authorized doctor can request laboratory tests.')

        emp_id = request.user.employee_id or doctor_profile.employee_code or ''
        with transaction.atomic():
            lab_req = LabTestRequest.objects.create(
                doctor=doctor_profile,
                doctor_employee_id=emp_id,
                **validated_data,
            )
            if apps.is_installed('billing'):
                from billing.services import add_lab_charge_to_invoice
                add_lab_charge_to_invoice(lab_req, actor=request.user)
        return lab_req


class AssignTechnicianSerializer(serializers.Serializer):
    technician_id = serializers.UUIDField()

    def validate_technician_id(self, value):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        tech = User.objects.filter(
            pk=value,
            clinical_role=CustomUser.ClinicalRole.LAB_TECHNICIAN,
            is_active=True,
        ).first()
        if not tech:
            raise serializers.ValidationError('Active Laboratory Technician not found.')
        return tech


class RecordLabResultSerializer(serializers.Serializer):
    result_value = serializers.CharField()
    reference_range = serializers.CharField(max_length=150, required=False, allow_blank=True, default='')
    result_notes = serializers.CharField(required=False, allow_blank=True, default='')
    is_abnormal = serializers.BooleanField(default=False)
    verify_and_send = serializers.BooleanField(default=False, required=False)
    uploaded_file = serializers.FileField(required=False, allow_null=True)

    def validate_uploaded_file(self, value):
        if value:
            try:
                validate_uploaded_file(value, settings.ALLOWED_REPORT_EXTENSIONS)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(exc.messages)
        return value

    def save_uploaded_file(self, file_obj, request_number: str) -> str:
        if not file_obj:
            return ''
        _, ext = os.path.splitext(file_obj.name or '')
        filename = f'{request_number}_attachment{ext.lower()}'
        dest = get_private_storage_path('lab_uploads', filename)
        with open(dest, 'wb') as out:
            for chunk in file_obj.chunks():
                out.write(chunk)
        return f'lab_uploads/{dest.name}'
