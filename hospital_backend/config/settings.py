"""Django settings for Modern Hospital Management System (HMS)."""

import atexit
import os
import sys
import tempfile
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def _env_bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in {'1', 'true', 'yes', 'on'}


def _env_list(key: str, default: list[str]) -> list[str]:
    val = os.getenv(key, '')
    if not val.strip():
        return default
    return [item.strip() for item in val.split(',') if item.strip()]


def _env_origin_list(key: str, default: list[str]) -> list[str]:
    val = os.getenv(key, '')
    if not val.strip():
        return default
    return [item.strip().rstrip('/') for item in val.split(',') if item.strip().rstrip('/')]


SECRET_KEY = os.getenv('SECRET_KEY') or os.getenv(
    'DJANGO_SECRET_KEY',
    'dev-only-insecure-hms-secret-key-change-before-production',
)
DEBUG = _env_bool('DEBUG', _env_bool('DJANGO_DEBUG', True))
if not DEBUG and (SECRET_KEY.startswith('dev-only-insecure') or len(SECRET_KEY) < 32):
    raise ImproperlyConfigured('A strong >=32 char SECRET_KEY must be set in .env when DEBUG=False.')

ALLOWED_HOSTS = _env_list(
    'ALLOWED_HOSTS',
    _env_list('DJANGO_ALLOWED_HOSTS', ['localhost', '127.0.0.1', 'hospital-management-system-g95b.onrender.com']),
)
_RENDER_HOSTNAME = os.getenv('RENDER_EXTERNAL_HOSTNAME', '').strip()
for _host in (_RENDER_HOSTNAME, 'hospital-management-system-g95b.onrender.com' if not DEBUG else ''):
    if _host and _host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_host)

FRONTEND_URL = os.getenv('FRONTEND_URL', 'https://hospital-management-system-silk-one.vercel.app').rstrip('/')

CORS_ALLOWED_ORIGINS = _env_origin_list(
    'CORS_ALLOWED_ORIGINS',
    [
        'http://localhost:5173',
        'http://127.0.0.1:5173',
        'https://hospital-management-system-silk-one.vercel.app',
        'https://hospital-management-system-one-rose.vercel.app',
    ],
)
CSRF_TRUSTED_ORIGINS = _env_origin_list(
    'CSRF_TRUSTED_ORIGINS',
    [
        'http://localhost:5173',
        'http://127.0.0.1:5173',
        'https://hospital-management-system-silk-one.vercel.app',
        'https://hospital-management-system-one-rose.vercel.app',
    ],
)
for _origin in (
    FRONTEND_URL,
    'https://hospital-management-system-silk-one.vercel.app',
    'https://hospital-management-system-one-rose.vercel.app',
):
    if _origin and _origin not in CORS_ALLOWED_ORIGINS:
        CORS_ALLOWED_ORIGINS.append(_origin)
    if _origin and _origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(_origin)

if DEBUG:
    for _dev_origin in ('http://localhost:5173', 'http://127.0.0.1:5173'):
        if _dev_origin not in CORS_ALLOWED_ORIGINS:
            CORS_ALLOWED_ORIGINS.append(_dev_origin)
        if _dev_origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(_dev_origin)

CORS_ALLOW_CREDENTIALS = True

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Third-party
    'rest_framework',
    'corsheaders',
    # Local HMS apps
    'accounts.apps.AccountsConfig',
    'departments.apps.DepartmentsConfig',
    'doctors.apps.DoctorsConfig',
    'staff.apps.StaffConfig',
    'wards.apps.WardsConfig',
    'patients.apps.PatientsConfig',
    'admissions.apps.AdmissionsConfig',
    'notifications.apps.NotificationsConfig',
    'appointments.apps.AppointmentsConfig',
    'medical_records.apps.MedicalRecordsConfig',
    'pharmacy.apps.PharmacyConfig',
    'laboratory.apps.LaboratoryConfig',
    'billing.apps.BillingConfig',
    'dashboards.apps.DashboardsConfig',
    'reports.apps.ReportsConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'accounts.middleware.InactivityAndNoCacheMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# SQLite Default Database (strictly required - no MySQL/PostgreSQL)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': os.getenv('DATABASE_PATH', str(BASE_DIR / 'db.sqlite3')),
        'OPTIONS': {
            'timeout': 20,
        },
    }
}

AUTH_USER_MODEL = 'accounts.CustomUser'

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher',
]

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Render terminates HTTPS at its proxy; trust its forwarded scheme for secure
# cookies, redirects, and CSRF checks.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Public media only for non-sensitive assets (e.g. hospital logo).
# Private medical files & payment receipts go to PRIVATE_MEDIA_ROOT and are NEVER served publicly.
MEDIA_URL = '/media/'
MEDIA_ROOT = Path(os.getenv('MEDIA_ROOT', str(BASE_DIR / 'media')))
# Isolate test-generated PDFs/uploads from real server private_media storage
if len(sys.argv) >= 2 and sys.argv[1] == 'test':
    _TEST_PRIVATE_MEDIA_DIR = tempfile.TemporaryDirectory(prefix='hms_test_private_media_')
    atexit.register(_TEST_PRIVATE_MEDIA_DIR.cleanup)
    PRIVATE_MEDIA_ROOT = Path(_TEST_PRIVATE_MEDIA_DIR.name)
