/**
 * WhatsApp Click-to-Chat and Tel link utilities adhering strictly to Section 4:
 * - Official placeholders [HOSPITAL_WHATSAPP_NUMBER] and [HOSPITAL_CALLING_NUMBER]
 * - Properly URL-encoded prefilled message
 * - Selected appointment date automatically included
 * - Never claims appointment is confirmed simply because WhatsApp opened
 */

export const PLACEHOLDER_WHATSAPP = '[HOSPITAL_WHATSAPP_NUMBER]';
export const PLACEHOLDER_CALLING = '[HOSPITAL_CALLING_NUMBER]';

export function isPlaceholderContact(value) {
  if (!value) return true;
  const trimmed = String(value).trim();
  return trimmed === PLACEHOLDER_WHATSAPP || trimmed === PLACEHOLDER_CALLING || trimmed.includes('[');
}

export function sanitizePhoneDigits(numberStr) {
  if (!numberStr || isPlaceholderContact(numberStr)) return '';
  return String(numberStr).replace(/[^\d]/g, '');
}

export function buildTelHref(callingNumber) {
  if (!callingNumber || isPlaceholderContact(callingNumber)) return '';
  const cleaned = String(callingNumber).replace(/[^\d+]/g, '');
  return cleaned ? `tel:${cleaned}` : '';
}

export function formatWhatsAppAppointmentMessage({
  patientType,
  patientName,
  patientId,
  department,
  doctor,
  preferredDate,
  contactNumber,
}) {
  const typeLabel = patientType === 'EXISTING' ? 'Existing' : 'New';
  const pidDisplay = patientType === 'EXISTING' ? (patientId || 'Not Provided') : 'N/A (New Patient)';
  return [
    'Hello, I would like to book a hospital appointment.',
    '',
    `Patient Type: ${typeLabel}`,
    `Patient Name: ${patientName || 'Not Provided'}`,
    `Patient ID: ${pidDisplay}`,
    `Department: ${department || 'Any Department'}`,
    `Doctor: ${doctor || 'Any Available Doctor'}`,
    `Preferred Appointment Date: ${preferredDate || 'Flexible'}`,
    `Contact Number: ${contactNumber || 'Not Provided'}`,
  ].join('\n');
}

export function buildWhatsAppClickToChatUrl(whatsappNumber, message) {
  const digits = sanitizePhoneDigits(whatsappNumber);
  const encoded = encodeURIComponent(message);
  if (!digits) {
    return `https://wa.me/?text=${encoded}`;
  }
  return `https://wa.me/${digits}?text=${encoded}`;
}
