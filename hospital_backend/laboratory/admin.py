from django.contrib import admin
from .models import LabReport, LabTestRequest, LaboratoryTest


@admin.register(LaboratoryTest)
class LaboratoryTestAdmin(admin.ModelAdmin):
    list_display = ('test_code', 'name', 'category', 'sample_type', 'price', 'is_active')


@admin.register(LabTestRequest)
class LabTestRequestAdmin(admin.ModelAdmin):
    list_display = ('request_number', 'patient', 'doctor', 'test', 'priority', 'status', 'requested_at')
    list_filter = ('status', 'priority')


@admin.register(LabReport)
class LabReportAdmin(admin.ModelAdmin):
    list_display = ('report_number', 'lab_request', 'is_abnormal', 'recorded_by', 'verified_by', 'verified_at')
