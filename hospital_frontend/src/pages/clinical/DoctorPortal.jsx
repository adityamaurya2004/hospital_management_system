import React, { useCallback, useEffect, useState } from 'react';
import {
  BedDouble,
  Calendar,
  Download,
  FlaskConical,
  Mail,
  Plus,
  Stethoscope,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { downloadPrivateFile } from '../../services/apiClient';
import { hospitalApi } from '../../services/hmsApi';
import { Badge, EmployeeGreetingBanner, Modal, StatCard } from '../../components/CommonUI';
import { extractApiError, formatDate, formatDateTime } from '../../utils/formatters';
import { DoctorSpecialtyBadge } from '../../utils/specialties';

export function DoctorPortal({ activeTab }) {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [dash, setDash] = useState({ summary: {}, today_appointments: [] });
  const [selfProfile, setSelfProfile] = useState(null);
  const [appointments, setAppointments] = useState([]);
  const [patients, setPatients] = useState([]);
  const [records, setRecords] = useState([]);
  const [admissions, setAdmissions] = useState([]);
  const [labTests, setLabTests] = useState([]);
  const [labRequests, setLabRequests] = useState([]);
  const [medicines, setMedicines] = useState([]);
  const [schedules, setSchedules] = useState([]);

  const [consultForm, setConsultForm] = useState({
    patient: '',
    appointment: '',
    symptoms: '',
    bp: '',
    temp: '',
    diagnosis: '',
    treatment_plan: '',
    consultation_notes: '',
  });
  const [rxModalRecord, setRxModalRecord] = useState(null);
  const [rxForm, setRxForm] = useState({
    instructions: '',
    medicine: '',
    medicine_name: '',
    dosage: '500mg',
    frequency: 'Twice daily',
    duration_days: 5,
    quantity: 10,
  });
  const [labReqForm, setLabReqForm] = useState({
    patient: '',
    patient_uhid: '',
    test: '',
    priority: 'ROUTINE',
    clinical_notes: '',
  });
  const [summaryAdm, setSummaryAdm] = useState(null);
  const [summaryText, setSummaryText] = useState('');
  const [schedForm, setSchedForm] = useState({
    day_of_week: 0,
    start_time: '09:00',
    end_time: '12:00',
    slot_duration_minutes: 20,
  });

  const loadAll = useCallback(async () => {
    try {
      const [dRes, selfRes, aRes, pRes, mrRes, admRes, ltRes, lrRes, mRes] = await Promise.all([
        hospitalApi.getDashboard(),
        hospitalApi.getDoctorSelf(),
        hospitalApi.listAppointments(),
        hospitalApi.listPatients(),
        hospitalApi.listMedicalRecords(),
        hospitalApi.listAdmissions(),
        hospitalApi.listLabTests(),
        hospitalApi.listLabRequests(),
        hospitalApi.listMedicines(),
      ]);
      setDash(dRes.data);
      setSelfProfile(selfRes.data);
      setSchedules(selfRes.data.schedules || []);
      setAppointments(aRes.data.results || aRes.data || []);
      setPatients(pRes.data.results || pRes.data || []);
      setRecords(mrRes.data.results || mrRes.data || []);
      setAdmissions(admRes.data.results || admRes.data || []);
      setLabTests(ltRes.data.results || ltRes.data || []);
      setLabRequests(lrRes.data.results || lrRes.data || []);
      setMedicines(mRes.data.results || mRes.data || []);
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  }, [showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSaveConsult = async (e) => {
    e.preventDefault();
    try {
      await hospitalApi.createMedicalRecord({
        patient: consultForm.patient,
        appointment: consultForm.appointment || null,
        symptoms: consultForm.symptoms,
        vital_signs: { bp: consultForm.bp, temp: consultForm.temp },
        diagnosis: consultForm.diagnosis,
        treatment_plan: consultForm.treatment_plan,
        consultation_notes: consultForm.consultation_notes,
        is_finalized: true,
      });
      showToast('Medical record saved with clinical audit trail.');
      setConsultForm({
        patient: '',
        appointment: '',
        symptoms: '',
        bp: '',
        temp: '',
        diagnosis: '',
        treatment_plan: '',
        consultation_notes: '',
      });
      loadAll();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleIssuePrescription = async (e) => {
    e.preventDefault();
    if (!rxModalRecord) return;
    try {
      await hospitalApi.createPrescription({
        medical_record: rxModalRecord.id,
        instructions: rxForm.instructions,
        medicines: [
          {
            medicine: rxForm.medicine || null,
            medicine_name: rxForm.medicine_name,
            dosage: rxForm.dosage,
            frequency: rxForm.frequency,
            duration_days: Number(rxForm.duration_days),
            quantity: Number(rxForm.quantity),
          },
        ],
      });
      showToast('Prescription issued and emailed to patient.');
      setRxModalRecord(null);
      loadAll();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleRequestLabTest = async (e) => {
    e.preventDefault();
    if (!String(labReqForm.patient_uhid || '').trim() && !labReqForm.patient) {
      showToast('Patient ID (UHID) is mandatory to send a lab request.', 'error');
      return;
    }
    try {
      await hospitalApi.createLabRequest({
        patient: labReqForm.patient || null,
        patient_uhid: labReqForm.patient_uhid.trim(),
        test: labReqForm.test,
        priority: labReqForm.priority,
        clinical_notes: labReqForm.clinical_notes,
      });
      showToast(`Lab request sent with Doctor Emp ID ${selfProfile?.employee_id || selfProfile?.employee_code || ''}.`);
      setLabReqForm({ patient: '', patient_uhid: '', test: '', priority: 'ROUTINE', clinical_notes: '' });
      loadAll();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleSaveDischargeSummary = async (e) => {
    e.preventDefault();
    if (!summaryAdm) return;
    try {
      await hospitalApi.prepareDischargeSummary(summaryAdm.id, {
        discharge_summary_text: summaryText,
        discharge_summary_status: 'FINALIZED',
      });
      showToast('Clinical discharge summary saved.');
      setSummaryAdm(null);
      loadAll();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  if (activeTab === 'dashboard') {
    const s = dash.summary || {};
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <EmployeeGreetingBanner
          user={user}
          departmentName={selfProfile?.department_name || 'Clinical Consultation Department'}
          badgeLabel="Medical Consultant"
          rightSlot={
            selfProfile ? (
              <DoctorSpecialtyBadge
                specialization={selfProfile.specialization}
                departmentName={selfProfile.department_name}
              />
            ) : null
          }
          subtitle={
            selfProfile
              ? `Dr. ${selfProfile.full_name} (${selfProfile.specialization}) \u2022 Consultations, prescriptions, lab reviews & discharge summaries.`
              : undefined
          }
        />
        <div className="stats-grid">
          <StatCard label="Today's Appointments" value={s.today_appointments_count ?? 0} icon={Calendar} />
          <StatCard label="Assigned Inpatients" value={s.assigned_inpatients_count ?? 0} icon={BedDouble} />
          <StatCard label="Pending Lab Reviews" value={s.pending_lab_reviews_count ?? 0} icon={FlaskConical} />
          <StatCard label="Consultations Authored" value={s.medical_records_authored ?? 0} icon={Stethoscope} />
        </div>
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Today&apos;s Schedule</h2>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Appt No</th>
                  <th>Patient (UHID)</th>
                  <th>Slot</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {(dash.today_appointments || []).map((a) => (
                  <tr key={a.id}>
                    <td><strong>{a.appointment_number}</strong></td>
                    <td>{a.patient_name} ({a.patient_uhid})</td>
                    <td>{a.start_time}</td>
                    <td><Badge status={a.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  if (activeTab === 'appointments') {
    return (
      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Assigned Appointments</h2>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Ref</th>
                <th>Patient</th>
                <th>Date &amp; Slot</th>
                <th>Reason</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {appointments.map((a) => (
                <tr key={a.id}>
                  <td><strong>{a.appointment_number}</strong></td>
                  <td>{a.patient_name} ({a.patient_uhid})</td>
                  <td>{formatDate(a.appointment_date)} {a.start_time.slice(0, 5)}</td>
                  <td>{a.reason || '-'}</td>
                  <td><Badge status={a.status} /></td>
                  <td>
                    {['PENDING', 'CONFIRMED'].includes(a.status) ? (
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={async () => {
                          await hospitalApi.completeAppointment(a.id);
                          showToast('Consultation completed.');
                          loadAll();
                        }}
                      >
                        Complete
                      </button>
                    ) : '-'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (activeTab === 'patients') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Record Clinical Consultation &amp; Diagnosis</h2>
          </div>
          <form onSubmit={handleSaveConsult} className="form-grid">
            <div className="form-group">
              <label className="form-label">Assigned Patient *</label>
              <select className="select" required value={consultForm.patient} onChange={(e) => setConsultForm({ ...consultForm, patient: e.target.value })}>
                <option value="">Select Patient</option>
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>{p.uhid} | {p.full_name}</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Linked Appointment (Optional)</label>
              <select className="select" value={consultForm.appointment} onChange={(e) => setConsultForm({ ...consultForm, appointment: e.target.value })}>
                <option value="">Direct / Inpatient Consultation</option>
                {appointments.filter((a) => !consultForm.patient || a.patient === consultForm.patient).map((a) => (
                  <option key={a.id} value={a.id}>{a.appointment_number} ({a.appointment_date})</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Blood Pressure</label>
              <input className="input" placeholder="120/80 mmHg" value={consultForm.bp} onChange={(e) => setConsultForm({ ...consultForm, bp: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label">Temperature</label>
              <input className="input" placeholder="98.6 F" value={consultForm.temp} onChange={(e) => setConsultForm({ ...consultForm, temp: e.target.value })} />
            </div>
            <div className="form-group full">
              <label className="form-label">Symptoms *</label>
              <textarea className="textarea" required value={consultForm.symptoms} onChange={(e) => setConsultForm({ ...consultForm, symptoms: e.target.value })} />
            </div>
            <div className="form-group full">
              <label className="form-label">Diagnosis *</label>
              <textarea className="textarea" required value={consultForm.diagnosis} onChange={(e) => setConsultForm({ ...consultForm, diagnosis: e.target.value })} />
            </div>
            <div className="form-group full">
              <label className="form-label">Treatment Plan *</label>
              <textarea className="textarea" required value={consultForm.treatment_plan} onChange={(e) => setConsultForm({ ...consultForm, treatment_plan: e.target.value })} />
            </div>
            <div className="form-group full">
              <label className="form-label">Consultation Notes</label>
              <input className="input" value={consultForm.consultation_notes} onChange={(e) => setConsultForm({ ...consultForm, consultation_notes: e.target.value })} />
            </div>
            <div className="form-group full">
              <button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>
                Save Clinical Record
              </button>
            </div>
          </form>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Patient Medical History &amp; Prescriptions</h2>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Record No</th>
                  <th>Patient (UHID)</th>
                  <th>Date</th>
                  <th>Diagnosis</th>
                  <th>Prescriptions</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {records.map((r) => (
                  <tr key={r.id}>
                    <td><strong>{r.record_number}</strong></td>
                    <td>{r.patient_name} ({r.patient_uhid})</td>
                    <td>{formatDateTime(r.visit_date)}</td>
                    <td>{r.diagnosis}</td>
                    <td>{r.prescriptions?.map((rx) => rx.prescription_number).join(', ') || 'None'}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        <button type="button" className="btn btn-primary btn-sm" onClick={() => setRxModalRecord(r)}>
                          + Prescribe
                        </button>
                        <button type="button" className="btn btn-outline btn-sm" onClick={() => downloadPrivateFile(`/medical-records/${r.id}/pdf/`, `${r.record_number}.pdf`)}>
                          <Download size={14} /> PDF
                        </button>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={async () => {
                            try {
                              const res = await hospitalApi.sendMedicalRecordEmail(r.id);
                              showToast(res.data?.detail || `Report ${r.record_number} sent to patient email.`);
                            } catch (err) {
                              showToast(extractApiError(err, 'Failed to email medical report.'), 'error');
                            }
                          }}
                        >
                          <Mail size={14} /> Email Report
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <Modal open={Boolean(rxModalRecord)} title="Issue Medical Prescription" onClose={() => setRxModalRecord(null)}>
          <form onSubmit={handleIssuePrescription} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div className="form-group">
              <label className="form-label">Pharmacy Catalog Medicine (Optional)</label>
              <select
                className="select"
                value={rxForm.medicine}
                onChange={(e) => {
                  const found = medicines.find((m) => m.id === e.target.value);
                  setRxForm({
                    ...rxForm,
                    medicine: e.target.value,
                    medicine_name: found ? found.name : rxForm.medicine_name,
                  });
                }}
              >
                <option value="">Custom / Free-text medicine</option>
                {medicines.map((m) => (
                  <option key={m.id} value={m.id}>{m.name} ({m.stock_quantity} in stock)</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Medicine Name *</label>
              <input className="input" required value={rxForm.medicine_name} onChange={(e) => setRxForm({ ...rxForm, medicine_name: e.target.value })} />
            </div>
            <div className="form-grid">
              <div className="form-group">
                <label className="form-label">Dosage *</label>
                <input className="input" required value={rxForm.dosage} onChange={(e) => setRxForm({ ...rxForm, dosage: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Frequency *</label>
                <input className="input" required value={rxForm.frequency} onChange={(e) => setRxForm({ ...rxForm, frequency: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Duration (Days)</label>
                <input type="number" min="1" className="input" required value={rxForm.duration_days} onChange={(e) => setRxForm({ ...rxForm, duration_days: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label">Quantity</label>
                <input type="number" min="1" className="input" required value={rxForm.quantity} onChange={(e) => setRxForm({ ...rxForm, quantity: e.target.value })} />
              </div>
            </div>
            <div className="form-group">
              <label className="form-label">Instructions</label>
              <input className="input" value={rxForm.instructions} onChange={(e) => setRxForm({ ...rxForm, instructions: e.target.value })} />
            </div>
            <button type="submit" className="btn btn-primary">Issue &amp; Email Prescription PDF</button>
          </form>
        </Modal>
      </div>
    );
  }

  if (activeTab === 'admissions') {
    return (
      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Assigned Inpatients &amp; Discharge Summaries</h2>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Admission No</th>
                <th>Patient</th>
                <th>Ward / Bed</th>
                <th>Status</th>
                <th>Summary Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {admissions.map((adm) => (
                <tr key={adm.id}>
                  <td><strong>{adm.admission_number}</strong></td>
                  <td>{adm.patient_name} ({adm.patient_uhid})</td>
                  <td>{adm.ward_name} / {adm.bed_identifier}</td>
                  <td><Badge status={adm.status} /></td>
                  <td><Badge status={adm.discharge?.discharge_summary_status || 'PENDING'} /></td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => {
                        setSummaryAdm(adm);
                        setSummaryText(adm.discharge?.discharge_summary_text || '');
                      }}
                    >
                      Prepare Summary
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <Modal open={Boolean(summaryAdm)} title="Clinical Discharge Summary" onClose={() => setSummaryAdm(null)}>
          <form onSubmit={handleSaveDischargeSummary} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div className="form-group">
              <label className="form-label">Clinical Discharge Summary &amp; Follow-up Advice *</label>
              <textarea className="textarea" rows={6} required value={summaryText} onChange={(e) => setSummaryText(e.target.value)} />
            </div>
            <button type="submit" className="btn btn-primary">Finalize Clinical Summary</button>
          </form>
        </Modal>
      </div>
    );
  }

  if (activeTab === 'laboratory') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Request Diagnostic Laboratory Test</h2>
              <p className="card-subtitle">
                Patient ID (UHID) is mandatory &bull; Doctor Employee ID:{' '}
                <strong>{selfProfile?.employee_id || selfProfile?.employee_code || 'Assigned'}</strong>
              </p>
            </div>
          </div>
          <form onSubmit={handleRequestLabTest} className="form-grid">
            <div className="form-group">
              <label className="form-label">Select Patient</label>
              <select
                className="select"
                value={labReqForm.patient}
                onChange={(e) => {
                  const selId = e.target.value;
                  const pObj = patients.find((p) => p.id === selId);
                  setLabReqForm({
                    ...labReqForm,
                    patient: selId,
                    patient_uhid: pObj ? pObj.uhid : labReqForm.patient_uhid,
                  });
                }}
              >
                <option value="">Choose from directory or type Patient ID below</option>
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>{p.uhid} | {p.full_name}</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Patient ID (UHID) *</label>
              <input
                className="input"
                required
                placeholder="e.g. HMS-2026-000001"
                value={labReqForm.patient_uhid}
                onChange={(e) => {
                  const uhidVal = e.target.value;
                  const matched = patients.find((p) => p.uhid.toLowerCase() === uhidVal.trim().toLowerCase());
                  setLabReqForm({
                    ...labReqForm,
                    patient_uhid: uhidVal,
                    patient: matched ? matched.id : '',
                  });
                }}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Laboratory Test *</label>
              <select className="select" required value={labReqForm.test} onChange={(e) => setLabReqForm({ ...labReqForm, test: e.target.value })}>
                <option value="">Select Test</option>
                {labTests.map((t) => (
                  <option key={t.id} value={t.id}>{t.name} ({t.test_code})</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Priority</label>
              <select className="select" value={labReqForm.priority} onChange={(e) => setLabReqForm({ ...labReqForm, priority: e.target.value })}>
                <option value="ROUTINE">Routine</option>
                <option value="URGENT">Urgent</option>
                <option value="STAT">STAT</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Clinical Notes</label>
              <input className="input" value={labReqForm.clinical_notes} onChange={(e) => setLabReqForm({ ...labReqForm, clinical_notes: e.target.value })} />
            </div>
            <div className="form-group full">
              <button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Send Lab Request</button>
            </div>
          </form>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Laboratory Results Review</h2>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Request No</th>
                  <th>Doctor Emp ID</th>
                  <th>Patient</th>
                  <th>Test</th>
                  <th>Status</th>
                  <th>Result</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {labRequests.map((lr) => (
                  <tr key={lr.id}>
                    <td><strong>{lr.request_number}</strong></td>
                    <td><strong>{lr.doctor_employee_id || '-'}</strong></td>
                    <td>{lr.patient_name} ({lr.patient_uhid})</td>
                    <td>{lr.test_name}</td>
                    <td><Badge status={lr.status} /></td>
                    <td>{lr.report ? `${lr.report.result_value} (${lr.report.is_abnormal ? 'ABNORMAL' : 'Normal'})` : 'Pending'}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 6 }}>
                        {lr.report && lr.status === 'RESULT_RECORDED' ? (
                          <button type="button" className="btn btn-primary btn-sm" onClick={async () => { await hospitalApi.verifyLabReport(lr.report.id); showToast('Report verified & emailed!'); loadAll(); }}>
                            Verify &amp; Release
                          </button>
                        ) : null}
                        {lr.report ? (
                          <>
                            <button type="button" className="btn btn-outline btn-sm" onClick={() => downloadPrivateFile(`/laboratory/reports/${lr.report.id}/download/`, `${lr.report.report_number}.pdf`)}>
                              <Download size={14} /> PDF
                            </button>
                            {lr.status === 'VERIFIED' ? (
                              <button
                                type="button"
                                className="btn btn-outline btn-sm"
                                onClick={async () => {
                                  try {
                                    const res = await hospitalApi.sendLabReportEmail(lr.report.id);
                                    showToast(res.data?.detail || 'Lab report sent from server to Patient email!');
                                  } catch (err) {
                                    showToast(extractApiError(err, 'Failed to email lab report.'), 'error');
                                  }
                                }}
                              >
                                <Mail size={14} /> Email Patient
                              </button>
                            ) : null}
                          </>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Doctor Availability Status</h2>
            <p className="card-subtitle">Department: {selfProfile?.department_name} &bull; {selfProfile?.specialization}</p>
          </div>
          <button
            type="button"
            className={`btn ${selfProfile?.is_available ? 'btn-primary' : 'btn-outline'}`}
            onClick={async () => {
              await hospitalApi.updateDoctorSelf({ is_available: !selfProfile?.is_available });
              showToast('Availability updated.');
              loadAll();
            }}
          >
            {selfProfile?.is_available ? 'Currently Available (Click to Pause)' : 'Unavailable (Click to Enable)'}
          </button>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Weekly Schedule Slots</h2>
        </div>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await hospitalApi.createDoctorSchedule({ ...schedForm, doctor: selfProfile.id });
              showToast('Schedule slot added.');
              loadAll();
            } catch (err) {
              showToast(extractApiError(err), 'error');
            }
          }}
          className="form-grid"
          style={{ marginBottom: 16 }}
        >
          <div className="form-group">
            <label className="form-label">Day of Week</label>
            <select className="select" value={schedForm.day_of_week} onChange={(e) => setSchedForm({ ...schedForm, day_of_week: Number(e.target.value) })}>
              {['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map((day, idx) => (
                <option key={day} value={idx}>{day}</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Slot Duration (Minutes)</label>
            <input type="number" min="5" className="input" value={schedForm.slot_duration_minutes} onChange={(e) => setSchedForm({ ...schedForm, slot_duration_minutes: Number(e.target.value) })} />
          </div>
          <div className="form-group">
            <label className="form-label">Start Time</label>
            <input type="time" className="input" value={schedForm.start_time} onChange={(e) => setSchedForm({ ...schedForm, start_time: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">End Time</label>
            <input type="time" className="input" value={schedForm.end_time} onChange={(e) => setSchedForm({ ...schedForm, end_time: e.target.value })} />
          </div>
          <div className="form-group full">
            <button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>
              <Plus size={15} /> Add Schedule Block
            </button>
          </div>
        </form>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Day</th>
                <th>Window</th>
                <th>Slot Length</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {schedules.map((s) => (
                <tr key={s.id}>
                  <td><strong>{s.day_name}</strong></td>
                  <td>{s.start_time.slice(0, 5)} - {s.end_time.slice(0, 5)}</td>
                  <td>{s.slot_duration_minutes} mins</td>
                  <td>
                    <button type="button" className="btn btn-danger btn-sm" onClick={async () => { await hospitalApi.deleteDoctorSchedule(s.id); loadAll(); }}>
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
