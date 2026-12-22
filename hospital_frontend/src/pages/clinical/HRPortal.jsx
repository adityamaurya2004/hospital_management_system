import React, { useCallback, useEffect, useState } from 'react';
import { Activity, Calendar, FlaskConical, Pill, Stethoscope, Users } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { authApi, hospitalApi } from '../../services/hmsApi';
import { Badge, EmployeeGreetingBanner, Modal, StatCard } from '../../components/CommonUI';
import { extractApiError, sanitizeTenDigitMobile } from '../../utils/formatters';
import { DoctorSpecialtyBadge } from '../../utils/specialties';

export function HRPortal({ activeTab }) {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [dash, setDash] = useState({ summary: {} });
  const [employees, setEmployees] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [empSearch, setEmpSearch] = useState('');
  const [createdEmpBanner, setCreatedEmpBanner] = useState(null);
  const [createdDocBanner, setCreatedDocBanner] = useState(null);
  const [resetPwdTarget, setResetPwdTarget] = useState(null);
  const [resetPwdValue, setResetPwdValue] = useState('');

  const [empForm, setEmpForm] = useState({
    roleKey: 'RECEPTIONIST',
    full_name: '',
    email: '',
    mobile_number: '',
    salutation: 'Mr.',
    designation: 'Front Desk Receptionist',
    department: '',
    shift: 'MORNING',
    joining_date: new Date().toISOString().slice(0, 10),
    password: '',
  });

  const [docForm, setDocForm] = useState({
    user_full_name: '',
    user_email: '',
    user_mobile_number: '',
    user_password: '',
    department: '',
    specialization: '',
    qualification: 'MBBS, MD',
    registration_number: '',
    experience_years: 5,
    consultation_fee: '600.00',
  });

  const roleDefaultDesignation = {
    RECEPTIONIST: 'Front Desk Receptionist',
    NURSE: 'Staff Nurse',
    LAB_TECHNICIAN: 'Laboratory Technician',
    PHARMACIST: 'Registered Pharmacist',
  };

  const loadAll = useCallback(async () => {
    try {
      const [dRes, uRes, deptRes, docRes] = await Promise.all([
        hospitalApi.getDashboard(),
        authApi.listUsers(),
        hospitalApi.listDepartments(),
        hospitalApi.listDoctors(),
      ]);
      setDash(dRes.data || { summary: {} });
      setEmployees(uRes.data.results || uRes.data || []);
      setDepartments(deptRes.data.results || deptRes.data || []);
      setDoctors(docRes.data.results || docRes.data || []);
    } catch (err) {
      showToast(extractApiError(err, 'Failed to load HR directory.'), 'error');
    }
  }, [showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  if (activeTab === 'dashboard') {
    const s = dash.summary || {};
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <EmployeeGreetingBanner
          user={user}
          departmentName="Human Resources Department"
          badgeLabel="HR Management"
          subtitle="Create and manage hospital employee and doctor accounts with permanent 5-digit Employee IDs, assign designations and departments, reset credentials, and preserve historical records."
        />

        <div className="stats-grid">
          <StatCard label="Total Employees" value={s.total_employees ?? 0} subtitle={`${s.active_employees ?? 0} active / ${s.deactivated_employees ?? 0} inactive`} icon={Users} />
          <StatCard label="Active Doctors" value={s.doctors ?? 0} icon={Stethoscope} />
          <StatCard label="Nurses" value={s.nurses ?? 0} icon={Activity} />
          <StatCard label="Receptionists" value={s.receptionists ?? 0} icon={Calendar} />
          <StatCard label="Lab Technicians" value={s.lab_technicians ?? 0} icon={FlaskConical} />
          <StatCard label="Pharmacists" value={s.pharmacists ?? 0} icon={Pill} />
        </div>
      </div>
    );
  }

  if (activeTab === 'employees') {
    const q = empSearch.trim().toLowerCase();
    const filteredEmployees = employees.filter((emp) => {
      if (!q) return true;
      return (
        String(emp.employee_id || '').toLowerCase().includes(q)
        || String(emp.full_name || '').toLowerCase().includes(q)
        || String(emp.email || '').toLowerCase().includes(q)
        || String(emp.effective_role || '').toLowerCase().includes(q)
      );
    });

    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        {createdEmpBanner ? (
          <div className="alert alert-success">
            <strong>Employee Account Created:</strong> {createdEmpBanner.full_name} ({createdEmpBanner.effective_role}) &bull; Employee ID: <strong>{createdEmpBanner.employee_id}</strong> &bull; Login on Employee Portal using this 5-digit Employee ID.
          </div>
        ) : null}

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Create Hospital Employee (Auto 5-Digit Employee ID)</h2>
              <p className="card-subtitle">For Doctors with medical specialty/license/fee, use the Doctor Profiles tab.</p>
            </div>
            <Users size={20} color="var(--brand-primary)" />
          </div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                const isReceptionist = empForm.roleKey === 'RECEPTIONIST';
                const res = await authApi.createUser({
                  full_name: empForm.full_name,
                  email: empForm.email,
                  mobile_number: empForm.mobile_number,
                  salutation: empForm.salutation,
                  primary_role: isReceptionist ? 'RECEPTIONIST' : null,
                  clinical_role: isReceptionist ? 'NONE' : empForm.roleKey,
                  designation: empForm.designation,
                  department: empForm.department || null,
                  shift: empForm.shift,
                  joining_date: empForm.joining_date,
                  password: empForm.password,
                });
                setCreatedEmpBanner(res.data);
                showToast(`Employee created with ID ${res.data?.employee_id || ''}.`);
                setEmpForm({
                  roleKey: 'RECEPTIONIST',
                  full_name: '',
                  email: '',
                  mobile_number: '',
                  salutation: 'Mr.',
                  designation: roleDefaultDesignation.RECEPTIONIST,
                  department: '',
                  shift: 'MORNING',
                  joining_date: new Date().toISOString().slice(0, 10),
                  password: '',
                });
                loadAll();
              } catch (err) {
                showToast(extractApiError(err), 'error');
              }
            }}
            className="form-grid"
          >
            <div className="form-group">
              <label className="form-label">Employee Role *</label>
              <select
                className="select"
                value={empForm.roleKey}
                onChange={(e) => {
                  const nextRole = e.target.value;
                  setEmpForm({
                    ...empForm,
                    roleKey: nextRole,
                    designation: roleDefaultDesignation[nextRole] || empForm.designation,
                  });
                }}
              >
                <option value="RECEPTIONIST">Receptionist</option>
                <option value="NURSE">Nurse</option>
                <option value="LAB_TECHNICIAN">Laboratory Technician</option>
                <option value="PHARMACIST">Pharmacist</option>
              </select>
            </div>
            <div className="form-group"><label className="form-label">Full Name *</label><input className="input" required value={empForm.full_name} onChange={(e) => setEmpForm({ ...empForm, full_name: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Official Email *</label><input type="email" className="input" required value={empForm.email} onChange={(e) => setEmpForm({ ...empForm, email: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Mobile (10 digits)</label><input className="input" maxLength={10} inputMode="numeric" pattern="[0-9]{10}" title="Mobile number must be 10 digits" placeholder="9876543210" value={empForm.mobile_number} onChange={(e) => setEmpForm({ ...empForm, mobile_number: sanitizeTenDigitMobile(e.target.value) })} /></div>
            <div className="form-group">
              <label className="form-label">Salutation</label>
              <select className="select" value={empForm.salutation} onChange={(e) => setEmpForm({ ...empForm, salutation: e.target.value })}>
                <option value="Sir">Sir</option>
                <option value="Ma'am">Ma&apos;am</option>
                <option value="Mr.">Mr.</option>
                <option value="Ms.">Ms.</option>
                <option value="Dr.">Dr.</option>
              </select>
            </div>
            <div className="form-group"><label className="form-label">Designation *</label><input className="input" required value={empForm.designation} onChange={(e) => setEmpForm({ ...empForm, designation: e.target.value })} /></div>
            <div className="form-group">
              <label className="form-label">Department</label>
              <select className="select" value={empForm.department} onChange={(e) => setEmpForm({ ...empForm, department: e.target.value })}>
                <option value="">General / Cross-Department</option>
                {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Shift</label>
              <select className="select" value={empForm.shift} onChange={(e) => setEmpForm({ ...empForm, shift: e.target.value })}>
                <option value="MORNING">Morning</option>
                <option value="EVENING">Evening</option>
                <option value="NIGHT">Night</option>
                <option value="ROTATIONAL">Rotational</option>
              </select>
            </div>
            <div className="form-group"><label className="form-label">Joining Date</label><input type="date" className="input" value={empForm.joining_date} onChange={(e) => setEmpForm({ ...empForm, joining_date: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Initial Password *</label><input type="password" className="input" required minLength={8} value={empForm.password} onChange={(e) => setEmpForm({ ...empForm, password: e.target.value })} /></div>
            <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Create Employee Account</button></div>
          </form>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Hospital Employees ({filteredEmployees.length})</h2>
            <input
              className="input"
              style={{ maxWidth: 260 }}
              placeholder="Search Employee ID, name, role..."
              value={empSearch}
              onChange={(e) => setEmpSearch(e.target.value)}
            />
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Emp ID</th><th>Name</th><th>Role</th><th>Designation</th><th>Department</th><th>Email</th><th>Mobile</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>
                {filteredEmployees.map((emp) => (
                  <tr key={emp.id}>
                    <td><strong>{emp.employee_id || '-'}</strong></td>
                    <td>{emp.full_name}</td>
                    <td><Badge status="ACTIVE" label={emp.effective_role} /></td>
                    <td>{emp.staff_designation || emp.effective_role}</td>
                    <td>{emp.staff_department_name || '-'}</td>
                    <td>{emp.email}</td>
                    <td>{emp.mobile_number || '-'}</td>
                    <td><Badge status={emp.is_active ? 'AVAILABLE' : 'OCCUPIED'} label={emp.is_active ? 'Active' : 'Inactive'} /></td>
                    <td>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        {emp.is_active ? (
                          <button type="button" className="btn btn-outline btn-sm" onClick={async () => { await authApi.deactivateUser(emp.id); showToast('Employee deactivated.'); loadAll(); }}>
                            Deactivate
                          </button>
                        ) : (
                          <button type="button" className="btn btn-primary btn-sm" onClick={async () => { await authApi.activateUser(emp.id); showToast('Employee activated.'); loadAll(); }}>
                            Activate
                          </button>
                        )}
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={() => {
                            setResetPwdTarget(emp);
                            setResetPwdValue('');
                          }}
                        >
                          Reset Password
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
                {filteredEmployees.length === 0 ? (
                  <tr><td colSpan={9} style={{ textAlign: 'center', color: 'var(--text-muted)' }}>No employees matched.</td></tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </div>

        <Modal open={Boolean(resetPwdTarget)} title={`Reset Employee Password | ${resetPwdTarget?.full_name || ''}`} onClose={() => setResetPwdTarget(null)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await authApi.resetUserPassword(resetPwdTarget.id, resetPwdValue);
                showToast(`Password updated for ${resetPwdTarget.full_name} (ID: ${resetPwdTarget.employee_id || ''}).`);
                setResetPwdTarget(null);
                setResetPwdValue('');
              } catch (err) {
                showToast(extractApiError(err), 'error');
              }
            }}
            style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
          >
            <div className="form-group">
              <label className="form-label">New Password (min 8 chars) *</label>
              <input type="password" className="input" required minLength={8} value={resetPwdValue} onChange={(e) => setResetPwdValue(e.target.value)} />
            </div>
            <button type="submit" className="btn btn-primary">Confirm Password Reset</button>
          </form>
        </Modal>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {createdDocBanner ? (
        <div className="alert alert-success">
          <strong>Doctor Account Registered:</strong> Dr. {createdDocBanner.full_name} &bull; Employee ID: <strong>{createdDocBanner.employee_id}</strong> &bull; Login on Employee Portal using this 5-digit Employee ID.
        </div>
      ) : null}

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Register New Doctor Account &amp; Profile (HR)</h2>
            <p className="card-subtitle">Automatically issues a permanent 5-digit Employee ID for the Doctor</p>
          </div>
          <Stethoscope size={20} color="var(--brand-primary)" />
        </div>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              const res = await hospitalApi.createDoctor(docForm);
              setCreatedDocBanner(res.data);
              showToast(`Doctor registered with Employee ID ${res.data?.employee_id || ''}.`);
              setDocForm({
                user_full_name: '',
                user_email: '',
                user_mobile_number: '',
                user_password: '',
                department: '',
                specialization: '',
                qualification: 'MBBS, MD',
                registration_number: '',
                experience_years: 5,
                consultation_fee: '600.00',
              });
              loadAll();
            } catch (err) {
              showToast(extractApiError(err), 'error');
            }
          }}
          className="form-grid"
        >
          <div className="form-group"><label className="form-label">Full Name *</label><input className="input" required value={docForm.user_full_name} onChange={(e) => setDocForm({ ...docForm, user_full_name: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Official Email *</label><input type="email" className="input" required value={docForm.user_email} onChange={(e) => setDocForm({ ...docForm, user_email: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Mobile (10 digits)</label><input className="input" maxLength={10} inputMode="numeric" pattern="[0-9]{10}" title="Mobile number must be 10 digits" placeholder="9876543210" value={docForm.user_mobile_number} onChange={(e) => setDocForm({ ...docForm, user_mobile_number: sanitizeTenDigitMobile(e.target.value) })} /></div>
          <div className="form-group"><label className="form-label">Initial Password *</label><input type="password" className="input" required minLength={8} value={docForm.user_password} onChange={(e) => setDocForm({ ...docForm, user_password: e.target.value })} /></div>
          <div className="form-group">
            <label className="form-label">Department *</label>
            <select className="select" required value={docForm.department} onChange={(e) => setDocForm({ ...docForm, department: e.target.value })}>
              <option value="">Select Department</option>
              {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
          <div className="form-group"><label className="form-label">Specialization *</label><input className="input" required placeholder="Cardiology, Dentist, Neurologist, Orthopaedic..." value={docForm.specialization} onChange={(e) => setDocForm({ ...docForm, specialization: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Qualification *</label><input className="input" required value={docForm.qualification} onChange={(e) => setDocForm({ ...docForm, qualification: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Medical Registration No *</label><input className="input" required value={docForm.registration_number} onChange={(e) => setDocForm({ ...docForm, registration_number: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Experience (Years)</label><input type="number" min="0" className="input" value={docForm.experience_years} onChange={(e) => setDocForm({ ...docForm, experience_years: Number(e.target.value) })} /></div>
          <div className="form-group"><label className="form-label">Consultation Fee *</label><input type="number" step="0.01" className="input" required value={docForm.consultation_fee} onChange={(e) => setDocForm({ ...docForm, consultation_fee: e.target.value })} /></div>
          <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Register Doctor Account</button></div>
        </form>
      </div>

      <div className="card">
        <div className="card-header"><h2 className="card-title">Registered Doctors ({doctors.length})</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Emp ID</th><th>Doctor Name</th><th>Department</th><th>Specialty Focus</th><th>Reg. No</th><th>Status</th></tr></thead>
            <tbody>
              {doctors.map((d) => (
                <tr key={d.id}>
                  <td><strong>{d.employee_id || d.employee_code}</strong></td>
                  <td>Dr. {d.full_name}</td>
                  <td>{d.department_name}</td>
                  <td>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                      <span>{d.specialization}</span>
                      <DoctorSpecialtyBadge specialization={d.specialization} departmentName={d.department_name} />
                    </div>
                  </td>
                  <td>{d.registration_number}</td>
                  <td><Badge status={d.user_is_active ? 'AVAILABLE' : 'MAINTENANCE'} label={d.user_is_active ? 'Active' : 'Inactive'} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
