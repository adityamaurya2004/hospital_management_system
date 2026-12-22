import React from 'react';
import { Link } from 'react-router-dom';
import { LogIn } from 'lucide-react';
import { ArogyaLogo } from '../../components/CommonUI';
import { ThemeToggleButton } from '../../components/ThemeToggleButton';

export function LandingHeader({ hospital }) {
  return (
    <header className="topbar" style={{ position: 'sticky', top: 0 }}>
      <div className="topbar-left">
        <div className="brand-badge">
          <ArogyaLogo size={22} />
        </div>
        <div style={{ minWidth: 0 }}>
          <div style={{ fontWeight: 800, fontSize: 15.5, letterSpacing: '-0.015em', lineHeight: 1.25 }}>
            {hospital.hospital_name}
          </div>
          <div style={{ fontSize: 12, color: 'var(--text-muted)' }} className="hide-xs">
            {hospital.tagline}
          </div>
        </div>
      </div>
      <div className="topbar-right">
        <ThemeToggleButton />
        <Link to="/login" className="btn btn-primary btn-sm">
          <LogIn size={15} />
          <span>Login</span>
        </Link>
      </div>
    </header>
  );
}
