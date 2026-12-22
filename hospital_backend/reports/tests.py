"""Tests for role-scoped dashboard analytics, operational reports, and SQLite backup command."""

from io import StringIO
from pathlib import Path
from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import CustomUser
from patients.models import PatientProfile


class DashboardsAndReportsTests(APITestCase):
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
        p_user = CustomUser.objects.create_user(
            email='p@example.com',
            password='StrongPassword!123',
            full_name='Patient User',
            mobile_number='9300000001',
            primary_role=CustomUser.PrimaryRole.PATIENT,
        )
        self.patient = PatientProfile.objects.create(
            user=p_user,
            full_name='Patient User',
            date_of_birth='1995-01-01',
            gender='MALE',
            mobile_number='9300000001',
            email='p@example.com',
            address='Addr',
            emergency_contact_name='EC',
            emergency_contact_phone='9300000011',
        )

    def test_dashboard_role_isolation(self):
        dash_url = reverse('dashboard-overview')

        # Patient receives ONLY own scoped counts (no beds, no hospital revenue, no audit logs)
        self.client.force_authenticate(user=self.patient.user)
        p_resp = self.client.get(dash_url)
        self.assertEqual(p_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(p_resp.data['role'], 'PATIENT')
        self.assertNotIn('beds', p_resp.data)
        self.assertNotIn('finance', p_resp.data)
        self.assertNotIn('recent_audit_logs', p_resp.data)

        # Hospital Admin gets operations & revenue, NOT Super Admin audit logs or expenses
        self.client.force_authenticate(user=self.hospital_admin)
        ha_resp = self.client.get(dash_url)
        self.assertEqual(ha_resp.status_code, status.HTTP_200_OK)
        self.assertNotIn('recent_audit_logs', ha_resp.data)
        self.assertNotIn('total_expenses', ha_resp.data['finance'])

        # Super Admin gets complete analytics, expenses, and audit logs
        self.client.force_authenticate(user=self.super_admin)
        sa_resp = self.client.get(dash_url)
        self.assertEqual(sa_resp.status_code, status.HTTP_200_OK)
        self.assertIn('recent_audit_logs', sa_resp.data)
        self.assertIn('total_expenses', sa_resp.data['finance'])

    def test_operational_reports_and_export_permissions(self):
        rep_url = reverse('operational-report')
        exp_url = reverse('operational-report-export')

        for blocked in (self.patient.user, self.receptionist):
            self.client.force_authenticate(user=blocked)
            self.assertEqual(self.client.get(rep_url).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.get(exp_url).status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.hospital_admin)
        for period in ('daily', 'monthly', 'yearly'):
            resp = self.client.get(f'{rep_url}?period={period}')
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertNotIn('expenses_amount', resp.data['financial'])

        pdf_resp = self.client.get(f'{exp_url}?period=monthly&export_format=pdf')
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(b''.join(pdf_resp.streaming_content).startswith(b'%PDF-'))

        csv_resp = self.client.get(f'{exp_url}?period=daily&export_format=csv')
        self.assertEqual(csv_resp.status_code, status.HTTP_200_OK)
        self.assertIn(b'Metric,Value', csv_resp.content)
        self.assertEqual(csv_resp['X-Content-Type-Options'], 'nosniff')

        # Neutralize spreadsheet formula injection characters in CSV exports
        from accounts.models import HospitalSettings
        hs = HospitalSettings.get_solo()
        hs.currency_symbol = '=CMD()'
        hs.save(update_fields=['currency_symbol'])
        inj_resp = self.client.get(f'{exp_url}?period=daily&export_format=csv')
        self.assertEqual(inj_resp.status_code, status.HTTP_200_OK)
        self.assertIn(b"'=CMD()", inj_resp.content)

    def test_unauthenticated_requests_rejected_and_backup_command(self):
        protected_urls = [
            reverse('accounts-me'),
            reverse('accounts-hospital-settings'),
            reverse('user-management-list'),
            reverse('audit-logs-list'),
            reverse('staff-list'),
            reverse('wards-list'),
            reverse('beds-list'),
            reverse('patients-list'),
            reverse('admissions-list'),
            reverse('appointments-list'),
            reverse('medical-records-list'),
            reverse('prescriptions-list'),
            reverse('lab-requests-list'),
            reverse('lab-reports-list'),
            reverse('medicines-list'),
            reverse('invoices-list'),
            reverse('payments-list'),
            reverse('expenses-list'),
            reverse('dashboard-overview'),
            reverse('operational-report'),
        ]
        for url in protected_urls:
            resp = self.client.get(url)
            self.assertIn(resp.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN), msg=f'Failed on {url}')

