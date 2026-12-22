import React from 'react';
import { MessageCircle, PhoneCall } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { buildTelHref } from '../utils/whatsapp';

export function HospitalContactActions({ onOpenWhatsApp, compact = false }) {
  const { hospital } = useAuth();
  const telHref = buildTelHref(hospital.calling_number);

  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
      <button type="button" className="btn btn-whatsapp" onClick={onOpenWhatsApp}>
        <MessageCircle size={17} />
        <span>{compact ? 'WhatsApp Booking' : `WhatsApp Appointment (${hospital.whatsapp_number})`}</span>
      </button>

      <a
        href={telHref || `tel:${hospital.calling_number}`}
        className="btn btn-outline"
      >
        <PhoneCall size={17} />
        <span>{compact ? 'Call Hospital' : `Call Hospital: ${hospital.calling_number}`}</span>
      </a>
    </div>
  );
}
