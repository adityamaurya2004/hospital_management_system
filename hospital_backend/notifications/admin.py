from django.contrib import admin
from .models import EmailNotification


@admin.register(EmailNotification)
class EmailNotificationAdmin(admin.ModelAdmin):
    list_display = ('event_type', 'recipient_email', 'patient_uhid', 'status', 'attempts', 'sent_at', 'created_at')
    list_filter = ('status', 'event_type')
    search_fields = ('recipient_email', 'patient_uhid', 'reference_number', 'subject')
