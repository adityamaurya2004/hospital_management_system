"""Tests for billing, stay charges, billing clearance on discharge, HMAC gateway verification, and refunds."""

from datetime import timedelta
from decimal import Decimal
import tempfile
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from billing.models import Invoice, Payment
from billing.services import compute_gateway_signature
from departments.models import Department
from doctors.models import DoctorProfile
from patients.models import PatientProfile
from wards.models import Bed, Room, RoomCategory, Ward


_TEST_PRIVATE_MEDIA = tempfile.TemporaryDirectory()


@override_settings(
    MAILERS={'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}},
    EMAIL_ASYNC=False,
    PRIVATE_MEDIA_ROOT=_TEST_PRIVATE_MEDIA.name,
)
class BillingModuleTests(APITestCase):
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
        self.doc_user = CustomUser.objects.create_user(
            email='doc@hms.local',
            password='StrongPassword!123',
            full_name='Dr. Vivek Menon',
            primary_role=None,
            clinical_role=CustomUser.ClinicalRole.DOCTOR,
        )
        self.dept = Department.objects.create(name='Orthopedics', code='ORTH')
        self.doctor = DoctorProfile.objects.create(
            user=self.doc_user,
            department=self.dept,
            specialization='Orthopedic Surgery',
            registration_number='MCI-5501',
        )
        self.cat = RoomCategory.objects.create(name='Deluxe', daily_room_charge='3000.00', daily_bed_charge='1000.00')
        self.ward = Ward.objects.create(name='Ortho Ward', code='ORTW', department=self.dept)
        self.room = Room.objects.create(ward=self.ward, category=self.cat, room_number='201', room_type='Deluxe Single')
        self.bed = Bed.objects.create(room=self.room, bed_number='B1')

        p1_user = CustomUser.objects.create_user(
            email='p1@example.com',
            password='StrongPassword!123',
            full_name='Patient One',
            mobile_number='9400000001',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.patient1 = PatientProfile.objects.create(
            user=p1_user,
            full_name='Patient One',
            date_of_birth='1990-01-01',
            gender='MALE',
            mobile_number='9400000001',
            email='p1@example.com',
            address='Addr 1',
            emergency_contact_name='EC 1',
            emergency_contact_phone='9400000011',
        )
        p2_user = CustomUser.objects.create_user(
            email='p2@example.com',
            password='StrongPassword!123',
            full_name='Patient Two',
            mobile_number='9400000002',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.patient2 = PatientProfile.objects.create(
            user=p2_user,
            full_name='Patient Two',
            date_of_birth='1993-01-01',
            gender='FEMALE',
            mobile_number='9400000002',
            email='p2@example.com',
            address='Addr 2',
            emergency_contact_name='EC 2',
            emergency_contact_phone='9400000022',
        )

    def test_admission_billing_clearance_gateway_verification_discount_and_refund(self):
        self.client.force_authenticate(user=self.receptionist)
        adm_resp = self.client.post(
            reverse('admissions-list'),
            {
                'patient': str(self.patient1.id),
                'department': str(self.dept.id),
                'attending_doctor': str(self.doctor.id),
                'ward': str(self.ward.id),
                'room': str(self.room.id),
                'bed': str(self.bed.id),
                'admission_reason': 'Knee arthroscopy',
                'admission_fee': '1000.00',
            },
            format='json',
        )
        self.assertEqual(adm_resp.status_code, status.HTTP_201_CREATED)
        admission_id = adm_resp.data['id']

        invoice = Invoice.objects.get(admission_id=admission_id)
        self.assertEqual(invoice.total_amount, Decimal('1000.00'))

        # Discharge attempt without clearing bill fails for Receptionist (409) and finalizes stay charges (1000 + 3000 + 1000 = 5000)
        dis_resp = self.client.post(
            reverse('admissions-discharge', kwargs={'pk': admission_id}),
            {'discharge_datetime': (timezone.now() + timedelta(hours=3)).isoformat()},
            format='json',
        )
        self.assertEqual(dis_resp.status_code, status.HTTP_409_CONFLICT)

        invoice.refresh_from_db()
        self.assertEqual(invoice.total_amount, Decimal('5000.00'))
        self.assertEqual(invoice.balance_due, Decimal('5000.00'))

        # Receptionist CANNOT apply unauthorized discount
        self.assertEqual(
            self.client.post(
                reverse('invoices-apply-discount', kwargs={'pk': invoice.id}),
                {'discount_amount': '500.00', 'discount_reason': 'Freebie'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Hospital Admin applies authorized 500.00 discount -> balance becomes 4500.00
        self.client.force_authenticate(user=self.hospital_admin)
        disc_resp = self.client.post(
            reverse('invoices-apply-discount', kwargs={'pk': invoice.id}),
            {'discount_amount': '500.00', 'discount_reason': 'Senior citizen welfare'},
            format='json',
        )
        self.assertEqual(disc_resp.status_code, status.HTTP_200_OK)
        invoice.refresh_from_db()
        self.assertEqual(invoice.balance_due, Decimal('4500.00'))

        # Patient 1 initiates online payment for 2500.00; forged signature is rejected!
        self.client.force_authenticate(user=self.patient1.user)
        init_resp = self.client.post(
            reverse('payments-initiate-online'),
            {'invoice': str(invoice.id), 'amount': '2500.00', 'payment_type': 'PARTIAL'},
            format='json',
        )
        self.assertEqual(init_resp.status_code, status.HTTP_201_CREATED)
        order_id = init_resp.data['gateway_order_id']
        payment_id = init_resp.data['payment_id']

        forged_resp = self.client.post(
            reverse('payments-verify-online'),
            {
                'gateway_order_id': order_id,
                'gateway_payment_id': 'FAKE-123',
                'gateway_signature': 'forged-signature',
            },
            format='json',
        )
        self.assertEqual(forged_resp.status_code, status.HTTP_400_BAD_REQUEST)
        invoice.refresh_from_db()
        self.assertEqual(invoice.paid_amount, Decimal('0.00'))

        # Re-initiate and verify with genuine server-side HMAC signature
        init_resp2 = self.client.post(
            reverse('payments-initiate-online'),
            {'invoice': str(invoice.id), 'amount': '2500.00', 'payment_type': 'PARTIAL'},
            format='json',
        )
        order_id2 = init_resp2.data['gateway_order_id']
        payment_id2 = init_resp2.data['payment_id']
        gw_pay_id = 'GWPAY-998877'
        valid_sig = compute_gateway_signature(order_id2, gw_pay_id, Decimal('2500.00'))

        mail.outbox.clear()
        ver_resp = self.client.post(
            reverse('payments-verify-online'),
            {
                'gateway_order_id': order_id2,
                'gateway_payment_id': gw_pay_id,
                'gateway_signature': valid_sig,
            },
            format='json',
        )
        self.assertEqual(ver_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(ver_resp.data['status'], Payment.Status.VERIFIED)
        invoice.refresh_from_db()
        self.assertEqual(invoice.balance_due, Decimal('2000.00'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['p1@example.com'])
        self.assertEqual(len(mail.outbox[0].attachments), 1)

        # Patient 2 cannot download Patient 1's receipt PDF
        receipt_url = reverse('payments-receipt-pdf', kwargs={'pk': payment_id2})
        self.client.force_authenticate(user=self.patient2.user)
        self.assertEqual(self.client.get(receipt_url).status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(user=self.patient1.user)
        rcp_pdf = self.client.get(receipt_url)
        self.assertEqual(rcp_pdf.status_code, status.HTTP_200_OK)
        self.assertTrue(b''.join(rcp_pdf.streaming_content).startswith(b'%PDF-'))

        # Receptionist collects remaining 2000.00 via UPI and discharges Patient 1
        self.client.force_authenticate(user=self.receptionist)
        off_resp = self.client.post(
            reverse('payments-record-offline'),
            {
                'invoice': str(invoice.id),
                'amount': '2000.00',
                'payment_type': 'FINAL',
                'payment_method': 'UPI',
            },
            format='json',
        )
        self.assertEqual(off_resp.status_code, status.HTTP_201_CREATED)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.Status.PAID)

        dis_ok = self.client.post(
            reverse('admissions-discharge', kwargs={'pk': admission_id}),
            {'discharge_datetime': (timezone.now() + timedelta(hours=3)).isoformat()},
            format='json',
        )
        self.assertEqual(dis_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(dis_ok.data['status'], 'DISCHARGED')

        # Hospital Admin processes partial refund of 500.00 -> email sent
        mail.outbox.clear()
        self.client.force_authenticate(user=self.hospital_admin)
        ref_resp = self.client.post(
            reverse('payments-refund', kwargs={'pk': payment_id2}),
            {'amount': '500.00', 'reason': 'Duplicate lab charge adjustment'},
            format='json',
        )
        self.assertEqual(ref_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(mail.outbox), 1)

        # Hospital Expenses are restricted strictly to Super Admin
        exp_url = reverse('expenses-list')
        self.assertEqual(self.client.get(exp_url).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(user=self.super_admin)
        self.assertEqual(
            self.client.post(
                exp_url,
                {'category': 'SUPPLIES', 'title': 'Surgical Gloves', 'amount': '12000.00'},
                format='json',
            ).status_code,
            status.HTTP_201_CREATED,
        )

        # Receptionist creates standalone Patient Bill & sends Bill PDF from server; Patient 1 sends Bill + Receipt emails; Patient 2 isolated
        self.client.force_authenticate(user=self.receptionist)
        bill_resp = self.client.post(
            reverse('invoices-list'),
            {
                'patient': str(self.patient1.id),
                'bill_type': 'GENERAL',
                'items': [
                    {
                        'charge_type': 'OTHER',
                        'description': 'Physiotherapy Follow-up',
                        'quantity': '2',
                        'unit_price': '400.00',
                    }
                ],
            },
            format='json',
        )
        self.assertEqual(bill_resp.status_code, status.HTTP_201_CREATED)
        bill_id = bill_resp.data['id']
        self.assertEqual(bill_resp.data['total_amount'], '800.00')

        mail.outbox.clear()
        send_bill = self.client.post(reverse('invoices-send-bill-email', kwargs={'pk': bill_id}))
        self.assertEqual(send_bill.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['p1@example.com'])
        self.assertEqual(len(mail.outbox[0].attachments), 1)

        mail.outbox.clear()
        self.client.force_authenticate(user=self.patient1.user)
        self.assertEqual(self.client.post(reverse('invoices-send-bill-email', kwargs={'pk': bill_id})).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.post(reverse('payments-send-receipt-email', kwargs={'pk': payment_id2})).status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual([m.to for m in mail.outbox], [['p1@example.com'], ['p1@example.com']])

        self.client.force_authenticate(user=self.patient2.user)
        self.assertEqual(self.client.post(reverse('invoices-send-bill-email', kwargs={'pk': bill_id})).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.post(reverse('payments-send-receipt-email', kwargs={'pk': payment_id2})).status_code, status.HTTP_404_NOT_FOUND)

        # Real server bills and payments MUST NEVER be deletable (even by Super Admin or Hospital Admin)
        from django.contrib import admin as dj_admin
        from billing.admin import InvoiceAdmin, PaymentAdmin, PaymentReceiptAdmin, RefundAdmin
        from billing.models import PaymentReceipt, Refund

        for admin_cls, model_cls in (
            (InvoiceAdmin, Invoice),
            (PaymentAdmin, Payment),
            (PaymentReceiptAdmin, PaymentReceipt),
            (RefundAdmin, Refund),
        ):
            self.assertFalse(admin_cls(model_cls, dj_admin.site).has_delete_permission(None))

        for actor in (self.super_admin, self.hospital_admin, self.receptionist, self.patient1.user):
            self.client.force_authenticate(user=actor)
            self.assertEqual(
                self.client.delete(reverse('invoices-detail', kwargs={'pk': bill_id})).status_code,
                status.HTTP_405_METHOD_NOT_ALLOWED,
            )
            self.assertEqual(
                self.client.delete(reverse('payments-detail', kwargs={'pk': payment_id2})).status_code,
                status.HTTP_405_METHOD_NOT_ALLOWED,
            )

        # Deleting Patient 1 removes patient row & user from DB while preserving real bills and payment records on the server
        patient1_id = self.patient1.id
        patient1_user_id = self.patient1.user_id
        patient1_uhid = self.patient1.uhid
        patient1_name = self.patient1.full_name

        self.client.force_authenticate(user=self.hospital_admin)
        self.assertEqual(
            self.client.delete(reverse('patients-detail', kwargs={'pk': patient1_id})).status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertFalse(PatientProfile.objects.filter(pk=patient1_id).exists())
        self.assertFalse(CustomUser.objects.filter(pk=patient1_user_id).exists())
        self.assertTrue(Invoice.objects.filter(pk=bill_id).exists())
        self.assertTrue(Payment.objects.filter(pk=payment_id2).exists())

        preserved_inv = Invoice.objects.get(pk=bill_id)
        self.assertIsNone(preserved_inv.patient)
        self.assertEqual(preserved_inv.patient_uhid_snapshot, patient1_uhid)
        self.assertEqual(preserved_inv.patient_name_snapshot, patient1_name)

        inv_get = self.client.get(reverse('invoices-detail', kwargs={'pk': bill_id}))
        self.assertEqual(inv_get.status_code, status.HTTP_200_OK)
        self.assertEqual(inv_get.data['patient_uhid'], patient1_uhid)
        self.assertEqual(inv_get.data['patient_name'], patient1_name)

        inv_search = self.client.get(reverse('invoices-list') + f'?uhid={patient1_uhid}')
        self.assertEqual(inv_search.status_code, status.HTTP_200_OK)
        self.assertTrue(any(row['id'] == str(bill_id) for row in inv_search.data['results']))

        pay_get = self.client.get(reverse('payments-detail', kwargs={'pk': payment_id2}))
        self.assertEqual(pay_get.status_code, status.HTTP_200_OK)
        self.assertEqual(pay_get.data['patient_uhid'], patient1_uhid)
        self.assertEqual(pay_get.data['patient_name'], patient1_name)
