"""Tests for laboratory test requests, technician results, verification, and private report download."""

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from departments.models import Department
from doctors.models import DoctorProfile
from patients.models import PatientProfile
from .models import LaboratoryTest


@override_settings(
    MAILERS={'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}},
    EMAIL_ASYNC=False,
)
class LaboratoryModuleTests(APITestCase):
    def setUp(self):
        self.doc_user = CustomUser.objects.create_user(
            email='doc@hms.local',
            password='StrongPassword!123',
            full_name='Dr. Anil Kulkarni',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.DOCTOR,
        )
        self.tech_user = CustomUser.objects.create_user(
            email='lab@hms.local',
            password='StrongPassword!123',
            full_name='Ramesh Lab Tech',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.LAB_TECHNICIAN,
        )
        self.receptionist = CustomUser.objects.create_user(
            email='rec@hms.local',
            password='StrongPassword!123',
            full_name='Reception',
            primary_role=CustomUser.PrimaryRole.RECEPTIONIST,
        )
        self.dept = Department.objects.create(name='Pathology', code='PATH')
        self.doctor = DoctorProfile.objects.create(
            user=self.doc_user,
            department=self.dept,
            specialization='Internal Medicine',
            registration_number='MCI-9901',
        )
        p1_user = CustomUser.objects.create_user(
            email='p1@example.com',
            password='StrongPassword!123',
            full_name='Patient One',
            mobile_number='9500000001',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.patient1 = PatientProfile.objects.create(
            user=p1_user,
            full_name='Patient One',
            date_of_birth='1991-01-01',
            gender='MALE',
            mobile_number='9500000001',
            email='p1@example.com',
            address='Addr 1',
            emergency_contact_name='EC 1',
            emergency_contact_phone='9500000011',
        )
        p2_user = CustomUser.objects.create_user(
            email='p2@example.com',
            password='StrongPassword!123',
            full_name='Patient Two',
            mobile_number='9500000002',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.patient2 = PatientProfile.objects.create(
            user=p2_user,
            full_name='Patient Two',
            date_of_birth='1992-01-01',
            gender='FEMALE',
            mobile_number='9500000002',
            email='p2@example.com',
            address='Addr 2',
            emergency_contact_name='EC 2',
            emergency_contact_phone='9500000022',
        )
        self.cbc_test = LaboratoryTest.objects.create(
            test_code='CBC01',
            name='Complete Blood Count',
            sample_type='Whole Blood',
            normal_range='13.0 - 17.0',
            unit='g/dL',
            price='450.00',
        )

    def test_lab_request_to_verified_report_and_privacy(self):
        self.client.force_authenticate(user=self.doc_user)

        # Patient ID is mandatory when doctor requests a lab test
        missing_patient_resp = self.client.post(
            reverse('lab-requests-list'),
            {
                'test': str(self.cbc_test.id),
                'priority': 'URGENT',
            },
            format='json',
        )
        self.assertEqual(missing_patient_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Doctor submits lab request using Patient UHID -> Doctor Employee ID attaches automatically
        req_resp = self.client.post(
            reverse('lab-requests-list'),
            {
                'patient_uhid': self.patient1.uhid,
                'test': str(self.cbc_test.id),
                'priority': 'URGENT',
                'clinical_notes': 'Rule out anemia',
            },
            format='json',
        )
        self.assertEqual(req_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(req_resp.data['patient_uhid'], self.patient1.uhid)
        self.assertEqual(req_resp.data['doctor_employee_id'], self.doc_user.employee_id)
        self.assertEqual(req_resp.data['doctor_email'], 'doc@hms.local')
        self.assertEqual(req_resp.data['patient_email'], 'p1@example.com')
        req_id = req_resp.data['id']

        # Lab technician records result with validated PDF upload
        self.client.force_authenticate(user=self.tech_user)
        fake_pdf = SimpleUploadedFile('cbc_raw.pdf', b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF', content_type='application/pdf')
        rec_resp = self.client.post(
            reverse('lab-requests-record-result', kwargs={'pk': req_id}),
            {
                'result_value': '14.2',
                'result_notes': 'Within normal physiological range.',
                'is_abnormal': 'false',
                'uploaded_file': fake_pdf,
            },
            format='multipart',
        )
        self.assertEqual(rec_resp.status_code, status.HTTP_200_OK)
        report_id = rec_resp.data['id']

        # Before verification, Patient 1 cannot see unverified report
        self.client.force_authenticate(user=self.patient1.user)
        self.assertEqual(self.client.get(reverse('lab-reports-list')).data['count'], 0)

        # Lab technician verifies report -> email + PDF sent to BOTH Patient 1 & Requesting Doctor
        mail.outbox.clear()
        self.client.force_authenticate(user=self.tech_user)
        ver_resp = self.client.post(reverse('lab-reports-verify', kwargs={'pk': report_id}))
        self.assertEqual(ver_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 2)
        recipients = {tuple(m.to) for m in mail.outbox}
        self.assertEqual(recipients, {('p1@example.com',), ('doc@hms.local',)})
        for msg in mail.outbox:
            self.assertEqual(len(msg.attachments), 1)
            self.assertIn(self.doc_user.employee_id, msg.body)

        # Direct Fill & Send workflow (verify_and_send=true) emails both Patient & Doctor in one action
        self.client.force_authenticate(user=self.doc_user)
        req2_resp = self.client.post(
            reverse('lab-requests-list'),
            {'patient_uhid': self.patient1.uhid, 'test': str(self.cbc_test.id), 'priority': 'STAT'},
            format='json',
        )
        self.assertEqual(req2_resp.status_code, status.HTTP_201_CREATED)
        mail.outbox.clear()
        self.client.force_authenticate(user=self.tech_user)
        send_resp = self.client.post(
            reverse('lab-requests-record-result', kwargs={'pk': req2_resp.data['id']}),
            {'result_value': '9.1', 'is_abnormal': 'true', 'verify_and_send': 'true'},
            format='multipart',
        )
        self.assertEqual(send_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(send_resp.data['request_status'], 'VERIFIED')
        self.assertEqual({tuple(m.to) for m in mail.outbox}, {('p1@example.com',), ('doc@hms.local',)})

        # Patient 1 can download verified report; Patient 2 and Receptionist are blocked
        dl_url = reverse('lab-reports-download', kwargs={'pk': report_id})
        self.client.force_authenticate(user=self.patient1.user)
        dl_resp = self.client.get(dl_url)
        self.assertEqual(dl_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(b''.join(dl_resp.streaming_content).startswith(b'%PDF-'))

        self.client.force_authenticate(user=self.patient2.user)
        self.assertEqual(self.client.get(dl_url).status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(user=self.receptionist)
        self.assertEqual(self.client.get(dl_url).status_code, status.HTTP_403_FORBIDDEN)

        # Explicit server-side Send Report Email (Lab Tech sends to Patient + Doctor; Patient sends to own email only)
        send_email_url = reverse('lab-reports-send-email', kwargs={'pk': report_id})
        mail.outbox.clear()
        self.client.force_authenticate(user=self.tech_user)
        lt_send = self.client.post(send_email_url, {}, format='json')
        self.assertEqual(lt_send.status_code, status.HTTP_200_OK)
        self.assertTrue(lt_send.data['patient_email_sent'])
        self.assertTrue(lt_send.data['doctor_email_sent'])
        self.assertEqual({tuple(m.to) for m in mail.outbox}, {('p1@example.com',), ('doc@hms.local',)})

        mail.outbox.clear()
        self.client.force_authenticate(user=self.patient1.user)
        pt_send = self.client.post(send_email_url, {}, format='json')
        self.assertEqual(pt_send.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['p1@example.com'])
        self.assertEqual(len(mail.outbox[0].attachments), 1)

        self.client.force_authenticate(user=self.patient2.user)
        self.assertEqual(self.client.post(send_email_url, {}, format='json').status_code, status.HTTP_404_NOT_FOUND)
        self.client.force_authenticate(user=self.receptionist)
        self.assertEqual(self.client.post(send_email_url, {}, format='json').status_code, status.HTTP_403_FORBIDDEN)
