import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  BriefcaseMedical,
  Eye,
  EyeOff,
  IdCard,
  KeyRound,
  Shield,
  Smartphone,
  UserPlus,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { authApi } from '../../services/hmsApi';
import { ArogyaLogo } from '../../components/CommonUI';
import { ThemeToggleButton } from '../../components/ThemeToggleButton';
import { extractApiError } from '../../utils/formatters';

const PORTAL_LOGIN_CONFIG = {
  PATIENT: {
    key: 'PATIENT',
    title: 'Patient Login',
    subtitle: 'Patients can sign in with their registered mobile number, email, or OTP.',
    identifierLabel: 'Registered Email or Mobile Number',
    identifierPlaceholder: 'e.g. 9900000099 or patient@hospital.local',
    badgeText: 'Patient Portal',
    allowOtp: true,
    showRegisterLinks: true,
  },
  EMPLOYEE: {
    key: 'EMPLOYEE',
    title: 'Employee Login',
    subtitle: 'Doctors, Nurses, Receptionists, Lab Techs and Pharmacists sign in using their Employee ID and password.',
    identifierLabel: 'Employee ID',
    identifierPlaceholder: 'e.g. 10001 or DOC-26-0001 / STF-26-0002',
    badgeText: 'Employee Portal',
    allowOtp: false,
    showRegisterLinks: false,
  },
  ADMIN: {
    key: 'ADMIN',
    title: 'Admin Login',
    subtitle: 'Hospital Admin and Super Admin access portal.',
    identifierLabel: 'Admin Email or Mobile Number',
    identifierPlaceholder: 'e.g. superadmin@hospital.local or admin@hospital.local',
    badgeText: 'Administration Portal',
    allowOtp: false,
    showRegisterLinks: false,
  },
};

