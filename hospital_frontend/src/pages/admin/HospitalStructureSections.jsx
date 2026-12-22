import React, { useState } from 'react';
import { downloadPrivateFile } from '../../services/apiClient';
import { authApi, hospitalApi } from '../../services/hmsApi';
import { Badge, Modal } from '../../components/CommonUI';
import { extractApiError, formatCurrency, formatDate, formatDateTime, sanitizeTenDigitMobile } from '../../utils/formatters';
import { DoctorSpecialtyBadge } from '../../utils/specialties';

export function AdminDepartmentsSection({ departments, showToast, loadCore }) {
  const [deptForm, setDeptForm] = useState({ name: '', code: '', floor: '', phone_extension: '' });
  const [editDeptModal, setEditDeptModal] = useState(null);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header"><h2 className="card-title">Add Hospital Department</h2></div>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await hospitalApi.createDepartment(deptForm);
              showToast('Department created.');
              setDeptForm({ name: '', code: '', floor: '', phone_extension: '' });
              loadCore();
            } catch (err) {
              showToast(extractApiError(err), 'error');
            }
          }}
          className="form-grid"
        >
          <div className="form-group"><label className="form-label">Department Name *</label><input className="input" required value={deptForm.name} onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Code *</label><input className="input" required value={deptForm.code} onChange={(e) => setDeptForm({ ...deptForm, code: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Floor</label><input className="input" value={deptForm.floor} onChange={(e) => setDeptForm({ ...deptForm, floor: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">Phone Extension</label><input className="input" value={deptForm.phone_extension} onChange={(e) => setDeptForm({ ...deptForm, phone_extension: e.target.value })} /></div>
          <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Create Department</button></div>
        </form>
      </div>

      <div className="card">
        <div className="card-header"><h2 className="card-title">Hospital Departments (GET / POST / PUT / PATCH / DELETE)</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Code</th><th>Department</th><th>Floor</th><th>Active Doctors</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {departments.map((d) => (
                <tr key={d.id}>
                  <td><strong>{d.code}</strong></td><td>{d.name}</td><td>{d.floor || '-'}</td><td>{d.active_doctors_count}</td>
                  <td><Badge status={d.is_active ? 'AVAILABLE' : 'MAINTENANCE'} label={d.is_active ? 'Active' : 'Inactive'} /></td>
                  <td>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        onClick={() => setEditDeptModal({
                          id: d.id,
                          name: d.name,
                          code: d.code,
                          description: d.description || '',
                          floor: d.floor || '',
                          phone_extension: d.phone_extension || '',
                          is_active: d.is_active,
                        })}
                      >
                        Edit (PUT)
                      </button>
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        onClick={async () => {
                          try {
                            await hospitalApi.updateDepartment(d.id, { is_active: !d.is_active });
                            showToast(`Partially updated (PATCH) ${d.name}.`);
                            loadCore();
                          } catch (err) { showToast(extractApiError(err), 'error'); }
                        }}
                      >
                        Toggle (PATCH)
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        onClick={async () => {
                          try {
                            await hospitalApi.deleteDepartment(d.id);
                            showToast(`Deleted department ${d.name}.`);
                            loadCore();
                          } catch (err) { showToast(extractApiError(err, 'Cannot delete department with active records.'), 'error'); }
                        }}
                      >
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={Boolean(editDeptModal)} title="Update Department (PUT)" onClose={() => setEditDeptModal(null)}>
        {editDeptModal ? (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await hospitalApi.replaceDepartment(editDeptModal.id, {
                  name: editDeptModal.name,
                  code: editDeptModal.code,
                  description: editDeptModal.description,
                  floor: editDeptModal.floor,
                  phone_extension: editDeptModal.phone_extension,
                  is_active: editDeptModal.is_active,
                });
                showToast('Department completely updated via PUT.');
                setEditDeptModal(null);
                loadCore();
              } catch (err) { showToast(extractApiError(err), 'error'); }
            }}
            style={{ display: 'flex', flexDirection: 'column', gap: 12 }}
          >
            <input className="input" required placeholder="Department Name" value={editDeptModal.name} onChange={(e) => setEditDeptModal({ ...editDeptModal, name: e.target.value })} />
            <input className="input" required placeholder="Code" value={editDeptModal.code} onChange={(e) => setEditDeptModal({ ...editDeptModal, code: e.target.value })} />
            <input className="input" placeholder="Floor" value={editDeptModal.floor} onChange={(e) => setEditDeptModal({ ...editDeptModal, floor: e.target.value })} />
            <input className="input" placeholder="Phone Extension" value={editDeptModal.phone_extension} onChange={(e) => setEditDeptModal({ ...editDeptModal, phone_extension: e.target.value })} />
            <input className="input" placeholder="Description" value={editDeptModal.description} onChange={(e) => setEditDeptModal({ ...editDeptModal, description: e.target.value })} />
            <button type="submit" className="btn btn-primary">Save Complete Update (PUT)</button>
          </form>
        ) : null}
      </Modal>
    </div>
  );
}

export function AdminDoctorsSection({ hospital, isSuperAdmin, departments, doctors, showToast, loadCore }) {
  const [docForm, setDocForm] = useState({
    user_email: '',
    user_full_name: '',
    user_mobile_number: '',
    user_password: '',
    department: '',
    specialization: '',
    qualification: 'MBBS, MD',
    registration_number: '',
    experience_years: 5,
    consultation_fee: '600.00',
  });
  const [docSchedForm, setDocSchedForm] = useState({
    doctor: '',
    day_of_week: 0,
    start_time: '09:00',
    end_time: '13:00',
    slot_duration_minutes: 30,
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {isSuperAdmin ? (
        <div className="card">
          <div className="card-header"><h2 className="card-title">Create Doctor Account &amp; Profile (Super Admin)</h2></div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await hospitalApi.createDoctor(docForm);
                showToast('Doctor account & profile created.');
                setDocForm({ user_email: '', user_full_name: '', user_mobile_number: '', user_password: '', department: '', specialization: '', qualification: 'MBBS, MD', registration_number: '', experience_years: 5, consultation_fee: '600.00' });
                loadCore();
              } catch (err) {
                showToast(extractApiError(err), 'error');
              }
            }}
            className="form-grid"
          >
            <div className="form-group"><label className="form-label">Full Name *</label><input className="input" required value={docForm.user_full_name} onChange={(e) => setDocForm({ ...docForm, user_full_name: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Email *</label><input type="email" className="input" required value={docForm.user_email} onChange={(e) => setDocForm({ ...docForm, user_email: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Mobile (10 digits)</label><input className="input" maxLength={10} inputMode="numeric" pattern="[0-9]{10}" title="Mobile number must be 10 digits" placeholder="9876543210" value={docForm.user_mobile_number} onChange={(e) => setDocForm({ ...docForm, user_mobile_number: sanitizeTenDigitMobile(e.target.value) })} /></div>
            <div className="form-group"><label className="form-label">Password *</label><input type="password" className="input" required minLength={8} value={docForm.user_password} onChange={(e) => setDocForm({ ...docForm, user_password: e.target.value })} /></div>
            <div className="form-group">
              <label className="form-label">Department *</label>
              <select className="select" required value={docForm.department} onChange={(e) => setDocForm({ ...docForm, department: e.target.value })}>
                <option value="">Select Department</option>
                {departments.map((d) => (<option key={d.id} value={d.id}>{d.name}</option>))}
              </select>
            </div>
            <div className="form-group"><label className="form-label">Specialization *</label><input className="input" required value={docForm.specialization} onChange={(e) => setDocForm({ ...docForm, specialization: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Registration No *</label><input className="input" required value={docForm.registration_number} onChange={(e) => setDocForm({ ...docForm, registration_number: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Consultation Fee *</label><input type="number" step="0.01" className="input" required value={docForm.consultation_fee} onChange={(e) => setDocForm({ ...docForm, consultation_fee: e.target.value })} /></div>
            <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Register Doctor</button></div>
          </form>
        </div>
      ) : null}

      <div className="card">
        <div className="card-header"><h2 className="card-title">Assign Doctor Weekly Schedule</h2></div>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await hospitalApi.createDoctorSchedule(docSchedForm);
              showToast('Doctor schedule block added.');
              loadCore();
            } catch (err) {
              showToast(extractApiError(err), 'error');
            }
          }}
          className="form-grid"
        >
          <div className="form-group">
            <label className="form-label">Doctor *</label>
            <select className="select" required value={docSchedForm.doctor} onChange={(e) => setDocSchedForm({ ...docSchedForm, doctor: e.target.value })}>
              <option value="">Select Doctor</option>
              {doctors.map((d) => (<option key={d.id} value={d.id}>Dr. {d.full_name}</option>))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Day *</label>
            <select className="select" value={docSchedForm.day_of_week} onChange={(e) => setDocSchedForm({ ...docSchedForm, day_of_week: Number(e.target.value) })}>
              {['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map((day, idx) => (
                <option key={day} value={idx}>{day}</option>
              ))}
            </select>
          </div>
          <div className="form-group"><label className="form-label">Start Time</label><input type="time" className="input" required value={docSchedForm.start_time} onChange={(e) => setDocSchedForm({ ...docSchedForm, start_time: e.target.value })} /></div>
          <div className="form-group"><label className="form-label">End Time</label><input type="time" className="input" required value={docSchedForm.end_time} onChange={(e) => setDocSchedForm({ ...docSchedForm, end_time: e.target.value })} /></div>
          <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Add Schedule</button></div>
        </form>
      </div>

      <div className="card">
        <div className="card-header"><h2 className="card-title">Doctors &amp; Availability</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Code</th><th>Doctor</th><th>Department</th><th>Specialization</th><th>Fee</th><th>Availability</th><th>Action</th></tr></thead>
            <tbody>
              {doctors.map((doc) => (
                <tr key={doc.id}>
                  <td><strong>{doc.employee_code}</strong></td>
                  <td>Dr. {doc.full_name}</td>
                  <td>{doc.department_name}</td>
                  <td>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 4, alignItems: 'flex-start' }}>
                      <DoctorSpecialtyBadge specialization={doc.specialization} departmentName={doc.department_name} />
                      <span style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>{doc.specialization}</span>
                    </div>
                  </td>
                  <td>{formatCurrency(doc.consultation_fee, hospital.currency_symbol)}</td>
                  <td><Badge status={doc.is_available ? 'AVAILABLE' : 'MAINTENANCE'} label={doc.is_available ? 'Available' : 'Unavailable'} /></td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      onClick={async () => {
                        await hospitalApi.updateDoctor(doc.id, { is_available: !doc.is_available });
                        showToast('Doctor availability toggled.');
                        loadCore();
                      }}
                    >
                      Toggle Availability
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

export function AdminStaffSection({ user, isSuperAdmin, staff, showToast, loadCore }) {
  const [recForm, setRecForm] = useState({ email: '', full_name: '', mobile_number: '', password: '' });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {!isSuperAdmin && user?.can_manage_receptionists ? (
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Create Receptionist Account</h2>
              <p className="card-subtitle">Authorized by Super Admin</p>
            </div>
          </div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await authApi.createUser({
                  email: recForm.email,
                  full_name: recForm.full_name,
                  mobile_number: recForm.mobile_number,
                  primary_role: 'RECEPTIONIST',
                  clinical_role: 'NONE',
                  password: recForm.password,
                });
                showToast('Receptionist account created.');
                setRecForm({ email: '', full_name: '', mobile_number: '', password: '' });
                loadCore();
              } catch (err) {
                showToast(extractApiError(err), 'error');
              }
            }}
            className="form-grid"
          >
            <div className="form-group"><label className="form-label">Full Name *</label><input className="input" required value={recForm.full_name} onChange={(e) => setRecForm({ ...recForm, full_name: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Email *</label><input type="email" className="input" required value={recForm.email} onChange={(e) => setRecForm({ ...recForm, email: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Mobile (10 digits)</label><input className="input" maxLength={10} inputMode="numeric" pattern="[0-9]{10}" title="Mobile number must be 10 digits" placeholder="9876543210" value={recForm.mobile_number} onChange={(e) => setRecForm({ ...recForm, mobile_number: sanitizeTenDigitMobile(e.target.value) })} /></div>
            <div className="form-group"><label className="form-label">Password *</label><input type="password" className="input" required minLength={8} value={recForm.password} onChange={(e) => setRecForm({ ...recForm, password: e.target.value })} /></div>
            <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Add Receptionist</button></div>
          </form>
        </div>
      ) : null}

      <div className="card">
        <div className="card-header"><h2 className="card-title">Staff Profiles</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Emp Code</th><th>Name</th><th>Category</th><th>Designation</th><th>Shift</th><th>Status</th></tr></thead>
            <tbody>
              {staff.map((st) => (
                <tr key={st.id}>
                  <td><strong>{st.employee_code}</strong></td>
                  <td>{st.full_name} ({st.email})</td>
                  <td>{st.staff_category}</td>
                  <td>{st.designation}</td>
                  <td>{st.shift}</td>
                  <td><Badge status={st.is_active ? 'AVAILABLE' : 'MAINTENANCE'} label={st.is_active ? 'Active' : 'Inactive'} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function AdminWardsSection({ hospital, departments, wards, categories, rooms, beds, showToast, loadCore }) {
  const [wardForm, setWardForm] = useState({ name: '', code: '', department: '', floor: '' });
  const [catForm, setCatForm] = useState({ name: '', daily_room_charge: '1500.00', daily_bed_charge: '500.00' });
  const [roomForm, setRoomForm] = useState({ ward: '', category: '', room_number: '', room_type: 'Single Room' });
  const [bedForm, setBedForm] = useState({ room: '', bed_number: 'B1' });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="grid-2">
        <div className="card">
          <div className="card-header"><h2 className="card-title">Create Room Category</h2></div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await hospitalApi.createRoomCategory(catForm);
                showToast('Room category created.');
                setCatForm({ name: '', daily_room_charge: '1500.00', daily_bed_charge: '500.00' });
                loadCore();
              } catch (err) { showToast(extractApiError(err), 'error'); }
            }}
            style={{ display: 'flex', flexDirection: 'column', gap: 10 }}
          >
            <input className="input" placeholder="Category Name (e.g. Deluxe Suite)" required value={catForm.name} onChange={(e) => setCatForm({ ...catForm, name: e.target.value })} />
            <div className="form-grid">
              <input type="number" step="0.01" className="input" placeholder="Daily Room Charge" required value={catForm.daily_room_charge} onChange={(e) => setCatForm({ ...catForm, daily_room_charge: e.target.value })} />
              <input type="number" step="0.01" className="input" placeholder="Daily Bed Charge" required value={catForm.daily_bed_charge} onChange={(e) => setCatForm({ ...catForm, daily_bed_charge: e.target.value })} />
            </div>
            <button type="submit" className="btn btn-primary btn-sm">Add Category</button>
          </form>
        </div>

        <div className="card">
          <div className="card-header"><h2 className="card-title">Create Ward</h2></div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await hospitalApi.createWard(wardForm);
                showToast('Ward created.');
                setWardForm({ name: '', code: '', department: '', floor: '' });
                loadCore();
              } catch (err) { showToast(extractApiError(err), 'error'); }
            }}
            style={{ display: 'flex', flexDirection: 'column', gap: 10 }}
          >
            <div className="form-grid">
              <input className="input" placeholder="Ward Name" required value={wardForm.name} onChange={(e) => setWardForm({ ...wardForm, name: e.target.value })} />
              <input className="input" placeholder="Code (e.g. ICUB)" required value={wardForm.code} onChange={(e) => setWardForm({ ...wardForm, code: e.target.value })} />
            </div>
            <div className="form-grid">
              <select className="select" required value={wardForm.department} onChange={(e) => setWardForm({ ...wardForm, department: e.target.value })}>
                <option value="">Department</option>
                {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
              <input className="input" placeholder="Floor" value={wardForm.floor} onChange={(e) => setWardForm({ ...wardForm, floor: e.target.value })} />
            </div>
            <button type="submit" className="btn btn-primary btn-sm">Add Ward</button>
          </form>
        </div>

        <div className="card">
          <div className="card-header"><h2 className="card-title">Add Room</h2></div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await hospitalApi.createRoom(roomForm);
                showToast('Room created.');
                setRoomForm({ ward: '', category: '', room_number: '', room_type: 'Single Room' });
                loadCore();
              } catch (err) { showToast(extractApiError(err), 'error'); }
            }}
            style={{ display: 'flex', flexDirection: 'column', gap: 10 }}
          >
            <div className="form-grid">
              <select className="select" required value={roomForm.ward} onChange={(e) => setRoomForm({ ...roomForm, ward: e.target.value })}>
                <option value="">Select Ward</option>
                {wards.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
              </select>
              <select className="select" required value={roomForm.category} onChange={(e) => setRoomForm({ ...roomForm, category: e.target.value })}>
                <option value="">Category</option>
                {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
            <div className="form-grid">
              <input className="input" placeholder="Room Number" required value={roomForm.room_number} onChange={(e) => setRoomForm({ ...roomForm, room_number: e.target.value })} />
              <input className="input" placeholder="Room Type" required value={roomForm.room_type} onChange={(e) => setRoomForm({ ...roomForm, room_type: e.target.value })} />
            </div>
            <button type="submit" className="btn btn-primary btn-sm">Add Room</button>
          </form>
        </div>

        <div className="card">
          <div className="card-header"><h2 className="card-title">Add Bed</h2></div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await hospitalApi.createBed(bedForm);
                showToast('Bed created.');
                setBedForm({ room: '', bed_number: 'B1' });
                loadCore();
              } catch (err) { showToast(extractApiError(err), 'error'); }
            }}
            style={{ display: 'flex', flexDirection: 'column', gap: 10 }}
          >
            <select className="select" required value={bedForm.room} onChange={(e) => setBedForm({ ...bedForm, room: e.target.value })}>
              <option value="">Select Room</option>
              {rooms.map((r) => <option key={r.id} value={r.id}>{r.ward_name} - Room {r.room_number}</option>)}
            </select>
            <input className="input" placeholder="Bed Number (e.g. B1)" required value={bedForm.bed_number} onChange={(e) => setBedForm({ ...bedForm, bed_number: e.target.value })} />
            <button type="submit" className="btn btn-primary btn-sm">Add Bed</button>
          </form>
        </div>
      </div>

      <div className="card">
        <div className="card-header"><h2 className="card-title">All Beds &amp; Occupancy</h2></div>
        <div className="bed-grid">
          {beds.map((b) => (
            <div key={b.id} className="bed-card">
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <strong>{b.bed_identifier}</strong>
                <Badge status={b.status} />
              </div>
              <div style={{ fontSize: 13 }}>{b.ward_name} &bull; Room {b.room_number} ({b.category_name})</div>
              <div style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
                Room: {formatCurrency(b.daily_room_charge, hospital.currency_symbol)}/day &bull; Bed: {formatCurrency(b.daily_bed_charge, hospital.currency_symbol)}/day
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function AdminPatientsSection({ patients, showToast, loadCore }) {
  const [patientSearch, setPatientSearch] = useState('');
  const [deletePatientModal, setDeletePatientModal] = useState(null);

  const pq = patientSearch.trim().toLowerCase();
  const filteredPatients = patients.filter((p) => {
    if (!pq) return true;
    return (
      String(p.uhid || '').toLowerCase().includes(pq)
      || String(p.full_name || '').toLowerCase().includes(pq)
      || String(p.mobile_number || '').toLowerCase().includes(pq)
      || String(p.email || '').toLowerCase().includes(pq)
    );
  });

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Registered Patients ({filteredPatients.length})</h2>
          <p className="card-subtitle">Hospital Admin and Super Admin can remove/archive non-admitted patient accounts</p>
        </div>
        <input
          className="input"
          style={{ maxWidth: 260 }}
          placeholder="Search UHID, name, mobile, email..."
          value={patientSearch}
          onChange={(e) => setPatientSearch(e.target.value)}
        />
      </div>
      <div className="table-wrap">
        <table className="data-table">
          <thead><tr><th>UHID</th><th>Name</th><th>Mobile</th><th>Email</th><th>Gender</th><th>Admitted</th><th>Actions</th></tr></thead>
          <tbody>
            {filteredPatients.map((p) => (
              <tr key={p.id}>
                <td><strong>{p.uhid}</strong></td><td>{p.full_name}</td><td>{p.mobile_number}</td><td>{p.email}</td><td>{p.gender}</td>
                <td><Badge status={p.is_currently_admitted ? 'OCCUPIED' : 'AVAILABLE'} label={p.is_currently_admitted ? 'Yes' : 'No'} /></td>
                <td>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    disabled={Boolean(p.is_currently_admitted)}
                    title={p.is_currently_admitted ? 'Discharge active admission before deleting' : 'Delete / Archive Patient'}
                    onClick={() => setDeletePatientModal(p)}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {filteredPatients.length === 0 ? (
              <tr><td colSpan={7} style={{ textAlign: 'center', color: 'var(--text-muted)' }}>No active registered patients found.</td></tr>
            ) : null}
          </tbody>
        </table>
      </div>

      <Modal open={Boolean(deletePatientModal)} title={`Delete Patient | ${deletePatientModal?.full_name || ''}`} onClose={() => setDeletePatientModal(null)}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <p className="card-subtitle">
            Are you sure you want to permanently delete patient <strong>{deletePatientModal?.full_name}</strong> (UHID: <strong>{deletePatientModal?.uhid}</strong>) from the database?
            Their patient profile, login account, and personal directory entry will be permanently deleted, while real server billing ledgers and audit logs remain preserved.
          </p>
          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
            <button type="button" className="btn btn-outline" onClick={() => setDeletePatientModal(null)}>
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={async () => {
                try {
                  await hospitalApi.deletePatient(deletePatientModal.id);
                  showToast(`Patient ${deletePatientModal.uhid} deleted successfully.`);
                  setDeletePatientModal(null);
                  loadCore();
                } catch (err) {
                  showToast(extractApiError(err, 'Unable to delete patient.'), 'error');
                }
              }}
            >
              Confirm Delete
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

export function AdminAdmissionsSection({ admissions }) {
  return (
    <div className="card">
      <div className="card-header"><h2 className="card-title">Admissions &amp; Discharges</h2></div>
      <div className="table-wrap">
        <table className="data-table">
          <thead><tr><th>Admission No</th><th>Patient</th><th>Doctor</th><th>Bed</th><th>Admitted</th><th>Status</th><th>Docs</th></tr></thead>
          <tbody>
            {admissions.map((a) => (
              <tr key={a.id}>
                <td><strong>{a.admission_number}</strong></td>
                <td>{a.patient_name} ({a.patient_uhid})</td>
                <td>Dr. {a.attending_doctor_name}</td>
                <td>{a.bed_identifier}</td>
                <td>{formatDateTime(a.admission_datetime)}</td>
                <td><Badge status={a.status} /></td>
                <td>
                  <button type="button" className="btn btn-outline btn-sm" onClick={() => downloadPrivateFile(`/admissions/${a.id}/receipt/`, `${a.admission_number}.pdf`)}>
                    Receipt
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminAppointmentsSection({ appointments }) {
  return (
    <div className="card">
      <div className="card-header"><h2 className="card-title">All Hospital Appointments</h2></div>
      <div className="table-wrap">
        <table className="data-table">
          <thead><tr><th>Ref No</th><th>Patient</th><th>Doctor</th><th>Department</th><th>Date &amp; Slot</th><th>Status</th></tr></thead>
          <tbody>
            {appointments.map((a) => (
              <tr key={a.id}>
                <td><strong>{a.appointment_number}</strong></td>
                <td>{a.patient_name} ({a.patient_uhid})</td>
                <td>Dr. {a.doctor_name}</td>
                <td>{a.department_name}</td>
                <td>{formatDate(a.appointment_date)} {a.start_time.slice(0, 5)}</td>
                <td><Badge status={a.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
