"""Tests for transactional admission, double-bed protection, discharge, and PDF generation."""

from datetime import timedelta
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser, HospitalSettings
from departments.models import Department
from doctors.models import DoctorProfile
from patients.models import PatientProfile
from wards.models import Bed, Room, RoomBedStatus, RoomCategory, Ward


@override_settings(
    MAILERS={'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}},
    EMAIL_ASYNC=False,
)
class AdmissionsModuleTests(APITestCase):
    def setUp(self):
        self.receptionist = CustomUser.objects.create_user(
            email='rec@hms.local',
            password='StrongPassword!123',
            full_name='Desk Receptionist',
            primary_role=CustomUser.PrimaryRole.RECEPTIONIST,
        )
        self.doc_user = CustomUser.objects.create_user(
            email='doc@hms.local',
            password='StrongPassword!123',
            full_name='Arjun Rao',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.DOCTOR,
        )
        self.dept = Department.objects.create(name='Surgery', code='SURG')
        self.doctor = DoctorProfile.objects.create(
            user=self.doc_user,
            department=self.dept,
            specialization='General Surgery',
            registration_number='MCI-7788',
        )
        self.cat = RoomCategory.objects.create(name='Private', daily_room_charge='2500.00', daily_bed_charge='500.00')
        self.ward = Ward.objects.create(name='Surgical Ward', code='SURGW', department=self.dept)
        self.room = Room.objects.create(ward=self.ward, category=self.cat, room_number='101', room_type='Private Single')
        self.bed = Bed.objects.create(room=self.room, bed_number='B1')

        p1_user = CustomUser.objects.create_user(
            email='p1@example.com',
            password='StrongPassword!123',
            full_name='Patient One',
            mobile_number='9800000001',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.patient1 = PatientProfile.objects.create(
            user=p1_user,
            full_name='Patient One',
            date_of_birth='1990-01-01',
            gender='MALE',
            mobile_number='9800000001',
            email='p1@example.com',
            address='Address 1',
            emergency_contact_name='EC 1',
            emergency_contact_phone='9800000011',
        )
        p2_user = CustomUser.objects.create_user(
            email='p2@example.com',
            password='StrongPassword!123',
            full_name='Patient Two',
            mobile_number='9800000002',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.patient2 = PatientProfile.objects.create(
            user=p2_user,
            full_name='Patient Two',
            date_of_birth='1992-02-02',
            gender='FEMALE',
            mobile_number='9800000002',
            email='p2@example.com',
            address='Address 2',
            emergency_contact_name='EC 2',
            emergency_contact_phone='9800000022',
        )

    def test_admission_double_bed_protection_and_discharge_flow(self):
        mail.outbox.clear()
        self.client.force_authenticate(user=self.receptionist)
        admit_url = reverse('admissions-list')

        payload = {
            'patient': str(self.patient1.id),
            'department': str(self.dept.id),
            'attending_doctor': str(self.doctor.id),
            'ward': str(self.ward.id),
            'room': str(self.room.id),
            'bed': str(self.bed.id),
            'admission_reason': 'Scheduled laparoscopic procedure',
        }
        resp = self.client.post(admit_url, payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        admission_id = resp.data['id']

        self.bed.refresh_from_db()
        self.room.refresh_from_db()
        self.assertEqual(self.bed.status, RoomBedStatus.OCCUPIED)
        self.assertEqual(self.room.status, RoomBedStatus.OCCUPIED)
        self.assertTrue(self.patient1.is_currently_admitted)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['p1@example.com'])

        # Double-bed allocation MUST be rejected
        payload_p2 = dict(payload, patient=str(self.patient2.id))
        resp_conflict = self.client.post(admit_url, payload_p2, format='json')
        self.assertEqual(resp_conflict.status_code, status.HTTP_409_CONFLICT)

        # RESERVED or MAINTENANCE bed cannot be allocated
        bed2 = Bed.objects.create(room=self.room, bed_number='B2', status=RoomBedStatus.RESERVED)
        resp_reserved = self.client.post(admit_url, dict(payload_p2, bed=str(bed2.id)), format='json')
        self.assertEqual(resp_reserved.status_code, status.HTTP_409_CONFLICT)

        # Admission Receipt PDF download works for Patient 1, blocked for Patient 2
        receipt_url = reverse('admissions-receipt', kwargs={'pk': admission_id})
        self.client.force_authenticate(user=self.patient2.user)
        self.assertEqual(self.client.get(receipt_url).status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(user=self.patient1.user)
        pdf_resp = self.client.get(receipt_url)
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        content = b''.join(pdf_resp.streaming_content)
        self.assertTrue(content.startswith(b'%PDF-'))

        # Receptionist CANNOT write clinical discharge summary
        summary_url = reverse('admissions-prepare-discharge-summary', kwargs={'pk': admission_id})
        self.client.force_authenticate(user=self.receptionist)
        self.assertEqual(
            self.client.post(summary_url, {'discharge_summary_text': 'Illegal'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Doctor prepares clinical discharge summary
        self.client.force_authenticate(user=self.doc_user)
        sum_resp = self.client.post(
            summary_url,
            {'discharge_summary_text': 'Post-operative recovery stable. Advise rest for 7 days.'},
            format='json',
        )
        self.assertEqual(sum_resp.status_code, status.HTTP_200_OK)

        # Receptionist discharges Patient 1 (with clearance check disabled for operational flow test;
        # billing clearance enforcement is covered in billing.tests) -> bed becomes AVAILABLE again
        hs = HospitalSettings.get_solo()
        hs.require_billing_clearance_for_discharge = False
        hs.save()
        mail.outbox.clear()
        self.client.force_authenticate(user=self.receptionist)
        dis_resp = self.client.post(
            reverse('admissions-discharge', kwargs={'pk': admission_id}),
            {
                'discharge_datetime': (timezone.now() + timedelta(hours=4)).isoformat(),
                'discharge_remarks': 'Patient stable at discharge',
                'discharge_summary_status': 'FINALIZED',
            },
            format='json',
        )
        self.assertEqual(dis_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(dis_resp.data['status'], 'DISCHARGED')
        self.bed.refresh_from_db()
        self.room.refresh_from_db()
        self.assertEqual(self.bed.status, RoomBedStatus.AVAILABLE)
        self.assertEqual(self.room.status, RoomBedStatus.AVAILABLE)
        self.assertGreaterEqual(len(mail.outbox), 1)
        self.assertEqual(len(mail.outbox[0].attachments), 1)

        # Now Patient 2 CAN be admitted to the freed bed!
        resp_p2_ok = self.client.post(admit_url, payload_p2, format='json')
        self.assertEqual(resp_p2_ok.status_code, status.HTTP_201_CREATED)
