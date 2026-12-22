from django.contrib import admin
from .models import StaffProfile


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ('employee_code', 'user', 'staff_category', 'department', 'shift', 'is_active')
    list_filter = ('staff_category', 'shift', 'is_active')
    search_fields = ('employee_code', 'user__full_name', 'designation')
