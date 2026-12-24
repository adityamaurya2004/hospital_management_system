# Arogya Care Hospital Management System (HMS)

## 1. Project Description

A multi-specialty **Hospital Management System (HMS)** built with **Django**, **Django REST Framework**, **SQLite**, and **React**. The platform enforces role-based access control, object-level patient privacy, transactional bed allocation preventing double occupancy, clinical medical record audit trails, laboratory verification, server-verified billing and PDF receipts, SMTP email notifications, and WhatsApp Click-to-Chat appointment requests.

---

## 2. Main Project Features

- **Hierarchical Role-Based Access & Security**: Strict account hierarchy (`Super Admin -> Hospital Admin -> HR -> Employees`) across primary system roles (`SUPER_ADMIN`, `HOSPITAL_ADMIN`, `RECEPTIONIST`, `PATIENT`) and staff/clinical designations (`HR`, `DOCTOR`, `NURSE`, `LAB_TECHNICIAN`, `PHARMACIST`) with non-reusable 5-digit Employee IDs and HR replacement audit history.
- **Patient Registration & Simple Authentication**: Unique auto-generated Patient ID (`UHID`, e.g., `HMS-2026-000001`), duplicate prevention, login via registered mobile number or email, optional 6-digit OTP login, email verification, email-based password reset, and login rate limiting.
- **Inpatient Admission & Discharge**: Atomic SQLite partial unique constraints and transactional bed claiming (`AVAILABLE -> OCCUPIED`), Admission Receipt PDF, clinical discharge summary preparation by doctors, billing clearance verification, automatic bed release (`AVAILABLE`), and Discharge Summary PDF.
- **Visual Room & Bed Management**: Wards, room categories with daily room/bed charges, rooms, unique bed identifiers (`WARD-ROOM-BED`), real-time occupancy board (`Available`, `Occupied`, `Reserved`, `Maintenance`), and current inpatient details.
- **Appointments & Scheduling**: Department/doctor slot schedules, doctor leaves, live slot availability checks, policy-controlled cancellations and reschedules, and reminder command.
- **Clinical Medical Records & Prescriptions**: Doctor-only creation/editing of symptoms, vitals, diagnoses, treatment plans, consultation notes, and prescriptions with immutable `MedicalRecordAudit` history and Prescription PDFs.
- **Laboratory & Pharmacy**: Doctor test requests, technician sample tracking, result recording with validated file uploads (`PDF/PNG/JPG`), verification workflow, Lab Report PDFs, medicine inventory with atomic stock deduction, and automatic billing linkage.
- **Billing, Refunds & Gateway Verification**: Itemized consultation, admission, room, bed, lab, pharmacy, and other charges; authorized discounts; tax calculation; Cash/UPI/Card desk payments; HMAC-SHA256 backend-verified online payments; refunds; PDF invoices & receipts; and Super Admin expense tracking.
- **Automated SMTP Email Notifications**: Persistent `EmailNotification` queue with HTML + PDF attachments for registration, appointments, prescriptions, lab reports, admissions, discharges, payment receipts, reminders, and refunds, with cross-patient email leak prevention.
- **WhatsApp Click-to-Chat & Calling Integration**: Default example contacts (`9999999999` for WhatsApp and `+91 9999999999` for Calling) stored in `HospitalSettings` (`db.sqlite3`), `config/settings.py`, and frontend fallback state (without requiring `.env` entries), plus Existing vs. New Patient modal workflow, automatic appointment date inclusion, URL-encoded `https://wa.me/` links, and `tel:` hospital calling links.
- **Responsive Light/Dark React UI**: Mobile slide-over navigation drawer, Chart.js analytics, and a dedicated simplified Patient Portal.

---

## 3. Technology Stack

- **Backend**: Python 3.15, Django 6.1.4, Django REST Framework 3.18.3, `django-cors-headers`, `python-dotenv`
- **Database**: SQLite (`django.db.backends.sqlite3`) with `PRAGMA foreign_keys=ON` and WAL mode
- **PDF Generation**: ReportLab 5.1.3 & Pillow 13.0.0
- **Frontend**: React 18, Vite 6 (`@rollup/wasm-node` compatibility), React Router 7, Axios, Chart.js / `react-chartjs-2`, Lucide Icons
- **Auth & Security**: Django Session Authentication, CSRF protection (`X-CSRFToken`), PBKDF2 password hashing, DB-backed login rate limiting

