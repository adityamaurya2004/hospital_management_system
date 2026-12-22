from django.core.management.base import BaseCommand
from notifications.models import EmailNotification
from notifications.services import dispatch_notification


class Command(BaseCommand):
    help = 'Process pending or retryable failed email notifications in the queue.'

    def add_arguments(self, parser):
        parser.add_argument('--max-attempts', type=int, default=5)

    def handle(self, *args, **options):
        max_attempts = options['max_attempts']
        pending = EmailNotification.objects.filter(
            status__in=[EmailNotification.Status.PENDING, EmailNotification.Status.FAILED],
            attempts__lt=max_attempts,
        ).order_by('created_at')
        sent_count = 0
        failed_count = 0
        for item in pending:
            if dispatch_notification(item.id):
                sent_count += 1
            else:
                failed_count += 1
        self.stdout.write(self.style.SUCCESS(f'Processed queue: {sent_count} sent, {failed_count} failed.'))
