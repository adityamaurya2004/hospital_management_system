import React, { useState } from 'react';
import { ShieldCheck } from 'lucide-react';
import { authApi } from '../../services/hmsApi';
import { Badge, Modal } from '../../components/CommonUI';
import { extractApiError, formatDate, sanitizeTenDigitMobile } from '../../utils/formatters';

export function AdminUsersSection({ user, usersList, showToast, loadCore }) {
  const [userForm, setUserForm] = useState({
    email: '',
    full_name: '',
    mobile_number: '',
    primary_role: 'RECEPTIONIST',
    clinical_role: 'NONE',
    can_manage_receptionists: false,
    password: '',
  });
  const [resetPwdModal, setResetPwdModal] = useState(null);
  const [newPasswordInput, setNewPasswordInput] = useState('');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Create User &amp; Assign Role (Super Admin Only)</h2>
            <p className="card-subtitle">Hierarchy: Super Admin creates Hospital Admin; Hospital Admin creates HR; HR creates Hospital Employees</p>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn btn-outline btn-sm"
              onClick={() =>
                setUserForm({
                  ...userForm,
                  primary_role: 'HOSPITAL_ADMIN',
                  clinical_role: 'NONE',
                  can_manage_receptionists: true,
                })
              }
            >
              Quick Setup: Hospital Admin
            </button>
            <ShieldCheck size={20} color="var(--brand-primary)" />
          </div>
        </div>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await authApi.createUser({
                ...userForm,
                primary_role: userForm.primary_role || null,
              });
              showToast('User account created.');
              setUserForm({
                email: '',
                full_name: '',
                mobile_number: '',
                primary_role: 'RECEPTIONIST',
                clinical_role: 'NONE',
                can_manage_receptionists: false,
                password: '',
              });
              loadCore();
            } catch (err) {
              showToast(extractApiError(err), 'error');
            }
          }}
          className="form-grid"
        >
          <div className="form-group"><label className="form-label">Full Name *</label><input className="input" required value={userForm.full_name} onChange={(e) => setUserForm({ ...userForm, full_name: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Email *</label><input type="email" className="input" required value={userForm.email} onChange={(e) => setUserForm({ ...userForm, email: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Mobile Number (10 digits)</label><input className="input" maxLength={10} inputMode="numeric" pattern="[0-9]{10}" title="Mobile number must be 10 digits" placeholder="9876543210" value={userForm.mobile_number} onChange={(e) => setUserForm({ ...userForm, mobile_number: sanitizeTenDigitMobile(e.target.value) })} /></div>
          <div className="form-group"><label className="form-label">Password *</label><input type="password" className="input" required minLength={8} value={userForm.password} onChange={(e) => setUserForm({ ...userForm, password: e.target.value })} /></div>
          <div className="form-group">
            <label className="form-label">Primary Role</label>
            <select className="select" value={userForm.primary_role} onChange={(e) => setUserForm({ ...userForm, primary_role: e.target.value })}>
              <option value="">None (Clinical Staff Only)</option>
              <option value="SUPER_ADMIN">Super Admin</option>
              <option value="HOSPITAL_ADMIN">Hospital Admin</option>
              <option value="RECEPTIONIST">Receptionist</option>
              <option value="PATIENT">Patient</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Clinical Designation</label>
            <select className="select" value={userForm.clinical_role} onChange={(e) => setUserForm({ ...userForm, clinical_role: e.target.value })}>
              <option value="NONE">None</option>
              <option value="HR">HR Manager</option>
              <option value="DOCTOR">Doctor</option>
              <option value="NURSE">Nurse</option>
              <option value="LAB_TECHNICIAN">Lab Technician</option>
              <option value="PHARMACIST">Pharmacist</option>
            </select>
          </div>
          {userForm.primary_role === 'HOSPITAL_ADMIN' ? (
            <label className="form-group full" style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <input type="checkbox" checked={userForm.can_manage_receptionists} onChange={(e) => setUserForm({ ...userForm, can_manage_receptionists: e.target.checked })} />
              <span>Authorize this Hospital Admin to manage Receptionist accounts</span>
            </label>
          ) : null}
          <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Create Account</button></div>
        </form>
      </div>

      <div className="card">
        <div className="card-header"><h2 className="card-title">All Registered Accounts</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Name</th><th>Emp ID</th><th>Email</th><th>Mobile</th><th>Effective Role</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {usersList.map((u) => (
                <tr key={u.id}>
                  <td><strong>{u.full_name}</strong></td>
                  <td><strong>{u.employee_id || '-'}</strong></td>
                  <td>{u.email}</td>
                  <td>{u.mobile_number || '-'}</td>
                  <td><Badge status="ACTIVE" label={u.effective_role} /></td>
                  <td><Badge status={u.is_active ? 'AVAILABLE' : 'OCCUPIED'} label={u.is_active ? 'Active' : 'Inactive'} /></td>
                  <td>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      {u.id !== user.id ? (
                        u.is_active ? (
                          <button type="button" className="btn btn-outline btn-sm" onClick={async () => { await authApi.deactivateUser(u.id); loadCore(); }}>
                            Deactivate
                          </button>
                        ) : (
                          <button type="button" className="btn btn-primary btn-sm" onClick={async () => { await authApi.activateUser(u.id); loadCore(); }}>
                            Activate
                          </button>
                        )
                      ) : null}
                      {u.primary_role === 'HOSPITAL_ADMIN' ? (
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={async () => {
                            await authApi.updateUser(u.id, { can_manage_receptionists: !u.can_manage_receptionists });
                            showToast('Updated receptionist delegation permission.');
                            loadCore();
                          }}
                        >
                          {u.can_manage_receptionists ? 'Revoke Rec. Mgmt' : 'Allow Rec. Mgmt'}
                        </button>
                      ) : null}
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        onClick={() => {
                          setResetPwdModal(u);
                          setNewPasswordInput('');
                        }}
                      >
                        Reset Password
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={Boolean(resetPwdModal)} title={`Reset Password | ${resetPwdModal?.full_name || ''}`} onClose={() => setResetPwdModal(null)}>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await authApi.resetUserPassword(resetPwdModal.id, newPasswordInput);
              showToast(`Password reset for ${resetPwdModal.full_name}.`);
              setResetPwdModal(null);
              setNewPasswordInput('');
            } catch (err) {
              showToast(extractApiError(err), 'error');
            }
          }}
          style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
        >
          <div className="form-group">
            <label className="form-label">New Password (min 8 chars) *</label>
            <input
              type="password"
              className="input"
              required
              minLength={8}
              value={newPasswordInput}
              onChange={(e) => setNewPasswordInput(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary">Confirm Password Reset</button>
        </form>
      </Modal>
    </div>
  );
}

export function AdminHRSection({ user, departments, hrData, showToast, loadCore }) {
  const [hrForm, setHrForm] = useState({
    full_name: '',
    email: '',
    mobile_number: '',
    salutation: 'Ms.',
    designation: 'HR Manager',
    department: '',
    joining_date: new Date().toISOString().slice(0, 10),
    password: '',
    replace_hr_id: '',
    last_working_date: new Date().toISOString().slice(0, 10),
    replacement_reason: '',
  });
  const [createdHrBanner, setCreatedHrBanner] = useState(null);
  const [deactivateHrModal, setDeactivateHrModal] = useState(null);
  const [deactivateHrReason, setDeactivateHrReason] = useState('');

  const hrAccounts = hrData.hr_accounts || [];
  const replacementHistory = hrData.replacement_history || [];
  const activeHrs = hrAccounts.filter((item) => item.is_active);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="alert alert-info">
        <strong>Account Hierarchy (Super Admin &rarr; Hospital Admin &rarr; HR &rarr; Employees):</strong> Appoint or replace HR accounts here. Every HR receives a permanent, never-reused 5-digit Employee ID. Replacing an HR preserves 100% of employee, patient, medical, admission, and billing records.
      </div>

      {createdHrBanner ? (
        <div className="alert alert-success">
          <strong>HR Account Created:</strong> {createdHrBanner.full_name} &bull; Employee ID: <strong>{createdHrBanner.employee_id}</strong> &bull; Share this 5-digit Employee ID for login on the Employee Portal.
        </div>
      ) : null}

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Appoint HR Account (Auto 5-Digit Employee ID)</h2>
            <p className="card-subtitle">Optionally replace an existing active HR while retaining all historical records</p>
          </div>
          <ShieldCheck size={20} color="var(--brand-primary)" />
        </div>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              const payload = {
                full_name: hrForm.full_name,
                email: hrForm.email,
                mobile_number: hrForm.mobile_number,
                salutation: hrForm.salutation,
                designation: hrForm.designation,
                department: hrForm.department || null,
                joining_date: hrForm.joining_date || undefined,
                password: hrForm.password,
                replace_hr_id: hrForm.replace_hr_id || null,
                last_working_date: hrForm.replace_hr_id ? (hrForm.last_working_date || null) : null,
                replacement_reason: hrForm.replace_hr_id ? hrForm.replacement_reason : '',
              };
              const res = await authApi.createOrReplaceHR(payload);
              const created = res.data?.hr_account;
              setCreatedHrBanner(created || null);
              showToast(`HR account ready with Employee ID ${created?.employee_id || ''}.`);
              setHrForm({
                full_name: '',
                email: '',
                mobile_number: '',
                salutation: 'Ms.',
                designation: 'HR Manager',
                department: '',
                joining_date: new Date().toISOString().slice(0, 10),
                password: '',
                replace_hr_id: '',
                last_working_date: new Date().toISOString().slice(0, 10),
                replacement_reason: '',
              });
              loadCore();
            } catch (err) {
              showToast(extractApiError(err), 'error');
            }
          }}
          className="form-grid"
        >
          <div className="form-group"><label className="form-label">Full Name *</label><input className="input" required value={hrForm.full_name} onChange={(e) => setHrForm({ ...hrForm, full_name: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Official Email *</label><input type="email" className="input" required value={hrForm.email} onChange={(e) => setHrForm({ ...hrForm, email: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Mobile (10 digits)</label><input className="input" maxLength={10} inputMode="numeric" pattern="[0-9]{10}" title="Mobile number must be 10 digits" placeholder="9876543210" value={hrForm.mobile_number} onChange={(e) => setHrForm({ ...hrForm, mobile_number: sanitizeTenDigitMobile(e.target.value) })} /></div>
          <div className="form-group">
            <label className="form-label">Salutation</label>
            <select className="select" value={hrForm.salutation} onChange={(e) => setHrForm({ ...hrForm, salutation: e.target.value })}>
              <option value="Sir">Sir</option>
              <option value="Ma'am">Ma&apos;am</option>
              <option value="Mr.">Mr.</option>
              <option value="Ms.">Ms.</option>
              <option value="Dr.">Dr.</option>
            </select>
          </div>
          <div className="form-group"><label className="form-label">Designation *</label><input className="input" required value={hrForm.designation} onChange={(e) => setHrForm({ ...hrForm, designation: e.target.value })} /></div>
          <div className="form-group">
            <label className="form-label">Department</label>
            <select className="select" value={hrForm.department} onChange={(e) => setHrForm({ ...hrForm, department: e.target.value })}>
              <option value="">Human Resources (General)</option>
              {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
          <div className="form-group"><label className="form-label">Joining Date</label><input type="date" className="input" value={hrForm.joining_date} onChange={(e) => setHrForm({ ...hrForm, joining_date: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Initial Password *</label><input type="password" className="input" required minLength={8} value={hrForm.password} onChange={(e) => setHrForm({ ...hrForm, password: e.target.value })} /></div>
          <div className="form-group">
            <label className="form-label">Replace Previous HR (Optional)</label>
            <select className="select" value={hrForm.replace_hr_id} onChange={(e) => setHrForm({ ...hrForm, replace_hr_id: e.target.value })}>
              <option value="">New / Additional HR Appointment</option>
              {activeHrs.map((hr) => (
                <option key={hr.id} value={hr.id}>{hr.full_name} (ID: {hr.employee_id})</option>
              ))}
            </select>
          </div>
          {hrForm.replace_hr_id ? (
            <>
              <div className="form-group"><label className="form-label">Previous HR Last Working Date</label><input type="date" className="input" value={hrForm.last_working_date} onChange={(e) => setHrForm({ ...hrForm, last_working_date: e.target.value })} /></div>
              <div className="form-group full"><label className="form-label">Replacement / Handover Reason</label><input className="input" placeholder="Resignation / Transfer / Promotion" value={hrForm.replacement_reason} onChange={(e) => setHrForm({ ...hrForm, replacement_reason: e.target.value })} /></div>
            </>
          ) : null}
          <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Create / Appoint HR Account</button></div>
        </form>
      </div>

      <div className="card">
        <div className="card-header"><h2 className="card-title">HR Accounts Directory ({hrAccounts.length})</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Employee ID</th><th>Name</th><th>Designation</th><th>Email</th><th>Mobile</th><th>Joining Date</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {hrAccounts.map((hr) => (
                <tr key={hr.id}>
                  <td><strong>{hr.employee_id || '-'}</strong></td>
                  <td>{hr.full_name}</td>
                  <td>{hr.staff_designation || 'HR Manager'}</td>
                  <td>{hr.email}</td>
                  <td>{hr.mobile_number || '-'}</td>
                  <td>{formatDate(hr.joining_date || hr.created_at)}</td>
                  <td><Badge status={hr.is_active ? 'AVAILABLE' : 'OCCUPIED'} label={hr.is_active ? 'Active' : 'Resigned / Inactive'} /></td>
                  <td>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      {hr.is_active && hr.id !== user?.id ? (
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          onClick={() => {
                            setDeactivateHrModal(hr);
                            setDeactivateHrReason('');
                          }}
                        >
                          Mark Resigned / Deactivate
                        </button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
              {hrAccounts.length === 0 ? (
                <tr><td colSpan={8} style={{ textAlign: 'center', color: 'var(--text-muted)' }}>No HR accounts created yet.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-header"><h2 className="card-title">HR Replacement &amp; Handover Audit History ({replacementHistory.length})</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Previous HR</th><th>Prev. ID</th><th>Last Working Date</th><th>New HR</th><th>New ID</th><th>Appointed Date</th><th>Appointed By</th><th>Reason</th></tr></thead>
            <tbody>
              {replacementHistory.map((rec) => (
                <tr key={rec.id}>
                  <td>{rec.previous_hr_name || '-'}</td>
                  <td><strong>{rec.previous_hr_employee_id || '-'}</strong></td>
                  <td>{rec.last_working_date ? formatDate(rec.last_working_date) : '-'}</td>
                  <td>{rec.new_hr_name}</td>
                  <td><strong>{rec.new_hr_employee_id}</strong></td>
                  <td>{formatDate(rec.appointment_date)}</td>
                  <td>{rec.replaced_by_name || rec.replaced_by_email || '-'}</td>
                  <td>{rec.reason || '-'}</td>
                </tr>
              ))}
              {replacementHistory.length === 0 ? (
                <tr><td colSpan={8} style={{ textAlign: 'center', color: 'var(--text-muted)' }}>No HR handover history logged yet.</td></tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={Boolean(deactivateHrModal)} title={`Deactivate / Mark HR Resigned | ${deactivateHrModal?.full_name || ''}`} onClose={() => setDeactivateHrModal(null)}>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await authApi.deactivateHR(deactivateHrModal.id, { reason: deactivateHrReason });
              showToast(`HR ${deactivateHrModal.full_name} deactivated. All employee & hospital records preserved.`);
              setDeactivateHrModal(null);
              setDeactivateHrReason('');
              loadCore();
            } catch (err) {
              showToast(extractApiError(err), 'error');
            }
          }}
          style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
        >
          <p className="card-subtitle">
            Deactivating revokes login access immediately while keeping Employee ID <strong>{deactivateHrModal?.employee_id}</strong> retired and all created staff/patient records intact.
          </p>
          <div className="form-group">
            <label className="form-label">Reason (Resignation / Exit Note)</label>
            <input className="input" placeholder="Resigned / Tenure Completed" value={deactivateHrReason} onChange={(e) => setDeactivateHrReason(e.target.value)} />
          </div>
          <button type="submit" className="btn btn-danger">Confirm Deactivation</button>
        </form>
      </Modal>
    </div>
  );
}
