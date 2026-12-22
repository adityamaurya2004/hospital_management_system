"""Django Admin configuration for accounts app."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import AuditLog, CustomUser, HospitalSettings, HRReplacementHistory, OTPVerification


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    model = CustomUser
    list_display = ('email', 'employee_id', 'full_name', 'mobile_number', 'primary_role', 'clinical_role', 'is_active', 'is_verified')
    list_filter = ('primary_role', 'clinical_role', 'is_active', 'is_verified')
    search_fields = ('email', 'employee_id', 'full_name', 'mobile_number')
    ordering = ('-created_at',)
    fieldsets = (
        (None, {'fields': ('email', 'employee_id', 'mobile_number', 'password')}),
        ('Personal Info', {'fields': ('full_name',)}),
        ('Roles & Permissions', {'fields': ('primary_role', 'clinical_role', 'can_manage_receptionists', 'is_verified', 'is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important Dates', {'fields': ('last_login', 'deactivated_at')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'full_name', 'mobile_number', 'primary_role', 'clinical_role', 'password1', 'password2'),
        }),
    )


@admin.register(HospitalSettings)
class HospitalSettingsAdmin(admin.ModelAdmin):
    list_display = ('hospital_name', 'whatsapp_number', 'calling_number', 'updated_at')


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'actor_email', 'actor_role', 'action', 'resource_type', 'patient_uhid')
    list_filter = ('action', 'resource_type', 'actor_role')
    search_fields = ('actor_email', 'patient_uhid', 'resource_id')
    readonly_fields = [f.name for f in AuditLog._meta.fields]


@admin.register(OTPVerification)
class OTPVerificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'purpose', 'code_salt', 'expires_at', 'attempts', 'is_used', 'created_at')
    readonly_fields = ('code_salt', 'code_hash')


@admin.register(HRReplacementHistory)
class HRReplacementHistoryAdmin(admin.ModelAdmin):
    list_display = ('previous_hr_employee_id', 'previous_hr_name', 'new_hr_employee_id', 'new_hr_name', 'appointment_date', 'replaced_by')
