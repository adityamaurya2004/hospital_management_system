import test from 'node:test';
import assert from 'node:assert/strict';
import { normalizeApiBaseUrl } from './apiUrl.js';

test('normalizes VITE_API_BASE_URL cleanly with /api suffix', () => {
  assert.equal(normalizeApiBaseUrl(''), '/api');
  assert.equal(normalizeApiBaseUrl(undefined), '/api');
  assert.equal(normalizeApiBaseUrl('https://hms-api.onrender.com'), 'https://hms-api.onrender.com/api');
  assert.equal(normalizeApiBaseUrl('https://hms-api.onrender.com/'), 'https://hms-api.onrender.com/api');
  assert.equal(normalizeApiBaseUrl('https://hms-api.onrender.com/api'), 'https://hms-api.onrender.com/api');
  assert.equal(normalizeApiBaseUrl('https://hms-api.onrender.com/api/'), 'https://hms-api.onrender.com/api');
});
