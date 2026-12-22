import React, { useEffect, useId } from 'react';
import { X } from 'lucide-react';
import { statusBadgeVariant } from '../utils/formatters';

export function ArogyaLogo({ size = 22, className = '' }) {
  const maskId = useId();
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="8 11 48 44"
      width={size}
      height={size}
      className={className}
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <mask id={maskId}>
          <rect x="8" y="11" width="48" height="44" fill="#FFFFFF" />
          <path
            d="M 10 32.5 L 21.2 32.5 L 25.4 22.0 L 31.0 42.6 L 36.3 27.2 L 39.9 32.5 L 54 32.5"
            fill="none"
            stroke="#000000"
            strokeWidth="3.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </mask>
      </defs>
      <path
        d="M 32 50.2 C 32 50.2 12.2 38.2 12.2 25.2 C 12.2 19.0 17.2 14.2 23.4 14.2 C 27.4 14.2 30.5 16.2 32 19.0 C 33.5 16.2 36.6 14.2 40.6 14.2 C 46.8 14.2 51.8 19.0 51.8 25.2 C 51.8 38.2 32 50.2 32 50.2 Z"
        fill="currentColor"
        mask={`url(#${maskId})`}
      />
    </svg>
  );
}

export function Badge({ status, label }) {
  const variant = statusBadgeVariant(status);
  return (
    <span className={`badge badge-${variant}`}>
      <span className="badge-dot" aria-hidden="true" />
      <span>{label || String(status || '').replace(/_/g, ' ')}</span>
    </span>
  );
}

export function StatCard({ label, value, icon: Icon, subtitle }) {
  return (
    <div className="stat-card">
      <div>
        <div className="stat-label">{label}</div>
        <div className="stat-value">{value}</div>
        {subtitle ? <div className="card-subtitle">{subtitle}</div> : null}
      </div>
      {Icon ? (
        <div className="stat-icon">
          <Icon size={20} />
        </div>
      ) : null}
    </div>
  );
}

export function Modal({ open, title, onClose, children }) {
  useEffect(() => {
    if (!open || !onClose) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="card-header">
          <h3 className="card-title">{title}</h3>
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={onClose}
            aria-label="Close dialog"
          >
            <X size={15} />
            <span>Close</span>
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function getTimeBasedGreeting(salutation) {
  const hour = new Date().getHours();
  const base = hour < 12 ? 'Good Morning' : hour < 17 ? 'Good Afternoon' : 'Good Evening';
  const suffix = salutation ? String(salutation).trim() : "Sir/Ma'am";
  return `${base}, ${suffix}!`;
}

export function EmployeeGreetingBanner({
  user,
  departmentName = '',
  subtitle = '',
  badgeLabel = '',
  rightSlot = null,
}) {
  const todayLabel = new Date().toLocaleDateString('en-IN', {
    weekday: 'long',
    day: '2-digit',
    month: 'long',
    year: 'numeric',
  });
  const roleLabel = badgeLabel || String(user?.effective_role || 'STAFF').replace(/_/g, ' ');
  return (
    <div className="portal-welcome-banner" style={{ alignItems: 'flex-start', flexDirection: 'column' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          width: '100%',
          gap: 14,
          alignItems: 'flex-start',
          flexWrap: 'wrap',
          position: 'relative',
          zIndex: 1,
        }}
      >
        <div>
          <h2 style={{ margin: 0, fontSize: 22, fontWeight: 800, letterSpacing: '-0.02em' }}>
            {getTimeBasedGreeting(user?.salutation)}
          </h2>
          <div style={{ marginTop: 8, display: 'flex', flexDirection: 'column', gap: 3 }}>
            <strong style={{ fontSize: 16.5, color: '#ffffff' }}>{user?.full_name || 'Staff Member'}</strong>
            {user?.designation ? (
              <span style={{ color: '#e2e8f0', fontSize: 13.5 }}>{user.designation}</span>
            ) : null}
            {departmentName ? (
              <span style={{ color: '#cbd5e1', fontSize: 13.5 }}>{departmentName}</span>
            ) : null}
            <span style={{ color: '#99f6e4', fontWeight: 700, fontSize: 13.5 }}>
              {user?.employee_id ? `Employee ID: ${user.employee_id} \u2022 ` : ''}
              {todayLabel}
            </span>
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          {rightSlot}
          <span className="hero-pill" style={{ background: 'rgba(255,255,255,0.16)' }}>
            {roleLabel}
          </span>
        </div>
      </div>
      {subtitle ? (
        <p style={{ margin: '4px 0 0', fontSize: 13, color: '#cbd5e1', position: 'relative', zIndex: 1 }}>
          {subtitle}
        </p>
      ) : null}
    </div>
  );
}
