const API_BASE = '/api/v1';

/**
 * All API calls use credentials: 'include' to send the httpOnly session cookie.
 * The X-API-Key header is kept as fallback for external API consumers.
 */
const authFetch = (url, opts = {}) =>
  fetch(url, { credentials: 'include', ...opts });

/**
 * Extract a human-readable error message from a FastAPI error response.
 * Handles both simple string detail and Pydantic 422 validation arrays.
 */
function extractError(data, fallback = 'Something went wrong') {
  const detail = data?.detail;
  if (!detail) return fallback;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    // Pydantic validation errors: [{loc, msg, type}, ...]
    // msg format is "Value error, <message>" — strip the prefix
    return detail
      .map((e) => (e.msg || '').replace(/^Value error,\s*/i, ''))
      .filter(Boolean)
      .join('. ') || fallback;
  }
  return fallback;
}

export async function fetchMe() {
  const res = await authFetch(`${API_BASE}/billing/me`);
  if (!res.ok) return null;
  return res.json();
}

export async function login(email, password) {
  const res = await authFetch(`${API_BASE}/billing/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(extractError(data, 'Login failed'));
  }
  return res.json();
}

export async function signup(company_name, email, password, tier) {
  const res = await authFetch(`${API_BASE}/billing/signup`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ company_name, email, password, tier }),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(extractError(data, 'Signup failed'));
  }
  return res.json();
}

export async function logout() {
  await authFetch(`${API_BASE}/billing/logout`, { method: 'POST' });
}

export async function fetchDashboardStats() {
  const res = await authFetch(`${API_BASE}/dashboard/stats`);
  if (!res.ok) throw new Error('Failed to fetch stats');
  return res.json();
}

export async function fetchCancellations(page = 1, limit = 20) {
  const res = await authFetch(`${API_BASE}/dashboard/cancellations?page=${page}&limit=${limit}`);
  if (!res.ok) throw new Error('Failed to fetch cancellations');
  return res.json();
}

export async function fetchAuditTrail(cancellationId) {
  const res = await authFetch(`${API_BASE}/audit/${cancellationId}`);
  if (!res.ok) throw new Error('Failed to fetch audit trail');
  return res.json();
}

export async function fetchComplianceOverview() {
  const res = await authFetch(`${API_BASE}/dashboard/compliance`);
  if (!res.ok) throw new Error('Failed to fetch compliance');
  return res.json();
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`);
  return res.json();
}

export async function exportReport(cancellationId) {
  const res = await authFetch(`${API_BASE}/reports/${cancellationId}/pdf`);
  if (!res.ok) throw new Error('Failed to generate report');
  return res.text();
}

export async function exportAuditJson(cancellationId) {
  const res = await authFetch(`${API_BASE}/audit/${cancellationId}/export`);
  if (!res.ok) throw new Error('Failed to export audit trail');
  return res.json();
}

export async function saveOnboarding(processor, jurisdictions) {
  const res = await authFetch(`${API_BASE}/billing/onboarding-complete`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ processor, jurisdictions }),
  });
  if (!res.ok) throw new Error('Failed to save settings');
  return res.json();
}

export async function saveNotifications(settings) {
  const res = await authFetch(`${API_BASE}/billing/notifications`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(settings),
  });
  if (!res.ok) throw new Error('Failed to save notification settings');
  return res.json();
}
