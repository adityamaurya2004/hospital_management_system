import React from 'react';
import {
  Ambulance,
  Calendar,
  Clock,
  Mail,
  MapPin,
  MessageCircle,
  PhoneCall,
  ShieldCheck,
} from 'lucide-react';
import { HospitalContactActions } from '../../components/HospitalContactBanner';
import { getLocalTodayIso } from '../../utils/formatters';

function AppointmentFinder({
  departments,
  doctors,
  selectedDept,
  selectedDoctor,
  selectedDate,
  slots,
  chosenDeptObj,
  chosenDocObj,
  onDepartmentChange,
  onDoctorChange,
  onDateChange,
  onOpenWhatsApp,
}) {
  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Live Doctor Availability &amp; Slot Finder</h2>
          <p className="card-subtitle">
            Choose a specialty or date to prefill your WhatsApp appointment request.
          </p>
        </div>
        <span className="stat-icon" style={{ width: 38, height: 38 }}>
          <Calendar size={18} />
        </span>
      </div>

      {departments.length > 0 && (
        <div className="chip-bar" style={{ marginBottom: 14 }}>
          <button
            type="button"
            className={`chip-btn ${!selectedDept ? 'active' : ''}`}
            onClick={() => onDepartmentChange('')}
          >
            All Departments
          </button>
          {departments.map((department) => (
            <button
              key={department.id}
              type="button"
              className={`chip-btn ${selectedDept === department.id ? 'active' : ''}`}
              onClick={() => onDepartmentChange(department.id)}
            >
              {department.name}
            </button>
          ))}
        </div>
      )}

      <div className="form-grid">
        <div className="form-group">
          <label className="form-label">Department</label>
          <select
            className="select"
            value={selectedDept}
            onChange={(event) => onDepartmentChange(event.target.value)}
          >
            <option value="">All Departments</option>
            {departments.map((department) => (
              <option key={department.id} value={department.id}>
                {department.name}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Doctor</label>
          <select
            className="select"
            value={selectedDoctor}
            onChange={(event) => onDoctorChange(event.target.value)}
          >
            <option value="">Select Doctor</option>
            {doctors.map((doctor) => (
              <option key={doctor.id} value={doctor.id}>
                Dr. {doctor.full_name} ({doctor.specialization})
              </option>
            ))}
          </select>
        </div>

        <div className="form-group full">
          <label className="form-label">Preferred Appointment Date</label>
          <input
            type="date"
            className="input"
            value={selectedDate}
            min={getLocalTodayIso()}
            onChange={(event) => onDateChange(event.target.value)}
          />
        </div>
      </div>

      {selectedDoctor && (
        <div style={{ marginTop: 14 }}>
          <div className="form-label" style={{ marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
            <Clock size={14} />
            <span>Available Slots on {selectedDate}</span>
          </div>
          {slots.length === 0 ? (
            <div className="alert alert-warning">No active slots available on this date.</div>
          ) : (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              {slots.map((slot) => (
                <span
                  key={slot.start_time}
                  className={`badge ${slot.is_available ? 'badge-success' : 'badge-neutral'}`}
                >
                  <span className="badge-dot" aria-hidden="true" />
                  <span>
                    {slot.start_time} - {slot.end_time} ({slot.remaining_capacity} left)
                  </span>
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      <div style={{ marginTop: 18, display: 'flex', gap: 10, flexWrap: 'wrap' }}>
        <button
          type="button"
          className="btn btn-whatsapp"
          onClick={() =>
            onOpenWhatsApp({
              date: selectedDate,
              department: chosenDeptObj?.name || '',
              doctor: chosenDocObj ? `Dr. ${chosenDocObj.full_name}` : '',
            })
          }
        >
          <MessageCircle size={16} />
          <span>Send WhatsApp Request</span>
        </button>
      </div>
    </div>
  );
}

function HospitalContactCard({ hospital, onOpenWhatsApp }) {
  const location = [
    hospital.address,
    hospital.city,
    hospital.state,
    hospital.postal_code,
    hospital.country,
  ]
    .filter((value) => value && String(value).trim())
    .join(', ');

  return (
    <div className="card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 16 }}>
      <div>
        <div className="card-header">
          <div>
            <h2 className="card-title">Official Hospital Contact &amp; Helpdesk</h2>
            <p className="card-subtitle">Verified hospital communication channels</p>
          </div>
          <span className="stat-icon" style={{ width: 38, height: 38 }}>
            <ShieldCheck size={18} />
          </span>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 10, fontSize: 13.5 }}>
          <div className="contact-row">
            <span className="contact-row-icon"><PhoneCall size={16} /></span>
            <div>
              <div style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>Official Calling Number</div>
              <strong>{hospital.calling_number}</strong>
            </div>
          </div>
          <div className="contact-row">
            <span className="contact-row-icon"><MessageCircle size={16} /></span>
            <div>
              <div style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>Official WhatsApp Number</div>
              <strong>{hospital.whatsapp_number}</strong>
            </div>
          </div>
          <div className="contact-row">
            <span className="contact-row-icon"><Ambulance size={16} /></span>
            <div>
              <div style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>24x7 Emergency Helpline</div>
              <strong>{hospital.emergency_number || '108'}</strong>
            </div>
          </div>
          <div className="contact-row">
            <span className="contact-row-icon"><MapPin size={16} /></span>
            <div>
              <div style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>Location</div>
              <span>{location}</span>
            </div>
          </div>
          <div className="contact-row">
            <span className="contact-row-icon"><Mail size={16} /></span>
            <div>
              <div style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>Email Support</div>
              <span>{hospital.email}</span>
            </div>
          </div>
        </div>
      </div>

      <HospitalContactActions onOpenWhatsApp={onOpenWhatsApp} />
    </div>
  );
}

export function AppointmentAndContactSection({
  hospital,
  departments,
  doctors,
  selectedDept,
  selectedDoctor,
  selectedDate,
  slots,
  chosenDeptObj,
  chosenDocObj,
  onDepartmentChange,
  onDoctorChange,
  onDateChange,
  onOpenWhatsApp,
}) {
  const openAppointmentWhatsApp = () =>
    onOpenWhatsApp({
      date: selectedDate,
      department: chosenDeptObj?.name || '',
      doctor: chosenDocObj ? `Dr. ${chosenDocObj.full_name}` : '',
    });

  return (
    <section className="grid-2" style={{ marginBottom: 24 }}>
      <AppointmentFinder
        departments={departments}
        doctors={doctors}
        selectedDept={selectedDept}
        selectedDoctor={selectedDoctor}
        selectedDate={selectedDate}
        slots={slots}
        chosenDeptObj={chosenDeptObj}
        chosenDocObj={chosenDocObj}
        onDepartmentChange={onDepartmentChange}
        onDoctorChange={onDoctorChange}
        onDateChange={onDateChange}
        onOpenWhatsApp={onOpenWhatsApp}
      />
      <HospitalContactCard hospital={hospital} onOpenWhatsApp={openAppointmentWhatsApp} />
    </section>
  );
}
