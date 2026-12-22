import React, { useState } from 'react';
import {
  Activity,
  BedDouble,
  Building2,
  Calendar,
  ClipboardList,
  CreditCard,
  FileBarChart2,
  FileText,
  FlaskConical,
  HeartPulse,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageCircle,
  PhoneCall,
  Pill,
  Settings,
  ShieldCheck,
  Stethoscope,
  UserCheck,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { buildTelHref } from '../utils/whatsapp';
import { ArogyaLogo } from './CommonUI';
import { MotivationalTicker } from './MotivationalTicker';
import { ThemeToggleButton } from './ThemeToggleButton';

export const ROLE_NAV_CONFIG = {
  PATIENT: [
    { key: 'profile', label: 'My Profile', icon: UserCheck },
    { key: 'history', label: 'My Medical History', icon: HeartPulse },
    { key: 'appointments', label: 'My Appointments', icon: Calendar },
    { key: 'appt_history', label: 'Appointment History', icon: ClipboardList },
    { key: 'reports', label: 'My Reports', icon: FileText },
    { key: 'payments', label: 'My Payments', icon: CreditCard },
    { key: 'contact', label: 'Contact Hospital', icon: PhoneCall },
  ],
  RECEPTIONIST: [
    { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { key: 'patients', label: 'Register & Find Patient', icon: UserPlus },
    { key: 'admit', label: 'Admit Patient', icon: BedDouble },
    { key: 'discharge', label: 'Discharge Patient', icon: UserCheck },
    { key: 'beds', label: 'Room & Bed Board', icon: Building2 },
    { key: 'appointments', label: 'Appointments & WhatsApp', icon: Calendar },
    { key: 'billing', label: 'Billing Counter', icon: CreditCard },
  ],
  HOSPITAL_ADMIN: [
    { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { key: 'hr', label: 'HR Management', icon: ShieldCheck },
    { key: 'departments', label: 'Departments', icon: Building2 },
    { key: 'doctors', label: 'Doctors & Schedules', icon: Stethoscope },
    { key: 'staff', label: 'Staff & Receptionists', icon: Users },
    { key: 'wards', label: 'Wards, Rooms & Beds', icon: BedDouble },
    { key: 'patients', label: 'Patients', icon: UserPlus },
    { key: 'admissions', label: 'Admissions & Discharges', icon: Activity },
    { key: 'appointments', label: 'Appointments', icon: Calendar },
    { key: 'billing', label: 'Billing & Refunds', icon: CreditCard },
    { key: 'reports', label: 'Operational Reports', icon: FileBarChart2 },
  ],
  SUPER_ADMIN: [
    { key: 'dashboard', label: 'System Dashboard', icon: LayoutDashboard },
    { key: 'users', label: 'Users & Roles', icon: ShieldCheck },
    { key: 'hr', label: 'HR Management', icon: ShieldCheck },
    { key: 'departments', label: 'Departments', icon: Building2 },
    { key: 'doctors', label: 'Doctors & Schedules', icon: Stethoscope },
    { key: 'staff', label: 'Staff Profiles', icon: Users },
    { key: 'wards', label: 'Wards, Rooms & Beds', icon: BedDouble },
    { key: 'patients', label: 'Patients', icon: UserPlus },
    { key: 'admissions', label: 'Admissions & Discharges', icon: Activity },
    { key: 'appointments', label: 'Appointments', icon: Calendar },
    { key: 'medical_audit', label: 'Medical Records (Audit)', icon: HeartPulse },
    { key: 'billing', label: 'Billing & Payments', icon: CreditCard },
    { key: 'expenses', label: 'Income & Expenses', icon: FileBarChart2 },
    { key: 'reports', label: 'Operational Reports', icon: FileText },
    { key: 'emails', label: 'Email Logs', icon: ClipboardList },
    { key: 'audit', label: 'System Audit Logs', icon: ShieldCheck },
    { key: 'settings', label: 'Hospital Settings', icon: Settings },
  ],
  DOCTOR: [
    { key: 'dashboard', label: 'Doctor Dashboard', icon: LayoutDashboard },
    { key: 'appointments', label: 'Assigned Appointments', icon: Calendar },
    { key: 'patients', label: 'Patients & Consultations', icon: Stethoscope },
    { key: 'admissions', label: 'Inpatients & Summaries', icon: BedDouble },
    { key: 'laboratory', label: 'Lab Requests & Results', icon: FlaskConical },
    { key: 'availability', label: 'My Availability', icon: Activity },
  ],
  LAB_TECHNICIAN: [
    { key: 'dashboard', label: 'Lab Dashboard', icon: LayoutDashboard },
    { key: 'requests', label: 'Lab Queue & Results', icon: FlaskConical },
    { key: 'catalog', label: 'Lab Test Catalog', icon: ClipboardList },
  ],
  PHARMACIST: [
    { key: 'dashboard', label: 'Pharmacy Dashboard', icon: LayoutDashboard },
    { key: 'inventory', label: 'Medicine Inventory', icon: Pill },
    { key: 'dispense', label: 'Dispense Prescriptions', icon: ClipboardList },
  ],
  NURSE: [
    { key: 'dashboard', label: 'Nurse Dashboard', icon: LayoutDashboard },
    { key: 'wards', label: 'Ward & Bed Status', icon: BedDouble },
    { key: 'inpatients', label: 'Active Inpatients', icon: Activity },
  ],
  HR: [
    { key: 'dashboard', label: 'HR Dashboard', icon: LayoutDashboard },
    { key: 'employees', label: 'Employees Management', icon: Users },
    { key: 'doctors', label: 'Doctor Profiles', icon: Stethoscope },
  ],
};

export function PortalLayout({ activeTab, onSelectTab, onOpenWhatsApp, children }) {
  const { user, motivationalBanner, hospital, logout } = useAuth();
  const [drawerOpen, setDrawerOpen] = useState(false);

  const role = user?.effective_role || 'PATIENT';
  const navItems = ROLE_NAV_CONFIG[role] || [];
  const currentNav = navItems.find((i) => i.key === activeTab);
  const telHref = buildTelHref(hospital.calling_number);
  const userInitials = (user?.full_name || 'HM')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || '')
    .join('');
  const todayChip = new Date().toLocaleDateString('en-IN', {
    weekday: 'short',
    day: '2-digit',
    month: 'short',
  });

  return (
    <div className="app-shell">
      <div
        className={`sidebar-backdrop ${drawerOpen ? 'open' : ''}`}
        onClick={() => setDrawerOpen(false)}
      />

      <aside className={`sidebar ${drawerOpen ? 'open' : ''}`}>
        <div className="sidebar-header">
          <div className="brand-mark">
            <span className="brand-badge">
              <ArogyaLogo size={22} />
            </span>
            <div style={{ minWidth: 0, flex: 1 }}>
              <div className="brand-title">{hospital.hospital_name}</div>
              <div className="brand-subtitle">{role.replace(/_/g, ' ')} Portal</div>
            </div>
          </div>
          <button
            type="button"
            className="btn btn-ghost btn-sm mobile-menu-btn"
            style={{ color: '#e2e8f0' }}
            onClick={() => setDrawerOpen(false)}
          >
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-nav" aria-label="Portal Navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.key}
                type="button"
                className={`nav-item ${activeTab === item.key ? 'active' : ''}`}
                onClick={() => {
                  onSelectTab(item.key);
                  setDrawerOpen(false);
                }}
              >
                <Icon size={18} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-user-chip">
            <span className="sidebar-avatar" aria-hidden="true">
              {userInitials || 'HM'}
            </span>
            <div style={{ minWidth: 0, flex: 1 }}>
              <div
                style={{
                  fontSize: 13,
                  fontWeight: 700,
                  color: '#f8fafc',
                  whiteSpace: 'nowrap',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                }}
              >
                {user?.full_name}
              </div>
              <div style={{ fontSize: 11, color: '#94a3b8' }}>
                {user?.designation || role.replace(/_/g, ' ')}
                {user?.employee_id ? ` • ID: ${user.employee_id}` : ''}
              </div>
            </div>
          </div>
          <button
            type="button"
            className="nav-item"
            style={{ color: '#fca5a5' }}
            onClick={logout}
          >
            <LogOut size={18} />
            <span>Logout</span>
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="btn btn-outline btn-sm mobile-menu-btn"
              onClick={() => setDrawerOpen(true)}
              aria-label="Open menu"
            >
              <Menu size={18} />
            </button>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0, flexWrap: 'wrap' }}>
              <div style={{ fontWeight: 700, fontSize: 16, letterSpacing: '-0.01em' }}>
                {currentNav?.label || 'Dashboard'}
              </div>
              <span className="topbar-date-chip hide-xs">{todayChip}</span>
            </div>
          </div>

          {user ? (
            <MotivationalTicker
              message={motivationalBanner || user.motivational_message}
              role={role}
              designation={user.designation}
            />
          ) : null}

          <div className="topbar-right">
            {role === 'PATIENT' ? (
              <>
                <button type="button" className="btn btn-whatsapp btn-sm" onClick={onOpenWhatsApp}>
                  <MessageCircle size={15} />
                  <span className="hide-xs">WhatsApp</span>
                </button>
                <a href={telHref || `tel:${hospital.calling_number}`} className="btn btn-outline btn-sm hide-xs">
                  <PhoneCall size={15} />
                  <span>{hospital.calling_number}</span>
                </a>
              </>
            ) : null}
            <ThemeToggleButton />
          </div>
        </header>

        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