---

## 4. System Architecture

```text
+--------------------------+        HTTPS / Vite Proxy (/api)        +---------------------------------+
|   React SPA Frontend     | --------------------------------------> |   Django + DRF REST Backend     |
|  (Port 5173 in Dev)      |   Session Cookie + X-CSRFToken Header   |   (Port 8000)                   |
|                          | <-------------------------------------- |                                 |
| - Public Landing & WA    |           JSON + Private PDF Blob       | - Session Auth & Rate Limiting  |
| - Auth / OTP / Reset     |                                         | - Role & Object-Level Perms     |
| - Role Portals & Charts  |                                         | - ReportLab PDF Engine          |
+--------------------------+                                         | - SMTP Email Queue Worker       |
                                                                     +----------------+----------------+
                                                                                      |
                                                                     +----------------v----------------+
                                                                     |  SQLite DB + Private Media Dir  |
                                                                     |  (db.sqlite3 & private_media/)  |
                                                                     +---------------------------------+
```

---

## 5. Project Folder Structure

```text
sms/
├── .gitignore
├── README.md
├── hospital_backend/
│   ├── config/                 # Django settings, root URLs, pagination, ReportLab PDF helper
│   ├── accounts/               # CustomUser, views_{auth,admin}.py, serializers_{auth,admin}.py, OTP, rate limiting, audit log
│   ├── departments/            # Hospital departments
│   ├── doctors/                # DoctorProfile, DoctorSchedule, DoctorLeave, available slot calculator
│   ├── staff/                  # StaffProfile for operational & clinical support staff
│   ├── wards/                  # RoomCategory, Ward, Room, Bed & availability summary
│   ├── patients/               # PatientProfile, UHID generator, self-registration, duplicate check
│   ├── admissions/             # Transactional Admission & Discharge, bed release, PDF receipts/summaries
│   ├── appointments/           # Appointment booking, confirm/cancel/reschedule, reminder command
│   ├── medical_records/        # MedicalRecord, MedicalRecordAudit, Prescription, PrescriptionMedicine
│   ├── pharmacy/               # Medicine inventory & atomic PharmacyDispense
│   ├── laboratory/             # LaboratoryTest catalog, LabTestRequest, private LabReport PDFs
│   ├── billing/                # Invoice, InvoiceItem, Payment, PaymentReceipt, Refund, HospitalExpense, HMAC gateway
│   ├── notifications/          # EmailNotification log/queue, SMTP dispatch & cross-patient guard
│   ├── dashboards/             # Role-isolated overview dashboards
│   ├── reports/                # Daily/monthly/yearly operational reports, CSV/PDF export & SQLite backup command
│   ├── private_media/          # Protected PDFs and lab attachments (never publicly served)
│   ├── backups/                # SQLite backup files
│   ├── manage.py
│   ├── requirements.txt
│   └── .env.example
└── hospital_frontend/
    ├── public/                 # Favicon assets (SVG, ICO, PNG), site.webmanifest, static images
    ├── src/
    │   ├── components/         # PortalLayout, CommonUI (with ArogyaLogo), Charts, WhatsAppModal, HospitalContactBanner
    │   ├── context/            # AuthContext, ThemeContext, ToastContext
    │   ├── pages/              # PublicLandingPage + modular subdirs: auth/, patient/, receptionist/, admin/, clinical/
    │   ├── services/           # apiClient.js (Axios + CSRF), hmsApi.js
    │   ├── styles/             # tokens.css, base.css, layout.css, components.css, portals.css, responsive.css, global.css
    │   └── utils/              # whatsapp.js, formatters.js, specialties.jsx
    ├── index.html
    ├── package.json
    └── vite.config.js
```

---

## 6. User Roles and Permissions

