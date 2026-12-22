import React, { useCallback, useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { hospitalApi } from '../services/hmsApi';
import { HospitalContactActions } from '../components/HospitalContactBanner';
import { extractApiError } from '../utils/formatters';
import { PatientHistorySection, PatientProfileSection } from './patient/ProfileAndHistorySection';
import { PatientAppointmentHistorySection, PatientAppointmentsSection } from './patient/AppointmentsSection';
import { PatientPaymentsSection, PatientReportsSection } from './patient/ReportsAndPaymentsSection';

export function PatientPortal({ activeTab, onOpenWhatsApp }) {
  const { hospital } = useAuth();
  const { showToast } = useToast();

  const [profile, setProfile] = useState(null);
  const [summary, setSummary] = useState({});
  const [departments, setDepartments] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [appointments, setAppointments] = useState([]);
  const [records, setRecords] = useState([]);
  const [prescriptions, setPrescriptions] = useState([]);
  const [labReports, setLabReports] = useState([]);
  const [admissions, setAdmissions] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [payments, setPayments] = useState([]);

  const [profileForm, setProfileForm] = useState({});
  const [savingProfile, setSavingProfile] = useState(false);
  const [bookingForm, setBookingForm] = useState({
    department: '',
    doctor: '',
    appointment_date: new Date().toISOString().slice(0, 10),
    start_time: '',
    reason: '',
  });
  const [slots, setSlots] = useState([]);
  const [rescheduleModal, setRescheduleModal] = useState(null);
  const [reschedForm, setReschedForm] = useState({ appointment_date: '', start_time: '' });
  const [reschedSlots, setReschedSlots] = useState([]);
  const [payingInvoice, setPayingInvoice] = useState(null);
  const [payAmount, setPayAmount] = useState('');
  const [payingBusy, setPayingBusy] = useState(false);

  const loadAll = useCallback(async () => {
    try {
      const [profRes, dashRes, deptRes, docRes, apptRes, mrRes, rxRes, labRes, admRes, invRes, payRes] =
        await Promise.all([
          hospitalApi.getPatientSelf(),
          hospitalApi.getDashboard(),
          hospitalApi.listDepartments(),
          hospitalApi.listDoctors(),
          hospitalApi.listAppointments(),
          hospitalApi.listMedicalRecords(),
          hospitalApi.listPrescriptions(),
          hospitalApi.listLabReports(),
          hospitalApi.listAdmissions(),
          hospitalApi.listInvoices(),
          hospitalApi.listPayments(),
        ]);
      setProfile(profRes.data);
      setProfileForm({
        full_name: profRes.data.full_name || '',
        mobile_number: profRes.data.mobile_number || '',
        address: profRes.data.address || '',
        city: profRes.data.city || '',
        state: profRes.data.state || '',
        postal_code: profRes.data.postal_code || '',
        emergency_contact_name: profRes.data.emergency_contact_name || '',
        emergency_contact_phone: profRes.data.emergency_contact_phone || '',
        emergency_contact_relation: profRes.data.emergency_contact_relation || '',
        blood_group: profRes.data.blood_group || '',
        allergies: profRes.data.allergies || '',
      });
      setSummary(dashRes.data.summary || {});
      setDepartments(deptRes.data.results || deptRes.data || []);
      setDoctors(docRes.data.results || docRes.data || []);
      setAppointments(apptRes.data.results || apptRes.data || []);
      setRecords(mrRes.data.results || mrRes.data || []);
      setPrescriptions(rxRes.data.results || rxRes.data || []);
      setLabReports(labRes.data.results || labRes.data || []);
      setAdmissions(admRes.data.results || admRes.data || []);
      setInvoices(invRes.data.results || invRes.data || []);
      setPayments(payRes.data.results || payRes.data || []);
    } catch (err) {
      showToast(extractApiError(err, 'Could not load patient portal data.'), 'error');
    }
  }, [showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (!bookingForm.doctor || !bookingForm.appointment_date) {
      setSlots([]);
      return;
    }
    hospitalApi
      .getDoctorSlots(bookingForm.doctor, bookingForm.appointment_date)
      .then((res) => setSlots(res.data.slots || []))
      .catch(() => setSlots([]));
  }, [bookingForm.doctor, bookingForm.appointment_date]);

  useEffect(() => {
    if (!rescheduleModal || !reschedForm.appointment_date) {
      setReschedSlots([]);
      return;
    }
    hospitalApi
      .getDoctorSlots(rescheduleModal.doctor, reschedForm.appointment_date)
      .then((res) => setReschedSlots(res.data.slots || []))
      .catch(() => setReschedSlots([]));
  }, [rescheduleModal, reschedForm.appointment_date]);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      const res = await hospitalApi.updatePatientSelf(profileForm);
      setProfile(res.data);
      showToast('Profile details updated.');
    } catch (err) {
      showToast(extractApiError(err), 'error');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleBookAppointment = async (e) => {
    e.preventDefault();
    try {
      await hospitalApi.createAppointment(bookingForm);
      showToast('Appointment request submitted! Confirmation will be sent via email.');
      setBookingForm((prev) => ({ ...prev, start_time: '', reason: '' }));
      loadAll();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleCancelAppointment = async (appt) => {
    try {
      await hospitalApi.cancelAppointment(appt.id, 'Cancelled by patient via portal');
      showToast('Appointment cancelled.');
      loadAll();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleRescheduleSubmit = async (e) => {
    e.preventDefault();
    try {
      await hospitalApi.rescheduleAppointment(rescheduleModal.id, reschedForm);
      showToast('Appointment rescheduled successfully.');
      setRescheduleModal(null);
      loadAll();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleServerVerifiedOnlinePayment = async (e) => {
    e.preventDefault();
    if (!payingInvoice) return;
    setPayingBusy(true);
    try {
      const initRes = await hospitalApi.initiateOnlinePayment({
        invoice: payingInvoice.id,
        amount: payAmount,
        payment_type: Number(payAmount) >= Number(payingInvoice.balance_due) ? 'FINAL' : 'PARTIAL',
      });
      const orderId = initRes.data.gateway_order_id;
      const gwRes = await hospitalApi.demoGatewayAuthorize(orderId);
      await hospitalApi.verifyOnlinePayment(gwRes.data);
      showToast('Payment verified by gateway! Receipt emailed and ready to download.');
      setPayingInvoice(null);
      loadAll();
    } catch (err) {
      showToast(extractApiError(err, 'Online payment verification failed.'), 'error');
    } finally {
      setPayingBusy(false);
    }
  };

  const todayIso = new Date().toISOString().slice(0, 10);
  const upcomingAppointments = appointments.filter(
    (a) => a.appointment_date >= todayIso && ['PENDING', 'CONFIRMED'].includes(a.status)
  );
  const pastAppointments = appointments.filter(
    (a) => !upcomingAppointments.some((u) => u.id === a.id)
  );
  const filteredDoctors = doctors.filter((d) => !bookingForm.department || d.department === bookingForm.department);

  if (activeTab === 'profile') {
    return (
      <PatientProfileSection
        hospital={hospital}
        profile={profile}
        summary={summary}
        profileForm={profileForm}
        setProfileForm={setProfileForm}
        savingProfile={savingProfile}
        onSaveProfile={handleSaveProfile}
      />
    );
  }

  if (activeTab === 'history') {
    return <PatientHistorySection records={records} labReports={labReports} admissions={admissions} />;
  }

  if (activeTab === 'appointments') {
    return (
      <PatientAppointmentsSection
        hospital={hospital}
        profile={profile}
        departments={departments}
        filteredDoctors={filteredDoctors}
        doctors={doctors}
        bookingForm={bookingForm}
        setBookingForm={setBookingForm}
        slots={slots}
        todayIso={todayIso}
        upcomingAppointments={upcomingAppointments}
        rescheduleModal={rescheduleModal}
        setRescheduleModal={setRescheduleModal}
        reschedForm={reschedForm}
        setReschedForm={setReschedForm}
        reschedSlots={reschedSlots}
        onOpenWhatsApp={onOpenWhatsApp}
        onBookAppointment={handleBookAppointment}
        onCancelAppointment={handleCancelAppointment}
        onRescheduleSubmit={handleRescheduleSubmit}
      />
    );
  }

  if (activeTab === 'appt_history') {
    return <PatientAppointmentHistorySection pastAppointments={pastAppointments} />;
  }

  if (activeTab === 'reports') {
    return <PatientReportsSection labReports={labReports} records={records} prescriptions={prescriptions} showToast={showToast} />;
  }

  if (activeTab === 'payments') {
    return (
      <PatientPaymentsSection
        hospital={hospital}
        invoices={invoices}
        payments={payments}
        payingInvoice={payingInvoice}
        setPayingInvoice={setPayingInvoice}
        payAmount={payAmount}
        setPayAmount={setPayAmount}
        payingBusy={payingBusy}
        onServerVerifiedOnlinePayment={handleServerVerifiedOnlinePayment}
        showToast={showToast}
      />
    );
  }

  return (
    <div className="card" style={{ maxWidth: 720 }}>
      <div className="card-header">
        <div>
          <h2 className="card-title">Contact {hospital.hospital_name}</h2>
          <p className="card-subtitle">Official hospital phone, WhatsApp desk, and address</p>
        </div>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginBottom: 18, fontSize: 14.5 }}>
        <div><strong>Patient ID (UHID):</strong> {profile?.uhid}</div>
        <div><strong>Official Calling Number:</strong> {hospital.calling_number}</div>
        <div><strong>Official WhatsApp Number:</strong> {hospital.whatsapp_number}</div>
        <div><strong>Hospital Email:</strong> {hospital.email}</div>
        <div><strong>Address:</strong> {hospital.address}, {hospital.city}, {hospital.state}</div>
      </div>
      <HospitalContactActions onOpenWhatsApp={() => onOpenWhatsApp({ patientProfile: profile })} />
    </div>
  );
}
