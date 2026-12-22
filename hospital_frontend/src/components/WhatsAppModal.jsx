import React, { useEffect, useState } from 'react';
import { AlertCircle, Check, Copy, ExternalLink, MessageCircle, PhoneCall } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { hospitalApi } from '../services/hmsApi';
import { sanitizeTenDigitMobile } from '../utils/formatters';
import {
  buildTelHref,
  buildWhatsAppClickToChatUrl,
  formatWhatsAppAppointmentMessage,
  isPlaceholderContact,
} from '../utils/whatsapp';
import { Modal } from './CommonUI';

export function HospitalContactActions({ onOpenWhatsApp, compact = false }) {
  const { hospital } = useAuth();
  const telHref = buildTelHref(hospital.calling_number);

  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
      <button type="button" className="btn btn-whatsapp" onClick={onOpenWhatsApp}>
        <MessageCircle size={17} />
        <span>{compact ? 'WhatsApp Booking' : `WhatsApp Appointment (${hospital.whatsapp_number})`}</span>
      </button>

      {telHref ? (
        <a href={telHref} className="btn btn-outline">
          <PhoneCall size={17} />
          <span>{compact ? 'Call Hospital' : `Call Hospital: ${hospital.calling_number}`}</span>
        </a>
      ) : (
        <a
          href={`tel:${hospital.calling_number}`}
          className="btn btn-outline"
          title="Configure official hospital calling number in Super Admin Settings"
        >
          <PhoneCall size={17} />
          <span>{compact ? 'Call Hospital' : `Call Hospital: ${hospital.calling_number}`}</span>
        </a>
      )}
    </div>
  );
}

