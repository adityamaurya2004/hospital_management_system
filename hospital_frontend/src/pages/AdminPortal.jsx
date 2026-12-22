import React, { useCallback, useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { authApi, hospitalApi } from '../services/hmsApi';
import { extractApiError } from '../utils/formatters';
import { AdminDashboardSection, AdminReportsSection } from './admin/AdminOverviewSection';
import { AdminHRSection, AdminUsersSection } from './admin/UsersAndHRSections';
import {
  AdminAdmissionsSection,
  AdminAppointmentsSection,
  AdminDepartmentsSection,
  AdminDoctorsSection,
  AdminPatientsSection,
  AdminStaffSection,
  AdminWardsSection,
} from './admin/HospitalStructureSections';
import {
  AdminAuditSection,
  AdminBillingSection,
  AdminEmailsSection,
  AdminExpensesSection,
  AdminMedicalAuditSection,
  AdminSettingsSection,
} from './admin/GovernanceAndBillingSections';

export function AdminPortal({ activeTab }) {
  const { user, hospital, refreshHospitalConfig } = useAuth();
  const { showToast } = useToast();
  const isSuperAdmin = user?.primary_role === 'SUPER_ADMIN';

  const [dash, setDash] = useState({ beds: {}, summary: {}, finance: {}, users_breakdown: {}, recent_audit_logs: [] });
  const [departments, setDepartments] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [staff, setStaff] = useState([]);
  const [categories, setCategories] = useState([]);
  const [wards, setWards] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [beds, setBeds] = useState([]);
  const [patients, setPatients] = useState([]);
  const [admissions, setAdmissions] = useState([]);
  const [appointments, setAppointments] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [payments, setPayments] = useState([]);

  const [usersList, setUsersList] = useState([]);
  const [hrData, setHrData] = useState({ hr_accounts: [], replacement_history: [] });
  const [auditLogs, setAuditLogs] = useState([]);
  const [emailLogs, setEmailLogs] = useState([]);
  const [expenses, setExpenses] = useState([]);
  const [medicalRecords, setMedicalRecords] = useState([]);
  const [settingsForm, setSettingsForm] = useState(null);

  const [reportPeriod, setReportPeriod] = useState('monthly');
  const [reportDate, setReportDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [opReport, setOpReport] = useState(null);

  const loadCore = useCallback(async () => {
    try {
      const [dRes, deptRes, docRes, stfRes, catRes, wRes, rRes, bRes, pRes, admRes, aptRes, invRes, payRes] =
        await Promise.all([
          hospitalApi.getDashboard(),
          hospitalApi.listDepartments(),
          hospitalApi.listDoctors(),
          hospitalApi.listStaff(),
          hospitalApi.listRoomCategories(),
          hospitalApi.listWards(),
          hospitalApi.listRooms(),
          hospitalApi.listBeds(),
          hospitalApi.listPatients(),
          hospitalApi.listAdmissions(),
          hospitalApi.listAppointments(),
          hospitalApi.listInvoices(),
          hospitalApi.listPayments(),
        ]);
      setDash(dRes.data);
      setDepartments(deptRes.data.results || deptRes.data || []);
      setDoctors(docRes.data.results || docRes.data || []);
      setStaff(stfRes.data.results || stfRes.data || []);
      setCategories(catRes.data.results || catRes.data || []);
      setWards(wRes.data.results || wRes.data || []);
      setRooms(rRes.data.results || rRes.data || []);
      setBeds(bRes.data.results || bRes.data || []);
      setPatients(pRes.data.results || pRes.data || []);
      setAdmissions(admRes.data.results || admRes.data || []);
      setAppointments(aptRes.data.results || aptRes.data || []);
      setInvoices(invRes.data.results || invRes.data || []);
      setPayments(payRes.data.results || payRes.data || []);

      if (isSuperAdmin || user?.primary_role === 'HOSPITAL_ADMIN') {
        const hrRes = await authApi.listHR();
        setHrData(hrRes.data || { hr_accounts: [], replacement_history: [] });
      }

      if (isSuperAdmin || user?.can_manage_receptionists) {
        const uRes = await authApi.listUsers();
        setUsersList(uRes.data.results || uRes.data || []);
      }

      if (isSuperAdmin) {
        const [auditRes, mailRes, expRes, mrRes, setRes] = await Promise.all([
          authApi.listAuditLogs(),
          hospitalApi.listEmailNotifications(),
          hospitalApi.listExpenses(),
          hospitalApi.listMedicalRecords(),
          authApi.getHospitalSettings(),
        ]);
        setAuditLogs(auditRes.data.results || auditRes.data || []);
        setEmailLogs(mailRes.data.results || mailRes.data || []);
        setExpenses(expRes.data.results || expRes.data || []);
        setMedicalRecords(mrRes.data.results || mrRes.data || []);
        setSettingsForm(setRes.data);
      }
    } catch (err) {
      showToast(extractApiError(err, 'Failed to load administrative data.'), 'error');
    }
  }, [isSuperAdmin, user?.primary_role, user?.can_manage_receptionists, showToast]);

  useEffect(() => {
    loadCore();
  }, [loadCore]);

  useEffect(() => {
    if (activeTab === 'reports') {
      hospitalApi
        .getOperationalReport({ period: reportPeriod, date: reportDate })
        .then((res) => setOpReport(res.data))
        .catch(() => {});
    }
  }, [activeTab, reportPeriod, reportDate]);

  if (activeTab === 'dashboard') {
    return <AdminDashboardSection user={user} hospital={hospital} isSuperAdmin={isSuperAdmin} dash={dash} />;
  }
  if (activeTab === 'users' && isSuperAdmin) {
    return <AdminUsersSection user={user} usersList={usersList} showToast={showToast} loadCore={loadCore} />;
  }
  if (activeTab === 'hr') {
    return <AdminHRSection user={user} departments={departments} hrData={hrData} showToast={showToast} loadCore={loadCore} />;
  }
  if (activeTab === 'departments') {
    return <AdminDepartmentsSection departments={departments} showToast={showToast} loadCore={loadCore} />;
  }
  if (activeTab === 'doctors') {
    return <AdminDoctorsSection hospital={hospital} isSuperAdmin={isSuperAdmin} departments={departments} doctors={doctors} showToast={showToast} loadCore={loadCore} />;
  }
  if (activeTab === 'staff') {
    return <AdminStaffSection user={user} isSuperAdmin={isSuperAdmin} staff={staff} showToast={showToast} loadCore={loadCore} />;
  }
  if (activeTab === 'wards') {
    return <AdminWardsSection hospital={hospital} departments={departments} wards={wards} categories={categories} rooms={rooms} beds={beds} showToast={showToast} loadCore={loadCore} />;
  }
  if (activeTab === 'patients') {
    return <AdminPatientsSection patients={patients} showToast={showToast} loadCore={loadCore} />;
  }
  if (activeTab === 'admissions') {
    return <AdminAdmissionsSection admissions={admissions} />;
  }
  if (activeTab === 'appointments') {
    return <AdminAppointmentsSection appointments={appointments} />;
  }
  if (activeTab === 'medical_audit' && isSuperAdmin) {
    return <AdminMedicalAuditSection medicalRecords={medicalRecords} showToast={showToast} loadCore={loadCore} />;
  }
  if (activeTab === 'billing') {
    return <AdminBillingSection hospital={hospital} invoices={invoices} payments={payments} showToast={showToast} loadCore={loadCore} />;
  }
  if (activeTab === 'expenses' && isSuperAdmin) {
    return <AdminExpensesSection hospital={hospital} expenses={expenses} showToast={showToast} loadCore={loadCore} />;
  }
  if (activeTab === 'reports') {
    return (
      <AdminReportsSection
        hospital={hospital}
        reportPeriod={reportPeriod}
        setReportPeriod={setReportPeriod}
        reportDate={reportDate}
        setReportDate={setReportDate}
        opReport={opReport}
      />
    );
  }
  if (activeTab === 'emails' && isSuperAdmin) {
    return <AdminEmailsSection emailLogs={emailLogs} />;
  }
  if (activeTab === 'audit' && isSuperAdmin) {
    return <AdminAuditSection auditLogs={auditLogs} />;
  }
  if (activeTab === 'settings' && isSuperAdmin && settingsForm) {
    return (
      <AdminSettingsSection
        settingsForm={settingsForm}
        setSettingsForm={setSettingsForm}
        refreshHospitalConfig={refreshHospitalConfig}
        showToast={showToast}
      />
    );
  }
  return null;
}
