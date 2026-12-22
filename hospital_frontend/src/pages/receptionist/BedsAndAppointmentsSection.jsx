import React from 'react';
import { hospitalApi } from '../../services/hmsApi';
import { Badge } from '../../components/CommonUI';
import { formatDate, formatDateTime } from '../../utils/formatters';

export function ReceptionBedsSection({
  wards,
  beds,
  bedStatusFilter,
  setBedStatusFilter,
  bedWardFilter,
  setBedWardFilter,
  onToggleBedStatus,
}) {
  const filteredBeds = beds.filter(
    (b) => (!bedStatusFilter || b.status === bedStatusFilter) && (!bedWardFilter || b.ward_id === bedWardFilter)
  );

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Room &amp; Bed Occupancy Board</h2>
          <p className="card-subtitle">Real-time room, ward, bed availability, admitted patient, and discharge status</p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <select className="select" style={{ width: 'auto' }} value={bedWardFilter} onChange={(e) => setBedWardFilter(e.target.value)}>
            <option value="">All Wards</option>
            {wards.map((w) => (
              <option key={w.id} value={w.id}>{w.name}</option>
            ))}
          </select>
          <select className="select" style={{ width: 'auto' }} value={bedStatusFilter} onChange={(e) => setBedStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="AVAILABLE">Available</option>
            <option value="OCCUPIED">Occupied</option>
            <option value="RESERVED">Reserved</option>
            <option value="MAINTENANCE">Maintenance</option>
          </select>
        </div>
      </div>

      <div className="bed-grid">
        {filteredBeds.map((b) => (
          <div key={b.id} className="bed-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <strong>{b.bed_identifier}</strong>
              <Badge status={b.status} />
            </div>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
              <div><strong>Ward:</strong> {b.ward_name}</div>
              <div><strong>Room:</strong> {b.room_number} ({b.room_type})</div>
              <div><strong>Bed No:</strong> {b.bed_number}</div>
              {b.current_admission ? (
                <div style={{ marginTop: 6, paddingTop: 6, borderTop: '1px solid var(--border-subtle)' }}>
                  <div><strong>Patient:</strong> {b.current_admission.patient_name} ({b.current_admission.patient_uhid})</div>
                  <div><strong>Admitted:</strong> {formatDateTime(b.current_admission.admission_datetime)}</div>
                  <div><strong>Discharge Status:</strong> {b.current_admission.discharge_status}</div>
                </div>
              ) : (
                <div style={{ marginTop: 6, color: 'var(--text-muted)' }}>No active patient assigned</div>
              )}
            </div>
            {b.status !== 'OCCUPIED' ? (
              <div style={{ display: 'flex', gap: 6, marginTop: 'auto', paddingTop: 6 }}>
                {b.status !== 'AVAILABLE' ? (
                  <button type="button" className="btn btn-outline btn-sm" onClick={() => onToggleBedStatus(b.id, 'AVAILABLE')}>
                    Mark Available
                  </button>
                ) : null}
                {b.status !== 'RESERVED' ? (
                  <button type="button" className="btn btn-outline btn-sm" onClick={() => onToggleBedStatus(b.id, 'RESERVED')}>
                    Reserve
                  </button>
                ) : null}
                {b.status !== 'MAINTENANCE' ? (
                  <button type="button" className="btn btn-outline btn-sm" onClick={() => onToggleBedStatus(b.id, 'MAINTENANCE')}>
                    Maintenance
                  </button>
                ) : null}
              </div>
            ) : null}
          </div>
        ))}
      </div>
    </div>
  );
}

