from django.contrib import admin, messages
from rest_framework.exceptions import ValidationError as DRFValidationError
from .models import PatientProfile
from .services import hard_delete_patient_record


@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ('uhid', 'full_name', 'mobile_number', 'email', 'gender', 'blood_group', 'is_deleted', 'created_at')
    search_fields = ('uhid', 'full_name', 'mobile_number', 'email')
    list_filter = ('gender', 'blood_group', 'is_deleted')

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.is_currently_admitted:
            return False
        return super().has_delete_permission(request, obj=obj)

    def delete_model(self, request, obj):
        hard_delete_patient_record(obj)

    def delete_queryset(self, request, queryset):
        blocked = []
        for obj in queryset:
            try:
                hard_delete_patient_record(obj)
            except DRFValidationError:
                blocked.append(obj.uhid)
        if blocked:
            self.message_user(
                request,
                f'Skipped actively admitted patient(s): {", ".join(blocked)}. Discharge before deleting.',
                level=messages.ERROR,
            )
