from django.contrib import admin
from .models import Admission, Discharge


@admin.register(Admission)
class AdmissionAdmin(admin.ModelAdmin):
    list_display = ('admission_number', 'patient', 'department', 'attending_doctor', 'bed', 'status', 'admission_datetime')
    list_filter = ('status', 'department', 'ward')
    search_fields = ('admission_number', 'patient__uhid', 'patient__full_name', 'bed__bed_identifier')


@admin.register(Discharge)
class DischargeAdmin(admin.ModelAdmin):
    list_display = ('discharge_number', 'admission', 'discharge_summary_status', 'billing_cleared', 'discharge_datetime')
    list_filter = ('discharge_summary_status', 'billing_cleared')
