import React, { useCallback, useEffect, useState } from 'react';
import { Activity, BedDouble, Calendar } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { hospitalApi } from '../../services/hmsApi';
import { Badge, EmployeeGreetingBanner, StatCard } from '../../components/CommonUI';
import { extractApiError, formatDateTime } from '../../utils/formatters';

export function NursePortal({ activeTab }) {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [dash, setDash] = useState({ beds: {}, summary: {} });
  const [beds, setBeds] = useState([]);
  const [admissions, setAdmissions] = useState([]);

  const loadAll = useCallback(async () => {
    try {
      const [dRes, bRes, aRes] = await Promise.all([
        hospitalApi.getDashboard(),
        hospitalApi.listBeds(),
        hospitalApi.listAdmissions({ status: 'ACTIVE' }),
      ]);
      setDash(dRes.data);
      setBeds(bRes.data.results || bRes.data || []);
      setAdmissions(aRes.data.results || aRes.data || []);
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  }, [showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  if (activeTab === 'dashboard') {
    const s = dash.summary || {};
    const b = dash.beds || {};
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <EmployeeGreetingBanner
          user={user}
          departmentName="Inpatient Nursing & Ward Care"
          badgeLabel="Nursing Station"
          subtitle="Monitor active inpatients, ward bed allocations, and real-time admission status."
        />
        <div className="stats-grid">
          <StatCard label="Active Inpatients" value={s.active_inpatients ?? 0} icon={Activity} />
          <StatCard label="Occupied Beds" value={b.occupied ?? 0} subtitle={`of ${b.total ?? 0} total`} icon={BedDouble} />
          <StatCard label="Available Beds" value={b.available ?? 0} icon={BedDouble} />
          <StatCard label="Admissions Today" value={s.admissions_today ?? 0} icon={Calendar} />
        </div>
      </div>
    );
  }

  if (activeTab === 'wards') {
    return (
      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Ward &amp; Bed Status</h2>
        </div>
        <div className="bed-grid">
          {beds.map((b) => (
            <div key={b.id} className="bed-card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong>{b.bed_identifier}</strong>
                <Badge status={b.status} />
              </div>
              <div style={{ fontSize: 13 }}>
                {b.ward_name} &bull; Room {b.room_number} ({b.room_type})
              </div>
              {b.current_admission ? (
                <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                  Patient: {b.current_admission.patient_name} ({b.current_admission.patient_uhid})
                </div>
              ) : null}
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="card">
      <div className="card-header">
        <h2 className="card-title">Active Inpatients</h2>
      </div>
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Admission No</th>
              <th>Patient (UHID)</th>
              <th>Ward / Bed</th>
              <th>Attending Doctor</th>
              <th>Admitted On</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {admissions.map((adm) => (
              <tr key={adm.id}>
                <td><strong>{adm.admission_number}</strong></td>
                <td>{adm.patient_name} ({adm.patient_uhid})</td>
                <td>{adm.ward_name} / {adm.bed_identifier}</td>
                <td>Dr. {adm.attending_doctor_name}</td>
                <td>{formatDateTime(adm.admission_datetime)}</td>
                <td><Badge status={adm.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