export function LoginPage({ portalType = 'PATIENT' }) {
  const { login, loginWithOtp, hospital } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const cfg = PORTAL_LOGIN_CONFIG[portalType] || PORTAL_LOGIN_CONFIG.PATIENT;

  const [mode, setMode] = useState('PASSWORD');
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [otpSent, setOtpSent] = useState(false);
  const [otpCode, setOtpCode] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const redirectNotice = location.state?.redirectNotice || '';

  useEffect(() => {
    setMode('PASSWORD');
    setIdentifier('');
    setPassword('');
    setOtpSent(false);
    setOtpCode('');
    setError('');
  }, [portalType]);

  const handleLoginError = (err, fallbackMsg) => {
    const redirectTo = err?.response?.data?.redirect_to;
    const detailMsg = extractApiError(err, fallbackMsg);
    if (redirectTo) {
      setIdentifier('');
      setPassword('');
      setOtpCode('');
      setOtpSent(false);
      showToast(detailMsg, 'error');
      navigate(redirectTo, { replace: true, state: { redirectNotice: detailMsg } });
      return;
    }
    setError(detailMsg);
  };

  const handlePasswordLogin = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(identifier, password, cfg.key);
      showToast('Signed in successfully.');
      navigate('/portal');
    } catch (err) {
      handleLoginError(err, 'Invalid credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRequestOtp = async () => {
    setError('');
    setSubmitting(true);
    try {
      await authApi.requestOtp({ identifier, purpose: 'LOGIN' });
      setOtpSent(true);
      showToast('Verification code dispatched to your registered email.');
    } catch (err) {
      setError(extractApiError(err, 'Could not request OTP.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await loginWithOtp(identifier, otpCode, cfg.key);
      showToast('Authenticated via OTP.');
      navigate('/portal');
    } catch (err) {
      handleLoginError(err, 'OTP verification failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page-wrap">
      <div className="auth-split-card">
        <div className="auth-split-media">
          <img
            src="/image/images.jpg"
            alt={`${hospital.hospital_name} clinical portal`}
            className="auth-hero-img"
          />
          <div className="auth-split-overlay">
            <span
              className="badge"
              style={{
                background: 'rgba(20, 184, 166, 0.28)',
                color: '#ccfbf1',
                width: 'fit-content',
                marginBottom: 10,
              }}
            >
              {cfg.badgeText}
            </span>
            <h2 style={{ margin: '0 0 6px', fontSize: 20, fontWeight: 800, lineHeight: 1.25 }}>
              {hospital.hospital_name}
            </h2>
            <p style={{ margin: 0, fontSize: 13, color: '#e2e8f0' }}>
              {hospital.tagline}
            </p>
            <div className="auth-trust-panel">
              <span>Helpline: {hospital.calling_number}</span>
            </div>
          </div>
        </div>

        <div className="auth-split-form">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14, gap: 8 }}>
            <Link to="/" className="btn btn-ghost btn-sm" style={{ paddingLeft: 0 }}>
              <ArrowLeft size={16} />
              <span>Back to Home</span>
            </Link>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <ThemeToggleButton />
              <span className="brand-badge">
                <ArogyaLogo size={20} />
              </span>
            </div>
          </div>

          <div className="segmented-control" style={{ marginBottom: 16 }} aria-label="Login portal switcher">
            <Link to="/login" className={`segmented-btn ${cfg.key === 'PATIENT' ? 'active' : ''}`}>
              <UserPlus size={14} />
              <span>Patient</span>
            </Link>
            <Link to="/employee-login" className={`segmented-btn ${cfg.key === 'EMPLOYEE' ? 'active' : ''}`}>
              <BriefcaseMedical size={14} />
              <span>Employee</span>
            </Link>
            <Link to="/admin-login" className={`segmented-btn ${cfg.key === 'ADMIN' ? 'active' : ''}`}>
              <Shield size={14} />
              <span>Admin</span>
            </Link>
          </div>

          <div style={{ fontSize: 12, color: 'var(--brand-primary)', fontWeight: 700, textTransform: 'uppercase' }}>
            {hospital.hospital_name}
          </div>
          <h1 style={{ margin: '4px 0 4px', fontSize: 22, fontWeight: 800 }}>{cfg.title}</h1>
          <p className="card-subtitle" style={{ marginBottom: 16 }}>
            {cfg.subtitle}
          </p>

          {redirectNotice ? (
            <div className="alert alert-warning" style={{ marginBottom: 14 }}>
              <IdCard size={17} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>{redirectNotice}</span>
            </div>
          ) : null}

          {cfg.allowOtp ? (
            <div className="segmented-control" style={{ marginBottom: 16 }}>
              <button
                type="button"
                className={`segmented-btn ${mode === 'PASSWORD' ? 'active' : ''}`}
                onClick={() => {
                  setMode('PASSWORD');
                  setError('');
                }}
              >
                <KeyRound size={15} />
                <span>Password Login</span>
              </button>
              <button
                type="button"
                className={`segmented-btn ${mode === 'OTP' ? 'active' : ''}`}
                onClick={() => {
                  setMode('OTP');
                  setError('');
                }}
              >
                <Smartphone size={15} />
                <span>Mobile / Email OTP</span>
              </button>
            </div>
          ) : null}

          {error ? (
            <div className="alert alert-danger" style={{ marginBottom: 14 }}>
              {error}
            </div>
          ) : null}

          {mode === 'PASSWORD' || !cfg.allowOtp ? (
            <form onSubmit={handlePasswordLogin} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div className="form-group">
                <label className="form-label">{cfg.identifierLabel}</label>
                <input
                  className="input"
                  required
                  placeholder={cfg.identifierPlaceholder}
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                />
              </div>
              <div className="form-group">
                <label className="form-label">Password</label>
                <div className="input-with-action">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    className="input"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                  />
                  <button
                    type="button"
                    className="input-action-btn"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    title={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>
              <button type="submit" className="btn btn-primary" disabled={submitting}>
                {submitting ? 'Signing In...' : `Sign In as ${cfg.key === 'ADMIN' ? 'Admin' : cfg.key === 'EMPLOYEE' ? 'Employee' : 'Patient'}`}
              </button>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, flexWrap: 'wrap', gap: 8 }}>
                <Link to="/forgot-password" style={{ color: 'var(--brand-primary)', fontWeight: 600 }}>
                  Forgot Password?
                </Link>
                {cfg.showRegisterLinks ? (
                  <Link to="/register" style={{ color: 'var(--brand-secondary)', fontWeight: 600 }}>
                    New Patient? Register
                  </Link>
                ) : (
                  <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                    Patient? <Link to="/login" style={{ color: 'var(--brand-secondary)', fontWeight: 600 }}>Patient Login</Link>
                  </span>
                )}
              </div>
            </form>
          ) : (
            <form onSubmit={handleVerifyOtp} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div className="form-group">
                <label className="form-label">Registered Mobile Number or Email</label>
                <input
                  className="input"
                  required
                  placeholder="9900000099 or patient@hospital.local"
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                />
              </div>
              {!otpSent ? (
                <button type="button" className="btn btn-primary" disabled={submitting || !identifier} onClick={handleRequestOtp}>
                  {submitting ? 'Sending OTP...' : 'Send 6-Digit OTP'}
                </button>
              ) : (
                <>
                  <div className="form-group">
                    <label className="form-label">Enter 6-Digit OTP</label>
                    <input
                      className="input"
                      required
                      maxLength={6}
                      placeholder="6-digit code"
                      value={otpCode}
                      onChange={(e) => setOtpCode(e.target.value)}
                    />
                  </div>
                  <button type="submit" className="btn btn-primary" disabled={submitting}>
                    {submitting ? 'Verifying...' : 'Verify & Sign In'}
                  </button>
                </>
              )}
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
