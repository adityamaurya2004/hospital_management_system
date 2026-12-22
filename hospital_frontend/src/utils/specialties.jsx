import React from 'react';
import {
  Activity,
  Baby,
  Bone,
  Brain,
  Droplets,
  Ear,
  Eye,
  HeartPulse,
  Microscope,
  Scissors,
  Stethoscope,
  Wind,
} from 'lucide-react';
import { classifyDoctorSpecialty } from './specialtiesLogic';

export function TeethIcon({ size = 16, color = 'currentColor' }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke={color}
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M7 3C4.5 3 3 5.2 3 8c0 2.7 1.1 5.1 1.8 8 .5 2.1 1 5 2.4 5 1.1 0 1.6-2 2.2-4 .5-1.6 1.4-2.5 2.6-2.5s2.1.9 2.6 2.5c.6 2 1.1 4 2.2 4 1.4 0 1.9-2.9 2.4-5C19.9 13.1 21 10.7 21 8c0-2.8-1.5-5-4-5-1.8 0-3 .9-5 .9S8.8 3 7 3z" />
    </svg>
  );
}

const ICON_BY_KEY = {
  DENTIST: TeethIcon,
  NEUROLOGIST: Brain,
  ORTHOPEDIC: Bone,
  CARDIOLOGY: HeartPulse,
  PEDIATRICS: Baby,
  OPHTHALMOLOGY: Eye,
  ENT: Ear,
  DERMATOLOGY: Droplets,
  PULMONOLOGY: Wind,
  PATHOLOGY: Microscope,
  SURGERY: Scissors,
  GENERAL_MEDICINE: Stethoscope,
  SPECIALIST: Activity,
};

export function getDoctorSpecialtyMeta(specialization = '', departmentName = '') {
  const classified = classifyDoctorSpecialty(specialization, departmentName);
  return {
    ...classified,
    Icon: ICON_BY_KEY[classified.key] || Activity,
  };
}

export function DoctorSpecialtyBadge({ specialization = '', departmentName = '' }) {
  const { label, Icon, bg, color } = getDoctorSpecialtyMeta(specialization, departmentName);
  return (
    <span
      className="badge"
      style={{
        background: bg,
        color,
        border: `1px solid ${color}25`,
        display: 'inline-flex',
        alignItems: 'center',
        gap: 6,
      }}
      title={specialization || label}
    >
      <Icon size={14} />
      <span>{label}</span>
    </span>
  );
}
