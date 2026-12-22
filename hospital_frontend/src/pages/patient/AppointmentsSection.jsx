import React from 'react';
import { MessageCircle, RefreshCw } from 'lucide-react';
import { Badge, Modal } from '../../components/CommonUI';
import { formatCurrency, formatDate } from '../../utils/formatters';

export function PatientAppointmentsSection({
  hospital,
  profile,
  departments,
  filteredDoctors,
  doctors,
  bookingForm,
  setBookingForm,
  slots,
  todayIso,
  upcomingAppointments,
  rescheduleModal,
  setRescheduleModal,
  reschedForm,
  setReschedForm,
  reschedSlots,
  onOpenWhatsApp,
  onBookAppointment,
  onCancelAppointment,
  onRescheduleSubmit,
}) {
  const selectedDeptObj = departments.find((d) => d.id === bookingForm.department);
  const selectedDocObj = doctors.find((d) => d.id === bookingForm.doctor);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Book an Appointment</h2>
            <p className="card-subtitle">Choose department, doctor, date, and an open time slot</p>
          </div>
          <button
            type="button"
            className="btn btn-whatsapp btn-sm"
            onClick={() =>
              onOpenWhatsApp({
                date: bookingForm.appointment_date,
                department: selectedDeptObj?.name || '',
                doctor: selectedDocObj ? `Dr. ${selectedDocObj.full_name}` : '',
                patientProfile: profile,
              })
            }
          >
            <MessageCircle size={15} />
            <span>Book via WhatsApp</span>
          </button>
        </div>

        <form onSubmit={onBookAppointment} className="form-grid">
          <div className="form-group">
            <label className="form-label">Department</label>
            <select
              className="select"
              required
              value={bookingForm.department}
              onChange={(e) => setBookingForm({ ...bookingForm, department: e.target.value, doctor: '', start_time: '' })}
            >
              <option value="">Select Department</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Doctor</label>
            <select
              className="select"
              required
              value={bookingForm.doctor}
              onChange={(e) => setBookingForm({ ...bookingForm, doctor: e.target.value, start_time: '' })}
            >
              <option value="">Select Doctor</option>
              {filteredDoctors.map((doc) => (
                <option key={doc.id} value={doc.id}>
                  Dr. {doc.full_name} ({formatCurrency(doc.consultation_fee, hospital.currency_symbol)})
                </option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Appointment Date</label>
            <input
              type="date"
              className="input"
              required
              min={todayIso}
              value={bookingForm.appointment_date}
              onChange={(e) => setBookingForm({ ...bookingForm, appointment_date: e.target.value, start_time: '' })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Available Slot</label>
            <select
              className="select"
              required
              value={bookingForm.start_time}
              onChange={(e) => setBookingForm({ ...bookingForm, start_time: e.target.value })}
            >
              <option value="">Select Available Slot</option>
              {slots.filter((s) => s.is_available).map((s) => (
                <option key={s.start_time} value={s.start_time}>
                  {s.start_time} - {s.end_time} ({s.remaining_capacity} available)
                </option>
              ))}
            </select>
          </div>
          <div className="form-group full">
            <label className="form-label">Reason for Visit</label>
            <input
              className="input"
              placeholder="Brief symptom or consultation reason"
              value={bookingForm.reason}
              onChange={(e) => setBookingForm({ ...bookingForm, reason: e.target.value })}
            />
          </div>
          <div className="form-group full">
            <button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>
              Confirm Appointment Request
            </button>
          </div>
        </form>
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Upcoming Appointments</h2>
        </div>
        {upcomingAppointments.length === 0 ? (
          <div className="alert alert-info">No upcoming appointments booked.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Ref No</th>
                  <th>Date &amp; Slot</th>
                  <th>Department</th>
                  <th>Doctor</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {upcomingAppointments.map((a) => (
                  <tr key={a.id}>
                    <td><strong>{a.appointment_number}</strong></td>
                    <td>{formatDate(a.appointment_date)} ({a.start_time.slice(0, 5)})</td>
                    <td>{a.department_name}</td>
                    <td>Dr. {a.doctor_name}</td>
                    <td><Badge status={a.status} /></td>
                    <td>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={() => {
                            setRescheduleModal(a);
                            setReschedForm({ appointment_date: a.appointment_date, start_time: '' });
                          }}
                        >
                          <RefreshCw size={13} /> Reschedule
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          onClick={() => onCancelAppointment(a)}
                        >
                          Cancel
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

      <Modal open={Boolean(rescheduleModal)} title="Reschedule Appointment" onClose={() => setRescheduleModal(null)}>
        <form onSubmit={onRescheduleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="form-group">
            <label className="form-label">New Date</label>
            <input
              type="date"
              className="input"
              required
              min={todayIso}
              value={reschedForm.appointment_date}
              onChange={(e) => setReschedForm({ ...reschedForm, appointment_date: e.target.value, start_time: '' })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">New Available Slot</label>
            <select
              className="select"
              required
              value={reschedForm.start_time}
              onChange={(e) => setReschedForm({ ...reschedForm, start_time: e.target.value })}
            >
              <option value="">Select Slot</option>
              {reschedSlots.filter((s) => s.is_available).map((s) => (
                <option key={s.start_time} value={s.start_time}>
                  {s.start_time} - {s.end_time}
                </option>
              ))}
            </select>
          </div>
          <button type="submit" className="btn btn-primary">Confirm Reschedule</button>
        </form>
      </Modal>
    </div>
  );
}

export function PatientAppointmentHistorySection({ pastAppointments }) {
  return (
    <div className="card">
      <div className="card-header">
        <h2 className="card-title">Appointment History</h2>
      </div>
      {pastAppointments.length === 0 ? (
        <div className="alert alert-info">No past appointments yet.</div>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Ref No</th>
                <th>Date</th>
                <th>Doctor</th>
                <th>Department</th>
                <th>Status</th>
                <th>Notes / Reason</th>
              </tr>
            </thead>
            <tbody>
              {pastAppointments.map((a) => (
                <tr key={a.id}>
                  <td><strong>{a.appointment_number}</strong></td>
                  <td>{formatDate(a.appointment_date)} {a.start_time.slice(0, 5)}</td>
                  <td>Dr. {a.doctor_name}</td>
                  <td>{a.department_name}</td>
                  <td><Badge status={a.status} /></td>
                  <td>{a.reason || a.cancellation_reason || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
