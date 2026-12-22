"""Tests for staff visibility and ward/room/bed allocation rules."""

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from departments.models import Department
from staff.models import StaffProfile
from wards.models import Bed, Room, RoomCategory, Ward


class StaffAndWardsTests(APITestCase):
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
            full_name='Reception Desk',
            primary_role=CustomUser.PrimaryRole.RECEPTIONIST,
        )
        self.patient = CustomUser.objects.create_user(
            email='pat@hms.local',
            password='StrongPassword!123',
            full_name='Patient User',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.dept = Department.objects.create(name='General Medicine', code='GMED')
        self.cat = RoomCategory.objects.create(name='ICU', daily_room_charge='4000.00', daily_bed_charge='1500.00')
        self.ward = Ward.objects.create(name='ICU Ward A', code='ICUA', department=self.dept, floor='3rd Floor')
        self.room = Room.objects.create(ward=self.ward, category=self.cat, room_number='301', room_type='ICU Bay')
        self.bed = Bed.objects.create(room=self.room, bed_number='B1')

        StaffProfile.objects.create(
            user=self.receptionist,
            staff_category=StaffProfile.Category.RECEPTIONIST,
            department=self.dept,
            designation='Senior Front Desk Officer',
        )

    def test_patient_cannot_access_staff_or_wards(self):
        self.client.force_authenticate(user=self.patient)
        self.assertEqual(self.client.get(reverse('staff-list')).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(reverse('beds-list')).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(reverse('wards-availability-summary')).status_code, status.HTTP_403_FORBIDDEN)

    def test_receptionist_can_view_beds_and_reserve_free_bed(self):
        self.client.force_authenticate(user=self.receptionist)
        resp = self.client.get(reverse('beds-list'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['results'][0]['bed_identifier'], 'ICUA-301-B1')

        # Receptionist cannot create wards/rooms
        self.assertEqual(
            self.client.post(reverse('wards-list'), {'name': 'New', 'code': 'NEW', 'department': str(self.dept.id)}).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Receptionist can reserve an available bed, but cannot manually mark OCCUPIED
        set_status_url = reverse('beds-set-status', kwargs={'pk': self.bed.id})
        self.assertEqual(self.client.post(set_status_url, {'status': 'OCCUPIED'}, format='json').status_code, status.HTTP_400_BAD_REQUEST)
        resp = self.client.post(set_status_url, {'status': 'RESERVED'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.bed.refresh_from_db()
        self.room.refresh_from_db()
        self.assertEqual(self.bed.status, 'RESERVED')
        self.assertEqual(self.room.status, 'RESERVED')

        # Summary route works
        sum_resp = self.client.get(reverse('wards-availability-summary'))
        self.assertEqual(sum_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(sum_resp.data['totals']['reserved'], 1)
