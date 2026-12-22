import React from 'react';
import { HeartHandshake } from 'lucide-react';
import { getDoctorSpecialtyMeta } from '../utils/specialties';

export function MotivationalTicker({ message, role, designation = '' }) {
  if (!message) return null;

  const isNurse = role === 'NURSE';
  const specialty = getDoctorSpecialtyMeta(designation, '');
  const DoctorIcon = specialty.Icon;

  return (
    <div className="motivational-ticker-slot">
      <div
        className={`motivational-ticker ${isNurse ? 'ticker-nurse' : 'ticker-doctor'}`}
        role="region"
        aria-label={isNurse ? 'Nursing service pledge' : 'Physician service pledge'}
        tabIndex={0}
      >
        <span className="motivational-ticker-icon" aria-hidden="true" title={isNurse ? 'Nurse' : specialty.label}>
          {isNurse ? <HeartHandshake size={15} /> : <DoctorIcon size={15} />}
        </span>
        <div className="motivational-ticker-viewport">
          <div className="motivational-ticker-track">
            <span className="motivational-ticker-text">{message}</span>
            <span className="motivational-ticker-text" aria-hidden="true">
              {message}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