### Four Primary System Roles (`CustomUser.primary_role`)
1. **Super Admin (`SUPER_ADMIN`)**: Full system control—manage all users, assign/change primary and clinical roles, authorize Hospital Admins to manage Receptionists (`can_manage_receptionists`), manage `HospitalSettings` (including WhatsApp and calling numbers), view all admissions/beds/appointments/bills, track hospital income & expenses, view clinical records with mandatory audit logging, and inspect immutable `AuditLog` entries.
2. **Hospital Admin (`HOSPITAL_ADMIN`)**: Created exclusively by Super Admin. Manages daily operations—appoints, deactivates, and replaces **HR** accounts (`/api/accounts/hr-management/`), deletes/archives non-admitted patient records (`/api/patients/<id>/`), departments, doctor schedules, staff directory, wards/rooms/beds, billing discounts & refunds, and daily/monthly/yearly operational reports. **Cannot** access Super Admin settings, create another Hospital Admin or Super Admin, change their own role, or view system audit logs/expenses.
3. **Receptionist (`RECEPTIONIST`)**: Patient registration (UHID generation, duplicate detection), patient search, inpatient admission & available bed allocation, room/bed occupancy monitoring, discharge execution (with billing clearance checks), appointment confirmation/booking (including WhatsApp requests), and desk payment collection. **Cannot** create/modify medical diagnoses, prescriptions, or lab reports.
4. **Patient (`PATIENT`)**: Simplified portal strictly limited to **My Profile**, **My Medical History** (read-only), **My Appointments**, **Appointment History**, **My Reports** (PDF downloads), **My Payments** (server-verified online payments & receipts), **Contact Hospital**, and **Logout**. Object-level isolation prevents accessing any other patient's data.

### Authorized Staff & Clinical Designations (`CustomUser.clinical_role`)
- **HR Manager (`HR`)**: Appointed by Hospital Admin with a permanent, never-reused 5-digit Employee ID. Creates and manages hospital employees (`DOCTOR`, `NURSE`, `RECEPTIONIST`, `LAB_TECHNICIAN`, `PHARMACIST`), assigns designations/departments/shifts, resets employee passwords, and toggles employee active status. Replacing a resigning HR revokes only the departing HR's login while preserving 100% of created employees, patients, medical histories, admissions, and financial records (`HRReplacementHistory`).
- **Doctor (`DOCTOR`)**: View assigned appointments & patients, record symptoms/vitals/diagnosis/treatment, issue prescriptions, request & review lab tests, prepare clinical discharge summaries, manage own availability.
- **Nurse (`NURSE`)**: Monitor ward & bed status and active inpatients.
- **Lab Technician (`LAB_TECHNICIAN`)**: Manage lab test catalog, collect samples, record test results with validated uploads, verify reports (triggering patient email + PDF).
- **Pharmacist (`PHARMACIST`)**: Manage medicine inventory and dispense prescriptions with atomic stock deduction and billing sync.

---

## 7. Database Information

- **Engine**: SQLite (`hospital_backend/db.sqlite3`) via Django's default `django.db.backends.sqlite3` driver.
- **Integrity Safeguards**:
  - `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = WAL` configured automatically on SQLite connections in `accounts/apps.py`.
  - Conditional partial unique constraints on `Admission` (`unique_active_admission_per_bed` and `unique_active_admission_per_patient`) prevent double bed occupancy at the database level.
  - Soft-delete flags (`is_deleted` on `PatientProfile`, `is_active` deactivation on `CustomUser`) preserve historical clinical and financial records.

---

## 8. Installation Instructions

### Prerequisites
- Python 3.11+ (verified on Python 3.15.0)
- Node.js 18+ and npm (verified on Node v26.13.0 / npm 11.20.0)

---

## 9. Python Virtual Environment Setup

From the project root (`sms/`):

