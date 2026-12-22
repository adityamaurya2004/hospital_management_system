"""Tests for medical records, prescriptions, clinical audit trail, and pharmacy dispensing."""

from django.core import mail
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from departments.models import Department
from doctors.models import DoctorProfile
from patients.models import PatientProfile
from pharmacy.models import Medicine
from .models import MedicalRecordAudit


@override_settings(
    MAILERS={'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}},
    EMAIL_ASYNC=False,
)
class MedicalRecordsAndPharmacyTests(APITestCase):
    def setUp(self):
        self.super_admin = CustomUser.objects.create_superuser(
            email='sa@hms.local',
            password='StrongPassword!123',
            full_name='Super Admin',
        )
        self.receptionist = CustomUser.objects.create_user(
            email='rec@hms.local',
            password='StrongPassword!123',
            full_name='Receptionist',
            primary_role=CustomUser.PrimaryRole.RECEPTIONIST,
        )
        self.doc_user = CustomUser.objects.create_user(
            email='doc@hms.local',
            password='StrongPassword!123',
            full_name='Dr. Kavita Iyer',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.DOCTOR,
        )
        self.pharm_user = CustomUser.objects.create_user(
            email='pharm@hms.local',
            password='StrongPassword!123',
            full_name='Suresh Pharmacist',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.PHARMACIST,
        )
        self.dept = Department.objects.create(name='Internal Medicine', code='IMED')
        self.doctor = DoctorProfile.objects.create(
            user=self.doc_user,
            department=self.dept,
            specialization='General Physician',
            registration_number='MCI-3311',
        )
        p1_user = CustomUser.objects.create_user(
            email='p1@example.com',
            password='StrongPassword!123',
            full_name='Patient Alpha',
            mobile_number='9600000001',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.patient1 = PatientProfile.objects.create(
            user=p1_user,
            full_name='Patient Alpha',
            date_of_birth='1985-03-10',
            gender='MALE',
            mobile_number='9600000001',
            email='p1@example.com',
            address='Addr 1',
            emergency_contact_name='EC 1',
            emergency_contact_phone='9600000011',
        )
        p2_user = CustomUser.objects.create_user(
            email='p2@example.com',
            password='StrongPassword!123',
            full_name='Patient Beta',
            mobile_number='9600000002',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.patient2 = PatientProfile.objects.create(
            user=p2_user,
            full_name='Patient Beta',
            date_of_birth='1987-07-10',
            gender='FEMALE',
            mobile_number='9600000002',
            email='p2@example.com',
            address='Addr 2',
            emergency_contact_name='EC 2',
            emergency_contact_phone='9600000022',
        )
        self.med = Medicine.objects.create(
            code='PARA500',
            name='Paracetamol 500mg',
            unit_price='5.00',
            stock_quantity=100,
        )

    def test_clinical_exclusivity_audit_prescription_pdf_and_pharmacy(self):
        mr_url = reverse('medical-records-list')

        # Receptionist CANNOT create or view medical records
        self.client.force_authenticate(user=self.receptionist)
        self.assertEqual(self.client.get(mr_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.post(mr_url, {'patient': str(self.patient1.id), 'symptoms': 'Fever', 'diagnosis': 'Viral', 'treatment_plan': 'Rest'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Patient CANNOT create medical records or access pharmacy inventory
        self.client.force_authenticate(user=self.patient1.user)
        self.assertEqual(self.client.post(mr_url, {'symptoms': 'Self'}, format='json').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(reverse('medicines-list')).status_code, status.HTTP_403_FORBIDDEN)

        # Doctor creates MedicalRecord + Prescription
        self.client.force_authenticate(user=self.doc_user)
        mr_resp = self.client.post(
            mr_url,
            {
                'patient': str(self.patient1.id),
                'symptoms': 'High fever and fatigue',
                'vital_signs': {'temp_f': 101.4, 'bp': '120/80'},
                'diagnosis': 'Acute viral pyrexia',
                'treatment_plan': 'Antipyretics and hydration',
            },
            format='json',
        )
        self.assertEqual(mr_resp.status_code, status.HTTP_201_CREATED)
        mr_id = mr_resp.data['id']

        mail.outbox.clear()
        rx_resp = self.client.post(
            reverse('prescriptions-list'),
            {
                'medical_record': mr_id,
                'instructions': 'Take after meals.',
                'medicines': [
                    {
                        'medicine': str(self.med.id),
                        'medicine_name': 'Paracetamol 500mg',
                        'dosage': '500mg',
                        'frequency': 'Twice daily',
                        'duration_days': 5,
                        'quantity': 10,
                    }
                ],
            },
            format='json',
        )
        self.assertEqual(rx_resp.status_code, status.HTTP_201_CREATED)
        rx_id = rx_resp.data['id']
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['p1@example.com'])
        self.assertEqual(len(mail.outbox[0].attachments), 1)

        # Patient 1 can view own record & download prescription PDF; cannot edit it; Patient 2 blocked
        self.client.force_authenticate(user=self.patient1.user)
        self.assertEqual(self.client.get(reverse('medical-records-detail', kwargs={'pk': mr_id})).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.patch(reverse('medical-records-detail', kwargs={'pk': mr_id}), {'diagnosis': 'Hacked'}, format='json').status_code, status.HTTP_403_FORBIDDEN)
        pdf_resp = self.client.get(reverse('prescriptions-pdf', kwargs={'pk': rx_id}))
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(b''.join(pdf_resp.streaming_content).startswith(b'%PDF-'))

        self.client.force_authenticate(user=self.patient2.user)
        self.assertEqual(self.client.get(reverse('medical-records-detail', kwargs={'pk': mr_id})).status_code, status.HTTP_404_NOT_FOUND)

        # Super Admin views record -> creates clinical audit log entry
        self.client.force_authenticate(user=self.super_admin)
        self.assertEqual(self.client.get(reverse('medical-records-detail', kwargs={'pk': mr_id})).status_code, status.HTTP_200_OK)
        self.assertTrue(MedicalRecordAudit.objects.filter(medical_record_id=mr_id, action='VIEWED').exists())

        # Pharmacist dispenses prescription -> stock decreases atomically
        self.client.force_authenticate(user=self.pharm_user)
        disp_resp = self.client.post(
            reverse('pharmacy-dispenses-list'),
            {
                'prescription': rx_id,
                'dispense_items': [{'medicine_id': str(self.med.id), 'quantity': 10}],
            },
            format='json',
        )
        self.assertEqual(disp_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(disp_resp.data['total_amount'], '50.00')
        self.med.refresh_from_db()
        self.assertEqual(self.med.stock_quantity, 90)

        # Patient 1 can download & email Consultation Medical Report PDF and Prescription PDF from server
        self.client.force_authenticate(user=self.patient1.user)
        mr_pdf = self.client.get(reverse('medical-records-pdf', kwargs={'pk': mr_id}))
        self.assertEqual(mr_pdf.status_code, status.HTTP_200_OK)
        self.assertTrue(b''.join(mr_pdf.streaming_content).startswith(b'%PDF-'))

        mail.outbox.clear()
        send_mr = self.client.post(reverse('medical-records-send-email', kwargs={'pk': mr_id}))
        self.assertEqual(send_mr.status_code, status.HTTP_200_OK)
        send_rx = self.client.post(reverse('prescriptions-send-email', kwargs={'pk': rx_id}))
        self.assertEqual(send_rx.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual([m.to for m in mail.outbox], [['p1@example.com'], ['p1@example.com']])
        self.assertEqual(len(mail.outbox[0].attachments), 1)
        self.assertEqual(len(mail.outbox[1].attachments), 1)

        # Doctor can also send patient's consultation report from server; Patient 2 & Receptionist blocked
        mail.outbox.clear()
        self.client.force_authenticate(user=self.doc_user)
        self.assertEqual(self.client.post(reverse('medical-records-send-email', kwargs={'pk': mr_id})).status_code, status.HTTP_200_OK)
        self.assertEqual(mail.outbox[0].to, ['p1@example.com'])

        self.client.force_authenticate(user=self.patient2.user)
        self.assertEqual(self.client.post(reverse('medical-records-send-email', kwargs={'pk': mr_id})).status_code, status.HTTP_404_NOT_FOUND)
        self.client.force_authenticate(user=self.receptionist)
        self.assertEqual(self.client.post(reverse('medical-records-send-email', kwargs={'pk': mr_id})).status_code, status.HTTP_404_NOT_FOUND)
