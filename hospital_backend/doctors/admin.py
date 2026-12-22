from django.contrib import admin
from .models import DoctorLeave, DoctorProfile, DoctorSchedule


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ('employee_code', 'user', 'department', 'specialization', 'consultation_fee', 'is_available')
    list_filter = ('department', 'is_available')
    search_fields = ('employee_code', 'user__full_name', 'registration_number')


@admin.register(DoctorSchedule)
class DoctorScheduleAdmin(admin.ModelAdmin):
    list_display = ('doctor', 'day_of_week', 'start_time', 'end_time', 'slot_duration_minutes', 'is_active')


@admin.register(DoctorLeave)
class DoctorLeaveAdmin(admin.ModelAdmin):
    list_display = ('doctor', 'leave_date', 'reason')
