"""Tests for authentication, role-based permissions, rate limiting, OTP, and settings."""

import re
import time
from datetime import timedelta
from django.conf import settings
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import AuditLog, CustomUser, HospitalSettings, HRReplacementHistory, OTPVerification
from .utils import DOCTOR_MOTIVATIONAL_MESSAGE, NURSE_MOTIVATIONAL_MESSAGE, create_otp_for_user


@override_settings(
    MAILERS={'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}},
    LOGIN_RATE_LIMIT_ATTEMPTS=5,
)
class AccountsModuleTests(APITestCase):
    def setUp(self):
        self.super_admin = CustomUser.objects.create_superuser(
            email='superadmin@hms.local',
            password='StrongPassword!123',
            full_name='Chief Super Admin',
            mobile_number='9000000001',
        )
        self.hospital_admin = CustomUser.objects.create_user(
            email='hadmin@hms.local',
            password='StrongPassword!123',
            full_name='Operations Hospital Admin',
            mobile_number='9000000002',
            primary_role=CustomUser.PrimaryRole.HOSPITAL_ADMIN,
            is_verified=True,
        )
        self.receptionist = CustomUser.objects.create_user(
            email='reception@hms.local',
            password='StrongPassword!123',
            full_name='Front Desk Receptionist',
            mobile_number='9000000003',
            primary_role=CustomUser.PrimaryRole.RECEPTIONIST,
            is_verified=True,
        )
        self.patient = CustomUser.objects.create_user(
            email='patient1@hms.local',
            password='StrongPassword!123',
            full_name='Ravi Patient',
            mobile_number='9000000004',
            primary_role=CustomUser.PrimaryRole.PATIENT,
            is_verified=True,
        )
        self.doctor = CustomUser.objects.create_user(
            email='doctor1@hms.local',
            password='StrongPassword!123',
            full_name='Dr. Asha Verma',
            mobile_number='9000000005',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.DOCTOR,
            is_verified=True,
        )

    def test_public_config_defaults_and_super_admin_settings_isolation(self):
        resp = self.client.get(reverse('accounts-public-config'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['whatsapp_number'], '9999999999')
        self.assertEqual(resp.data['calling_number'], '+91 9999999999')
        self.assertEqual(resp.data['established_year'], 2012)
        self.assertIn('2012', resp.data['about_us'])

        # Hospital Admin cannot access Super Admin settings
        self.client.force_authenticate(user=self.hospital_admin)
        resp = self.client.get(reverse('accounts-hospital-settings'))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        resp = self.client.patch(reverse('accounts-hospital-settings'), {'hospital_name': 'Hacked'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # Super Admin can update hospital settings
        self.client.force_authenticate(user=self.super_admin)
        resp = self.client.patch(
            reverse('accounts-hospital-settings'),
            {'whatsapp_number': '+919876543210', 'calling_number': '+918040001234'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(HospitalSettings.get_solo().whatsapp_number, '+919876543210')

    def test_login_by_email_and_mobile_plus_logout(self):
        # Login by 10-digit mobile number (with spaces/dashes normalized)
        resp = self.client.post(
            reverse('accounts-login'),
            {'identifier': '90000-00004', 'password': 'StrongPassword!123'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['user']['primary_role'], 'PATIENT')

        # Self profile cannot escalate primary_role
        resp = self.client.patch(
            reverse('accounts-me'),
            {'full_name': 'Ravi Updated', 'primary_role': 'SUPER_ADMIN'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.patient.refresh_from_db()
        self.assertEqual(self.patient.primary_role, 'PATIENT')
        self.assertEqual(self.patient.full_name, 'Ravi Updated')

        # Logout
        resp = self.client.post(reverse('accounts-logout'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        resp = self.client.get(reverse('accounts-me'))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_login_rate_limiting(self):
        for _ in range(4):
            resp = self.client.post(
                reverse('accounts-login'),
                {'identifier': 'patient1@hms.local', 'password': 'WrongPassword!1'},
                format='json',
            )
            self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # 5th failed attempt locks out
        resp = self.client.post(
            reverse('accounts-login'),
            {'identifier': 'patient1@hms.local', 'password': 'WrongPassword!1'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        # Even correct password is blocked during lockout window
        resp = self.client.post(
            reverse('accounts-login'),
            {'identifier': 'patient1@hms.local', 'password': 'StrongPassword!123'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_otp_login_and_password_reset_flow(self):
        mail.outbox.clear()
        resp = self.client.post(
            reverse('accounts-otp-request'),
            {'identifier': '9000000004', 'purpose': 'LOGIN'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        match = re.search(r'(\d{6})', mail.outbox[0].body)
        self.assertIsNotNone(match)
        otp_code = match.group(1)

        resp = self.client.post(
            reverse('accounts-otp-verify'),
            {'identifier': '9000000004', 'code': otp_code, 'purpose': 'LOGIN'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['user']['email'], 'patient1@hms.local')

        # Password reset request + confirm
        mail.outbox.clear()
        resp = self.client.post(
            reverse('accounts-password-reset-request'),
            {'email': 'patient1@hms.local'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        link_match = re.search(r'uid=([^&\s]+)&token=([^\s]+)', mail.outbox[0].body)
        self.assertIsNotNone(link_match)
        uid, token = link_match.group(1), link_match.group(2)

        resp = self.client.post(
            reverse('accounts-password-reset-confirm'),
            {'uid': uid, 'token': token, 'new_password': 'NewStrongPassword!999'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        resp = self.client.post(
            reverse('accounts-login'),
            {'identifier': 'patient1@hms.local', 'password': 'NewStrongPassword!999'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_role_management_and_privilege_escalation_guards(self):
        users_url = reverse('user-management-list')

        # Unauthorized roles cannot list users
        for user in (self.patient, self.receptionist, self.doctor, self.hospital_admin):
            self.client.force_authenticate(user=user)
            resp = self.client.get(users_url)
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # Super Admin authorizes Hospital Admin to manage receptionists
        self.client.force_authenticate(user=self.super_admin)
        resp = self.client.patch(
            reverse('user-management-detail', kwargs={'pk': self.hospital_admin.pk}),
            {'can_manage_receptionists': True},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        # Authorized Hospital Admin CAN list/create Receptionist ONLY
        self.hospital_admin.refresh_from_db()
        self.client.force_authenticate(user=self.hospital_admin)
        resp = self.client.get(users_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        emails = [u['email'] for u in resp.data['results']]
        self.assertEqual(emails, ['reception@hms.local'])

        resp = self.client.post(
            users_url,
            {
                'email': 'reception2@hms.local',
                'full_name': 'Desk Two',
                'mobile_number': '9000000010',
                'primary_role': 'RECEPTIONIST',
                'password': 'StrongPassword!123',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

        # Hospital Admin CANNOT create Super Admin or Hospital Admin or change role
        resp = self.client.post(
            users_url,
            {
                'email': 'rogue@hms.local',
                'full_name': 'Rogue Admin',
                'primary_role': 'SUPER_ADMIN',
                'password': 'StrongPassword!123',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Audit logs accessible ONLY to Super Admin
        resp = self.client.get(reverse('audit-logs-list'))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.super_admin)
        resp = self.client.get(reverse('audit-logs-list'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreater(AuditLog.objects.count(), 0)

    def test_motivational_banner_by_designation_after_login_only(self):
        banner_url = reverse('accounts-motivational-banner')

        # Unauthenticated request rejected
        self.assertEqual(self.client.get(banner_url).status_code, status.HTTP_403_FORBIDDEN)

        # Doctor receives exact Doctor motivational message on login and banner endpoint
        login_doc = self.client.post(
            reverse('accounts-login'),
            {'identifier': 'doctor1@hms.local', 'password': 'StrongPassword!123'},
            format='json',
        )
        self.assertEqual(login_doc.status_code, status.HTTP_200_OK)
        self.assertEqual(login_doc.data['user']['motivational_message'], DOCTOR_MOTIVATIONAL_MESSAGE)

        banner_doc = self.client.get(banner_url)
        self.assertEqual(banner_doc.status_code, status.HTTP_200_OK)
        self.assertEqual(banner_doc.data['message'], DOCTOR_MOTIVATIONAL_MESSAGE)

        # Nurse receives exact Nurse motivational message
        nurse = CustomUser.objects.create_user(
            email='nurse1@hms.local',
            password='StrongPassword!123',
            full_name='Sister Anjali',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.NURSE,
            is_verified=True,
        )
        self.client.force_authenticate(user=nurse)
        banner_nurse = self.client.get(banner_url)
        self.assertEqual(banner_nurse.status_code, status.HTTP_200_OK)
        self.assertEqual(banner_nurse.data['message'], NURSE_MOTIVATIONAL_MESSAGE)
        self.assertIn('સેવા પરમો ધર્મ', banner_nurse.data['message'])

        # Other employee roles & patients receive None (message hidden)
        lab_tech = CustomUser.objects.create_user(
            email='lab1@hms.local',
            password='StrongPassword!123',
            full_name='Lab Tech',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.LAB_TECHNICIAN,
            is_verified=True,
        )
        pharmacist = CustomUser.objects.create_user(
            email='pharm1@hms.local',
            password='StrongPassword!123',
            full_name='Pharmacist',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.PHARMACIST,
            is_verified=True,
        )
        for other_user in (self.super_admin, self.hospital_admin, self.receptionist, self.patient, lab_tech, pharmacist):
            self.client.force_authenticate(user=other_user)
            resp = self.client.get(banner_url)
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertIsNone(resp.data['message'])
            me_resp = self.client.get(reverse('accounts-me'))
            self.assertIsNone(me_resp.data['user']['motivational_message'])

    def test_otp_hashing_and_auto_delete_on_expiry(self):
        raw_otp = create_otp_for_user(self.patient, purpose=OTPVerification.Purpose.LOGIN, ttl_minutes=5)
        otp_obj = OTPVerification.objects.get(user=self.patient)
        # OTP must be explicitly salted + PBKDF2-hashed, never stored in plaintext
        self.assertTrue(len(otp_obj.code_salt) >= 16)
        self.assertTrue(otp_obj.code_hash.startswith('pbkdf2_sha256$'))
        self.assertNotEqual(otp_obj.code_hash, raw_otp)
        self.assertNotIn(raw_otp, otp_obj.code_hash)

        # Every issued OTP gets a distinct cryptographic salt and hash
        raw_otp2 = create_otp_for_user(self.patient, purpose=OTPVerification.Purpose.LOGIN, ttl_minutes=5)
        otp_obj2 = OTPVerification.objects.get(user=self.patient)
        self.assertNotEqual(otp_obj2.code_salt, otp_obj.code_salt)
        self.assertNotEqual(otp_obj2.code_hash, otp_obj.code_hash)
        self.assertNotEqual(raw_otp2, '')

        # Expire OTP directly in DB -> automatic purge deletes row even on query alone
        OTPVerification._base_manager.filter(pk=otp_obj2.pk).update(
            expires_at=timezone.now() - timedelta(seconds=10)
        )
        self.assertEqual(OTPVerification.objects.filter(user=self.patient).count(), 0)
        self.assertEqual(OTPVerification._base_manager.filter(user=self.patient).count(), 0)

        # Verification attempt against expired OTP fails cleanly and DB remains empty
        resp = self.client.post(
            reverse('accounts-otp-verify'),
            {'identifier': 'patient1@hms.local', 'code': raw_otp2, 'purpose': 'LOGIN'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(OTPVerification._base_manager.filter(user=self.patient).count(), 0)

        # Exhausting max wrong attempts (5) automatically deletes OTP from DB
        from accounts.utils import clear_login_rate_limit

        clear_login_rate_limit('otp-verify:patient1@hms.local', '127.0.0.1')
        valid_otp = create_otp_for_user(self.patient, purpose=OTPVerification.Purpose.VERIFY_ACCOUNT, ttl_minutes=5)
        wrong_otp = '000000' if valid_otp != '000000' else '111111'
        for _ in range(5):
            bad_resp = self.client.post(
                reverse('accounts-otp-verify'),
                {'identifier': 'patient1@hms.local', 'code': wrong_otp, 'purpose': 'VERIFY_ACCOUNT'},
                format='json',
            )
            self.assertIn(bad_resp.status_code, (status.HTTP_400_BAD_REQUEST, status.HTTP_429_TOO_MANY_REQUESTS))
        self.assertEqual(OTPVerification._base_manager.filter(user=self.patient).count(), 0)

        # Successful OTP verification immediately removes the OTP row from DB
        clear_login_rate_limit('otp-verify:patient1@hms.local', '127.0.0.1')
        fresh_otp = create_otp_for_user(self.patient, purpose=OTPVerification.Purpose.VERIFY_ACCOUNT, ttl_minutes=5)
        ok_resp = self.client.post(
            reverse('accounts-otp-verify'),
            {'identifier': 'patient1@hms.local', 'code': fresh_otp, 'purpose': 'VERIFY_ACCOUNT'},
            format='json',
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(OTPVerification._base_manager.filter(user=self.patient).count(), 0)

    def test_session_cookie_inactivity_logout_and_role_exemptions(self):
        self.assertTrue(settings.SESSION_EXPIRE_AT_BROWSER_CLOSE)
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)

        nurse = CustomUser.objects.create_user(
            email='nurse_idle@hms.local',
            password='StrongPassword!123',
            full_name='Nurse Idle Check',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.NURSE,
            is_verified=True,
        )

        # Non-exempt role (Patient) -> auto-logged out after inactivity
        self.client.post(
            reverse('accounts-login'),
            {'identifier': 'patient1@hms.local', 'password': 'StrongPassword!123'},
            format='json',
        )
        sess = self.client.session
        sess['last_activity_ts'] = int(time.time()) - 2000
        sess.save()

        timeout_resp = self.client.get(reverse('accounts-me'))
        self.assertEqual(timeout_resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(timeout_resp.json().get('code'), 'SESSION_TIMEOUT')
        self.assertIn('no-store', timeout_resp['Cache-Control'])

        # Exempt roles (Receptionist, Doctor, Nurse) -> NOT logged out on inactivity
        for exempt_email in ('reception@hms.local', 'doctor1@hms.local', 'nurse_idle@hms.local'):
            self.client.logout()
            login_resp = self.client.post(
                reverse('accounts-login'),
                {'identifier': exempt_email, 'password': 'StrongPassword!123'},
                format='json',
            )
            self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
            self.assertTrue(login_resp.data['user']['idle_exempt'])
            sess = self.client.session
            sess['last_activity_ts'] = int(time.time()) - 5000
            sess.save()
            me_resp = self.client.get(reverse('accounts-me'))
            self.assertEqual(me_resp.status_code, status.HTTP_200_OK)

    def test_all_five_http_methods_get_post_put_patch_delete(self):
        self.client.force_authenticate(user=self.hospital_admin)
        list_url = reverse('departments-list')

        # 1. POST - Create new data
        post_resp = self.client.post(
            list_url,
            {'name': 'Dental Clinic', 'code': 'DENTX', 'floor': '1st Floor', 'phone_extension': '111'},
            format='json',
        )
        self.assertEqual(post_resp.status_code, status.HTTP_201_CREATED)
        dept_id = post_resp.data['id']
        detail_url = reverse('departments-detail', kwargs={'pk': dept_id})

        # 2. GET - Retrieve existing data
        get_resp = self.client.get(detail_url)
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(get_resp.data['code'], 'DENTX')

        # 3. PUT - Completely update an existing resource
        put_resp = self.client.put(
            detail_url,
            {
                'name': 'Dental & Implantology',
                'code': 'DENTX',
                'description': 'Complete oral care unit',
                'floor': '2nd Floor',
                'phone_extension': '211',
                'is_active': True,
            },
            format='json',
        )
        self.assertEqual(put_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(put_resp.data['name'], 'Dental & Implantology')
        self.assertEqual(put_resp.data['floor'], '2nd Floor')

        # 4. PATCH - Partially update an existing resource
        patch_resp = self.client.patch(detail_url, {'is_active': False}, format='json')
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(patch_resp.data['is_active'])

        # 5. DELETE - Delete an existing resource
        del_resp = self.client.delete(detail_url)
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_404_NOT_FOUND)

    def test_employee_and_admin_portal_login_redirects_and_employee_id(self):
        # Employees receive auto-generated 5-digit Employee ID; Patients & Super Admin do not
        self.assertRegex(self.receptionist.employee_id, r'^\d{5}$')
        self.assertRegex(self.doctor.employee_id, r'^\d{5}$')
        self.assertIsNone(self.patient.employee_id)
        self.assertIsNone(self.super_admin.employee_id)

        # Employee trying Patient Login (password) must be blocked from session & redirected to Employee Login
        redirect_resp = self.client.post(
            reverse('accounts-login'),
            {'identifier': self.doctor.email, 'password': 'StrongPassword!123', 'login_portal': 'PATIENT'},
            format='json',
        )
        self.assertEqual(redirect_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(redirect_resp.data['code'], 'REDIRECT_EMPLOYEE_LOGIN')
        self.assertEqual(redirect_resp.data['redirect_to'], '/employee-login')
        self.assertEqual(self.client.get(reverse('accounts-me')).status_code, status.HTTP_403_FORBIDDEN)

        # Employee trying Patient Login (OTP) must also redirect without logging in
        otp_code = create_otp_for_user(self.receptionist, purpose=OTPVerification.Purpose.LOGIN)
        otp_redirect = self.client.post(
            reverse('accounts-otp-verify'),
            {'identifier': self.receptionist.email, 'code': otp_code, 'purpose': 'LOGIN', 'login_portal': 'PATIENT'},
            format='json',
        )
        self.assertEqual(otp_redirect.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(otp_redirect.data['code'], 'REDIRECT_EMPLOYEE_LOGIN')

        # Employee Login requires Employee ID + Password (not email)
        bad_emp_email = self.client.post(
            reverse('accounts-login'),
            {'identifier': self.doctor.email, 'password': 'StrongPassword!123', 'login_portal': 'EMPLOYEE'},
            format='json',
        )
        self.assertEqual(bad_emp_email.status_code, status.HTTP_400_BAD_REQUEST)

        # Employee logs in successfully with 5-digit Employee ID + Password
        emp_ok = self.client.post(
            reverse('accounts-login'),
            {'identifier': self.doctor.employee_id, 'password': 'StrongPassword!123', 'login_portal': 'EMPLOYEE'},
            format='json',
        )
        self.assertEqual(emp_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(emp_ok.data['user']['employee_id'], self.doctor.employee_id)
        self.client.post(reverse('accounts-logout'))

        # Admin trying Patient Login redirects to Admin Login; succeeds on Admin Login
        admin_redirect = self.client.post(
            reverse('accounts-login'),
            {'identifier': self.super_admin.email, 'password': 'StrongPassword!123', 'login_portal': 'PATIENT'},
            format='json',
        )
        self.assertEqual(admin_redirect.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(admin_redirect.data['code'], 'REDIRECT_ADMIN_LOGIN')
        self.assertEqual(admin_redirect.data['redirect_to'], '/admin-login')

        # Reject mobile numbers exceeding 10 digits on user creation
        self.client.force_authenticate(user=self.super_admin)
        too_long_user = self.client.post(
            reverse('user-management-list'),
            {
                'email': 'invalidmob@hms.local',
                'full_name': 'Long Mobile User',
                'mobile_number': '98765432101',
                'primary_role': 'RECEPTIONIST',
                'password': 'StrongPassword!123',
            },
            format='json',
        )
        self.assertEqual(too_long_user.status_code, status.HTTP_400_BAD_REQUEST)

        admin_ok = self.client.post(
            reverse('accounts-login'),
            {'identifier': self.super_admin.email, 'password': 'StrongPassword!123', 'login_portal': 'ADMIN'},
            format='json',
        )
        self.assertEqual(admin_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_ok.data['user']['primary_role'], 'SUPER_ADMIN')

    def test_global_drf_api_rate_throttling(self):
        from django.core.cache import cache
        from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

        cache.clear()
        orig_anon = AnonRateThrottle.THROTTLE_RATES.get('anon')
        orig_user = UserRateThrottle.THROTTLE_RATES.get('user')
        AnonRateThrottle.THROTTLE_RATES['anon'] = '2/min'
        UserRateThrottle.THROTTLE_RATES['user'] = '2/min'
        try:
            url = reverse('accounts-public-config')
            self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)
            self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)
            throttled = self.client.get(url)
            self.assertEqual(throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        finally:
            if orig_anon is not None:
                AnonRateThrottle.THROTTLE_RATES['anon'] = orig_anon
            if orig_user is not None:
                UserRateThrottle.THROTTLE_RATES['user'] = orig_user
            cache.clear()

    def test_hierarchical_creation_and_hr_replacement_preserves_history(self):
        from departments.models import Department
        from doctors.models import DoctorProfile
        from patients.models import PatientProfile

        dept = Department.objects.create(name='Cardiology', code='CARD')
        patient_user = CustomUser.objects.create_user(
            email='history.patient@hms.local',
            password='StrongPassword!123',
            full_name='Historical Patient',
            mobile_number='9811111111',
            primary_role=CustomUser.PrimaryRole.PATIENT,
            is_verified=True,
        )
        patient_profile = PatientProfile.objects.create(
            user=patient_user,
            full_name='Historical Patient',
            date_of_birth='1990-05-10',
            gender='MALE',
            mobile_number='9811111111',
            email='history.patient@hms.local',
            address='Mumbai',
            emergency_contact_name='Kin',
            emergency_contact_phone='9822222222',
        )

        # 1. Super Admin creates a new Hospital Admin
        self.client.force_authenticate(user=self.super_admin)
        h_admin_res = self.client.post(
            reverse('user-management-list'),
            {
                'email': 'newhadmin@hms.local',
                'full_name': 'New Hospital Admin',
                'mobile_number': '9810000001',
                'primary_role': 'HOSPITAL_ADMIN',
                'can_manage_receptionists': True,
                'password': 'StrongPassword!123',
            },
            format='json',
        )
        self.assertEqual(h_admin_res.status_code, status.HTTP_201_CREATED)
        new_hadmin = CustomUser.objects.get(email='newhadmin@hms.local')

        # 2. Hospital Admin cannot create another Hospital Admin or Super Admin
        self.client.force_authenticate(user=new_hadmin)
        for blocked_role in ['HOSPITAL_ADMIN', 'SUPER_ADMIN']:
            res = self.client.post(
                reverse('user-management-list'),
                {
                    'email': f'blocked_{blocked_role.lower()}@hms.local',
                    'full_name': 'Blocked Escalation',
                    'mobile_number': '9810000099',
                    'primary_role': blocked_role,
                    'password': 'StrongPassword!123',
                },
                format='json',
            )
            self.assertIn(res.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN])

        # 3. Hospital Admin appoints first HR (auto 5-digit Employee ID)
        hr1_res = self.client.post(
            reverse('hr-management-list'),
            {
                'full_name': 'Anjali HR One',
                'email': 'hr1@hms.local',
                'mobile_number': '9810000002',
                'salutation': "Ma'am",
                'designation': 'Lead HR Manager',
                'joining_date': '2026-01-10',
                'password': 'StrongPassword!123',
            },
            format='json',
        )
        self.assertEqual(hr1_res.status_code, status.HTTP_201_CREATED)
        hr1_data = hr1_res.data['hr_account']
        hr1_emp_id = hr1_data['employee_id']
        self.assertRegex(hr1_emp_id, r'^\d{5}$')
        hr1 = CustomUser.objects.get(pk=hr1_data['id'])
        self.assertEqual(hr1.effective_role, 'HR')

        # 4. HR1 logs in via Employee Portal using 5-digit Employee ID
        self.client.logout()
        hr1_login = self.client.post(
            reverse('accounts-login'),
            {'identifier': hr1_emp_id, 'password': 'StrongPassword!123', 'login_portal': 'EMPLOYEE'},
            format='json',
        )
        self.assertEqual(hr1_login.status_code, status.HTTP_200_OK)
        self.assertEqual(hr1_login.data['user']['effective_role'], 'HR')
        self.assertIsNone(hr1_login.data['user']['motivational_message'])

        # 5. HR1 creates employees (Nurse, Receptionist, Doctor)
        self.client.force_authenticate(user=hr1)
        nurse_res = self.client.post(
            reverse('user-management-list'),
            {
                'full_name': 'Kavita Nurse',
                'email': 'nurse.hr1@hms.local',
                'mobile_number': '9810000003',
                'salutation': "Ma'am",
                'primary_role': None,
                'clinical_role': 'NURSE',
                'designation': 'ICU Nurse',
                'department': str(dept.id),
                'shift': 'MORNING',
                'password': 'StrongPassword!123',
            },
            format='json',
        )
        self.assertEqual(nurse_res.status_code, status.HTTP_201_CREATED)
        self.assertRegex(nurse_res.data['employee_id'], r'^\d{5}$')
        self.assertEqual(nurse_res.data['created_by_employee_id'], hr1_emp_id)

        rec_res = self.client.post(
            reverse('user-management-list'),
            {
                'full_name': 'Aman Frontdesk',
                'email': 'rec.hr1@hms.local',
                'mobile_number': '9810000004',
                'primary_role': 'RECEPTIONIST',
                'clinical_role': 'NONE',
                'designation': 'Admission Receptionist',
                'password': 'StrongPassword!123',
            },
            format='json',
        )
        self.assertEqual(rec_res.status_code, status.HTTP_201_CREATED)
        self.assertRegex(rec_res.data['employee_id'], r'^\d{5}$')

        doc_res = self.client.post(
            '/api/doctors/',
            {
                'user_full_name': 'Dr. Vikram Mehta',
                'user_email': 'doc.hr1@hms.local',
                'user_mobile_number': '9810000005',
                'user_password': 'StrongPassword!123',
                'department': str(dept.id),
                'specialization': 'Cardiology',
                'qualification': 'MBBS, DM',
                'registration_number': 'MED-HR-9001',
                'experience_years': 9,
                'consultation_fee': '900.00',
            },
            format='json',
        )
        self.assertEqual(doc_res.status_code, status.HTTP_201_CREATED)
        self.assertRegex(doc_res.data['employee_id'], r'^\d{5}$')

        # 6. HR1 resets Nurse password and Nurse logs in with new password
        reset_res = self.client.post(
            f"/api/accounts/users/{nurse_res.data['id']}/reset-password/",
            {'new_password': 'NewNursePassword!456'},
            format='json',
        )
        self.assertEqual(reset_res.status_code, status.HTTP_200_OK)

        # HR Dashboard overview works cleanly
        dash_res = self.client.get('/api/dashboards/overview/')
        self.assertEqual(dash_res.status_code, status.HTTP_200_OK)
        self.assertEqual(dash_res.data['role'], 'HR')
        self.assertGreaterEqual(dash_res.data['summary']['active_employees'], 3)

        # 7. HR1 security boundaries: blocked from Admins, HR Mgmt, Settings, Audit Logs, Clinical records
        for blocked_payload in [
            {'email': 'bad_sa@hms.local', 'full_name': 'Bad SA', 'primary_role': 'SUPER_ADMIN', 'password': 'StrongPassword!123'},
            {'email': 'bad_ha@hms.local', 'full_name': 'Bad HA', 'primary_role': 'HOSPITAL_ADMIN', 'password': 'StrongPassword!123'},
            {'email': 'bad_hr@hms.local', 'full_name': 'Bad HR', 'primary_role': None, 'clinical_role': 'HR', 'password': 'StrongPassword!123'},
            {'email': 'bad_pt@hms.local', 'full_name': 'Bad PT', 'primary_role': 'PATIENT', 'password': 'StrongPassword!123'},
        ]:
            blk = self.client.post(reverse('user-management-list'), blocked_payload, format='json')
            self.assertEqual(blk.status_code, status.HTTP_400_BAD_REQUEST)

        self.assertEqual(self.client.get(reverse('hr-management-list')).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(reverse('accounts-hospital-settings')).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(reverse('audit-logs-list')).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.post('/api/medical-records/', {'patient': str(patient_profile.id)}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Nurse logs in with newly reset password
        self.client.logout()
        nurse_login = self.client.post(
            reverse('accounts-login'),
            {'identifier': nurse_res.data['employee_id'], 'password': 'NewNursePassword!456', 'login_portal': 'EMPLOYEE'},
            format='json',
        )
        self.assertEqual(nurse_login.status_code, status.HTTP_200_OK)

        # 8. Hospital Admin replaces HR1 with HR2 (resignation & replacement handover)
        self.client.force_authenticate(user=new_hadmin)
        hr2_res = self.client.post(
            reverse('hr-management-list'),
            {
                'full_name': 'Rohan HR Two',
                'email': 'hr2@hms.local',
                'mobile_number': '9810000006',
                'salutation': 'Sir',
                'designation': 'Senior HR Manager',
                'joining_date': '2026-06-01',
                'password': 'StrongPassword!123',
                'replace_hr_id': str(hr1.id),
                'last_working_date': '2026-05-31',
                'replacement_reason': 'Resignation and formal handover',
            },
            format='json',
        )
        self.assertEqual(hr2_res.status_code, status.HTTP_201_CREATED)
        hr2_emp_id = hr2_res.data['hr_account']['employee_id']
        self.assertRegex(hr2_emp_id, r'^\d{5}$')
        self.assertNotEqual(hr2_emp_id, hr1_emp_id)

        # Verify old HR1 is deactivated and blocked from logging in
        hr1.refresh_from_db()
        self.assertFalse(hr1.is_active)
        self.assertEqual(hr1.employee_id, hr1_emp_id)
        self.assertIsNotNone(hr1.staff_profile.leaving_date)
        self.client.logout()
        old_hr_login = self.client.post(
            reverse('accounts-login'),
            {'identifier': hr1_emp_id, 'password': 'StrongPassword!123', 'login_portal': 'EMPLOYEE'},
            format='json',
        )
        self.assertEqual(old_hr_login.status_code, status.HTTP_403_FORBIDDEN)

        # Verify ALL created employees and patients remain intact & visible to HR2
        hr2 = CustomUser.objects.get(email='hr2@hms.local')
        self.client.force_authenticate(user=hr2)
        list_emps = self.client.get(reverse('user-management-list'))
        self.assertEqual(list_emps.status_code, status.HTTP_200_OK)
        emp_rows = list_emps.data['results'] if isinstance(list_emps.data, dict) else list_emps.data
        emp_emails = {row['email'] for row in emp_rows}
        self.assertIn('nurse.hr1@hms.local', emp_emails)
        self.assertIn('rec.hr1@hms.local', emp_emails)
        self.assertIn('doc.hr1@hms.local', emp_emails)
        self.assertNotIn('superadmin@hms.local', emp_emails)
        self.assertNotIn('newhadmin@hms.local', emp_emails)
        self.assertTrue(DoctorProfile.objects.filter(registration_number='MED-HR-9001', user__is_active=True).exists())
        self.assertTrue(PatientProfile.objects.filter(pk=patient_profile.pk, is_deleted=False).exists())

        # Verify direct deactivation of HR2 by Hospital Admin & Super Admin visibility into replacement history
        self.client.force_authenticate(user=new_hadmin)
        deact_hr2 = self.client.post(f'/api/accounts/hr-management/{hr2.id}/deactivate/', {'reason': 'Tenure end'}, format='json')
        self.assertEqual(deact_hr2.status_code, status.HTTP_200_OK)
        hr2.refresh_from_db()
        self.assertFalse(hr2.is_active)

        # Even after both HR1 and HR2 are inactive, next HR3 NEVER reuses HR1 or HR2 employee IDs
        hr3_res = self.client.post(
            reverse('hr-management-list'),
            {
                'full_name': 'Meera HR Three',
                'email': 'hr3@hms.local',
                'mobile_number': '9810000007',
                'password': 'StrongPassword!123',
            },
            format='json',
        )
        self.assertEqual(hr3_res.status_code, status.HTTP_201_CREATED)
        hr3_emp_id = hr3_res.data['hr_account']['employee_id']
        self.assertNotIn(hr3_emp_id, {hr1_emp_id, hr2_emp_id})

        self.client.force_authenticate(user=self.super_admin)
        hist_res = self.client.get(reverse('hr-management-list'))
        self.assertEqual(hist_res.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(hist_res.data['replacement_history']), 2)
        self.assertTrue(
            HRReplacementHistory.objects.filter(
                previous_hr_employee_id=hr1_emp_id,
                new_hr_employee_id=hr2_emp_id,
                replaced_by=new_hadmin,
            ).exists()
        )

    def test_security_env_safety_salting_hashing_csrf_cookies_and_authorization(self):
        from pathlib import Path
        from rest_framework.test import APIClient

        repo_root = Path(settings.BASE_DIR).parent
        gitignore_text = (repo_root / '.gitignore').read_text(encoding='utf-8')
        self.assertIn('.env', gitignore_text)
        self.assertIn('*.sqlite3', gitignore_text)

        # Password hashing: PBKDF2-SHA256 with unique per-user cryptographic salt
        user_a = CustomUser.objects.create_user(
            email='salttest_a@hms.local',
            password='StrongPassword!123',
            full_name='Salt User A',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        user_b = CustomUser.objects.create_user(
            email='salttest_b@hms.local',
            password='StrongPassword!123',
            full_name='Salt User B',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.assertTrue(user_a.password.startswith('pbkdf2_sha256$'))
        self.assertTrue(user_b.password.startswith('pbkdf2_sha256$'))
        self.assertNotEqual(user_a.password, user_b.password)

        # Unauthenticated access rejected on protected endpoints
        for protected_url in (
            reverse('accounts-me'),
            '/api/patients/',
            '/api/dashboards/overview/',
            '/api/medical-records/',
            '/api/billing/invoices/',
            '/api/laboratory/requests/',
            reverse('audit-logs-list'),
        ):
            self.assertIn(
                self.client.get(protected_url).status_code,
                (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
            )

        # Session cookies & CSRF protection using APIClient(enforce_csrf_checks=True)
        csrf_client = APIClient(enforce_csrf_checks=True)
        csrf_resp = csrf_client.get(reverse('accounts-csrf'))
        self.assertEqual(csrf_resp.status_code, status.HTTP_200_OK)
        csrftoken = csrf_resp.cookies['csrftoken'].value

        # Valid login issues HttpOnly, SameSite=Lax, browser-close sessionid + no-store header
        ok_login = csrf_client.post(
            reverse('accounts-login'),
            {'identifier': 'patient1@hms.local', 'password': 'StrongPassword!123', 'login_portal': 'PATIENT'},
            format='json',
            HTTP_X_CSRFTOKEN=csrftoken,
        )
        self.assertEqual(ok_login.status_code, status.HTTP_200_OK)
        self.assertIn('no-store', ok_login['Cache-Control'])
        sess_cookie = ok_login.cookies[settings.SESSION_COOKIE_NAME]
        self.assertTrue(sess_cookie['httponly'])
        self.assertEqual(sess_cookie['samesite'], 'Lax')
        self.assertEqual(sess_cookie['expires'], '')  # Browser-close session cookie
        csrf_after_login = csrf_client.cookies['csrftoken'].value

        # Authenticated unsafe request WITHOUT X-CSRFToken MUST be rejected with 403 Forbidden
        no_csrf_patch = csrf_client.patch(
            reverse('accounts-me'),
            {'full_name': 'CSRF Tamper Attempt'},
            format='json',
        )
        self.assertEqual(no_csrf_patch.status_code, status.HTTP_403_FORBIDDEN)

        no_csrf_logout = csrf_client.post(reverse('accounts-logout'), {}, format='json')
        self.assertEqual(no_csrf_logout.status_code, status.HTTP_403_FORBIDDEN)

        # Logout with valid X-CSRFToken invalidates server session and clears cookies
        logout_res = csrf_client.post(
            reverse('accounts-logout'),
            {},
            format='json',
            HTTP_X_CSRFTOKEN=csrf_after_login,
        )
        self.assertEqual(logout_res.status_code, status.HTTP_200_OK)
        self.assertIn('no-store', logout_res['Cache-Control'])
        self.assertEqual(logout_res.cookies[settings.SESSION_COOKIE_NAME].value, '')
        self.assertIn(
            csrf_client.get(reverse('accounts-me')).status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_hardened_headers_ip_spoof_resistance_inactive_revocation_svg_and_otp_limits(self):
        from django.core.exceptions import ValidationError as DjangoValidationError
        from django.core.files.uploadedfile import SimpleUploadedFile
        from rest_framework.test import APIClient
        from accounts.utils import validate_uploaded_file

        # 1. Strict HTTP security headers on API responses
        public_res = self.client.get(reverse('accounts-public-config'))
        self.assertEqual(public_res.status_code, status.HTTP_200_OK)
        self.assertEqual(public_res['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(public_res['X-Frame-Options'], 'DENY')
        self.assertEqual(public_res['Referrer-Policy'], 'strict-origin-when-cross-origin')
        self.assertEqual(public_res['Cross-Origin-Opener-Policy'], 'same-origin')
        self.assertEqual(public_res['X-Permitted-Cross-Domain-Policies'], 'none')
        self.assertIn("default-src 'none'", public_res['Content-Security-Policy'])
        self.assertIn('camera=()', public_res['Permissions-Policy'])

        # 2. SVG upload rejection (Stored XSS prevention) & empty file rejection
        svg_payload = SimpleUploadedFile('logo.svg', b'<svg><script>alert(1)</script></svg>', content_type='image/svg+xml')
        with self.assertRaises(DjangoValidationError):
            validate_uploaded_file(svg_payload, settings.ALLOWED_LOGO_EXTENSIONS)
        empty_png = SimpleUploadedFile('empty.png', b'', content_type='image/png')
        with self.assertRaises(DjangoValidationError):
            validate_uploaded_file(empty_png, settings.ALLOWED_LOGO_EXTENSIONS)

        # 3. X-Forwarded-For spoofing cannot bypass rate limits when TRUST_X_FORWARDED_FOR is False
        spoof_client = APIClient()
        for idx in range(5):
            r = spoof_client.post(
                reverse('accounts-login'),
                {'identifier': self.patient.email, 'password': 'WrongPassword!'},
                format='json',
                HTTP_X_FORWARDED_FOR=f'203.0.113.{idx + 10}',
            )
        self.assertEqual(r.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        # 4. OTP request and password reset endpoints enforce rate limiting (429)
        for idx in range(settings.OTP_RATE_LIMIT_ATTEMPTS):
            otp_req = spoof_client.post(
                reverse('accounts-otp-request'),
                {'identifier': 'unknown_rate@hms.local', 'purpose': 'LOGIN'},
                format='json',
            )
        self.assertEqual(otp_req.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        for idx in range(settings.OTP_RATE_LIMIT_ATTEMPTS):
            pwr_req = spoof_client.post(
                reverse('accounts-password-reset-request'),
                {'email': 'unknown_pwreset@hms.local'},
                format='json',
            )
        self.assertEqual(pwr_req.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        # 5. Deactivating an account immediately revokes active authenticated session cookies
        deact_user = CustomUser.objects.create_user(
            email='deact_session@hms.local',
            password='StrongPassword!123',
            full_name='Deactivate Test Patient',
            primary_role=CustomUser.PrimaryRole.PATIENT,
            is_verified=True,
        )
        sess_client = APIClient()
        login_res = sess_client.post(
            reverse('accounts-login'),
            {'identifier': 'deact_session@hms.local', 'password': 'StrongPassword!123', 'login_portal': 'PATIENT'},
            format='json',
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertEqual(sess_client.get(reverse('accounts-me')).status_code, status.HTTP_200_OK)

        deact_user.is_active = False
        deact_user.save(update_fields=['is_active', 'updated_at'])
        revoked_res = sess_client.get(reverse('accounts-me'))
        self.assertIn(revoked_res.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_csrf_token_payload_and_seed_if_empty_initializes_six_doctors(self):
        from io import StringIO
        from django.core.management import call_command
        from departments.models import Department
        from doctors.models import DoctorProfile

        csrf_res = self.client.get(reverse('accounts-csrf'))
        self.assertEqual(csrf_res.status_code, status.HTTP_200_OK)
        self.assertTrue(csrf_res.data.get('csrfToken'))

        self.assertEqual(DoctorProfile.objects.count(), 0)
        first_out = StringIO()
        call_command('seed_hospital_data', '--if-empty', stdout=first_out)
        self.assertEqual(DoctorProfile.objects.count(), 6)
        self.assertEqual(Department.objects.count(), 7)

        docs_res = self.client.get('/api/doctors/')
        self.assertEqual(docs_res.status_code, status.HTTP_200_OK)
        self.assertEqual(docs_res.data['count'], 6)

        second_out = StringIO()
        call_command('seed_hospital_data', '--if-empty', stdout=second_out)
        self.assertIn('skipping seed', second_out.getvalue().lower())
        self.assertEqual(DoctorProfile.objects.count(), 6)