export function ReceptionAppointmentsSection({
  patients,
  departments,
  doctors,
  appointments,
  apptForm,
  setApptForm,
  apptSlots,
  onCreateAppointment,
  showToast,
  loadData,
}) {
  const deptDoctors = doctors.filter((d) => !apptForm.department || d.department === apptForm.department);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Book / Confirm Walk-in or WhatsApp Appointment</h2>
            <p className="card-subtitle">Verify patient and confirm booking to dispatch confirmation email</p>
          </div>
        </div>
        <form onSubmit={onCreateAppointment} className="form-grid">
          <div className="form-group">
            <label className="form-label">Patient *</label>
            <select className="select" required value={apptForm.patient} onChange={(e) => setApptForm({ ...apptForm, patient: e.target.value })}>
              <option value="">Select Patient</option>
              {patients.map((p) => (
                <option key={p.id} value={p.id}>{p.uhid} | {p.full_name} ({p.mobile_number})</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Booking Source</label>
            <select className="select" value={apptForm.booking_source} onChange={(e) => setApptForm({ ...apptForm, booking_source: e.target.value })}>
              <option value="RECEPTION">Reception Desk</option>
              <option value="WHATSAPP_REQUEST">WhatsApp Appointment Request</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Department *</label>
            <select className="select" required value={apptForm.department} onChange={(e) => setApptForm({ ...apptForm, department: e.target.value, doctor: '', start_time: '' })}>
              <option value="">Select Department</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Doctor *</label>
            <select className="select" required value={apptForm.doctor} onChange={(e) => setApptForm({ ...apptForm, doctor: e.target.value, start_time: '' })}>
              <option value="">Select Doctor</option>
              {deptDoctors.map((doc) => (
                <option key={doc.id} value={doc.id}>Dr. {doc.full_name}</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Date *</label>
            <input type="date" className="input" required value={apptForm.appointment_date} onChange={(e) => setApptForm({ ...apptForm, appointment_date: e.target.value, start_time: '' })} />
          </div>
          <div className="form-group">
            <label className="form-label">Available Time Slot *</label>
            <select className="select" required value={apptForm.start_time} onChange={(e) => setApptForm({ ...apptForm, start_time: e.target.value })}>
              <option value="">Select Slot</option>
              {apptSlots.filter((s) => s.is_available).map((s) => (
                <option key={s.start_time} value={s.start_time}>{s.start_time} - {s.end_time}</option>
              ))}
            </select>
          </div>
          <div className="form-group full">
            <label className="form-label">Reason / Notes</label>
            <input className="input" value={apptForm.reason} onChange={(e) => setApptForm({ ...apptForm, reason: e.target.value })} />
          </div>
          <div className="form-group full">
            <button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>
              Confirm &amp; Book Appointment
            </button>
          </div>
        </form>
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">All Appointments</h2>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Ref No</th>
                <th>Patient (UHID)</th>
                <th>Doctor / Dept</th>
                <th>Date &amp; Time</th>
                <th>Source</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {appointments.map((a) => (
                <tr key={a.id}>
                  <td><strong>{a.appointment_number}</strong></td>
                  <td>{a.patient_name} ({a.patient_uhid})</td>
                  <td>Dr. {a.doctor_name} ({a.department_name})</td>
                  <td>{formatDate(a.appointment_date)} {a.start_time.slice(0, 5)}</td>
                  <td>{a.booking_source}</td>
                  <td><Badge status={a.status} /></td>
                  <td>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      {a.status === 'PENDING' ? (
                        <button type="button" className="btn btn-primary btn-sm" onClick={async () => { await hospitalApi.confirmAppointment(a.id); showToast('Confirmed!'); loadData(); }}>
                          Confirm
                        </button>
                      ) : null}
                      {['PENDING', 'CONFIRMED'].includes(a.status) ? (
                        <>
                          <button type="button" className="btn btn-outline btn-sm" onClick={async () => { await hospitalApi.markNoShowAppointment(a.id); showToast('Marked No Show'); loadData(); }}>
                            No Show
                          </button>
                          <button type="button" className="btn btn-danger btn-sm" onClick={async () => { await hospitalApi.cancelAppointment(a.id, 'Cancelled by reception'); showToast('Cancelled'); loadData(); }}>
                            Cancel
                          </button>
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
