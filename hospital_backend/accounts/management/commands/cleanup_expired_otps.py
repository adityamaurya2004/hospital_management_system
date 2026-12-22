from django.core.management.base import BaseCommand
from accounts.utils import purge_expired_otps


class Command(BaseCommand):
    help = 'Delete all expired OTP records from the database.'

    def handle(self, *args, **options):
        count = purge_expired_otps()
        self.stdout.write(self.style.SUCCESS(f'Deleted {count} expired OTP record(s).'))
