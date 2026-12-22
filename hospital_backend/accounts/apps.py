"""Accounts app configuration with SQLite PRAGMA enforcement and background OTP purge."""

import os
import sys
import threading
import time
from django.apps import AppConfig
from django.db import close_old_connections
from django.db.backends.signals import connection_created


def _configure_sqlite_connection(sender, connection, **kwargs):
    if connection.vendor == 'sqlite':
        cursor = connection.cursor()
        cursor.execute('PRAGMA foreign_keys = ON;')
        db_name = str(connection.settings_dict.get('NAME', ''))
        if db_name and db_name != ':memory:':
            cursor.execute('PRAGMA journal_mode = WAL;')
            cursor.execute('PRAGMA synchronous = NORMAL;')


_REAPER_STARTED = False


def _start_otp_reaper_thread():
    global _REAPER_STARTED
    if _REAPER_STARTED:
        return

    # Avoid spawning background reaper during CLI management/migration/test runs
    skip_cmds = {
        'makemigrations', 'migrate', 'test', 'collectstatic', 'check',
        'shell', 'createsuperuser', 'seed_hospital_data', 'backup_database',
        'send_appointment_reminders',
    }
    if any(cmd in sys.argv for cmd in skip_cmds):
        return
    if 'runserver' in sys.argv and os.environ.get('RUN_MAIN') != 'true':
        return

    _REAPER_STARTED = True

    def _reaper_loop():
        from accounts.utils import purge_expired_otps

        while True:
            time.sleep(15)
            try:
                purge_expired_otps()
            except Exception:
                pass
            finally:
                close_old_connections()

    threading.Thread(target=_reaper_loop, name='hms-otp-reaper', daemon=True).start()


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'

    def ready(self):
        connection_created.connect(_configure_sqlite_connection, dispatch_uid='hms_sqlite_pragmas')
        _start_otp_reaper_thread()
