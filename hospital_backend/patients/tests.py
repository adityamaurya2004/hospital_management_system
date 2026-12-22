"""Tests for patient self-registration, duplicate detection, search, and privacy isolation."""

import re
from datetime import date, timedelta
from unittest.mock import patch
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser, OTPVerification
from notifications.models import EmailNotification
from notifications.services import enqueue_email
from .models import PatientProfile


@override_settings(
    MAILERS={'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}},
    EMAIL_ASYNC=False,
)
class PatientsModuleTests(APITestCase):
    def setUp(self):
        self.receptionist = CustomUser.objects.create_user(
            email='rec@hms.local',
            password='StrongPassword!123',
            full_name='Front Desk',
            primary_role=CustomUser.PrimaryRole.RECEPTIONIST,
        )

    def test_self_registration_duplicate_prevention_and_isolation(self):
        mail.outbox.clear()
        reg_url = reverse('patient-self-register')
        # Mobile number longer than 10 digits must be rejected
        too_long = self.client.post(
            reg_url,
            {
                'full_name': 'Long Number Test',
                'date_of_birth': '1994-05-12',
                'gender': 'FEMALE',
                'mobile_number': '98765432101',
                'email': 'longnum@example.com',
                'password': 'StrongPassword!123',
                'address': '42 Residency Road',
                'emergency_contact_name': 'Vikram',
                'emergency_contact_phone': '9876543211',
            },
            format='json',
        )
        self.assertEqual(too_long.status_code, status.HTTP_400_BAD_REQUEST)

        payload = {
            'full_name': 'Ananya Sharma',
            'date_of_birth': '1994-05-12',
            'gender': 'FEMALE',
            'mobile_number': '98765 43210',
            'email': 'ananya@example.com',
            'password': 'StrongPassword!123',
            'address': '42 Residency Road',
            'city': 'Bengaluru',
            'emergency_contact_name': 'Vikram Sharma',
            'emergency_contact_phone': '9876543211',
            'blood_group': 'O+',
        }
        resp = self.client.post(reg_url, payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        uhid = resp.data['uhid']
        self.assertTrue(uhid.startswith('HMS-'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(uhid, mail.outbox[0].body)
        self.assertEqual(mail.outbox[0].to, ['ananya@example.com'])

        # Duplicate registration with same mobile or email must be rejected
        dup_resp = self.client.post(reg_url, payload, format='json')
        self.assertEqual(dup_resp.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(dup_resp.data['existing_account'])

        # Register a second patient via Receptionist
        self.client.force_authenticate(user=self.receptionist)
        resp2 = self.client.post(
            reverse('patients-list'),
            {
                'full_name': 'Karan Verma',
                'date_of_birth': '1988-11-20',
                'gender': 'MALE',
                'mobile_number': '9111222333',
                'email': 'karan@example.com',
                'address': '10 MG Road',
                'emergency_contact_name': 'Neha Verma',
                'emergency_contact_phone': '9111222334',
            },
            format='json',
        )
        self.assertEqual(resp2.status_code, status.HTTP_201_CREATED)
        patient2_id = resp2.data['id']

        # Receptionist search by UHID & mobile works
        search_resp = self.client.get(f"{reverse('patients-list')}?search={uhid}")
        self.assertEqual(search_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(search_resp.data['count'], 1)

        # Patient 1 CANNOT view Patient 2 by changing ID in URL
        patient1 = PatientProfile.objects.get(uhid=uhid)
        self.client.force_authenticate(user=patient1.user)
        other_resp = self.client.get(reverse('patients-detail', kwargs={'pk': patient2_id}))
        self.assertEqual(other_resp.status_code, status.HTTP_404_NOT_FOUND)

        list_resp = self.client.get(reverse('patients-list'))
        self.assertEqual(list_resp.data['count'], 1)
        self.assertEqual(list_resp.data['results'][0]['uhid'], uhid)

        # Patient cannot register new patient via staff endpoint
        self.assertEqual(
            self.client.post(reverse('patients-list'), {'full_name': 'Hack'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Cross-patient email protection guard
        with self.assertRaises(ValueError):
            enqueue_email(
                recipient_email='karan@example.com',
                recipient_name='Ananya Sharma',
                patient=patient1,
                event_type=EmailNotification.EventType.LAB_REPORT_READY,
                subject='Wrong Target',
                heading='Test',
                intro='Test',
            )

    def test_self_registration_sends_6_digit_email_otp_and_verifies_account(self):
        mail.outbox.clear()
        reg_url = reverse('patient-self-register')
        resp = self.client.post(
            reg_url,
            {
                'full_name': 'Kaushal OTP Patient',
                'date_of_birth': '1997-04-14',
                'gender': 'MALE',
                'mobile_number': '9812345678',
                'email': 'otp.patient@example.com',
                'password': 'StrongPassword!123',
                'address': '15 MG Road',
                'emergency_contact_name': 'Parent',
                'emergency_contact_phone': '9812345679',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data['verification_required'])
        self.assertTrue(resp.data['otp_email_sent'])
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['otp.patient@example.com'])

        otp_match = re.search(r'Email Verification OTP \(6 Digits\):\s*(\d{6})', mail.outbox[0].body)
        self.assertIsNotNone(otp_match, f'Missing 6-digit OTP in email body: {mail.outbox[0].body}')
        otp_code = otp_match.group(1)

        user = CustomUser.objects.get(email='otp.patient@example.com')
        self.assertFalse(user.is_verified)

        otp_row = OTPVerification.objects.get(user=user, purpose=OTPVerification.Purpose.VERIFY_ACCOUNT)
        self.assertTrue(len(otp_row.code_salt) >= 16)
        self.assertNotIn(otp_code, otp_row.code_hash)

        # Verify with the 6-digit OTP -> verifies user and deletes OTP row automatically
        verify_resp = self.client.post(
            reverse('accounts-otp-verify'),
            {'identifier': 'otp.patient@example.com', 'code': otp_code, 'purpose': 'VERIFY_ACCOUNT'},
            format='json',
        )
        self.assertEqual(verify_resp.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertTrue(user.is_verified)
        self.assertEqual(OTPVerification.objects.filter(user=user).count(), 0)

    def test_hospital_admin_and_super_admin_can_delete_patients_with_guards(self):
        from accounts.models import AuditLog
        from departments.models import Department
        from doctors.models import DoctorProfile
        from wards.models import Bed, Room, RoomCategory, Ward

        hospital_admin = CustomUser.objects.create_user(
            email='hadmin.del@hms.local',
            password='StrongPassword!123',
            full_name='Hospital Admin',
            primary_role=CustomUser.PrimaryRole.HOSPITAL_ADMIN,
            is_verified=True,
        )
        super_admin = CustomUser.objects.create_superuser(
            email='sadmin.del@hms.local',
            password='StrongPassword!123',
            full_name='Super Admin',
        )
        hr_user = CustomUser.objects.create_user(
            email='hr.del@hms.local',
            password='StrongPassword!123',
            full_name='HR Manager',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.HR,
            is_verified=True,
        )

        def _make_patient(idx):
            u = CustomUser.objects.create_user(
                email=f'delp{idx}@example.com',
                password='StrongPassword!123',
                full_name=f'Delete Target {idx}',
                mobile_number=f'970000000{idx}',
                primary_role=CustomUser.PrimaryRole.PATIENT,
                is_verified=True,
            )
            return PatientProfile.objects.create(
                user=u,
                full_name=f'Delete Target {idx}',
                date_of_birth='1993-03-03',
                gender='OTHER',
                mobile_number=f'970000000{idx}',
                email=f'delp{idx}@example.com',
                address='City Road',
                emergency_contact_name='Guardian',
                emergency_contact_phone=f'971000000{idx}',
            )

        p1 = _make_patient(1)
        p2 = _make_patient(2)
        p3 = _make_patient(3)

        # Unauthorized roles (Receptionist, HR, Patient) CANNOT delete patients
        for actor in (self.receptionist, hr_user, p1.user):
            self.client.force_authenticate(user=actor)
            res = self.client.delete(reverse('patients-detail', kwargs={'pk': p1.id}))
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # Actively admitted patient CANNOT be deleted before discharge
        dept = Department.objects.create(name='Medicine', code='MEDDEL')
        doc_user = CustomUser.objects.create_user(
            email='doc.del@hms.local',
            password='StrongPassword!123',
            full_name='Doc Guard',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.DOCTOR,
        )
        doc = DoctorProfile.objects.create(
            user=doc_user,
            department=dept,
            specialization='General Medicine',
            registration_number='MCI-DEL-1',
        )
        cat = RoomCategory.objects.create(name='General', daily_room_charge='1000.00', daily_bed_charge='200.00')
        ward = Ward.objects.create(name='Ward Del', code='WDEL', department=dept)
        room = Room.objects.create(ward=ward, category=cat, room_number='D101', room_type='General')
        bed = Bed.objects.create(room=room, bed_number='B1')
        self.client.force_authenticate(user=self.receptionist)
        adm = self.client.post(
            reverse('admissions-list'),
            {
                'patient': str(p3.id),
                'department': str(dept.id),
                'attending_doctor': str(doc.id),
                'ward': str(ward.id),
                'room': str(room.id),
                'bed': str(bed.id),
                'admission_reason': 'Observation',
            },
            format='json',
        )
        self.assertEqual(adm.status_code, status.HTTP_201_CREATED)

        self.client.force_authenticate(user=hospital_admin)
        admitted_del = self.client.delete(reverse('patients-detail', kwargs={'pk': p3.id}))
        self.assertEqual(admitted_del.status_code, status.HTTP_400_BAD_REQUEST)

        # Hospital Admin CAN delete non-admitted patient permanently from database
        p1_id, p1_user_id, p1_uhid, p1_email = p1.id, p1.user_id, p1.uhid, p1.email
        p2_id, p2_user_id = p2.id, p2.user_id

        del1 = self.client.delete(reverse('patients-detail', kwargs={'pk': p1_id}))
        self.assertEqual(del1.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(PatientProfile.objects.filter(pk=p1_id).exists())
        self.assertFalse(CustomUser.objects.filter(pk=p1_user_id).exists())
        self.assertTrue(
            AuditLog.objects.filter(
                action='PATIENT_DELETED_BY_ADMIN',
                patient_uhid=p1_uhid,
                actor=hospital_admin,
            ).exists()
        )
        self.assertEqual(
            self.client.get(reverse('patients-detail', kwargs={'pk': p1_id})).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Deleted patient cannot log in anymore
        self.client.logout()
        login_res = self.client.post(
            reverse('accounts-login'),
            {'identifier': p1_email, 'password': 'StrongPassword!123', 'login_portal': 'PATIENT'},
            format='json',
        )
        self.assertEqual(login_res.status_code, status.HTTP_401_UNAUTHORIZED)

        # Super Admin CAN also delete non-admitted patient permanently from database
        self.client.force_authenticate(user=super_admin)
        del2 = self.client.delete(reverse('patients-detail', kwargs={'pk': p2_id}))
        self.assertEqual(del2.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(PatientProfile.objects.filter(pk=p2_id).exists())
        self.assertFalse(CustomUser.objects.filter(pk=p2_user_id).exists())

    def test_patient_dob_cannot_be_in_future_and_tracks_current_date(self):
        # 1. Self-registration rejects future DOB and allows current date
        with patch('patients.serializers.timezone.localdate', return_value=date(2026, 12, 19)), \
             patch('patients.models.timezone.localdate', return_value=date(2026, 12, 19)):
            bad_self = self.client.post(
                reverse('patient-self-register'),
                {
                    'full_name': 'Future Self',
                    'date_of_birth': '2026-12-20',
                    'gender': 'MALE',
                    'mobile_number': '9333300001',
                    'email': 'futureself@hms.local',
                    'password': 'StrongPassword!123',
                    'address': 'Test Lane',
                    'emergency_contact_name': 'Kin',
                    'emergency_contact_phone': '9333300002',
                },
                format='json',
            )
            self.assertEqual(bad_self.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn('date_of_birth', bad_self.data)

            ok_self = self.client.post(
                reverse('patient-self-register'),
                {
                    'full_name': 'Today Newborn',
                    'date_of_birth': '2026-12-19',
                    'gender': 'FEMALE',
                    'mobile_number': '9333300003',
                    'email': 'todaynewborn@hms.local',
                    'password': 'StrongPassword!123',
                    'address': 'Test Lane',
                    'emergency_contact_name': 'Kin',
                    'emergency_contact_phone': '9333300004',
                },
                format='json',
            )
            self.assertEqual(ok_self.status_code, status.HTTP_201_CREATED)

        # 2. Next day (20th): 20th is allowed while 21st is blocked
        self.client.force_authenticate(user=self.receptionist)
        with patch('patients.serializers.timezone.localdate', return_value=date(2026, 12, 20)), \
             patch('patients.models.timezone.localdate', return_value=date(2026, 12, 20)):
            bad_21 = self.client.post(
                reverse('patients-list'),
                {
                    'full_name': 'Tomorrow 21',
                    'date_of_birth': '2026-12-21',
                    'gender': 'MALE',
                    'mobile_number': '9333300005',
                    'email': 'tomorrow21@hms.local',
                    'address': 'Desk St',
                    'emergency_contact_name': 'Kin',
                    'emergency_contact_phone': '9333300006',
                },
                format='json',
            )
            self.assertEqual(bad_21.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn('date_of_birth', bad_21.data)

            ok_20 = self.client.post(
                reverse('patients-list'),
                {
                    'full_name': 'Allowed 20',
                    'date_of_birth': '2026-12-20',
                    'gender': 'MALE',
                    'mobile_number': '9333300007',
                    'email': 'allowed20@hms.local',
                    'address': 'Desk St',
                    'emergency_contact_name': 'Kin',
                    'emergency_contact_phone': '9333300008',
                },
                format='json',
            )
            self.assertEqual(ok_20.status_code, status.HTTP_201_CREATED)

        # 3. Day after (21st): 21st is allowed and direct model validation rejects 22nd
        with patch('patients.serializers.timezone.localdate', return_value=date(2026, 12, 21)), \
             patch('patients.models.timezone.localdate', return_value=date(2026, 12, 21)):
            ok_21 = self.client.post(
                reverse('patients-list'),
                {
                    'full_name': 'Allowed 21',
                    'date_of_birth': '2026-12-21',
                    'gender': 'FEMALE',
                    'mobile_number': '9333300009',
                    'email': 'allowed21@hms.local',
                    'address': 'Desk St',
                    'emergency_contact_name': 'Kin',
                    'emergency_contact_phone': '9333300010',
                },
                format='json',
            )
            self.assertEqual(ok_21.status_code, status.HTTP_201_CREATED)

            u_extra = CustomUser.objects.create_user(
                email='modelcheck@hms.local',
                password='StrongPassword!123',
                full_name='Model Check',
                primary_role=CustomUser.PrimaryRole.PATIENT,
            )
            with self.assertRaises(ValidationError):
                PatientProfile.objects.create(
                    user=u_extra,
                    full_name='Future Model',
                    date_of_birth=date(2026, 12, 21) + timedelta(days=1),
                    gender=PatientProfile.Gender.OTHER,
                    mobile_number='9333300011',
                    email='modelcheck@hms.local',
                    address='Desk St',
                    emergency_contact_name='Kin',
                    emergency_contact_phone='9333300012',
                )
