const pad = (n) => String(n).padStart(2, '0');

export function fmtTime(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return h ? `${h}:${pad(m)}:${pad(r)}` : `${m}:${pad(r)}`;
}

/** "mm:ss", "h:mm:ss" or plain seconds -> seconds (NaN if invalid). */
export function parseTime(str) {
  const v = String(str || '').trim();
  if (!v) return 0;
  const parts = v.split(':').map((p) => p.trim());
  if (parts.some((p) => p === '' || isNaN(Number(p)))) return NaN;
  return parts.reduce((acc, p) => acc * 60 + Number(p), 0);
}

export const scoreTone = (s) => (s >= 80 ? 'hi' : s >= 60 ? 'mid' : 'lo');

function toDate(v) {
  if (v === null || v === undefined || v === '') return null;
  if (typeof v === 'number') return new Date(v < 1e12 ? v * 1000 : v);
  const d = new Date(v);
  return isNaN(d) ? null : d;
}
export function fmtDate(v, withTime = false) {
  const d = toDate(v);
  if (!d) return '';
  const opts = { day: 'numeric', month: 'short', year: 'numeric' };
  if (withTime) Object.assign(opts, { hour: '2-digit', minute: '2-digit' });
  return d.toLocaleDateString('es-ES', opts);
}

export const fmtNum = (n) => Number(n || 0).toLocaleString('es-ES');
export const fmtCompact = (n) =>
  Number(n || 0).toLocaleString('es-ES', { notation: 'compact', maximumFractionDigits: 1 });

export const todayISO = () => {
  const d = new Date();
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    ta.remove();
  }
}

export const hashtagsToText = (tags) =>
  (tags || []).map((t) => (String(t).startsWith('#') ? t : `#${t}`)).join(' ');
export const textToHashtags = (txt) =>
  String(txt || '').split(/[\s,]+/).map((t) => t.replace(/^#+/, '').trim()).filter(Boolean).map((t) => `#${t}`);

export const LANGUAGES = {
  auto: 'Detectar automáticamente', es: 'Español', en: 'Inglés', fr: 'Francés',
  pt: 'Portugués', it: 'Italiano', de: 'Alemán',
};
export const langName = (code) => LANGUAGES[code] || (code ? code.toUpperCase() : '—');

export const PROCESSING_STATES = ['en cola', 'descargando', 'transcribiendo', 'analizando', 'renderizando'];
export const isProcessing = (status) => !['listo', 'error'].includes(status);

export const STATUS_LABEL = {
  'en cola': 'En cola', descargando: 'Descargando', transcribiendo: 'Transcribiendo',
  analizando: 'Analizando', renderizando: 'Creando vistas previas', listo: 'Listo', error: 'Error',
};
