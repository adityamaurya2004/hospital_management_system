import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { ArogyaLogo } from '../../components/CommonUI';
import { ThemeToggleButton } from '../../components/ThemeToggleButton';

export function AuthShell({ title, subtitle, children }) {
  const { hospital } = useAuth();
  return (
    <div className="auth-page-wrap">
      <div className="auth-single-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 18, gap: 8 }}>
          <Link to="/" className="btn btn-ghost btn-sm" style={{ paddingLeft: 0 }}>
            <ArrowLeft size={16} />
            <span>Back to Home</span>
          </Link>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <ThemeToggleButton showLabel={false} />
            <span className="brand-badge">
              <ArogyaLogo size={20} />
            </span>
          </div>
        </div>
        <div style={{ fontSize: 12, color: 'var(--brand-primary)', fontWeight: 700, textTransform: 'uppercase' }}>
          {hospital.hospital_name}
        </div>
        <h1 style={{ margin: '4px 0 4px', fontSize: 22, fontWeight: 800 }}>{title}</h1>
        <p className="card-subtitle" style={{ marginBottom: 20 }}>
          {subtitle}
        </p>
        {children}
      </div>
    </div>
  );
}
