import React from 'react';
import { Calendar, CreditCard, Download, FileText, HeartPulse, UserCheck } from 'lucide-react';
import { downloadPrivateFile } from '../../services/apiClient';
import { Badge, StatCard } from '../../components/CommonUI';
import { formatCurrency, formatDate, formatDateTime, sanitizeTenDigitMobile } from '../../utils/formatters';

export function PatientProfileSection({
  hospital,
  profile,
  summary,
  profileForm,
  setProfileForm,
  savingProfile,
  onSaveProfile,
}) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="portal-welcome-banner">
        <div style={{ position: 'relative', zIndex: 1 }}>
          <div style={{ fontSize: 12, fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', color: '#99f6e4' }}>
            Patient Health Portal
          </div>
          <h2 style={{ margin: '4px 0 6px', fontSize: 22, fontWeight: 800, letterSpacing: '-0.02em' }}>
            Welcome Back, {profile?.full_name || 'Patient'}!
          </h2>
          <div style={{ fontSize: 13.5, color: '#e2e8f0' }}>
            Permanent Patient ID (UHID): <strong>{profile?.uhid || '-'}</strong> &bull; {profile?.email || ''}
          </div>
        </div>
        <div style={{ position: 'relative', zIndex: 1, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <Badge status={profile?.is_verified ? 'AVAILABLE' : 'PENDING'} label={profile?.is_verified ? 'Email Verified' : 'Verify Email'} />
          <Badge status={profile?.is_currently_admitted ? 'ACTIVE' : 'AVAILABLE'} label={profile?.is_currently_admitted ? 'Currently Admitted' : 'Outpatient'} />
        </div>
      </div>

      <div className="stats-grid">
        <StatCard label="Patient ID (UHID)" value={profile?.uhid || '-'} icon={UserCheck} />
        <StatCard label="Upcoming Appointments" value={summary.upcoming_appointments ?? 0} icon={Calendar} />
        <StatCard label="Verified Lab Reports" value={summary.verified_lab_reports_count ?? 0} icon={FileText} />
        <StatCard
          label="Pending Balance"
          value={formatCurrency(summary.pending_balance_due || 0, hospital.currency_symbol)}
          icon={CreditCard}
        />
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">My Profile</h2>
            <p className="card-subtitle">
              UHID: <strong>{profile?.uhid}</strong> &bull; Email: {profile?.email} &bull; DOB:{' '}
              {formatDate(profile?.date_of_birth)} ({profile?.gender})
            </p>
          </div>
          <Badge status={profile?.is_currently_admitted ? 'ACTIVE' : 'AVAILABLE'} label={profile?.is_currently_admitted ? 'Currently Admitted' : 'Outpatient'} />
        </div>

        <form onSubmit={onSaveProfile} className="form-grid">
          <div className="form-group">
            <label className="form-label">Full Name</label>
            <input
              className="input"
              value={profileForm.full_name || ''}
              onChange={(e) => setProfileForm({ ...profileForm, full_name: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Mobile Number (10 digits)</label>
            <input
              className="input"
              maxLength={10}
              inputMode="numeric"
              pattern="[0-9]{10}"
              title="Mobile number must be exactly 10 digits"
              value={profileForm.mobile_number || ''}
              onChange={(e) => setProfileForm({ ...profileForm, mobile_number: sanitizeTenDigitMobile(e.target.value) })}
            />
          </div>
          <div className="form-group full">
            <label className="form-label">Address</label>
            <input
              className="input"
              value={profileForm.address || ''}
              onChange={(e) => setProfileForm({ ...profileForm, address: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">City</label>
            <input
              className="input"
              value={profileForm.city || ''}
              onChange={(e) => setProfileForm({ ...profileForm, city: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Blood Group</label>
            <select
              className="select"
              value={profileForm.blood_group || ''}
              onChange={(e) => setProfileForm({ ...profileForm, blood_group: e.target.value })}
            >
              <option value="">Select</option>
              {['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'UNKNOWN'].map((bg) => (
                <option key={bg} value={bg}>
                  {bg}
                </option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Emergency Contact Name</label>
            <input
              className="input"
              value={profileForm.emergency_contact_name || ''}
              onChange={(e) => setProfileForm({ ...profileForm, emergency_contact_name: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Emergency Contact Phone (10 digits)</label>
            <input
              className="input"
              maxLength={10}
              inputMode="numeric"
              pattern="[0-9]{10}"
              title="Emergency contact number must be exactly 10 digits"
              value={profileForm.emergency_contact_phone || ''}
              onChange={(e) => setProfileForm({ ...profileForm, emergency_contact_phone: sanitizeTenDigitMobile(e.target.value) })}
            />
          </div>
          <div className="form-group full">
            <label className="form-label">Known Allergies</label>
            <input
              className="input"
              value={profileForm.allergies || ''}
              onChange={(e) => setProfileForm({ ...profileForm, allergies: e.target.value })}
            />
          </div>
          <div className="form-group full">
            <button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }} disabled={savingProfile}>
              {savingProfile ? 'Saving...' : 'Update Permitted Profile Info'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function PatientHistorySection({ records, labReports, admissions }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Consultations, Diagnoses &amp; Prescriptions</h2>
            <p className="card-subtitle">Read-only clinical records authored by authorized hospital doctors</p>
          </div>
          <HeartPulse size={20} color="var(--brand-primary)" />
        </div>
        {records.length === 0 ? (
          <div className="alert alert-info">No consultation records found yet.</div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            {records.map((rec) => (
              <div key={rec.id} className="bed-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                  <div>
                    <strong>{rec.record_number}</strong> &bull; Dr. {rec.doctor_name} ({rec.department_name})
                  </div>
                  <span className="badge badge-info">{formatDateTime(rec.visit_date)}</span>
                </div>
                <div style={{ fontSize: 13.5 }}>
                  <strong>Symptoms:</strong> {rec.symptoms}
                </div>
                <div style={{ fontSize: 13.5 }}>
                  <strong>Diagnosis:</strong> {rec.diagnosis}
                </div>
                <div style={{ fontSize: 13.5 }}>
                  <strong>Treatment Plan:</strong> {rec.treatment_plan}
                </div>
                {rec.prescriptions?.length > 0 ? (
                  <div style={{ marginTop: 6, paddingTop: 8, borderTop: '1px solid var(--border-subtle)' }}>
                    <strong style={{ fontSize: 13 }}>Prescriptions:</strong>
                    {rec.prescriptions.map((rx) => (
                      <div key={rx.id} style={{ fontSize: 13, marginTop: 4, display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                        <span>
                          {rx.prescription_number}: {rx.medicines.map((m) => `${m.medicine_name} (${m.dosage}, ${m.frequency})`).join('; ')}
                        </span>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={() => downloadPrivateFile(`/medical-records/prescriptions/${rx.id}/pdf/`, `${rx.prescription_number}.pdf`)}
                        >
                          <Download size={14} /> PDF
                        </button>
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Verified Laboratory Reports</h2>
        </div>
        {labReports.length === 0 ? (
          <div className="alert alert-info">No verified laboratory reports available yet.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Report No</th>
                  <th>Test Name</th>
                  <th>Result</th>
                  <th>Verified Date</th>
                  <th>Download</th>
                </tr>
              </thead>
              <tbody>
                {labReports.map((rep) => (
                  <tr key={rep.id}>
                    <td><strong>{rep.report_number}</strong></td>
                    <td>{rep.test_name}</td>
                    <td>{rep.result_value} {rep.unit}</td>
                    <td>{formatDateTime(rep.verified_at)}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        onClick={() => downloadPrivateFile(`/laboratory/reports/${rep.id}/download/`, `${rep.report_number}.pdf`)}
                      >
                        <Download size={14} /> PDF
                      </button>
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
          <h2 className="card-title">Admission History &amp; Discharge Summaries</h2>
        </div>
        {admissions.length === 0 ? (
          <div className="alert alert-info">No inpatient admissions recorded.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Admission No</th>
                  <th>Department / Doctor</th>
                  <th>Admitted On</th>
                  <th>Status</th>
                  <th>Discharge Summary</th>
                  <th>Documents</th>
                </tr>
              </thead>
              <tbody>
                {admissions.map((adm) => (
                  <tr key={adm.id}>
                    <td><strong>{adm.admission_number}</strong></td>
                    <td>{adm.department_name} / Dr. {adm.attending_doctor_name}</td>
                    <td>{formatDateTime(adm.admission_datetime)}</td>
                    <td><Badge status={adm.status} /></td>
                    <td>{adm.discharge?.discharge_summary_text || '-'}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={() => downloadPrivateFile(`/admissions/${adm.id}/receipt/`, `${adm.admission_number}.pdf`)}
                        >
                          Receipt
                        </button>
                        {adm.status === 'DISCHARGED' ? (
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() => downloadPrivateFile(`/admissions/${adm.id}/discharge-document/`, `${adm.admission_number}_Discharge.pdf`)}
                          >
                            Discharge PDF
                          </button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