```powershell
cd hospital_backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

*(Note on Windows systems with Application Control policies: if `pip.exe` is restricted, invoke pip via `.\.venv\Scripts\python.exe -m pip ...`.)*

---

## 10. Dependency Installation

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

---

## 11. Environment Variable Configuration

Copy `.env.example` to `.env` inside `hospital_backend/`:

```powershell
Copy-Item .env.example .env
```

Key variables in `hospital_backend/.env`:
- `SECRET_KEY`: Random production secret key.
- `DEBUG`: `True` for local dev, `False` for production.
- `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL`.
- `SESSION_IDLE_TIMEOUT_SECONDS`: Idle auto-logout duration in seconds (default `900`; Receptionist, Doctor, and Nurse are exempt from inactivity timeout while tab/browser close still logs out all users).
- `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `EMAIL_ASYNC` (SMTP enables automatically when both `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD` are set).
- `PAYMENT_GATEWAY_SECRET`: Secret key used for HMAC-SHA256 online payment verification.
- `HOSPITAL_WHATSAPP_NUMBER` / `HOSPITAL_CALLING_NUMBER` *(optional in `.env`)*: If omitted from `.env`, the system uses `9999999999` (WhatsApp) and `+91 9999999999` (Calling) via `HospitalSettings` (`db.sqlite3`) and `config/settings.py`.

---

## 12. Django Migration Commands

```powershell
cd hospital_backend
.\.venv\Scripts\python.exe manage.py migrate
```

To generate migrations after model changes:

```powershell
.\.venv\Scripts\python.exe manage.py makemigrations
.\.venv\Scripts\python.exe manage.py migrate
```

---

## 13. Super Admin Creation Instructions

Create a Super Admin interactively via Django:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Or seed multi-specialty departments, wards, beds, lab tests, medicines, and demo role accounts (listed in Section 22) via:

```powershell
.\.venv\Scripts\python.exe manage.py seed_hospital_data
```

---

## 14. Django Backend Run Command

```powershell
cd hospital_backend
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

---

## 15. React Frontend Installation

```powershell
cd hospital_frontend
npm install
```

*(Note: `package.json` configures `rollup` via `@rollup/wasm-node` so Vite builds cleanly on Windows environments with strict native DLL policies.)*

---

## 16. React Frontend Run Command

Development server (proxies `/api` and `/media` to `http://127.0.0.1:8000`):

```powershell
cd hospital_frontend
npm run dev
```

Production bundle build:

```powershell
cd hospital_frontend
npm run build
```

---

## 17. API Documentation & Endpoint Overview

All endpoints live under `/api/` and require authenticated sessions unless marked public.

| Module | Key Endpoints | Access / Purpose |
| :--- | :--- | :--- |
| **Accounts & Auth** | `GET /api/accounts/csrf/`, `POST /api/accounts/login/`, `POST /api/accounts/logout/`, `GET/PATCH /api/accounts/me/`, `POST /api/accounts/otp/request/`, `POST /api/accounts/otp/verify/`, `POST /api/accounts/password-reset/request/`, `POST /api/accounts/password-reset/confirm/`, `POST /api/accounts/verify-email/` | Session auth, rate-limited login (email or mobile), OTP, password reset |
| **Settings, HR & Audit** | `GET /api/accounts/public-config/`, `GET/PATCH /api/accounts/hospital-settings/`, `/api/accounts/users/`, `POST .../reset-password/`, `/api/accounts/hr-management/`, `/api/accounts/audit-logs/` | Public contact info; Super Admin role/settings/audit mgmt; Hospital Admin HR appointment & replacement; HR employee mgmt |
| **Departments & Doctors** | `/api/departments/`, `/api/doctors/`, `GET /api/doctors/<id>/available-slots/?date=YYYY-MM-DD`, `/api/doctors/me/`, `/api/doctors/schedules/`, `/api/doctors/leaves/` | Public directory & slots; Hospital/Super Admin & Doctor availability mgmt |
| **Staff & Wards** | `/api/staff/`, `/api/wards/categories/`, `/api/wards/`, `/api/wards/rooms/`, `/api/wards/beds/`, `POST /api/wards/beds/<id>/set-status/`, `GET /api/wards/availability-summary/` | Staff & bed management (strictly blocked for Patients) |
| **Patients** | `POST /api/patients/self-register/`, `GET/PATCH /api/patients/me/`, `/api/patients/`, `GET /api/patients/check-duplicate/` | UHID generation, duplicate prevention, patient isolation |
| **Admissions** | `/api/admissions/`, `POST /api/admissions/<id>/discharge/`, `POST /api/admissions/<id>/prepare-discharge-summary/`, `GET /api/admissions/<id>/receipt/`, `GET /api/admissions/<id>/discharge-document/` | Transactional bed allocation, billing clearance, PDF receipts/summaries |
| **Appointments** | `/api/appointments/`, `POST /api/appointments/<id>/confirm/`, `complete/`, `no-show/`, `cancel/`, `reschedule/` | Slot-validated booking, status lifecycle, policy checks |
| **Clinical & Pharmacy** | `/api/medical-records/`, `/api/medical-records/prescriptions/`, `GET /api/medical-records/prescriptions/<id>/pdf/`, `/api/pharmacy/medicines/`, `/api/pharmacy/dispenses/` | Doctor-only clinical writes, audit trail, Prescription PDFs, stock dispensing |
| **Laboratory** | `/api/laboratory/tests/`, `/api/laboratory/requests/`, `POST .../record-result/`, `/api/laboratory/reports/`, `POST .../verify/`, `GET .../download/` | Lab requests, verified private PDFs, patient download isolation |
| **Billing & Expenses** | `/api/billing/invoices/`, `apply-discount/`, `send-reminder/`, `pdf/`, `/api/billing/payments/record-offline/`, `initiate-online/`, `verify-online/`, `refund/`, `receipt-pdf/`, `/api/billing/expenses/` | Billing, HMAC gateway verification, refunds, Super Admin expenses |
| **Dashboards & Reports** | `GET /api/dashboards/overview/`, `GET /api/reports/operational/`, `GET /api/reports/operational/export/`, `GET /api/notifications/emails/` | Role-scoped dashboards, daily/monthly/yearly PDF/CSV exports, email logs |

