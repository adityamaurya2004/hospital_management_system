export function normalizeApiBaseUrl(rawUrl) {
  const cleaned = String(rawUrl || '').trim().replace(/\/+$/, '');
  if (!cleaned) {
    return '/api';
  }
  return cleaned.endsWith('/api') ? cleaned : `${cleaned}/api`;
}
