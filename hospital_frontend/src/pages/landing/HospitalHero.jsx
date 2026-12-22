import React, { useState } from 'react';
import {
  Activity,
  HeartPulse,
  MessageCircle,
  PhoneCall,
  ShieldCheck,
} from 'lucide-react';
import { buildTelHref } from '../../utils/whatsapp';

const INITIAL_TILT = { rx: '1.5deg', ry: '-4deg' };

export function HospitalHero({
  hospital,
  departmentsCount,
  doctorsCount,
  establishedYear,
  yearsOfCare,
  selectedDate,
  chosenDeptObj,
  chosenDocObj,
  onOpenWhatsApp,
}) {
  const [heroTilt, setHeroTilt] = useState(INITIAL_TILT);

  const handleTiltMove = (event) => {
    const rect = event.currentTarget.getBoundingClientRect();
    if (!rect.width || !rect.height) return;

    const xRatio = (event.clientX - rect.left) / rect.width - 0.5;
    const yRatio = (event.clientY - rect.top) / rect.height - 0.5;
    setHeroTilt({
      rx: `${(-yRatio * 8).toFixed(2)}deg`,
      ry: `${(xRatio * 10).toFixed(2)}deg`,
    });
  };

  return (
    <section className="hero-bento">
      <div className="hero-bento-main">
        <div className="hero-pill">
          <span className="hero-live-dot" aria-hidden="true" />
          <span>Multi-Specialty Clinical &amp; Digital Health Portal</span>
        </div>

        <h1 style={{ margin: 0, fontSize: 'clamp(26px, 3.8vw, 42px)', lineHeight: 1.12, fontWeight: 800, letterSpacing: '-0.025em' }}>
          Coordinated Patient Care, Appointments &amp; Medical Records
        </h1>

        <p style={{ margin: 0, color: '#cbd5e1', fontSize: 15, maxWidth: 620 }}>
          Book consultations online, inspect real-time doctor availability, download verified PDF lab reports
          &amp; prescriptions, or message our front desk directly on WhatsApp.
        </p>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 4 }}>
          <button
            type="button"
            className="btn btn-whatsapp"
            onClick={() =>
              onOpenWhatsApp({
                date: selectedDate,
                department: chosenDeptObj?.name || '',
                doctor: chosenDocObj ? `Dr. ${chosenDocObj.full_name}` : '',
              })
            }
          >
            <MessageCircle size={17} />
            <span>WhatsApp ({hospital.whatsapp_number})</span>
          </button>
          <a
            href={buildTelHref(hospital.calling_number) || `tel:${hospital.calling_number}`}
            className="btn"
            style={{ background: '#ffffff', color: '#0f172a' }}
          >
            <PhoneCall size={17} />
            <span>Call {hospital.calling_number}</span>
          </a>
        </div>

        <div className="hero-kpi-strip">
          <div className="hero-kpi-tile">
            <div style={{ fontSize: 20, fontWeight: 800 }}>Est. {establishedYear}</div>
            <div style={{ fontSize: 12, color: '#cbd5e1' }}>{yearsOfCare}+ Years of Care</div>
          </div>
          <div className="hero-kpi-tile">
            <div style={{ fontSize: 20, fontWeight: 800 }}>{departmentsCount || 6}+ Specialties</div>
            <div style={{ fontSize: 12, color: '#cbd5e1' }}>{doctorsCount || 6}+ Senior Consultants</div>
          </div>
          <div className="hero-kpi-tile">
            <div style={{ fontSize: 20, fontWeight: 800 }}>Emergency {hospital.emergency_number || '108'}</div>
            <div style={{ fontSize: 12, color: '#cbd5e1' }}>Round-the-Clock Desk</div>
          </div>
        </div>
      </div>

      <div
        className="hero-bento-visual"
        style={{ '--rx': heroTilt.rx, '--ry': heroTilt.ry }}
        onMouseMove={handleTiltMove}
        onMouseLeave={() => setHeroTilt(INITIAL_TILT)}
      >
        <img src="/image/images.jpg" alt={`${hospital.hospital_name} modern clinical workstation`} />
        <div className="hero-float-hud" aria-hidden="true">
          <span className="hero-hud-chip">
            <ShieldCheck size={13} color="#5eead4" />
            <span>Verified Access</span>
          </span>
          <span className="hero-hud-chip">
            <HeartPulse size={13} color="#38bdf8" />
            <span>24x7 Hospital Care</span>
          </span>
        </div>
        <div className="hero-visual-caption">
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: '#5eead4', fontWeight: 700, marginBottom: 4 }}>
            <Activity size={14} />
            <span>Unified Care Network</span>
          </div>
          <div style={{ fontWeight: 700, fontSize: 15 }}>
            Permanent UHID Across Visits, Diagnostics &amp; Billing
          </div>
        </div>
      </div>
    </section>
  );
}
