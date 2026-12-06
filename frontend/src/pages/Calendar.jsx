import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  CalendarDays, ChevronLeft, ChevronRight, Plus, Check, X, RotateCcw, Trash2, AlertTriangle, ExternalLink, Settings as Cog,
} from 'lucide-react';
import { api, mediaUrl } from '../api.js';
import { useApp } from '../context.js';
import { Spinner, Empty } from '../components/ui.jsx';

const STATUS = {
  pendiente: ['Pendiente de aprobar', 'warn'], aprobado: ['Aprobado', 'info'], publicando: ['Publicando…', 'info'],
  publicado: ['Publicado', 'ok'], error: ['Error', 'bad'], cancelado: ['Cancelado', 'muted'],
};
const PLAT = { youtube: 'YouTube Shorts', tiktok: 'TikTok', simulado: 'Simulación' };
const MONTHS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const pad = (n) => String(n).padStart(2, '0');
const localInput = (ts) => { const d = new Date(ts * 1000); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`; };
const dayKey = (ts) => { const d = new Date(ts * 1000); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
const fmtWhen = (ts) => new Date(ts * 1000).toLocaleString('es-ES', { dateStyle: 'medium', timeStyle: 'short' });

export default function Calendar() {
  const { notify, toast, demo, refreshAlerts } = useApp();
  const [params, setParams] = useSearchParams();
  const [items, setItems] = useState(null);
  const [conn, setConn] = useState({});
  const [month, setMonth] = useState(() => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1); });
  const [form, setForm] = useState(null);
  const [clips, setClips] = useState([]);

  const load = useCallback(async () => {
    try {
      setItems(await api.schedule());
      if (!demo) setConn(await api.connections());
      refreshAlerts?.();
    } catch (e) { notify(e); setItems([]); }
  }, [demo, notify, refreshAlerts]);
  useEffect(() => { load(); const i = setInterval(load, 15000); return () => clearInterval(i); }, [load]);

  // Clips exportados para poder programarlos
  useEffect(() => {
    if (demo) return;
    (async () => {
      try {
        const ps = (await api.projects()).filter((p) => p.status === 'listo').slice(0, 8);
        const out = [];
        for (const p of ps) {
          const d = await api.project(p.id);
          (d.clips || []).forEach((c) => { if (Object.keys(c.exports || {}).length) out.push(c); });
        }
        setClips(out);
      } catch { /* sin clips */ }
    })();
  }, [demo]);

  // Llega desde el editor / un clip: abrir el formulario ya relleno
  useEffect(() => {
    const clip = params.get('clip');
    if (!clip || !clips.length) return;
    const c = clips.find((x) => x.id === clip);
    if (c) openForm(c, params.get('key'));
    setParams({}, { replace: true });
  }, [params, clips]); // eslint-disable-line react-hooks/exhaustive-deps

  function openForm(c, key) {
    const keys = Object.keys(c.exports || {});
    const k = key && keys.includes(key) ? key : (keys.includes('editado') ? 'editado' : keys[0]);
    const base = new Date(); base.setHours(18, 0, 0, 0);
    if (base < new Date()) base.setDate(base.getDate() + 1);
    setForm({ clip: c, key: k, platform: 'simulado', when: localInput(base.getTime() / 1000), title: c.title, description: c.description, tags: (c.hashtags || []).join(' ') });
  }

  async function submit(e) {
    e.preventDefault();
    try {
      await api.addSchedule({
        clip_id: form.clip.id, export_key: form.key, platform: form.platform,
        when_ts: new Date(form.when).getTime() / 1000, title: form.title, description: form.description,
        hashtags: form.tags.split(/\s+/).filter(Boolean),
      });
      toast('Programado. Falta que lo apruebes para que se publique.', 'ok');
      setForm(null); load();
    } catch (err) { notify(err); }
  }
  const act = (fn, msg) => async () => { try { await fn(); if (msg) toast(msg, 'ok'); load(); } catch (err) { notify(err); } };

  const byDay = useMemo(() => {
    const m = {};
    (items || []).filter((i) => i.status !== 'cancelado').forEach((i) => { (m[dayKey(i.when_ts)] ||= []).push(i); });
    return m;
  }, [items]);

  if (demo) return <div className="page"><Empty icon={CalendarDays} title="El calendario necesita el servidor local">Arranca ClipForge en tu PC para programar publicaciones.</Empty></div>;
  if (!items) return <div className="center-load"><Spinner size={26} /></div>;

  const first = (month.getDay() + 6) % 7;                       // lunes = 0
  const days = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
  const cells = [...Array(first).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  const errors = items.filter((i) => i.status === 'error');
  const anyConnected = Object.entries(conn).some(([k, v]) => k !== 'simulado' && v.connected);
  const exportKeys = form ? Object.keys(form.clip.exports || {}) : [];

  return (
    <div className="page">
      <div className="row between wrap">
        <h1 className="page-title">Calendario</h1>
        <button className="btn btn-primary btn-sm" onClick={() => clips[0] ? openForm(clips[0]) : toast('Primero exporta algún clip', 'error')}><Plus size={15} /> Programar clip</button>
      </div>

      {errors.length > 0 && (
        <div className="banner banner-bad"><AlertTriangle size={18} /><span>{errors.length} publicación(es) han fallado. Revísalas abajo.</span></div>
      )}
      {!anyConnected && (
        <div className="note note-info"><Cog size={16} /><div><strong>Aún no hay YouTube ni TikTok conectados</strong>
          <p>Puedes probar el calendario con «Simulación». Para publicar de verdad, conecta tus cuentas en <Link to="/ajustes">Ajustes</Link>.</p></div></div>
      )}

      <div className="card cal">
        <div className="row between">
          <button className="icon-btn" onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() - 1, 1))}><ChevronLeft size={18} /></button>
          <strong>{MONTHS[month.getMonth()]} {month.getFullYear()}</strong>
          <button className="icon-btn" onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() + 1, 1))}><ChevronRight size={18} /></button>
        </div>
        <div className="cal-grid">
          {['L', 'M', 'X', 'J', 'V', 'S', 'D'].map((d) => <div key={d} className="cal-h">{d}</div>)}
          {cells.map((d, i) => {
            const key = d ? `${month.getFullYear()}-${pad(month.getMonth() + 1)}-${pad(d)}` : null;
            const its = key ? byDay[key] || [] : [];
            return (
              <div key={i} className={`cal-cell ${d ? '' : 'empty'} ${key === dayKey(Date.now() / 1000) ? 'today' : ''}`}>
                {d && <span className="cal-n">{d}</span>}
                {its.map((it) => <i key={it.id} className={`cal-dot tone-${STATUS[it.status]?.[1]}`} title={`${PLAT[it.platform]} · ${STATUS[it.status]?.[0]}`} />)}
              </div>
            );
          })}
        </div>
        <p className="hint">Máximo 1 clip al día por plataforma. Nada se publica sin que pulses «Aprobar».</p>
      </div>

      <h2 className="panel-title">Programadas</h2>
      {items.length === 0 ? <Empty icon={CalendarDays} title="Nada programado">Exporta un clip y pulsa «Programar clip».</Empty> : (
        <div className="sched-list">
          {items.map((s) => {
            const [label, tone] = STATUS[s.status] || [s.status, 'muted'];
            return (
              <div key={s.id} className="sched card">
                <div className="sched-thumb">{s.thumb && <img src={mediaUrl(s.thumb)} alt="" />}</div>
                <div className="sched-main">
                  <strong>{s.title}</strong>
                  <span className="muted small">{PLAT[s.platform]} · {fmtWhen(s.when_ts)}</span>
                  <span className={`pill tone-${tone}`}>{label}</span>
                  {s.error && <p className="error-text small">{s.error}</p>}
                  {s.url && !s.url.startsWith('simulado') && <a className="small" href={s.url} target="_blank" rel="noreferrer"><ExternalLink size={12} /> Ver publicación</a>}
                </div>
                <div className="sched-actions">
                  {s.status === 'pendiente' && <button className="btn btn-ok btn-sm" onClick={act(() => api.patchSchedule(s.id, { status: 'aprobado' }), 'Aprobado: se publicará a su hora')}><Check size={14} /> Aprobar</button>}
                  {s.status === 'aprobado' && <button className="btn btn-ghost btn-sm" onClick={act(() => api.patchSchedule(s.id, { status: 'pendiente' }))}>Quitar aprobación</button>}
                  {s.status === 'error' && <button className="btn btn-primary btn-sm" onClick={act(() => api.retrySchedule(s.id), 'Reintentando…')}><RotateCcw size={14} /> Reintentar</button>}
                  {['pendiente', 'aprobado'].includes(s.status) && <button className="btn btn-ghost btn-sm" onClick={act(() => api.patchSchedule(s.id, { status: 'cancelado' }))}><X size={14} /> Cancelar</button>}
                  {s.status !== 'publicando' && <button className="icon-btn" title="Borrar" onClick={act(() => api.deleteSchedule(s.id))}><Trash2 size={15} /></button>}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {form && (
        <div className="modal-back" onClick={() => setForm(null)}>
          <form className="modal card" onClick={(e) => e.stopPropagation()} onSubmit={submit}>
            <h2 className="panel-title"><CalendarDays size={18} /> Programar publicación</h2>
            <label className="field-label">Clip</label>
            <select className="input" value={form.clip.id} onChange={(e) => openForm(clips.find((c) => c.id === e.target.value))}>
              {clips.map((c) => <option key={c.id} value={c.id}>{c.title.slice(0, 60)}</option>)}
            </select>
            <label className="field-label">Vídeo exportado</label>
            <select className="input" value={form.key} onChange={(e) => setForm({ ...form, key: e.target.value })}>
              {exportKeys.map((k) => <option key={k} value={k}>{k === 'editado' ? 'Clip editado' : k === 'preview' ? 'Vista previa 9:16' : k}</option>)}
            </select>
            <label className="field-label">Plataforma</label>
            <select className="input" value={form.platform} onChange={(e) => setForm({ ...form, platform: e.target.value })}>
              {Object.entries(PLAT).map(([k, l]) => <option key={k} value={k}>{l}{conn[k] && !conn[k].connected ? ' (sin conectar)' : ''}</option>)}
            </select>
            <label className="field-label">Fecha y hora</label>
            <input className="input" type="datetime-local" value={form.when} onChange={(e) => setForm({ ...form, when: e.target.value })} required />
            <label className="field-label">Título</label>
            <input className="input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} maxLength={100} />
            <label className="field-label">Descripción</label>
            <textarea className="input" rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            <label className="field-label">Hashtags</label>
            <input className="input" value={form.tags} onChange={(e) => setForm({ ...form, tags: e.target.value })} />
            <div className="row gap end">
              <button type="button" className="btn btn-ghost" onClick={() => setForm(null)}>Cancelar</button>
              <button className="btn btn-primary" type="submit">Programar</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
