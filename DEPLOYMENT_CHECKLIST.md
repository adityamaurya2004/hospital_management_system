# Production Deployment Checklist — Arogya Care HMS

This checklist configures and validates the Hospital Management System for production **without** any dependency on Git or GitHub.

## 1. Environment & Secrets (`hospital_backend/.env`)
- Set `DEBUG=False`
- Set a strong random 50+ character `SECRET_KEY` and `PAYMENT_GATEWAY_SECRET`
- Set `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, and `FRONTEND_URL` to your HTTPS production domain
- Configure Gmail / SMTP credentials (`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS=True`)
- Verify `.env` and backups stay listed in `.gitignore`

## 2. TLS & Cookie Security
- Terminate HTTPS at reverse proxy / load balancer and enable:
  - `SECURE_SSL_REDIRECT=True`
  - `SESSION_COOKIE_SECURE=True`
  - `CSRF_COOKIE_SECURE=True`
- Confirm Django deployment security passes with zero issues via `.\run_ci_checks.ps1`

## 3. Rate Limiting & Scheduled Tasks
- Keep global DRF throttling active (`API_THROTTLE_ANON=120/min`, `API_THROTTLE_USER=600/min`) alongside DB-backed `LoginAttempt` rate limiting
- Schedule daily cleanup and reminder jobs (Windows Task Scheduler or cron):
  - `.\.venv\Scripts\python.exe manage.py cleanup_expired_otps`
  - `.\.venv\Scripts\python.exe manage.py send_appointment_reminders`
  - `.\.venv\Scripts\python.exe manage.py backup_database --keep 14`

## 4. Local Validation & Database Recovery
- Local validation script: `.\run_ci_checks.ps1`
- Pre-deployment SQLite backup: always run `manage.py backup_database` before applying migrations
- Rollback procedure: stop app server, restore desired snapshot from `hospital_backend/backups/`, or roll back migration version on SQLite before redeploying previous bundle
