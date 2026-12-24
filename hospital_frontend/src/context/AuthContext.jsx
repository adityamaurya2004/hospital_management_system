import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { ensureCsrfCookie } from '../services/apiClient';
import { authApi } from '../services/hmsApi';
import { useToast } from './ToastContext';

const TAB_SESSION_KEY = 'hms_tab_session_active';

function setSessionIndicatorCookie(active) {
  if (active) {
    // Session cookie (no Expires/Max-Age): automatically cleared when browser closes
    document.cookie = 'hms_session_active=1; path=/; SameSite=Lax';
  } else {
    document.cookie = 'hms_session_active=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT; SameSite=Lax';
  }
}

const DEFAULT_HOSPITAL = {
  hospital_name: 'Arogya Care Multi-Specialty Hospital',
  tagline: 'Compassionate Care, Clinical Excellence',
  established_year: 2012,
  about_us:
    'Arogya Care Multi-Specialty Hospital has been serving patients since 2012 with dedicated 24x7 critical care ICUs, well-ventilated general and private wards, accredited diagnostic laboratories, and an experienced multi-specialty team of physicians and surgeons.',
  whatsapp_number: '9999999999',
  calling_number: '+91 9999999999',
  emergency_number: '108',
  address: '100 Madhuram Circle, Arogyam Hospital',
  city: 'Bengaluru',
  state: 'Karnataka',
  postal_code: '560001',
  country: 'India',
  email: 'care@arogyahms.local',
  currency_symbol: 'Rs.',
  appointment_cancel_hours: 2,
};

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const { showToast } = useToast();
  const [user, setUser] = useState(null);
  const [motivationalBanner, setMotivationalBanner] = useState(null);
  const [hospital, setHospital] = useState(DEFAULT_HOSPITAL);
  const [loading, setLoading] = useState(true);

  const syncBanner = useCallback(async (userObj) => {
    if (!userObj) {
      setMotivationalBanner(null);
      return;
    }
    try {
      const res = await authApi.getMotivationalBanner();
      setMotivationalBanner(res.data?.message || null);
    } catch {
      setMotivationalBanner(userObj.motivational_message || null);
    }
  }, []);

  const clearClientSession = useCallback(() => {
    sessionStorage.removeItem(TAB_SESSION_KEY);
    setSessionIndicatorCookie(false);
    setUser(null);
    setMotivationalBanner(null);
  }, []);

  const bootstrap = useCallback(async () => {
    try {
      await ensureCsrfCookie();
      const pubRes = await authApi.getPublicConfig();
      if (pubRes.data) setHospital((prev) => ({ ...prev, ...pubRes.data }));
    } catch {
      // ignore initial public config failure
    }

    try {
      const meRes = await authApi.getMe();
      // If tab/browser was closed and reopened, sessionStorage is empty -> invalidate session automatically
      if (!sessionStorage.getItem(TAB_SESSION_KEY)) {
        try {
          await authApi.logout();
        } catch {
          // ignore logout errors
        }
        clearClientSession();
      } else {
        setSessionIndicatorCookie(true);
        setUser(meRes.data.user);
        if (meRes.data.hospital) setHospital((prev) => ({ ...prev, ...meRes.data.hospital }));
        await syncBanner(meRes.data.user);
      }
    } catch {
      clearClientSession();
    } finally {
      setLoading(false);
    }
  }, [clearClientSession, syncBanner]);

  useEffect(() => {
    bootstrap();
  }, [bootstrap]);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      // ignore if session already expired
    } finally {
      clearClientSession();
      ensureCsrfCookie().catch(() => {});
    }
  }, [clearClientSession]);

  // Listen to backend SESSION_TIMEOUT 401 responses
  useEffect(() => {
    const onServerTimeout = (ev) => {
      clearClientSession();
      showToast(ev.detail || 'Session expired automatically due to inactivity.', 'error');
    };
    window.addEventListener('hms:session-timeout', onServerTimeout);
    return () => window.removeEventListener('hms:session-timeout', onServerTimeout);
  }, [clearClientSession, showToast]);

  // Frontend inactivity auto-logout for all roles EXCEPT Receptionist, Doctor, and Nurse
  useEffect(() => {
    if (!user || user.idle_exempt) {
      return undefined;
    }
    const timeoutMs = Math.max(60, Number(user.idle_timeout_seconds || 900)) * 1000;
    let timerId = null;

    const resetTimer = () => {
      if (timerId) clearTimeout(timerId);
      timerId = setTimeout(async () => {
        await logout();
        showToast('Logged out automatically due to inactivity.', 'error');
      }, timeoutMs);
    };

    const events = ['mousemove', 'mousedown', 'keydown', 'scroll', 'touchstart', 'click'];
    let lastPing = 0;
    const onActivity = () => {
      const now = Date.now();
      if (now - lastPing > 2000) {
        lastPing = now;
        resetTimer();
      }
    };

    resetTimer();
    events.forEach((ev) => window.addEventListener(ev, onActivity, { passive: true }));
    return () => {
      if (timerId) clearTimeout(timerId);
      events.forEach((ev) => window.removeEventListener(ev, onActivity));
    };
  }, [user, logout, showToast]);

  const login = async (identifier, password, loginPortal = 'ANY') => {
    await ensureCsrfCookie();
    const res = await authApi.login({ identifier, password, login_portal: loginPortal });
    await ensureCsrfCookie().catch(() => {});
    sessionStorage.setItem(TAB_SESSION_KEY, '1');
    setSessionIndicatorCookie(true);
    setUser(res.data.user);
    if (res.data.hospital) setHospital((prev) => ({ ...prev, ...res.data.hospital }));
    setMotivationalBanner(res.data.user?.motivational_message || null);
    await syncBanner(res.data.user);
    return res.data.user;
  };

  const loginWithOtp = async (identifier, code, loginPortal = 'ANY') => {
    await ensureCsrfCookie();
    const res = await authApi.verifyOtp({ identifier, code, purpose: 'LOGIN', login_portal: loginPortal });
    await ensureCsrfCookie().catch(() => {});
    sessionStorage.setItem(TAB_SESSION_KEY, '1');
    setSessionIndicatorCookie(true);
    setUser(res.data.user);
    if (res.data.hospital) setHospital((prev) => ({ ...prev, ...res.data.hospital }));
    setMotivationalBanner(res.data.user?.motivational_message || null);
    await syncBanner(res.data.user);
    return res.data.user;
  };

  const refreshHospitalConfig = async () => {
    const pubRes = await authApi.getPublicConfig();
    if (pubRes.data) setHospital((prev) => ({ ...prev, ...pubRes.data }));
  };

  const refreshUser = async () => {
    const meRes = await authApi.getMe();
    setUser(meRes.data.user);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        motivationalBanner,
        hospital,
        loading,
        login,
        loginWithOtp,
        logout,
        refreshHospitalConfig,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
