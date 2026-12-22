import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { MailCheck } from 'lucide-react';
import { authApi } from '../../services/hmsApi';
import { extractApiError } from '../../utils/formatters';
import { AuthShell } from './AuthShell';

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [done, setDone] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await authApi.requestPasswordReset({ email });
      setDone(true);
    } catch (err) {
      setError(extractApiError(err, 'Could not submit password reset request.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell title="Forgot Password" subtitle="Receive a secure password reset link on your registered email.">
      {error ? <div className="alert alert-danger" style={{ marginBottom: 12 }}>{error}</div> : null}
      {done ? (
        <div className="alert alert-success">
          If an active account exists for {email}, reset instructions have been sent.
        </div>
      ) : (
        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="form-group">
            <label className="form-label">Registered Email Address</label>
            <input type="email" className="input" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <button type="submit" className="btn btn-primary" disabled={loading}>
            {loading ? 'Sending...' : 'Send Reset Link'}
          </button>
        </form>
      )}
    </AuthShell>
  );
}

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const [password, setPassword] = useState('');
  const [done, setDone] = useState(false);
  const [error, setError] = useState('');
  const uid = params.get('uid') || '';
  const token = params.get('token') || '';

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    try {
      await authApi.confirmPasswordReset({ uid, token, new_password: password });
      setDone(true);
    } catch (err) {
      setError(extractApiError(err, 'Invalid or expired reset token.'));
    }
  };

  return (
    <AuthShell title="Set New Password" subtitle="Choose a strong password for your hospital portal account.">
      {error ? <div className="alert alert-danger" style={{ marginBottom: 12 }}>{error}</div> : null}
      {done ? (
        <div>
          <div className="alert alert-success" style={{ marginBottom: 14 }}>Password updated successfully!</div>
          <Link to="/login" className="btn btn-primary" style={{ width: '100%' }}>Sign In</Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="form-group">
            <label className="form-label">New Password</label>
            <input type="password" className="input" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          <button type="submit" className="btn btn-primary">Reset Password</button>
        </form>
      )}
    </AuthShell>
  );
}

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const [statusMsg, setStatusMsg] = useState('Verifying your email address...');
  const [isError, setIsError] = useState(false);

  useEffect(() => {
    const uid = params.get('uid') || '';
    const token = params.get('token') || '';
    if (!uid || !token) {
      setIsError(true);
      setStatusMsg('Missing verification parameters.');
      return;
    }
    authApi
      .verifyEmail({ uid, token })
      .then((res) => setStatusMsg(res.data.detail || 'Email verified successfully.'))
      .catch((err) => {
        setIsError(true);
        setStatusMsg(extractApiError(err, 'Verification link is invalid or expired.'));
      });
  }, [params]);

  return (
    <AuthShell title="Email Verification" subtitle="Account activation status">
      <div className={`alert ${isError ? 'alert-danger' : 'alert-success'}`} style={{ marginBottom: 14 }}>
        <MailCheck size={18} />
        <span>{statusMsg}</span>
      </div>
      <Link to="/login" className="btn btn-primary" style={{ width: '100%' }}>Go to Sign In</Link>
    </AuthShell>
  );
}