---

## 18. SMTP Email Configuration

Configure Django 6.1 `MAILERS` via `.env`:

```env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_HOST_USER=your-hospital-smtp@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
DEFAULT_FROM_EMAIL=Arogya Care HMS <your-hospital-smtp@gmail.com>
EMAIL_ASYNC=True
```

To flush or retry any pending/failed queued emails manually or via scheduled task:

```powershell
.\.venv\Scripts\python.exe manage.py process_email_queue
```

To send upcoming appointment reminders for tomorrow's confirmed bookings:

```powershell
.\.venv\Scripts\python.exe manage.py send_appointment_reminders
```

---

## 19. WhatsApp Number Configuration

Initial example contacts are `9999999999` (WhatsApp) and `+91 9999999999` (Calling). They do not need to be stored in `.env`; they are stored in the SQLite `HospitalSettings` table (`accounts_hospitalsettings` in `hospital_backend/db.sqlite3`), with fallback defaults in `hospital_backend/config/settings.py` and `hospital_frontend/src/context/AuthContext.jsx`.

1. Sign in as **Super Admin**.
2. Open **Hospital Settings** in the sidebar.
3. Update **Official Hospital WhatsApp Number** (e.g., `9999999999` or `+919876543210`) and **Official Hospital Calling Number** (e.g., `+91 9999999999`), then save.
4. All `https://wa.me/` Click-to-Chat links and `tel:` calling buttons across the public landing page and Patient Portal immediately reflect the saved database numbers.

---

## 20. Testing Instructions

### Backend Django Test Suite
```powershell
cd hospital_backend
.\.venv\Scripts\python.exe manage.py test -v 2
```

### Frontend Utility & Production Build Verification
```powershell
cd hospital_frontend
node --test src/utils/whatsapp.test.mjs src/utils/specialties.test.mjs
npm run build
```

---

## 21. Security Considerations

