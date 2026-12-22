import sqlite3
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone


class Command(BaseCommand):
    help = 'Create a consistent hot backup of the SQLite database using the SQLite backup API.'

    def add_arguments(self, parser):
        parser.add_argument('--keep', type=int, default=14, help='Number of newest backups to retain.')

    def handle(self, *args, **options):
        db_path = Path(settings.DATABASES['default']['NAME'])
        if not db_path.exists():
            self.stderr.write(self.style.ERROR(f'Database file not found: {db_path}'))
            return

        backup_dir = Path(settings.BACKUP_DIR)
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = timezone.localtime().strftime('%Y%m%d_%H%M%S')
        dest_path = backup_dir / f'hms_backup_{stamp}.sqlite3'

        src_conn = sqlite3.connect(str(db_path))
        dst_conn = sqlite3.connect(str(dest_path))
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()

        keep = max(1, options['keep'])
        backups = sorted(backup_dir.glob('hms_backup_*.sqlite3'), key=lambda p: p.stat().st_mtime, reverse=True)
        for old_file in backups[keep:]:
            old_file.unlink(missing_ok=True)

        self.stdout.write(self.style.SUCCESS(f'SQLite backup created successfully: {dest_path}'))