else:
    PRIVATE_MEDIA_ROOT = Path(
        os.getenv('PRIVATE_MEDIA_ROOT', str(BASE_DIR / 'private_media'))
    )
BACKUP_DIR = BASE_DIR / 'backups'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': os.getenv('API_THROTTLE_ANON', '120/min'),
        'user': os.getenv('API_THROTTLE_USER', '600/min'),
    },
    'DEFAULT_PAGINATION_CLASS': 'config.pagination.StandardResultsSetPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DATETIME_FORMAT': '%Y-%m-%dT%H:%M:%S%z',
}

# Session & CSRF security
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = os.getenv('SESSION_COOKIE_SAMESITE', 'Lax')
SESSION_COOKIE_AGE = 28800  # 8 hours max lifetime
SESSION_EXPIRE_AT_BROWSER_CLOSE = True  # Automatically invalidate session cookie on browser close
SESSION_IDLE_TIMEOUT_SECONDS = int(os.getenv('SESSION_IDLE_TIMEOUT_SECONDS', '900'))  # 15 min idle timeout
SESSION_SAVE_EVERY_REQUEST = True
CSRF_COOKIE_SAMESITE = os.getenv('CSRF_COOKIE_SAMESITE', 'Lax')
CSRF_COOKIE_HTTPONLY = False  # Frontend reads csrftoken cookie to attach X-CSRFToken header
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin'
PASSWORD_RESET_TIMEOUT = 1800  # 30 minutes
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
TRUST_X_FORWARDED_FOR = _env_bool('TRUST_X_FORWARDED_FOR', False)

SECURE_SSL_REDIRECT = _env_bool('SECURE_SSL_REDIRECT', False)
SESSION_COOKIE_SECURE = _env_bool('SESSION_COOKIE_SECURE', not DEBUG)
CSRF_COOKIE_SECURE = _env_bool('CSRF_COOKIE_SECURE', not DEBUG)
if not DEBUG:
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# Rate limiting configuration
LOGIN_RATE_LIMIT_ATTEMPTS = int(os.getenv('LOGIN_RATE_LIMIT_ATTEMPTS', '5'))
LOGIN_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv('LOGIN_RATE_LIMIT_WINDOW_SECONDS', '900'))
OTP_RATE_LIMIT_ATTEMPTS = int(os.getenv('OTP_RATE_LIMIT_ATTEMPTS', '6'))
OTP_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv('OTP_RATE_LIMIT_WINDOW_SECONDS', '900'))

# Email / Mailer configuration (Django 6.1 MAILERS)
_SMTP_USER = os.getenv('EMAIL_HOST_USER', '').strip()
_SMTP_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '').strip()
_DEFAULT_EMAIL_BACKEND = (
    'django.core.mail.backends.smtp.EmailBackend'
    if (_SMTP_USER and _SMTP_PASSWORD)
    else 'django.core.mail.backends.console.EmailBackend'
)
_EMAIL_BACKEND = os.getenv('EMAIL_BACKEND', _DEFAULT_EMAIL_BACKEND)
_MAILER_OPTIONS = {}
if _EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend':
    _MAILER_OPTIONS = {
        'host': os.getenv('EMAIL_HOST', 'smtp.gmail.com'),
        'port': int(os.getenv('EMAIL_PORT', '587')),
        'username': _SMTP_USER,
        'password': _SMTP_PASSWORD,
        'use_tls': _env_bool('EMAIL_USE_TLS', True),
        'use_ssl': _env_bool('EMAIL_USE_SSL', False),
        'timeout': int(os.getenv('EMAIL_TIMEOUT', '30')),
    }

MAILERS = {
    'default': {
        'BACKEND': _EMAIL_BACKEND,
        'OPTIONS': _MAILER_OPTIONS,
    }
}
_RAW_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', '').strip()
if _SMTP_USER and (not _RAW_FROM_EMAIL or 'hospital-hms.local' in _RAW_FROM_EMAIL):
    DEFAULT_FROM_EMAIL = f'Arogya Care HMS <{_SMTP_USER}>'
else:
    DEFAULT_FROM_EMAIL = _RAW_FROM_EMAIL or 'Arogya Care HMS <noreply@hospital-hms.local>'
EMAIL_ASYNC = _env_bool('EMAIL_ASYNC', True)

# Payment gateway server-side HMAC verification secret
PAYMENT_GATEWAY_SECRET = os.getenv(
    'PAYMENT_GATEWAY_SECRET',
    'dev-hms-payment-gateway-hmac-secret',
)

# Hospital default example numbers when omitted from .env (editable live in HospitalSettings DB record)
DEFAULT_HOSPITAL_WHATSAPP_NUMBER = os.getenv('HOSPITAL_WHATSAPP_NUMBER') or '9999999999'
DEFAULT_HOSPITAL_CALLING_NUMBER = os.getenv('HOSPITAL_CALLING_NUMBER') or '+91 9999999999'

# File upload security limits
MAX_UPLOAD_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_REPORT_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg'}
ALLOWED_LOGO_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp'}