- **No Plaintext Secrets/Passwords**: Passwords and 6-digit OTPs are salted and PBKDF2-hashed before database persistence; expired/consumed OTPs are removed automatically (`cleanup_expired_otps` and inline purge); secrets live in `.env` with `PASSWORD_RESET_TIMEOUT = 1800` (30 minutes).
- **CSRF, Cookies & Session Lifecycle**: `HttpOnly` session cookies (`SESSION_EXPIRE_AT_BROWSER_CLOSE=True`), `SameSite=Lax`, per-tab `sessionStorage` validation, server and client inactivity auto-logout, immediate server-side session revocation if an account becomes inactive, strict response security headers (`Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cache-Control: no-store` on API/private responses), and `X-CSRFToken` enforcement.
- **Anti-Spoofing Rate Limiting**: `TRUST_X_FORWARDED_FOR=False` default with validated IP extraction (`ipaddress`), `LoginAttempt` lockouts on password login, OTP requests/verifications, and password resets (`429 Too Many Requests`), plus DRF global API throttling.
- **Upload & Export Protection**: SVG uploads are rejected from hospital logos to prevent stored XSS (`ALLOWED_LOGO_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp'}`); image/PDF uploads verify binary headers via Pillow and `%PDF-`; operational CSV exports neutralize spreadsheet formula prefixes (`=`, `+`, `-`, `@`).
- **Private Document Protection**: Lab reports, prescriptions, admission receipts, discharge summaries, and billing receipts are stored outside `MEDIA_ROOT` inside `private_media/` and served exclusively via permission-checked `FileResponse` endpoints with path-traversal protection.
- **Cross-Patient Privacy & Gateway Verification**: Object-level `IsPatientRecordOwner` checks, `patient_email` verification inside `notifications.services.enqueue_email`, and HMAC-SHA256 gateway signature verification for online payments. Production frontend builds disable source maps (`sourcemap: false`).

---

## 22. Default Development Setup

After running `python manage.py seed_hospital_data`, separate login portals (`/login` Patient Login, `/employee-login` Employee Login via Employee ID, `/admin-login` Admin Login) are available with these development demo accounts (change all passwords before any non-local deployment):

- **Super Admin** (`/admin-login`): `superadmin@hospital.local` / `HmsAdmin@123`
- **Hospital Admin** (`/admin-login`): `admin@hospital.local` / `HmsAdmin@123`
- **Receptionist** (`/employee-login`, Employee ID `10001`): `10001` (`reception@hospital.local`) / `HmsStaff@123`
- **Lab Technician** (`/employee-login`, Employee ID `10002`): `10002` (`labtech@hospital.local`) / `HmsStaff@123`
- **Pharmacist** (`/employee-login`, Employee ID `10003`): `10003` (`pharmacy@hospital.local`) / `HmsStaff@123`
- **Doctor (Cardiology)** (`/employee-login`, Employee ID `10004`): `10004` (`dr.ananya@hospital.local`) / `HmsDoctor@123`
- **Doctor (General Medicine)** (`/employee-login`, Employee ID `10005`): `10005` (`dr.rohan@hospital.local`) / `HmsDoctor@123`
- **Doctor (Orthopedics / Bones)** (`/employee-login`, Employee ID `10006`): `10006` (`dr.meera@hospital.local`) / `HmsDoctor@123`
- **Doctor (Pediatrics)** (`/employee-login`, Employee ID `10007`): `10007` (`dr.karthik@hospital.local`) / `HmsDoctor@123`
- **Nurse** (`/employee-login`, Employee ID `10008`): `10008` (`nurse@hospital.local`) / `HmsStaff@123`
- **Doctor (Dentist / Teeth)** (`/employee-login`, Employee ID `10009`): `10009` (`dr.neha@hospital.local`) / `HmsDoctor@123`
- **Doctor (Neurologist)** (`/employee-login`, Employee ID `10010`): `10010` (`dr.siddharth@hospital.local`) / `HmsDoctor@123`
- **HR Manager** (`/employee-login`, Employee ID `10011`): `10011` (`hr@hospital.local`) / `HmsStaff@123`
- **Patient** (`/login`): `patient@hospital.local` / `HmsPatient@123` (or 10-digit mobile `9900000099`)

---

## 23. Production Deployment Instructions

1. Set `DJANGO_DEBUG=False` and configure strong random `DJANGO_SECRET_KEY` and `PAYMENT_GATEWAY_SECRET` in `.env`.
2. Enable HTTPS cookie and redirect settings in `.env`:
   `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`.
