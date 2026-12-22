import React from 'react';
import { BedDouble, CheckCircle2, Download } from 'lucide-react';
import { downloadPrivateFile } from '../../services/apiClient';
import { Badge, Modal } from '../../components/CommonUI';
import { formatDateTime } from '../../utils/formatters';

export function ReceptionAdmitSection({
  hospital,
  patients,
  departments,
  doctors,
  wards,
  rooms,
  beds,
  admitForm,
  setAdmitForm,
  onAdmit,
}) {
  const deptDoctors = doctors.filter((d) => !admitForm.department || d.department === admitForm.department);
  const wardRooms = rooms.filter((r) => !admitForm.ward || r.ward === admitForm.ward);
  const availableBeds = beds.filter((b) => b.status === 'AVAILABLE' && (!admitForm.room || b.room === admitForm.room));

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Admit Patient &amp; Allocate Available Bed</h2>
          <p className="card-subtitle">Only AVAILABLE beds can be allocated. Double allocation is blocked at database level.</p>
        </div>
        <BedDouble size={20} color="var(--brand-primary)" />
      </div>

      <form onSubmit={onAdmit} className="form-grid">
        <div className="form-group">
          <label className="form-label">Select Patient *</label>
          <select
            className="select"
            required
            value={admitForm.patient}
            onChange={(e) => setAdmitForm({ ...admitForm, patient: e.target.value })}
          >
            <option value="">Choose Patient</option>
            {patients.filter((p) => !p.is_currently_admitted).map((p) => (
              <option key={p.id} value={p.id}>
                {p.uhid} | {p.full_name} ({p.mobile_number})
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Admission Date &amp; Time *</label>
          <input
            type="datetime-local"
            className="input"
            required
            value={admitForm.admission_datetime}
            onChange={(e) => setAdmitForm({ ...admitForm, admission_datetime: e.target.value })}
          />
        </div>

        <div className="form-group">
          <label className="form-label">Department *</label>
          <select
            className="select"
            required
            value={admitForm.department}
            onChange={(e) => setAdmitForm({ ...admitForm, department: e.target.value, attending_doctor: '' })}
          >
            <option value="">Select Department</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Attending Doctor *</label>
          <select
            className="select"
            required
            value={admitForm.attending_doctor}
            onChange={(e) => setAdmitForm({ ...admitForm, attending_doctor: e.target.value })}
          >
            <option value="">Select Attending Doctor</option>
            {deptDoctors.map((doc) => (
              <option key={doc.id} value={doc.id}>Dr. {doc.full_name} ({doc.specialization})</option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Available Ward *</label>
          <select
            className="select"
            required
            value={admitForm.ward}
            onChange={(e) => setAdmitForm({ ...admitForm, ward: e.target.value, room: '', bed: '' })}
          >
            <option value="">Select Ward</option>
            {wards.filter((w) => w.available_beds > 0).map((w) => (
              <option key={w.id} value={w.id}>
                {w.name} ({w.available_beds} available)
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Available Room *</label>
          <select
            className="select"
            required
            value={admitForm.room}
            onChange={(e) => setAdmitForm({ ...admitForm, room: e.target.value, bed: '' })}
          >
            <option value="">Select Room</option>
            {wardRooms.filter((r) => r.available_bed_count > 0 && r.status !== 'MAINTENANCE').map((r) => (
              <option key={r.id} value={r.id}>
                Room {r.room_number} ({r.room_type}, {r.available_bed_count} free)
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Available Bed *</label>
          <select
            className="select"
            required
            value={admitForm.bed}
            onChange={(e) => setAdmitForm({ ...admitForm, bed: e.target.value })}
          >
            <option value="">Select Bed</option>
            {availableBeds.map((b) => (
              <option key={b.id} value={b.id}>
                {b.bed_identifier} (Room {b.room_number})
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Admission Fee ({hospital.currency_symbol})</label>
          <input
            type="number"
            step="0.01"
            min="0"
            className="input"
            required
            value={admitForm.admission_fee}
            onChange={(e) => setAdmitForm({ ...admitForm, admission_fee: e.target.value })}
          />
        </div>

        <div className="form-group full">
          <label className="form-label">Admission Reason *</label>
          <textarea
            className="textarea"
            required
            placeholder="Clinical indication / admission notes..."
            value={admitForm.admission_reason}
            onChange={(e) => setAdmitForm({ ...admitForm, admission_reason: e.target.value })}
          />
        </div>

        <div className="form-group full">
          <button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>
            <CheckCircle2 size={16} /> Confirm Admission &amp; Generate Receipt
          </button>
        </div>
      </form>
    </div>
  );
}

export function ReceptionDischargeSection({
  admissions,
  dischargingAdm,
  setDischargingAdm,
  dischargeForm,
  setDischargeForm,
  onDischargeSubmit,
}) {
  const activeAdms = admissions.filter((a) => a.status === 'ACTIVE');
  const historyAdms = admissions.filter((a) => a.status === 'DISCHARGED');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Active Admissions Ready for Discharge</h2>
            <p className="card-subtitle">Verifies billing clearance, frees allocated bed, and sends Discharge Summary PDF</p>
          </div>
        </div>
        {activeAdms.length === 0 ? (
          <div className="alert alert-info">No active inpatient admissions currently.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Admission No</th>
                  <th>Patient (UHID)</th>
                  <th>Ward / Bed</th>
                  <th>Doctor</th>
                  <th>Admitted On</th>
                  <th>Summary Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {activeAdms.map((adm) => (
                  <tr key={adm.id}>
                    <td><strong>{adm.admission_number}</strong></td>
                    <td>{adm.patient_name} ({adm.patient_uhid})</td>
                    <td>{adm.ward_name} / <strong>{adm.bed_identifier}</strong></td>
                    <td>Dr. {adm.attending_doctor_name}</td>
                    <td>{formatDateTime(adm.admission_datetime)}</td>
                    <td><Badge status={adm.discharge?.discharge_summary_status || 'PENDING'} /></td>
                    <td>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={() => downloadPrivateFile(`/admissions/${adm.id}/receipt/`, `${adm.admission_number}.pdf`)}
                        >
                          <Download size={14} /> Receipt
                        </button>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => {
                            setDischargingAdm(adm);
                            setDischargeForm({
                              discharge_datetime: new Date().toISOString().slice(0, 16),
                              discharge_remarks: '',
                              discharge_summary_status: adm.discharge?.discharge_summary_status || 'PENDING',
                            });
                          }}
                        >
                          Discharge Patient
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Completed Discharges History</h2>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Discharge No</th>
                <th>Admission No</th>
                <th>Patient</th>
                <th>Bed Released</th>
                <th>Discharged On</th>
                <th>Document</th>
              </tr>
            </thead>
            <tbody>
              {historyAdms.map((adm) => (
                <tr key={adm.id}>
                  <td><strong>{adm.discharge?.discharge_number || '-'}</strong></td>
                  <td>{adm.admission_number}</td>
                  <td>{adm.patient_name} ({adm.patient_uhid})</td>
                  <td>{adm.bed_identifier}</td>
                  <td>{formatDateTime(adm.discharge?.discharge_datetime)}</td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      onClick={() => downloadPrivateFile(`/admissions/${adm.id}/discharge-document/`, `${adm.discharge?.discharge_number || adm.admission_number}.pdf`)}
                    >
                      <Download size={14} /> Discharge PDF
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={Boolean(dischargingAdm)} title="Confirm Patient Discharge" onClose={() => setDischargingAdm(null)}>
        {dischargingAdm ? (
          <form onSubmit={onDischargeSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div className="alert alert-info">
              Discharging <strong>{dischargingAdm.patient_name}</strong> ({dischargingAdm.patient_uhid}) from bed{' '}
              <strong>{dischargingAdm.bed_identifier}</strong>.
            </div>
            <div className="form-group">
              <label className="form-label">Discharge Date &amp; Time *</label>
              <input
                type="datetime-local"
                className="input"
                required
                value={dischargeForm.discharge_datetime}
                onChange={(e) => setDischargeForm({ ...dischargeForm, discharge_datetime: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Discharge Summary Status</label>
              <select
                className="select"
                value={dischargeForm.discharge_summary_status}
                onChange={(e) => setDischargeForm({ ...dischargeForm, discharge_summary_status: e.target.value })}
              >
                <option value="PENDING">Pending Clinical Summary</option>
                <option value="PREPARED">Prepared by Doctor</option>
                <option value="FINALIZED">Finalized</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Discharge Remarks</label>
              <textarea
                className="textarea"
                placeholder="Discharge clearance and handoff notes..."
                value={dischargeForm.discharge_remarks}
                onChange={(e) => setDischargeForm({ ...dischargeForm, discharge_remarks: e.target.value })}
              />
            </div>
            <button type="submit" className="btn btn-primary">
              Confirm Discharge &amp; Release Bed
            </button>
          </form>
        ) : null}
      </Modal>
    </div>
  );
}
