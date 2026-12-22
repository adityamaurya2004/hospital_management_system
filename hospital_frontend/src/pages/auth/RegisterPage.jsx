import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck, UserPlus } from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import { authApi, hospitalApi } from '../../services/hmsApi';
import { extractApiError, getLocalTodayIso, sanitizeTenDigitMobile } from '../../utils/formatters';
import { AuthShell } from './AuthShell';

export function RegisterPage() {
  const { showToast } = useToast();
  const [form, setForm] = useState({
    full_name: '',
    date_of_birth: '',
    gender: 'MALE',
    mobile_number: '',
    email: '',
    password: '',
    address: '',
    city: '',
    emergency_contact_name: '',
    emergency_contact_phone: '',
    emergency_contact_relation: '',
    blood_group: '',
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [existingPrompt, setExistingPrompt] = useState(false);
  const [createdUhid, setCreatedUhid] = useState('');
  const [regEmail, setRegEmail] = useState('');
  const [otpEmailSent, setOtpEmailSent] = useState(true);
  const [emailError, setEmailError] = useState('');
  const [regOtp, setRegOtp] = useState('');
  const [otpVerified, setOtpVerified] = useState(false);
  const [otpError, setOtpError] = useState('');
  const [verifyingOtp, setVerifyingOtp] = useState(false);
  const [resendingOtp, setResendingOtp] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setExistingPrompt(false);
    if (form.date_of_birth && form.date_of_birth > getLocalTodayIso()) {
      setError('Date of birth cannot be after today.');
      return;
    }
    setSubmitting(true);
    try {
      const res = await hospitalApi.selfRegisterPatient(form);
      setCreatedUhid(res.data.uhid);
      setRegEmail(res.data.patient?.email || form.email);
      setOtpEmailSent(res.data.otp_email_sent !== false);
      setEmailError(res.data.email_error || '');
      if (res.data.otp_email_sent === false) {
        showToast('Account created, but OTP email failed to send. Please click Resend OTP.', 'error');
      } else {
        showToast(`Registered! Check ${form.email} for your 6-digit OTP and UHID ${res.data.uhid}.`);
      }
    } catch (err) {
      if (err?.response?.status === 409 && err?.response?.data?.existing_account) {
        setExistingPrompt(true);
      }
      setError(extractApiError(err, 'Registration failed.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerifyRegistrationOtp = async (e) => {
    e.preventDefault();
    setOtpError('');
    setVerifyingOtp(true);
    try {
      await authApi.verifyOtp({
        identifier: regEmail || form.email,
        code: regOtp.trim(),
        purpose: 'VERIFY_ACCOUNT',
      });
      setOtpVerified(true);
      showToast('Email verified successfully! You can now sign in.');
    } catch (err) {
      setOtpError(extractApiError(err, 'Invalid or expired OTP code.'));
    } finally {
      setVerifyingOtp(false);
    }
  };

  const handleResendRegistrationOtp = async () => {
    setOtpError('');
    setResendingOtp(true);
    try {
      await authApi.requestOtp({
        identifier: regEmail || form.email,
        purpose: 'VERIFY_ACCOUNT',
      });
      setOtpEmailSent(true);
      setEmailError('');
      showToast(`A new 6-digit OTP has been sent to ${regEmail || form.email}.`);
    } catch (err) {
      const msg = extractApiError(err, 'Could not resend OTP email.');
      setOtpError(msg);
      showToast(msg, 'error');
    } finally {
      setResendingOtp(false);
    }
  };

  if (createdUhid) {
    return (
      <AuthShell
        title={otpVerified ? 'Email Verified & Registration Complete' : 'Verify Your Email (6-Digit OTP)'}
        subtitle="Keep your unique Patient ID (UHID) for all hospital visits."
      >
        <div className={`alert ${otpEmailSent || otpVerified ? 'alert-success' : 'alert-warning'}`} style={{ marginBottom: 16 }}>
          <ShieldCheck size={18} style={{ flexShrink: 0 }} />
          <div>
            Your Patient ID (UHID): <strong>{createdUhid}</strong>
            <div style={{ marginTop: 4 }}>
              {otpVerified ? (
                <>Your email <strong>{regEmail}</strong> is verified and your account is active.</>
              ) : otpEmailSent ? (
                <>We sent a 6-digit verification OTP to <strong>{regEmail}</strong> (valid for 10 minutes).</>
              ) : (
                <>Could not deliver OTP email to <strong>{regEmail}</strong> ({emailError || 'SMTP timeout'}). Click Resend 6-Digit OTP below.</>
              )}
            </div>
          </div>
        </div>

        {otpError ? (
          <div className="alert alert-danger" style={{ marginBottom: 14 }}>{otpError}</div>
        ) : null}

        {otpVerified ? (
          <Link to="/login" className="btn btn-primary" style={{ width: '100%' }}>
            Proceed to Patient Login
          </Link>
        ) : (
          <form onSubmit={handleVerifyRegistrationOtp} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div className="form-group">
              <label className="form-label">Enter 6-Digit Email OTP *</label>
              <input
                className="input"
                required
                maxLength={6}
                inputMode="numeric"
                pattern="[0-9]{6}"
                placeholder="Enter 6-digit OTP"
                value={regOtp}
                onChange={(e) => setRegOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={verifyingOtp || regOtp.length !== 6}>
              {verifyingOtp ? 'Verifying OTP...' : 'Verify 6-Digit OTP'}
            </button>
            <div style={{ display: 'flex', gap: 10, justifyContent: 'space-between', flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                disabled={resendingOtp}
                onClick={handleResendRegistrationOtp}
              >
                {resendingOtp ? 'Sending...' : 'Resend 6-Digit OTP'}
              </button>
              <Link to="/login" className="btn btn-ghost btn-sm">
                Go to Login
              </Link>
            </div>
          </form>
        )}
      </AuthShell>
    );
  }

  return (
    <AuthShell
      title="Patient Self-Registration"
      subtitle="Create your patient account once to receive your unique Patient ID (UHID)."
    >
      {error ? (
        <div className={`alert ${existingPrompt ? 'alert-warning' : 'alert-danger'}`} style={{ marginBottom: 14 }}>
          <div>
            <div>{error}</div>
            {existingPrompt ? (
              <Link to="/login" className="btn btn-sm btn-primary" style={{ marginTop: 8 }}>
                Go to Sign In
              </Link>
            ) : null}
          </div>
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="form-grid">
        <div className="form-group full">
          <label className="form-label">Full Name *</label>
          <input
            className="input"
            required
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
          />
        </div>
        <div className="form-group">
          <label className="form-label">Date of Birth *</label>
          <input
            type="date"
            className="input"
            required
            max={getLocalTodayIso()}
            value={form.date_of_birth}
            onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })}
          />
        </div>
        <div className="form-group">
          <label className="form-label">Gender *</label>
          <select
            className="select"
            value={form.gender}
            onChange={(e) => setForm({ ...form, gender: e.target.value })}
          >
            <option value="MALE">Male</option>
            <option value="FEMALE">Female</option>
            <option value="OTHER">Other</option>
          </select>
        </div>
        <div className="form-group">
          <label className="form-label">Mobile Number * (10 digits)</label>
          <input
            className="input"
            required
            maxLength={10}
            inputMode="numeric"
            pattern="[0-9]{10}"
            title="Mobile number must be exactly 10 digits"
            placeholder="9876543210"
            value={form.mobile_number}
            onChange={(e) => setForm({ ...form, mobile_number: sanitizeTenDigitMobile(e.target.value) })}
          />
        </div>
        <div className="form-group">
          <label className="form-label">Email Address *</label>
          <input
            type="email"
            className="input"
            required
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
          />
        </div>
        <div className="form-group">
          <label className="form-label">Blood Group (Optional)</label>
          <select
            className="select"
            value={form.blood_group}
            onChange={(e) => setForm({ ...form, blood_group: e.target.value })}
          >
            <option value="">Select</option>
            {['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'UNKNOWN'].map((bg) => (
              <option key={bg} value={bg}>
                {bg}
              </option>
            ))}
          </select>
        </div>
        <div className="form-group">
          <label className="form-label">Password * (min 8 chars)</label>
          <input
            type="password"
            className="input"
            required
            minLength={8}
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
        </div>
        <div className="form-group full">
          <label className="form-label">Address *</label>
          <input
            className="input"
            required
            value={form.address}
            onChange={(e) => setForm({ ...form, address: e.target.value })}
          />
        </div>
        <div className="form-group">
          <label className="form-label">Emergency Contact Name *</label>
          <input
            className="input"
            required
            value={form.emergency_contact_name}
            onChange={(e) => setForm({ ...form, emergency_contact_name: e.target.value })}
          />
        </div>
        <div className="form-group">
          <label className="form-label">Emergency Contact Phone * (10 digits)</label>
          <input
            className="input"
            required
            maxLength={10}
            inputMode="numeric"
            pattern="[0-9]{10}"
            title="Emergency contact number must be exactly 10 digits"
            placeholder="9876543211"
            value={form.emergency_contact_phone}
            onChange={(e) => setForm({ ...form, emergency_contact_phone: sanitizeTenDigitMobile(e.target.value) })}
          />
        </div>
        <div className="form-group full" style={{ marginTop: 4 }}>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            <UserPlus size={16} />
            <span>{submitting ? 'Creating Account...' : 'Complete Registration'}</span>
          </button>
        </div>
      </form>
    </AuthShell>
  );
}
