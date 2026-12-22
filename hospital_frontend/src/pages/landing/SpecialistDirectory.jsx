import React from 'react';
import { Activity, MessageCircle, Stethoscope } from 'lucide-react';
import { formatCurrency } from '../../utils/formatters';
import { DoctorSpecialtyBadge } from '../../utils/specialties';

function DoctorCard({ doctor, currencySymbol, selectedDate, onOpenWhatsApp }) {
  return (
    <article className="bed-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
        <div>
          <strong style={{ fontSize: 15.5, display: 'block' }}>Dr. {doctor.full_name}</strong>
          <span style={{ fontSize: 12, color: 'var(--brand-primary-ink)', fontWeight: 600 }}>
            {doctor.department_name}
          </span>
        </div>
        <span className={`badge ${doctor.is_available ? 'badge-success' : 'badge-neutral'}`}>
          <span className="badge-dot" aria-hidden="true" />
          <span>{doctor.is_available ? 'Available' : 'Unavailable'}</span>
        </span>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        <DoctorSpecialtyBadge
          specialization={doctor.specialization}
          departmentName={doctor.department_name}
        />
      </div>

      <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
        {doctor.specialization} &bull; {doctor.qualification}
      </div>

      <div
        style={{
          fontSize: 13,
          color: 'var(--text-muted)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          paddingTop: 8,
          borderTop: '1px solid var(--border-subtle)',
          marginTop: 'auto',
        }}
      >
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
          <Activity size={13} />
          <span>{doctor.experience_years} yrs exp</span>
        </span>
        <strong style={{ color: 'var(--text-primary)' }}>
          {formatCurrency(doctor.consultation_fee, currencySymbol)}
        </strong>
      </div>

      <button
        type="button"
        className="btn btn-outline btn-sm"
        onClick={() =>
          onOpenWhatsApp({
            date: selectedDate,
            department: doctor.department_name,
            doctor: `Dr. ${doctor.full_name}`,
          })
        }
      >
        <MessageCircle size={14} />
        <span>Book Consultation</span>
      </button>
    </article>
  );
}

export function SpecialistDirectory({
  doctors,
  selectedDate,
  selectedDept,
  chosenDeptObj,
  loading,
  error,
  currencySymbol,
  onOpenWhatsApp,
}) {
  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Our Medical Specialists</h2>
          <p className="card-subtitle">
            {chosenDeptObj
              ? `Showing consultants in ${chosenDeptObj.name}`
              : 'Multi-specialty departments and senior consultants'}
          </p>
        </div>
        <span className="badge badge-info">
          <Stethoscope size={14} />
          <span>{doctors.length} Specialists</span>
        </span>
      </div>

      <div className="bed-grid">
        {loading ? (
          <div className="alert alert-info" style={{ gridColumn: '1 / -1' }}>
            Loading medical specialists...
          </div>
        ) : error ? (
          <div className="alert alert-warning" style={{ gridColumn: '1 / -1' }}>{error}</div>
        ) : doctors.length === 0 ? (
          <div className="alert alert-warning" style={{ gridColumn: '1 / -1' }}>
            {selectedDept
              ? 'No specialists are currently listed for this department.'
              : 'No specialists are currently listed.'}
          </div>
        ) : (
          doctors.map((doctor) => (
            <DoctorCard
              key={doctor.id}
              doctor={doctor}
              currencySymbol={currencySymbol}
              selectedDate={selectedDate}
              onOpenWhatsApp={onOpenWhatsApp}
            />
          ))
        )}
      </div>
    </section>
  );
}
