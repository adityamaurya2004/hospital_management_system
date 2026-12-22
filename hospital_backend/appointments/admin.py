from django.contrib import admin
from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('appointment_number', 'patient', 'doctor', 'department', 'appointment_date', 'start_time', 'status', 'booking_source')
    list_filter = ('status', 'booking_source', 'department', 'appointment_date')
    search_fields = ('appointment_number', 'patient__uhid', 'patient__full_name', 'doctor__user__full_name')
