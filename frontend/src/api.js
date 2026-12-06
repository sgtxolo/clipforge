import * as demo from './demo.js';

const LOCAL_HOSTS = ['localhost', '127.0.0.1', '[::1]', '::1'];
const STORAGE_KEY = 'clipforge_api';
export const DEFAULT_SERVER = 'http://127.0.0.1:8000';
export const DEMO_MSG = 'Disponible con el servidor local';
const OFFLINE_MSG = 'No se puede conectar con el servidor local';

export const isLocalHost = () => LOCAL_HOSTS.includes(location.hostname);
const clean = (v) => (v || '').trim().replace(/\/+$/, '');

/** Base URL of the API ('' = same origin). */
export function getApiBase() {
  const stored = localStorage.getItem(STORAGE_KEY);
  if (stored !== null) return clean(stored);
  // En localhost o abierto desde el propio servidor por IP de la red (móvil): mismo origen
  // …o desde el móvil a través de Tailscale (https://equipo.red.ts.net)
  const own = isLocalHost() || (location.protocol === 'http:' && location.port === '8000') || location.hostname.endsWith('.ts.net');
  return own ? '' : DEFAULT_SERVER;
}
export const getStoredApi = () => localStorage.getItem(STORAGE_KEY);
export function setApiBase(value) {
  if (value === null || value === undefined) localStorage.removeItem(STORAGE_KEY);
  else localStorage.setItem(STORAGE_KEY, clean(value));
}

let demoMode = false;
export const setDemoMode = (v) => { demoMode = !!v; };
export const isDemo = () => demoMode;

/** Media URLs come relative ("/media/...") — prefix them with the API base. */
export const mediaUrl = (u) => (!u ? null : /^(https?:|blob:|data:)/.test(u) ? u : getApiBase() + u);
export const downloadUrl = (clipId, key) =>
  `${getApiBase()}/api/clips/${clipId}/download?key=${encodeURIComponent(key)}`;

class DemoError extends Error {
  constructor() { super(DEMO_MSG); this.demo = true; }
}

function errorText(data, status) {
  const d = data && data.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return d.map((x) => x.msg || JSON.stringify(x)).join(' · ');
  if (typeof data === 'string' && data && data.length < 200) return data;
  return `Error ${status}`;
}

async function req(path, { method = 'GET', body, base, timeout } = {}) {
  const opts = { method, headers: {} };
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  let timer;
  if (timeout) {
    const ctrl = new AbortController();
    opts.signal = ctrl.signal;
    timer = setTimeout(() => ctrl.abort(), timeout);
  }
  let res;
  try {
    res = await fetch((base ?? getApiBase()) + path, opts);
  } catch {
    throw new Error(OFFLINE_MSG);
  } finally {
    clearTimeout(timer);
  }
  const txt = await res.text();
  let data = null;
  try { data = txt ? JSON.parse(txt) : null; } catch { data = txt; }
  if (!res.ok) throw new Error(errorText(data, res.status));
  return data;
}

const blocked = () => Promise.reject(new DemoError());
const later = (fn) => new Promise((resolve, reject) =>
  setTimeout(() => { try { resolve(structuredClone(fn())); } catch (e) { reject(e); } }, 200));

export const api = {
  health: (base) => req('/api/health', { base: base === undefined ? undefined : clean(base), timeout: 4000 }),
  options: () => (demoMode ? later(() => demo.options) : req('/api/options')),
  projects: () => (demoMode ? later(demo.projectList) : req('/api/projects')),
  project: (id) => (demoMode ? later(() => demo.getProject(id)) : req(`/api/projects/${id}`)),
  deleteProject: (id) => (demoMode ? blocked() : req(`/api/projects/${id}`, { method: 'DELETE' })),
  patchClip: (id, body) => (demoMode ? blocked() : req(`/api/clips/${id}`, { method: 'PATCH', body })),
  addViews: (id, body) => (demoMode ? blocked() : req(`/api/clips/${id}/views`, { method: 'POST', body })),
  exportClip: (id, body) => (demoMode ? blocked() : req(`/api/clips/${id}/export`, { method: 'POST', body })),
  job: (jobId) => req(`/api/jobs/${jobId}`),
  getEdit: (id) => (demoMode ? blocked() : req(`/api/clips/${id}/edit`)),
  saveEdit: (id, edit) => (demoMode ? blocked() : req(`/api/clips/${id}/edit`, { method: 'PUT', body: { edit } })),
  renderEdit: (id, edit) => (demoMode ? blocked() : req(`/api/clips/${id}/edit/render`, { method: 'POST', body: { edit } })),
  uploadMusic(file) {
    if (demoMode) return blocked();
    const fd = new FormData();
    fd.append('file', file);
    return fetch(getApiBase() + '/api/music', { method: 'POST', body: fd }).then(async (r) => {
      const d = await r.json();
      if (!r.ok) throw new Error(errorText(d, r.status));
      return d;
    });
  },
  recipes: () => (demoMode ? blocked() : req('/api/recipes')),
  uploadLogo(file) {
    const fd = new FormData();
    fd.append('file', file);
    return fetch(getApiBase() + '/api/brand/logo', { method: 'POST', body: fd }).then(async (r) => {
      const d = await r.json();
      if (!r.ok) throw new Error(errorText(d, r.status));
      return d;
    });
  },
  connections: () => (demoMode ? blocked() : req('/api/publish/connections')),
  credentials: () => (demoMode ? blocked() : req('/api/publish/credentials')),
  saveCredentials: (body) => req('/api/publish/credentials', { method: 'PUT', body }),
  watch: () => (demoMode ? blocked() : req('/api/watch')),
  saveWatch: (body) => req('/api/watch', { method: 'PUT', body }),
  ai: () => (demoMode ? blocked() : req('/api/ai')),
  saveAi: (body) => req('/api/ai', { method: 'PUT', body }),
  disconnect: (p) => req(`/api/auth/${p}/disconnect`, { method: 'POST' }),
  schedule: () => (demoMode ? later(() => []) : req('/api/schedule')),
  addSchedule: (body) => (demoMode ? blocked() : req('/api/schedule', { method: 'POST', body })),
  patchSchedule: (id, body) => (demoMode ? blocked() : req(`/api/schedule/${id}`, { method: 'PATCH', body })),
  retrySchedule: (id) => req(`/api/schedule/${id}/retry`, { method: 'POST' }),
  deleteSchedule: (id) => req(`/api/schedule/${id}`, { method: 'DELETE' }),
  alerts: () => (demoMode ? later(() => []) : req('/api/alerts')),
  insights: () => (demoMode ? later(demo.insights) : req('/api/insights')),

  /** Multipart upload with progress (XHR so large files report progress). */
  createProject(formData, onProgress) {
    if (demoMode) return blocked();
    return new Promise((resolve, reject) => {
      const x = new XMLHttpRequest();
      x.open('POST', getApiBase() + '/api/projects');
      x.upload.onprogress = (e) => { if (e.lengthComputable && onProgress) onProgress(e.loaded / e.total); };
      x.onload = () => {
        let d = null;
        try { d = JSON.parse(x.responseText); } catch { d = x.responseText; }
        if (x.status >= 200 && x.status < 300) resolve(d);
        else reject(new Error(errorText(d, x.status)));
      };
      x.onerror = () => reject(new Error(OFFLINE_MSG));
      x.onabort = () => reject(new Error('Subida cancelada'));
      x.send(formData);
    });
  },
};
