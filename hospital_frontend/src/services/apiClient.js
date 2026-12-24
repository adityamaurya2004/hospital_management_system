import axios from 'axios';
import { normalizeApiBaseUrl } from '../utils/apiUrl';

let cachedCsrfToken = '';

function getCookie(name) {
  const cookies = document.cookie ? document.cookie.split(';') : [];
  for (const raw of cookies) {
    const trimmed = raw.trim();
    if (trimmed.startsWith(`${name}=`)) {
      return decodeURIComponent(trimmed.slice(name.length + 1));
    }
  }
  return '';
}

const apiBaseUrl = normalizeApiBaseUrl(import.meta.env?.VITE_API_BASE_URL);

const apiClient = axios.create({
  baseURL: apiBaseUrl,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  const method = (config.method || 'get').toLowerCase();
  if (!['get', 'head', 'options'].includes(method)) {
    const csrfToken = getCookie('csrftoken') || cachedCsrfToken;
    if (csrfToken) {
      config.headers['X-CSRFToken'] = csrfToken;
    }
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error?.response?.status === 401 && error?.response?.data?.code === 'SESSION_TIMEOUT') {
      window.dispatchEvent(new CustomEvent('hms:session-timeout', { detail: error.response.data.detail }));
    }
    return Promise.reject(error);
  }
);

export async function ensureCsrfCookie() {
  const res = await apiClient.get('/accounts/csrf/');
  if (res?.data?.csrfToken) {
    cachedCsrfToken = res.data.csrfToken;
  }
  return cachedCsrfToken;
}

export async function downloadPrivateFile(apiPath, filename) {
  const response = await apiClient.get(apiPath, { responseType: 'blob' });
  const blobUrl = window.URL.createObjectURL(response.data);
  const link = document.createElement('a');
  link.href = blobUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}

export default apiClient;
