import React, { useCallback, useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { hospitalApi } from '../services/hmsApi';
import { extractApiError, getLocalTodayIso } from '../utils/formatters';
import { ReceptionDashboardSection, ReceptionPatientsSection } from './receptionist/DashboardAndPatientsSection';
import { ReceptionAdmitSection, ReceptionDischargeSection } from './receptionist/AdmissionDischargeSection';
import { ReceptionAppointmentsSection, ReceptionBedsSection } from './receptionist/BedsAndAppointmentsSection';
import { ReceptionBillingSection } from './receptionist/BillingDeskSection';

export function ReceptionistPortal({ activeTab, onNavigate }) {
  const { user, hospital } = useAuth();
  const { showToast } = useToast();

  const [dash, setDash] = useState({ beds: {}, summary: {}, upcoming_appointments: [] });
  const [patients, setPatients] = useState([]);
  const [patientSearch, setPatientSearch] = useState('');
  const [dupMatches, setDupMatches] = useState([]);

  const [departments, setDepartments] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [wards, setWards] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [beds, setBeds] = useState([]);
  const [bedStatusFilter, setBedStatusFilter] = useState('');
  const [bedWardFilter, setBedWardFilter] = useState('');

  const [admissions, setAdmissions] = useState([]);
  const [appointments, setAppointments] = useState([]);
  const [invoices, setInvoices] = useState([]);

  const [regForm, setRegForm] = useState({
    full_name: '',
    date_of_birth: '',
    gender: 'MALE',
    mobile_number: '',
    email: '',
    address: '',
    city: '',
    emergency_contact_name: '',
    emergency_contact_phone: '',
    emergency_contact_relation: '',
    blood_group: '',
  });

  const [admitForm, setAdmitForm] = useState({
    patient: '',
    admission_datetime: new Date().toISOString().slice(0, 16),
    department: '',
    attending_doctor: '',
    ward: '',
    room: '',
    bed: '',
    admission_reason: '',
    admission_fee: '500.00',
  });

  const [dischargingAdm, setDischargingAdm] = useState(null);
  const [dischargeForm, setDischargeForm] = useState({
    discharge_datetime: new Date().toISOString().slice(0, 16),
    discharge_remarks: '',
    discharge_summary_status: 'PENDING',
  });

  const [apptForm, setApptForm] = useState({
    patient: '',
    department: '',
    doctor: '',
    appointment_date: new Date().toISOString().slice(0, 10),
    start_time: '',
    booking_source: 'RECEPTION',
    reason: '',
    auto_confirm: true,
  });
  const [apptSlots, setApptSlots] = useState([]);

  const [collectingInv, setCollectingInv] = useState(null);
  const [payForm, setPayForm] = useState({ amount: '', payment_method: 'CASH', payment_type: 'FINAL', notes: '' });
  const [addItemModal, setAddItemModal] = useState(null);
  const [chargeForm, setChargeForm] = useState({ charge_type: 'OTHER', description: '', quantity: '1', unit_price: '' });
  const [newBillModal, setNewBillModal] = useState(false);
  const [newBillForm, setNewBillForm] = useState({
    patient: '',
    bill_type: 'GENERAL',
    charge_type: 'OTHER',
    description: '',
    quantity: '1',
    unit_price: '',
  });

  const loadData = useCallback(async () => {
    try {
      const [dRes, pRes, deptRes, docRes, wRes, rRes, bRes, admRes, aptRes, invRes] = await Promise.all([
        hospitalApi.getDashboard(),
        hospitalApi.listPatients({ search: patientSearch }),
        hospitalApi.listDepartments(),
        hospitalApi.listDoctors(),
        hospitalApi.listWards(),
        hospitalApi.listRooms(),
        hospitalApi.listBeds(),
        hospitalApi.listAdmissions(),
        hospitalApi.listAppointments(),
        hospitalApi.listInvoices(),
      ]);
      setDash(dRes.data);
      setPatients(pRes.data.results || pRes.data || []);
      setDepartments(deptRes.data.results || deptRes.data || []);
      setDoctors(docRes.data.results || docRes.data || []);
      setWards(wRes.data.results || wRes.data || []);
      setRooms(rRes.data.results || rRes.data || []);
      setBeds(bRes.data.results || bRes.data || []);
      setAdmissions(admRes.data.results || admRes.data || []);
      setAppointments(aptRes.data.results || aptRes.data || []);
      setInvoices(invRes.data.results || invRes.data || []);
    } catch (err) {
      showToast(extractApiError(err, 'Failed to load reception workspace.'), 'error');
    }
  }, [patientSearch, showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    const mobile = regForm.mobile_number.trim();
    const email = regForm.email.trim();
    if (mobile.length < 7 && !email.includes('@')) {
      setDupMatches([]);
      return;
    }
    const timer = setTimeout(() => {
      hospitalApi
        .checkDuplicatePatient({ mobile, email })
        .then((res) => setDupMatches(res.data.matches || []))
        .catch(() => {});
    }, 350);
    return () => clearTimeout(timer);
  }, [regForm.mobile_number, regForm.email]);

  useEffect(() => {
    if (!apptForm.doctor || !apptForm.appointment_date) {
      setApptSlots([]);
      return;
    }
    hospitalApi
      .getDoctorSlots(apptForm.doctor, apptForm.appointment_date)
      .then((res) => setApptSlots(res.data.slots || []))
      .catch(() => setApptSlots([]));
  }, [apptForm.doctor, apptForm.appointment_date]);

  const handleRegisterPatient = async (e) => {
    e.preventDefault();
    if (regForm.date_of_birth && regForm.date_of_birth > getLocalTodayIso()) {
      showToast('Date of birth cannot be after today.', 'error');
      return;
    }
    try {
      const res = await hospitalApi.createPatient(regForm);
      showToast(`Registered ${res.data.full_name} (UHID: ${res.data.uhid})`);
      setRegForm({
        full_name: '',
        date_of_birth: '',
        gender: 'MALE',
        mobile_number: '',
        email: '',
        address: '',
        city: '',
        emergency_contact_name: '',
        emergency_contact_phone: '',
        emergency_contact_relation: '',
        blood_group: '',
      });
      loadData();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleAdmit = async (e) => {
    e.preventDefault();
    try {
      const res = await hospitalApi.createAdmission({
        ...admitForm,
        admission_datetime: new Date(admitForm.admission_datetime).toISOString(),
      });
      showToast(`Patient admitted! Ref: ${res.data.admission_number}`);
      setAdmitForm({
        patient: '',
        admission_datetime: new Date().toISOString().slice(0, 16),
        department: '',
        attending_doctor: '',
        ward: '',
        room: '',
        bed: '',
        admission_reason: '',
        admission_fee: '500.00',
      });
      loadData();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleDischargeSubmit = async (e) => {
    e.preventDefault();
    if (!dischargingAdm) return;
    try {
      await hospitalApi.dischargeAdmission(dischargingAdm.id, {
        ...dischargeForm,
        discharge_datetime: new Date(dischargeForm.discharge_datetime).toISOString(),
      });
      showToast(`Discharged ${dischargingAdm.patient_name}. Bed ${dischargingAdm.bed_identifier} is now Available.`);
      setDischargingAdm(null);
      loadData();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleToggleBedStatus = async (bedId, nextStatus) => {
    try {
      await hospitalApi.setBedStatus(bedId, nextStatus);
      showToast(`Bed updated to ${nextStatus}.`);
      loadData();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleCreateAppointment = async (e) => {
    e.preventDefault();
    try {
      await hospitalApi.createAppointment(apptForm);
      showToast('Appointment created and notification sent.');
      setApptForm((prev) => ({ ...prev, start_time: '', reason: '' }));
      loadData();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleCollectPayment = async (e) => {
    e.preventDefault();
    if (!collectingInv) return;
    try {
      await hospitalApi.recordOfflinePayment({ invoice: collectingInv.id, ...payForm });
      showToast('Payment recorded and PDF receipt sent to patient.');
      setCollectingInv(null);
      loadData();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleAddChargeItem = async (e) => {
    e.preventDefault();
    if (!addItemModal) return;
    try {
      await hospitalApi.addInvoiceItem(addItemModal.id, chargeForm);
      showToast('Charge added to invoice.');
      setAddItemModal(null);
      setChargeForm({ charge_type: 'OTHER', description: '', quantity: '1', unit_price: '' });
      loadData();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleCreatePatientBill = async (e) => {
    e.preventDefault();
    try {
      await hospitalApi.createInvoice({
        patient: newBillForm.patient,
        bill_type: newBillForm.bill_type,
        items: [
          {
            charge_type: newBillForm.charge_type,
            description: newBillForm.description,
            quantity: newBillForm.quantity,
            unit_price: newBillForm.unit_price,
          },
        ],
      });
      showToast('Patient bill / invoice created with PDF.');
      setNewBillModal(false);
      setNewBillForm({
        patient: '',
        bill_type: 'GENERAL',
        charge_type: 'OTHER',
        description: '',
        quantity: '1',
        unit_price: '',
      });
      loadData();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  if (activeTab === 'dashboard') {
    return (
      <ReceptionDashboardSection
        user={user}
        dash={dash}
        onNavigate={onNavigate}
        showToast={showToast}
        loadData={loadData}
      />
    );
  }

  if (activeTab === 'patients') {
    return (
      <ReceptionPatientsSection
        patients={patients}
        patientSearch={patientSearch}
        setPatientSearch={setPatientSearch}
        dupMatches={dupMatches}
        regForm={regForm}
        setRegForm={setRegForm}
        onRegisterPatient={handleRegisterPatient}
      />
    );
  }

  if (activeTab === 'admit') {
    return (
      <ReceptionAdmitSection
        hospital={hospital}
        patients={patients}
        departments={departments}
        doctors={doctors}
        wards={wards}
        rooms={rooms}
        beds={beds}
        admitForm={admitForm}
        setAdmitForm={setAdmitForm}
        onAdmit={handleAdmit}
      />
    );
  }

  if (activeTab === 'discharge') {
    return (
      <ReceptionDischargeSection
        admissions={admissions}
        dischargingAdm={dischargingAdm}
        setDischargingAdm={setDischargingAdm}
        dischargeForm={dischargeForm}
        setDischargeForm={setDischargeForm}
        onDischargeSubmit={handleDischargeSubmit}
      />
    );
  }

  if (activeTab === 'beds') {
    return (
      <ReceptionBedsSection
        wards={wards}
        beds={beds}
        bedStatusFilter={bedStatusFilter}
        setBedStatusFilter={setBedStatusFilter}
        bedWardFilter={bedWardFilter}
        setBedWardFilter={setBedWardFilter}
        onToggleBedStatus={handleToggleBedStatus}
      />
    );
  }

  if (activeTab === 'appointments') {
    return (
      <ReceptionAppointmentsSection
        patients={patients}
        departments={departments}
        doctors={doctors}
        appointments={appointments}
        apptForm={apptForm}
        setApptForm={setApptForm}
        apptSlots={apptSlots}
        onCreateAppointment={handleCreateAppointment}
        showToast={showToast}
        loadData={loadData}
      />
    );
  }

  return (
    <ReceptionBillingSection
      hospital={hospital}
      patients={patients}
      invoices={invoices}
      collectingInv={collectingInv}
      setCollectingInv={setCollectingInv}
      payForm={payForm}
      setPayForm={setPayForm}
      addItemModal={addItemModal}
      setAddItemModal={setAddItemModal}
      chargeForm={chargeForm}
      setChargeForm={setChargeForm}
      newBillModal={newBillModal}
      setNewBillModal={setNewBillModal}
      newBillForm={newBillForm}
      setNewBillForm={setNewBillForm}
      onCollectPayment={handleCollectPayment}
      onAddChargeItem={handleAddChargeItem}
      onCreatePatientBill={handleCreatePatientBill}
      showToast={showToast}
    />
  );
}
