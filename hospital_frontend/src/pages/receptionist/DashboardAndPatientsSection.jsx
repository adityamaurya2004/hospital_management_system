import React from 'react';
import { BedDouble, Building2, Calendar, Search, UserCheck, UserPlus } from 'lucide-react';
import { hospitalApi } from '../../services/hmsApi';
import { Badge, EmployeeGreetingBanner, StatCard } from '../../components/CommonUI';
import { formatDate, getLocalTodayIso, sanitizeTenDigitMobile } from '../../utils/formatters';

export function ReceptionDashboardSection({
  user,
  dash,
  onNavigate,
  showToast,
  loadData,
}) {
  const b = dash.beds || {};
  const s = dash.summary || {};

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <EmployeeGreetingBanner
        user={user}
        departmentName="Front Desk & Admission Coordination"
        badgeLabel="Reception Desk"
        subtitle="Register patients (UHID), process admissions and available bed allocations, coordinate discharges, and confirm appointments."
      />

      <div className="stats-grid">
        <StatCard label="Available Beds" value={b.available ?? 0} subtitle={`Out of ${b.total ?? 0} total`} icon={BedDouble} />
        <StatCard label="Occupied Beds" value={b.occupied ?? 0} subtitle={`${s.active_admissions ?? 0} active inpatients`} icon={Building2} />
        <StatCard label="Pending Appointments" value={s.pending_appointments ?? 0} subtitle={`${s.confirmed_today ?? 0} confirmed today`} icon={Calendar} />
        <StatCard label="Today's Registrations" value={s.registrations_today ?? 0} icon={UserPlus} />
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Front Desk Quick Actions</h2>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
          <button type="button" className="btn btn-primary" onClick={() => onNavigate('patients')}>
            <UserPlus size={16} /> Register / Find Patient
          </button>
          <button type="button" className="btn btn-secondary" onClick={() => onNavigate('admit')}>
            <BedDouble size={16} /> Admit Patient
          </button>
          <button type="button" className="btn btn-outline" onClick={() => onNavigate('discharge')}>
            <UserCheck size={16} /> Discharge Patient
          </button>
          <button type="button" className="btn btn-outline" onClick={() => onNavigate('beds')}>
            <Building2 size={16} /> Room Availability
          </button>
          <button type="button" className="btn btn-outline" onClick={() => onNavigate('appointments')}>
            <Calendar size={16} /> Appointment Queue
          </button>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Upcoming &amp; Pending Appointments</h2>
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
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {(dash.upcoming_appointments || []).map((a) => (
                <tr key={a.id}>
                  <td><strong>{a.appointment_number}</strong></td>
                  <td>{a.patient_name} ({a.patient_uhid})</td>
                  <td>Dr. {a.doctor_name} ({a.department_name})</td>
                  <td>{formatDate(a.appointment_date)} {a.start_time}</td>
                  <td><Badge status="ACTIVE" label={a.booking_source} /></td>
                  <td><Badge status={a.status} /></td>
                  <td>
                    {a.status === 'PENDING' ? (
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={async () => {
                          await hospitalApi.confirmAppointment(a.id);
                          showToast(`Confirmed ${a.appointment_number}`);
                          loadData();
                        }}
                      >
                        Confirm
                      </button>
                    ) : '-'}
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

export function ReceptionPatientsSection({
  patients,
  patientSearch,
  setPatientSearch,
  dupMatches,
  regForm,
  setRegForm,
  onRegisterPatient,
}) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Find Existing Patient</h2>
            <p className="card-subtitle">Search by Patient ID (UHID), full name, or mobile number</p>
          </div>
          <Search size={18} />
        </div>
        <input
          className="input"
          placeholder="Search UHID (e.g. HMS-2026-000001), name, or mobile..."
          value={patientSearch}
          onChange={(e) => setPatientSearch(e.target.value)}
          style={{ marginBottom: 14 }}
        />
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>UHID</th>
                <th>Name</th>
                <th>Mobile</th>
                <th>Email</th>
                <th>DOB / Gender</th>
                <th>Admission Status</th>
              </tr>
            </thead>
            <tbody>
              {patients.map((p) => (
                <tr key={p.id}>
                  <td><strong>{p.uhid}</strong></td>
                  <td>{p.full_name}</td>
                  <td>{p.mobile_number}</td>
                  <td>{p.email}</td>
                  <td>{formatDate(p.date_of_birth)} ({p.gender})</td>
                  <td>
                    {p.is_currently_admitted ? (
                      <Badge status="OCCUPIED" label={`Admitted (${p.active_admission?.bed_identifier || 'Inpatient'})`} />
                    ) : (
                      <Badge status="AVAILABLE" label="Not Admitted" />
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Register New Patient</h2>
            <p className="card-subtitle">Automatically generates a unique UHID and emails portal instructions</p>
          </div>
        </div>
        {dupMatches.length > 0 ? (
          <div className="alert alert-warning" style={{ marginBottom: 14 }}>
            <div>
              <strong>Existing Patient Match Found!</strong> Avoid creating duplicate records:{' '}
              {dupMatches.map((m) => `${m.full_name} (${m.uhid}, ${m.mobile_number})`).join('; ')}
            </div>
          </div>
        ) : null}

        <form onSubmit={onRegisterPatient} className="form-grid">
          <div className="form-group">
            <label className="form-label">Full Name *</label>
            <input className="input" required value={regForm.full_name} onChange={(e) => setRegForm({ ...regForm, full_name: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Date of Birth *</label>
            <input type="date" className="input" required max={getLocalTodayIso()} value={regForm.date_of_birth} onChange={(e) => setRegForm({ ...regForm, date_of_birth: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Gender *</label>
            <select className="select" value={regForm.gender} onChange={(e) => setRegForm({ ...regForm, gender: e.target.value })}>
              <option value="MALE">Male</option>
              <option value="FEMALE">Female</option>
              <option value="OTHER">Other</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Mobile Number * (10 digits)</label>
            <input
              className="input"
              required
              maxLength={10}
              inputMode="numeric"
              pattern="[0-9]{10}"
              title="Mobile number must be exactly 10 digits"
              placeholder="9876543210"
              value={regForm.mobile_number}
              onChange={(e) => setRegForm({ ...regForm, mobile_number: sanitizeTenDigitMobile(e.target.value) })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Email Address *</label>
            <input type="email" className="input" required value={regForm.email} onChange={(e) => setRegForm({ ...regForm, email: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Blood Group</label>
            <select className="select" value={regForm.blood_group} onChange={(e) => setRegForm({ ...regForm, blood_group: e.target.value })}>
              <option value="">Optional</option>
              {['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'UNKNOWN'].map((bg) => (
                <option key={bg} value={bg}>{bg}</option>
              ))}
            </select>
          </div>
          <div className="form-group full">
            <label className="form-label">Address *</label>
            <input className="input" required value={regForm.address} onChange={(e) => setRegForm({ ...regForm, address: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Emergency Contact Name *</label>
            <input className="input" required value={regForm.emergency_contact_name} onChange={(e) => setRegForm({ ...regForm, emergency_contact_name: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Emergency Contact Phone * (10 digits)</label>
            <input
              className="input"
              required
              maxLength={10}
              inputMode="numeric"
              pattern="[0-9]{10}"
              title="Emergency contact number must be exactly 10 digits"
              placeholder="9876543211"
              value={regForm.emergency_contact_phone}
              onChange={(e) => setRegForm({ ...regForm, emergency_contact_phone: sanitizeTenDigitMobile(e.target.value) })}
            />
          </div>
          <div className="form-group full">
            <button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>
              <UserPlus size={16} /> Register Patient &amp; Generate UHID
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
