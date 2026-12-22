"""Tests for appointment booking, slot limits, confirmation, policy cancellation, and rescheduling."""

from datetime import date, datetime, time, timedelta
from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from departments.models import Department
from doctors.models import DoctorProfile, DoctorSchedule
from patients.models import PatientProfile


@override_settings(
    MAILERS={'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}},
    EMAIL_ASYNC=False,
)
class AppointmentsModuleTests(APITestCase):
    def setUp(self):
        self.receptionist = CustomUser.objects.create_user(
            email='rec@hms.local',
            password='StrongPassword!123',
            full_name='Receptionist',
            primary_role=CustomUser.PrimaryRole.RECEPTIONIST,
        )
        self.doc_user = CustomUser.objects.create_user(
            email='doc@hms.local',
            password='StrongPassword!123',
            full_name='Dr. Priya Nair',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.DOCTOR,
        )
        self.dept = Department.objects.create(name='Pediatrics', code='PED')
        self.doctor = DoctorProfile.objects.create(
            user=self.doc_user,
            department=self.dept,
            specialization='Pediatrics',
            registration_number='MCI-8811',
            consultation_fee='600.00',
        )
        self.target_date = timezone.localdate() + timedelta(days=3)
        DoctorSchedule.objects.create(
            doctor=self.doctor,
            day_of_week=self.target_date.weekday(),
            start_time=time(10, 0),
            end_time=time(11, 0),
            slot_duration_minutes=30,
            max_patients_per_slot=1,
        )

        p1_user = CustomUser.objects.create_user(
            email='p1@example.com',
            password='StrongPassword!123',
            full_name='Patient One',
            mobile_number='9700000001',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.patient1 = PatientProfile.objects.create(
            user=p1_user,
            full_name='Patient One',
            date_of_birth='2015-05-01',
            gender='MALE',
            mobile_number='9700000001',
            email='p1@example.com',
            address='Addr 1',
            emergency_contact_name='Parent 1',
            emergency_contact_phone='9700000011',
        )
        p2_user = CustomUser.objects.create_user(
            email='p2@example.com',
            password='StrongPassword!123',
            full_name='Patient Two',
            mobile_number='9700000002',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.patient2 = PatientProfile.objects.create(
            user=p2_user,
            full_name='Patient Two',
            date_of_birth='2014-05-01',
            gender='FEMALE',
            mobile_number='9700000002',
            email='p2@example.com',
            address='Addr 2',
            emergency_contact_name='Parent 2',
            emergency_contact_phone='9700000022',
        )

    def test_patient_booking_confirm_reschedule_cancel_and_isolation(self):
        mail.outbox.clear()
        self.client.force_authenticate(user=self.patient1.user)
        url = reverse('appointments-list')

        resp = self.client.post(
            url,
            {
                'department': str(self.dept.id),
                'doctor': str(self.doctor.id),
                'appointment_date': self.target_date.isoformat(),
                'start_time': '10:00',
                'reason': 'Routine pediatric checkup',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['status'], 'PENDING')
        appt_id = resp.data['id']
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['p1@example.com'])

        # Patient 2 cannot book the already-taken slot (max_patients_per_slot=1) or view Patient 1's appointment
        self.client.force_authenticate(user=self.patient2.user)
        self.assertEqual(
            self.client.get(reverse('appointments-detail', kwargs={'pk': appt_id})).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        resp_full = self.client.post(
            url,
            {
                'department': str(self.dept.id),
                'doctor': str(self.doctor.id),
                'appointment_date': self.target_date.isoformat(),
                'start_time': '10:00',
            },
            format='json',
        )
        self.assertEqual(resp_full.status_code, status.HTTP_400_BAD_REQUEST)

        # Patient cannot self-confirm appointment
        self.client.force_authenticate(user=self.patient1.user)
        self.assertEqual(
            self.client.post(reverse('appointments-confirm', kwargs={'pk': appt_id})).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Receptionist confirms appointment
        mail.outbox.clear()
        self.client.force_authenticate(user=self.receptionist)
        conf_resp = self.client.post(reverse('appointments-confirm', kwargs={'pk': appt_id}))
        self.assertEqual(conf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(conf_resp.data['status'], 'CONFIRMED')
        self.assertEqual(len(mail.outbox), 1)

        # Patient reschedules to 10:30 slot
        self.client.force_authenticate(user=self.patient1.user)
        resched_resp = self.client.post(
            reverse('appointments-reschedule', kwargs={'pk': appt_id}),
            {'appointment_date': self.target_date.isoformat(), 'start_time': '10:30'},
            format='json',
        )
        self.assertEqual(resched_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resched_resp.data['start_time'], '10:30:00')

        # Patient cancels appointment
        cancel_resp = self.client.post(
            reverse('appointments-cancel', kwargs={'pk': appt_id}),
            {'cancellation_reason': 'Rescheduling next week'},
            format='json',
        )
        self.assertEqual(cancel_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_resp.data['status'], 'CANCELLED')

    def test_appointment_reminder_management_command(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        DoctorSchedule.objects.get_or_create(
            doctor=self.doctor,
            day_of_week=tomorrow.weekday(),
            start_time=time(14, 0),
            defaults={'end_time': time(15, 0), 'slot_duration_minutes': 30},
        )
        self.client.force_authenticate(user=self.receptionist)
        resp = self.client.post(
            reverse('appointments-list'),
            {
                'patient': str(self.patient1.id),
                'department': str(self.dept.id),
                'doctor': str(self.doctor.id),
                'appointment_date': tomorrow.isoformat(),
                'start_time': '14:00',
                'auto_confirm': True,
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        mail.outbox.clear()
        call_command('send_appointment_reminders')
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Reminder', mail.outbox[0].subject)
