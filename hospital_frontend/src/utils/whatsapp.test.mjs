import test from 'node:test';
import assert from 'node:assert/strict';
import {
  PLACEHOLDER_CALLING,
  PLACEHOLDER_WHATSAPP,
  buildTelHref,
  buildWhatsAppClickToChatUrl,
  formatWhatsAppAppointmentMessage,
  isPlaceholderContact,
} from './whatsapp.js';

test('detects initial placeholders and generates clean wa.me & tel links', () => {
  assert.equal(isPlaceholderContact(PLACEHOLDER_WHATSAPP), true);
  assert.equal(isPlaceholderContact(PLACEHOLDER_CALLING), true);
  assert.equal(isPlaceholderContact('+919876543210'), false);

  assert.equal(buildTelHref(PLACEHOLDER_CALLING), '');
  assert.equal(buildTelHref('+91 9999999999'), 'tel:+919999999999');
  assert.equal(buildTelHref('+91 98765-43210'), 'tel:+919876543210');

  const msg = formatWhatsAppAppointmentMessage({
    patientType: 'EXISTING',
    patientName: 'Aarav Sharma',
    patientId: 'HMS-2026-000001',
    department: 'Cardiology',
    doctor: 'Dr. Ananya Iyer',
    preferredDate: '2026-12-22',
    contactNumber: '+919900000099',
  });
  assert.match(msg, /Patient Type: Existing/);
  assert.match(msg, /Patient ID: HMS-2026-000001/);
  assert.match(msg, /Preferred Appointment Date: 2026-12-22/);

  const exampleWaUrl = buildWhatsAppClickToChatUrl('9999999999', msg);
  assert.ok(exampleWaUrl.startsWith('https://wa.me/9999999999?text='));

  const url = buildWhatsAppClickToChatUrl('+91 98765-43210', msg);
  assert.ok(url.startsWith('https://wa.me/919876543210?text='));
  assert.ok(decodeURIComponent(url.split('?text=')[1]).includes('2026-12-22'));
});
