from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from appointments.models import Appointment
from appointments.serializers import send_appointment_email
from notifications.models import EmailNotification


class Command(BaseCommand):
    help = 'Send reminder emails for confirmed appointments scheduled for tomorrow.'

    def handle(self, *args, **options):
        tomorrow = timezone.localdate() + timedelta(days=1)
        qs = Appointment.objects.select_related('patient', 'department', 'doctor__user').filter(
            appointment_date=tomorrow,
            status=Appointment.Status.CONFIRMED,
            reminder_sent=False,
        )
        sent = 0
        for appt in qs:
            send_appointment_email(
                appt,
                EmailNotification.EventType.APPOINTMENT_REMINDER,
                'Appointment Reminder',
                'This is a reminder for your upcoming confirmed hospital appointment tomorrow.',
                'Appointment Reminder',
            )
            appt.reminder_sent = True
            appt.save(update_fields=['reminder_sent', 'updated_at'])
            sent += 1
        self.stdout.write(self.style.SUCCESS(f'Dispatched {sent} appointment reminder(s) for {tomorrow}.'))
