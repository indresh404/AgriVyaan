/**
 * AgriVyaan backend API client.
 * The web app should call the backend only (never Supabase directly).
 */
const API_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000/v1';

function getToken(): string | null {
  return localStorage.getItem('av_access_token');
}

export function setTokens(access: string, refresh: string) {
  localStorage.setItem('av_access_token', access);
  localStorage.setItem('av_refresh_token', refresh);
}

export function clearTokens() {
  localStorage.removeItem('av_access_token');
  localStorage.removeItem('av_refresh_token');
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(`${API_URL}${path}`, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data?.error?.message || data?.detail?.error?.message || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data as T;
}

export const api = {
  // Auth
  login: (phone: string, pin: string) => request<any>('/auth/login', { method: 'POST', body: JSON.stringify({ phone, pin }) }),
  register: (payload: any) => request<any>('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request<any>('/me'),

  // Fields / requests
  getFields: () => request<any>('/fields'),
  getRequests: () => request<any>('/requests'),
  getOperatorQueue: () => request<any>('/operator/queue'),
  updateRequest: (id: string | number, payload: any) => request<any>(`/requests/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),

  // Scans / reports
  getScan: (id: string) => request<any>(`/scans/${id}`),
  getReport: (id: string) => request<any>(`/reports/${id}`),
  getReports: () => request<any>('/reports'),

  // Risk / advice
  getRisk: (fieldid: number | string) => request<any>(`/fields/${fieldid}/risk`),
  getPlan: (fieldid: number | string, budget = 'low') => request<any>(`/fields/${fieldid}/plan?budget=${budget}`),
  getMarket: (fieldid: number | string) => request<any>(`/fields/${fieldid}/market`),

  // Agent
  chat: (message: string, fieldid?: number) => request<any>('/agent/chat', { method: 'POST', body: JSON.stringify({ message, fieldid }) }),
  confirmAction: (actionId: string) => request<any>(`/agent/confirm/${actionId}`, { method: 'POST' }),

  // Health / ML
  health: () => request<any>('/health'.replace('/v1', '')), // handled separately
  mlMetrics: () => request<any>('/ml/metrics'),
};
