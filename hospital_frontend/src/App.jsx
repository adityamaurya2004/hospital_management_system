import React, { useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import { PortalLayout, ROLE_NAV_CONFIG } from './components/PortalLayout';
import { WhatsAppAppointmentModal } from './components/WhatsAppModal';
import {
  ForgotPasswordPage,
  LoginPage,
  RegisterPage,
  ResetPasswordPage,
  VerifyEmailPage,
} from './pages/AuthPages';
import { PublicLandingPage } from './pages/PublicLandingPage';
import { PatientPortal } from './pages/PatientPortal';
import { ReceptionistPortal } from './pages/ReceptionistPortal';
import { AdminPortal } from './pages/AdminPortal';
import { DoctorPortal, HRPortal, LabTechPortal, NursePortal, PharmacistPortal } from './pages/ClinicalPortals';

function AuthenticatedPortal({ onOpenWhatsApp }) {
  const { user, loading } = useAuth();
  const role = user?.effective_role || 'PATIENT';
  const nav = ROLE_NAV_CONFIG[role] || [];
  const defaultTab = nav[0]?.key || 'dashboard';
  const [activeTab, setActiveTab] = useState(defaultTab);

  useEffect(() => {
    setActiveTab(defaultTab);
  }, [defaultTab]);

  if (loading) {
    return (
      <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center' }}>
        <div className="card">Loading Hospital Portal...</div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  const renderRoleContent = () => {
    switch (role) {
      case 'PATIENT':
        return <PatientPortal activeTab={activeTab} onOpenWhatsApp={onOpenWhatsApp} />;
      case 'RECEPTIONIST':
        return <ReceptionistPortal activeTab={activeTab} onNavigate={setActiveTab} />;
      case 'HOSPITAL_ADMIN':
      case 'SUPER_ADMIN':
        return <AdminPortal activeTab={activeTab} />;
      case 'DOCTOR':
        return <DoctorPortal activeTab={activeTab} />;
      case 'LAB_TECHNICIAN':
        return <LabTechPortal activeTab={activeTab} />;
      case 'PHARMACIST':
        return <PharmacistPortal activeTab={activeTab} />;
      case 'NURSE':
        return <NursePortal activeTab={activeTab} />;
      case 'HR':
        return <HRPortal activeTab={activeTab} />;
      default:
        return <div className="alert alert-danger">Unrecognized role configuration.</div>;
    }
  };

  return (
    <PortalLayout
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      onOpenWhatsApp={() => onOpenWhatsApp({})}
    >
      <div key={`${role}-${activeTab}`} className="tab-transition-pane">
        {renderRoleContent()}
      </div>
    </PortalLayout>
  );
}

function AppRoutes() {
  const { user } = useAuth();
  const [waState, setWaState] = useState({
    open: false,
    date: '',
    department: '',
    doctor: '',
    patientProfile: null,
  });

  const openWhatsApp = (opts = {}) => {
    setWaState({
      open: true,
      date: opts.date || '',
      department: opts.department || '',
      doctor: opts.doctor || '',
      patientProfile: opts.patientProfile || null,
    });
  };

  return (
    <>
      <Routes>
        <Route
          path="/"
          element={
            user ? <Navigate to="/portal" replace /> : <PublicLandingPage onOpenWhatsApp={openWhatsApp} />
          }
        />
        <Route path="/login" element={user ? <Navigate to="/portal" replace /> : <LoginPage portalType="PATIENT" />} />
        <Route path="/employee-login" element={user ? <Navigate to="/portal" replace /> : <LoginPage portalType="EMPLOYEE" />} />
        <Route path="/admin-login" element={user ? <Navigate to="/portal" replace /> : <LoginPage portalType="ADMIN" />} />
        <Route path="/register" element={user ? <Navigate to="/portal" replace /> : <RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/portal/*" element={<AuthenticatedPortal onOpenWhatsApp={openWhatsApp} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>

      <WhatsAppAppointmentModal
        open={waState.open}
        onClose={() => setWaState((prev) => ({ ...prev, open: false }))}
        preselectedDate={waState.date}
        preselectedDepartment={waState.department}
        preselectedDoctor={waState.doctor}
        patientProfile={waState.patientProfile}
      />
    </>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
