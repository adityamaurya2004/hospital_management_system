from django.contrib import admin
from .models import MedicalRecord, MedicalRecordAudit, Prescription, PrescriptionMedicine


@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    list_display = ('record_number', 'patient', 'doctor', 'visit_date', 'is_finalized')
    search_fields = ('record_number', 'patient__uhid', 'patient__full_name')


@admin.register(MedicalRecordAudit)
class MedicalRecordAuditAdmin(admin.ModelAdmin):
    list_display = ('medical_record', 'action', 'changed_by', 'created_at')


class PrescriptionMedicineInline(admin.TabularInline):
    model = PrescriptionMedicine
    extra = 0


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ('prescription_number', 'patient', 'doctor', 'issued_at')
    inlines = [PrescriptionMedicineInline]
