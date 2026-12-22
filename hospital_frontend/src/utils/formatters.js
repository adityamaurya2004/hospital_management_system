export function sanitizeTenDigitMobile(value) {
  return String(value || '').replace(/\D/g, '').slice(0, 10);
}

export function getLocalTodayIso(referenceDate = new Date()) {
  const year = referenceDate.getFullYear();
  const month = String(referenceDate.getMonth() + 1).padStart(2, '0');
  const day = String(referenceDate.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export function formatDateTime(isoString) {
  if (!isoString) return '—';
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) return isoString;
  return dt.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatDate(dateStr) {
  if (!dateStr) return '—';
  const dt = new Date(dateStr.includes('T') ? dateStr : `${dateStr}T00:00:00`);
  if (Number.isNaN(dt.getTime())) return dateStr;
  return dt.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export function formatCurrency(amount, symbol = 'Rs.') {
  const num = Number(amount || 0);
  return `${symbol} ${num.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function statusBadgeVariant(status) {
  const map = {
    AVAILABLE: 'success',
    VERIFIED: 'success',
    PAID: 'success',
    CONFIRMED: 'success',
    COMPLETED: 'info',
    ACTIVE: 'info',
    PREPARED: 'info',
    FINALIZED: 'success',
    PENDING: 'warning',
    PARTIAL: 'warning',
    RESERVED: 'warning',
    REQUESTED: 'warning',
    SAMPLE_COLLECTED: 'info',
    IN_PROGRESS: 'info',
    RESULT_RECORDED: 'warning',
    INITIATED: 'warning',
    OCCUPIED: 'danger',
    CANCELLED: 'danger',
    FAILED: 'danger',
    NO_SHOW: 'danger',
    MAINTENANCE: 'neutral',
    DISCHARGED: 'neutral',
    REFUNDED: 'neutral',
  };
  return map[status] || 'neutral';
}

export function extractApiError(err, fallback = 'An unexpected error occurred.') {
  const data = err?.response?.data;
  if (!data) return err?.message || fallback;
  if (typeof data.detail === 'string') return data.detail;
  if (typeof data === 'string') return data;
  const messages = [];
  for (const [field, val] of Object.entries(data)) {
    if (Array.isArray(val)) {
      messages.push(`${field}: ${val.join(' ')}`);
    } else if (typeof val === 'string') {
      messages.push(`${field}: ${val}`);
    }
  }
  return messages.join(' | ') || fallback;
}