export function WhatsAppAppointmentModal({
  open,
  onClose,
  preselectedDate = '',
  preselectedDepartment = '',
  preselectedDoctor = '',
  patientProfile = null,
}) {
  const { hospital } = useAuth();
  const { showToast } = useToast();
  const [step, setStep] = useState('CHOICE'); // CHOICE | FORM
  const [patientType, setPatientType] = useState('NEW');
  const [departments, setDepartments] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [form, setForm] = useState({
    patientName: '',
    patientId: '',
    contactNumber: '',
    department: '',
    doctor: '',
    preferredDate: '',
  });

  useEffect(() => {
    if (!open) return;
    hospitalApi.listDepartments().then((res) => setDepartments(res.data.results || res.data || [])).catch(() => {});
    hospitalApi.listDoctors().then((res) => setDoctors(res.data.results || res.data || [])).catch(() => {});
  }, [open]);

  useEffect(() => {
    if (!open) return;
    if (patientProfile) {
      setPatientType('EXISTING');
      setStep('FORM');
      setForm({
        patientName: patientProfile.full_name || '',
        patientId: patientProfile.uhid || '',
        contactNumber: patientProfile.mobile_number || '',
        department: preselectedDepartment || '',
        doctor: preselectedDoctor || '',
        preferredDate: preselectedDate || '',
      });
    } else {
      setStep('CHOICE');
      setForm((prev) => ({
        ...prev,
        department: preselectedDepartment || prev.department,
        doctor: preselectedDoctor || prev.doctor,
        preferredDate: preselectedDate || prev.preferredDate,
      }));
    }
  }, [open, patientProfile, preselectedDate, preselectedDepartment, preselectedDoctor]);

  const message = formatWhatsAppAppointmentMessage({
    patientType,
    patientName: form.patientName,
    patientId: form.patientId,
    department: form.department,
    doctor: form.doctor,
    preferredDate: form.preferredDate,
    contactNumber: form.contactNumber,
  });

  const waUrl = buildWhatsAppClickToChatUrl(hospital.whatsapp_number, message);
  const usingPlaceholder = isPlaceholderContact(hospital.whatsapp_number);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message);
      showToast('WhatsApp appointment message copied to clipboard.');
    } catch {
      showToast('Could not copy automatically. Please copy from the preview box.', 'error');
    }
  };

  return (
    <Modal open={open} title="WhatsApp Appointment Request" onClose={onClose}>
      {step === 'CHOICE' ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div className="alert alert-info">
            <MessageCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <div>
              <strong>Welcome! Are you an existing patient or a new patient?</strong>
              <div style={{ fontSize: 13, marginTop: 4 }}>
                Official Hospital WhatsApp: <strong>{hospital.whatsapp_number}</strong>
              </div>
            </div>
          </div>
          <div className="grid-2">
            <button
              type="button"
              className="card"
              style={{ textAlign: 'left', cursor: 'pointer', borderColor: 'var(--brand-primary)' }}
              onClick={() => {
                setPatientType('EXISTING');
                setStep('FORM');
              }}
            >
              <div style={{ fontWeight: 700, fontSize: 15, color: 'var(--brand-primary)' }}>1. Existing Patient</div>
              <p className="card-subtitle" style={{ marginTop: 6 }}>
                I already have a Patient ID (UHID) or registered mobile number.
              </p>
            </button>
            <button
              type="button"
              className="card"
              style={{ textAlign: 'left', cursor: 'pointer', borderColor: 'var(--brand-secondary)' }}
              onClick={() => {
                setPatientType('NEW');
                setStep('FORM');
              }}
            >
              <div style={{ fontWeight: 700, fontSize: 15, color: 'var(--brand-secondary)' }}>2. New Patient</div>
              <p className="card-subtitle" style={{ marginTop: 6 }}>
                First-time visit. Share your details and preferred department/date.
              </p>
            </button>
          </div>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span className="badge badge-info">
              {patientType === 'EXISTING' ? 'Existing Patient Workflow' : 'New Patient Workflow'}
            </span>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setStep('CHOICE')}>
              Switch Patient Type
            </button>
          </div>

          <div className="form-grid">
            <div className="form-group">
              <label className="form-label">Patient Name</label>
              <input
                className="input"
                placeholder="Full Name"
                value={form.patientName}
                onChange={(e) => setForm({ ...form, patientName: e.target.value })}
              />
            </div>

            {patientType === 'EXISTING' ? (
              <div className="form-group">
                <label className="form-label">Patient ID (UHID)</label>
                <input
                  className="input"
                  placeholder="e.g. HMS-2026-000001"
                  value={form.patientId}
                  onChange={(e) => setForm({ ...form, patientId: e.target.value })}
                />
              </div>
            ) : null}

            <div className="form-group">
              <label className="form-label">Registered / Contact Mobile Number</label>
              <input
                className="input"
                maxLength={10}
                inputMode="numeric"
                placeholder="9876543210"
                value={form.contactNumber}
                onChange={(e) => setForm({ ...form, contactNumber: sanitizeTenDigitMobile(e.target.value) })}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Preferred Department</label>
              <select
                className="select"
                value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })}
              >
                <option value="">Select Department</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.name}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Preferred Doctor (Optional)</label>
              <select
                className="select"
                value={form.doctor}
                onChange={(e) => setForm({ ...form, doctor: e.target.value })}
              >
                <option value="">Any Available Doctor</option>
                {doctors
                  .filter((doc) => !form.department || doc.department_name === form.department)
                  .map((doc) => (
                    <option key={doc.id} value={`Dr. ${doc.full_name}`}>
                      Dr. {doc.full_name} ({doc.department_name})
                    </option>
                  ))}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Preferred Appointment Date</label>
              <input
                type="date"
                className="input"
                value={form.preferredDate}
                onChange={(e) => setForm({ ...form, preferredDate: e.target.value })}
              />
            </div>
          </div>

          <div className="form-group">
            <label className="form-label">Prefilled WhatsApp Message Preview</label>
            <textarea className="textarea" readOnly rows={7} value={message} />
          </div>

          {usingPlaceholder ? (
            <div className="alert alert-warning">
              <AlertCircle size={18} style={{ flexShrink: 0 }} />
              <span>
                Hospital WhatsApp number is currently set to placeholder <strong>{hospital.whatsapp_number}</strong>.
                Super Admin can set the live digits number in Hospital Settings.
              </span>
            </div>
          ) : null}

          <div className="alert alert-info">
            <Check size={18} style={{ flexShrink: 0 }} />
            <span>
              <strong>Important:</strong> Opening WhatsApp does <strong>not</strong> confirm your appointment.
              Please send the message so our receptionist can verify and confirm your booking in the hospital system.
            </span>
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, flexWrap: 'wrap' }}>
            <button type="button" className="btn btn-outline" onClick={handleCopy}>
              <Copy size={16} />
              <span>Copy Message</span>
            </button>
            <a
              href={waUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="btn btn-whatsapp"
            >
              <ExternalLink size={16} />
              <span>Open WhatsApp Chat</span>
            </a>
          </div>
        </div>
      )}
    </Modal>
  );
}
