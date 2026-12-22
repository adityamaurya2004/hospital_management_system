import React from 'react';
import { BedDouble, CreditCard, Download, FileBarChart2, Stethoscope, Users } from 'lucide-react';
import { downloadPrivateFile } from '../../services/apiClient';
import { BedOccupancyChart, FinanceChart } from '../../components/Charts';
import { EmployeeGreetingBanner, StatCard } from '../../components/CommonUI';
import { formatCurrency } from '../../utils/formatters';

export function AdminDashboardSection({ user, hospital, isSuperAdmin, dash }) {
  const s = dash.summary || {};
  const f = dash.finance || {};
  const b = dash.beds || {};

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <EmployeeGreetingBanner
        user={user}
        departmentName={hospital.hospital_name}
        badgeLabel={isSuperAdmin ? 'Super Admin Portal' : 'Hospital Administration'}
        subtitle={
          isSuperAdmin
            ? 'Full hospital oversight across HR, clinical operations, financial ledger, and audit controls.'
            : 'Manage daily operations, HR appointments, departments, wards, billing, and operational reports.'
        }
      />

      <div className="stats-grid">
        <StatCard label="Registered Patients" value={s.registered_patients ?? 0} icon={Users} />
        <StatCard label="Active Doctors" value={s.active_doctors ?? 0} subtitle={`${s.departments ?? 0} departments`} icon={Stethoscope} />
        <StatCard label="Bed Occupancy" value={`${b.occupied ?? 0} / ${b.total ?? 0}`} subtitle={`${b.available ?? 0} beds free`} icon={BedDouble} />
        <StatCard label="Net Revenue" value={formatCurrency(f.net_revenue ?? 0, hospital.currency_symbol)} subtitle={`Pending: ${formatCurrency(f.pending_receivables ?? 0, hospital.currency_symbol)}`} icon={CreditCard} />
        {isSuperAdmin ? (
          <StatCard label="Hospital Expenses" value={formatCurrency(f.total_expenses ?? 0, hospital.currency_symbol)} subtitle={`Surplus: ${formatCurrency(f.net_balance ?? 0, hospital.currency_symbol)}`} icon={FileBarChart2} />
        ) : null}
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">{isSuperAdmin ? 'Monthly Income vs Expenses' : 'Monthly Revenue'}</h2>
              <p className="card-subtitle">Last 6 months financial performance</p>
            </div>
          </div>
          <FinanceChart series={f.monthly_series || []} includeExpenses={isSuperAdmin} currency={hospital.currency_symbol} />
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Bed Occupancy Breakdown</h2>
              <p className="card-subtitle">Available, Occupied, Reserved &amp; Maintenance</p>
            </div>
          </div>
          <BedOccupancyChart beds={b} />
        </div>
      </div>

      {isSuperAdmin && dash.users_breakdown ? (
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">System Users by Role</h2>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            {Object.entries(dash.users_breakdown).map(([k, v]) => (
              <span key={k} className="badge badge-info">
                {k.replace(/_/g, ' ')}: {v}
              </span>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function AdminReportsSection({ hospital, reportPeriod, setReportPeriod, reportDate, setReportDate, opReport }) {
  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Daily, Monthly &amp; Yearly Operational Reports</h2>
          <p className="card-subtitle">Operational and financial reporting with PDF and CSV export</p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <select className="select" style={{ width: 'auto' }} value={reportPeriod} onChange={(e) => setReportPeriod(e.target.value)}>
            <option value="daily">Daily</option>
            <option value="monthly">Monthly</option>
            <option value="yearly">Yearly</option>
          </select>
          <input type="date" className="input" style={{ width: 'auto' }} value={reportDate} onChange={(e) => setReportDate(e.target.value)} />
          <button type="button" className="btn btn-primary btn-sm" onClick={() => downloadPrivateFile(`/reports/operational/export/?period=${reportPeriod}&date=${reportDate}&export_format=pdf`, `hms_${reportPeriod}_${reportDate}.pdf`)}>
            <Download size={14} /> PDF
          </button>
          <button type="button" className="btn btn-outline btn-sm" onClick={() => downloadPrivateFile(`/reports/operational/export/?period=${reportPeriod}&date=${reportDate}&export_format=csv`, `hms_${reportPeriod}_${reportDate}.csv`)}>
            <Download size={14} /> CSV
          </button>
        </div>
      </div>

      {opReport ? (
        <div className="stats-grid">
          <StatCard label="New Patients" value={opReport.new_patients_registered} />
          <StatCard label="Admissions / Discharges" value={`${opReport.admissions_count} / ${opReport.discharges_count}`} />
          <StatCard label="Appointments (Completed)" value={`${opReport.appointments?.total} (${opReport.appointments?.completed})`} />
          <StatCard label="Bed Occupancy Rate" value={`${opReport.bed_occupancy?.occupancy_percent}%`} />
          <StatCard label="Collected Revenue" value={formatCurrency(opReport.financial?.collected_revenue, hospital.currency_symbol)} />
          <StatCard label="Net Collection" value={formatCurrency(opReport.financial?.net_collection, hospital.currency_symbol)} />
        </div>
      ) : null}
    </div>
  );
}