3. Set `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, and `FRONTEND_URL` to your HTTPS production domain.
4. Build static frontend assets (`npm run build` inside `hospital_frontend/`) and collect Django static files (`python manage.py collectstatic`).
5. Serve the React `dist/` bundle via Nginx/Caddy over HTTPS and proxy `/api/` and `/admin/` to Gunicorn/Waitress running Django (`config.wsgi:application`).
6. Ensure `hospital_backend/private_media/` and `hospital_backend/db.sqlite3` are on persistent backed-up storage and never exposed directly by the web server.

### Deploying the backend on Render

Create a **Web Service** for this repository and set **Root Directory** to `hospital_backend`.

- **Build Command:** `pip install -r requirements.txt && python manage.py collectstatic --no-input`
- **Start Command:** `python manage.py migrate && python manage.py seed_hospital_data --if-empty && gunicorn config.wsgi:application`

> Adding `--if-empty` automatically seeds the initial 7 departments and 6 doctors on a fresh Render database while skipping once hospital data already exists.

Set these environment variables in Render (do not upload or commit `.env`):

- `DEBUG=False`
- `SECRET_KEY`: a newly generated, strong random value (at least 50 characters)
- `PAYMENT_GATEWAY_SECRET`: a strong random value
- `ALLOWED_HOSTS`: your Render backend hostname, e.g. `your-service.onrender.com`
- `SECURE_SSL_REDIRECT=True`
- `SESSION_COOKIE_SECURE=True`
- `CSRF_COOKIE_SECURE=True`
- `SESSION_COOKIE_SAMESITE=None` and `CSRF_COOKIE_SAMESITE=None` (required when frontend on Vercel calls Render across origins over HTTPS)
- `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS`: your deployed frontend origin(s), e.g. `https://your-app.vercel.app`
- `FRONTEND_URL`: your deployed frontend URL, e.g. `https://your-app.vercel.app`

Render's default filesystem is ephemeral. If the service uses SQLite or stores uploaded/private files, attach a persistent disk (for example mounted at `/var/data`) and set `DATABASE_PATH=/var/data/db.sqlite3`, `MEDIA_ROOT=/var/data/media`, and `PRIVATE_MEDIA_ROOT=/var/data/private_media`. SQLite is suitable only for a single service instance; use a managed database for multi-instance production.

### Deploying the frontend on Vercel

Create a Vercel project for this repository with:

- **Root Directory:** `hospital_frontend`
- **Production Branch:** `development` *(or merge `development` into `main` first)*
- **Framework Preset:** `Vite` (Build Command: `npm run build`, Output Directory: `dist`)
- **API Proxy & SPA Routing:** `hospital_frontend/vercel.json` proxies `/api/*` and `/media/*` directly to `https://hospital-management-system-g95b.onrender.com` and serves `/index.html` for client routes (`/login`, `/employee-login`, `/admin-login`, `/register`, `/portal`).

Because `hospital_frontend/vercel.json` proxies `/api/*` on the same Vercel origin, **leave `VITE_API_BASE_URL` unset in Vercel** unless you intentionally want direct cross-origin requests (if you set `VITE_API_BASE_URL`, Render's `CORS_ALLOWED_ORIGINS` must also contain your exact `https://your-app.vercel.app` origin). Set `CSRF_TRUSTED_ORIGINS` and `FRONTEND_URL` on Render to your `https://your-app.vercel.app` origin for authenticated POST requests.

---

## 24. Backup and Recovery Instructions

### Creating a Hot SQLite Backup
Run the built-in management command (uses SQLite's online `.backup()` API safely even while the server is running):

```powershell
cd hospital_backend
.\.venv\Scripts\python.exe manage.py backup_database --keep 14
```

Backups are saved to `hospital_backend/backups/hms_backup_YYYYMMDD_HHMMSS.sqlite3`. Also back up `hospital_backend/private_media/` alongside the database file.

### Restoring from Backup
1. Stop the Django backend service.
2. Back up the current `db.sqlite3` if needed, then copy the desired `.sqlite3` backup file over `hospital_backend/db.sqlite3` (remove any stale `.sqlite3-wal` / `.sqlite3-shm` files if replacing cold).
3. Restore `hospital_backend/private_media/`.
4. Run `.\.venv\Scripts\python.exe manage.py check` and restart the backend server.
