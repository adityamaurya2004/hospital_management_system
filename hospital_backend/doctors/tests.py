"""Tests for departments, doctor profiles, availability, and schedule slots."""

from datetime import date, time, timedelta
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from departments.models import Department
from doctors.models import DoctorLeave, DoctorProfile, DoctorSchedule


class DepartmentsAndDoctorsTests(APITestCase):
    def setUp(self):
        self.super_admin = CustomUser.objects.create_superuser(
            email='sa@hms.local',
            password='StrongPassword!123',
            full_name='Super Admin',
        )
        self.hospital_admin = CustomUser.objects.create_user(
            email='ha@hms.local',
            password='StrongPassword!123',
            full_name='Hospital Admin',
            primary_role=CustomUser.PrimaryRole.HOSPITAL_ADMIN,
        )
        self.receptionist = CustomUser.objects.create_user(
            email='rec@hms.local',
            password='StrongPassword!123',
            full_name='Receptionist',
            primary_role=CustomUser.PrimaryRole.RECEPTIONIST,
        )
        self.patient = CustomUser.objects.create_user(
            email='pat@hms.local',
            password='StrongPassword!123',
            full_name='Patient User',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.doctor_user = CustomUser.objects.create_user(
            email='dr.meera@hms.local',
            password='StrongPassword!123',
            full_name='Meera Nair',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.DOCTOR,
        )
        self.cardiology = Department.objects.create(name='Cardiology', code='CARD', floor='2nd Floor')
        self.doctor = DoctorProfile.objects.create(
            user=self.doctor_user,
            department=self.cardiology,
            specialization='Interventional Cardiology',
            registration_number='MCI-12345',
            consultation_fee='800.00',
        )

    def test_department_permissions(self):
        url = reverse('departments-list')
        # Patient & Receptionist cannot create departments
        for user in (self.patient, self.receptionist):
            self.client.force_authenticate(user=user)
            resp = self.client.post(url, {'name': 'Neurology', 'code': 'NEUR'}, format='json')
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # Hospital Admin can create departments
        self.client.force_authenticate(user=self.hospital_admin)
        resp = self.client.post(url, {'name': 'Neurology', 'code': 'neur'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['code'], 'NEUR')

    def test_doctor_schedule_slots_and_leave(self):
        # Find next Monday
        today = date.today()
        next_monday = today + timedelta(days=(7 - today.weekday()) or 7)

        self.client.force_authenticate(user=self.hospital_admin)
        sched_resp = self.client.post(
            reverse('doctor-schedules-list'),
            {
                'doctor': str(self.doctor.id),
                'day_of_week': next_monday.weekday(),
                'start_time': '09:00',
                'end_time': '10:00',
                'slot_duration_minutes': 30,
                'max_patients_per_slot': 1,
            },
            format='json',
        )
        self.assertEqual(sched_resp.status_code, status.HTTP_201_CREATED)

        slots_url = reverse('doctors-available-slots', kwargs={'pk': self.doctor.id})
        resp = self.client.get(f'{slots_url}?date={next_monday.isoformat()}')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data['slots']), 2)
        self.assertEqual(resp.data['slots'][0]['start_time'], '09:00')
        self.assertEqual(resp.data['slots'][1]['start_time'], '09:30')

        # Doctor marks leave for that date -> slots become empty
        self.client.force_authenticate(user=self.doctor_user)
        leave_resp = self.client.post(
            reverse('doctor-leaves-list'),
            {'doctor': str(self.doctor.id), 'leave_date': next_monday.isoformat(), 'reason': 'CME Conference'},
            format='json',
        )
        self.assertEqual(leave_resp.status_code, status.HTTP_201_CREATED)

        resp = self.client.get(f'{slots_url}?date={next_monday.isoformat()}')
        self.assertEqual(resp.data['slots'], [])
