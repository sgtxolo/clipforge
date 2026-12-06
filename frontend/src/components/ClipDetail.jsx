import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  X, ArrowLeft, Check, Ban, RotateCcw, Copy, Download, Save, Film, Info, GraduationCap, Eye, Play, Plus, FolderOpen, Scissors, CalendarPlus,
} from 'lucide-react';
import { api, downloadUrl, getApiBase, mediaUrl } from '../api.js';
import { useApp } from '../context.js';
import { ScoreBadge, Chips, ProgressBar, Spinner } from './ui.jsx';
import StylePicker from './StylePicker.jsx';
import {
  copyText, fmtDate, fmtNum, fmtTime, hashtagsToText, scoreTone, textToHashtags, todayISO,
} from '../util.js';

const DIMS = [['gancho', 'Gancho'], ['fluidez', 'Fluidez'], ['valor', 'Valor'], ['tendencia', 'Tendencia']];
const PLATFORMS = ['TikTok', 'YouTube Shorts', 'Instagram Reels', 'Otro'];

function useCopy() {
  const { toast } = useApp();
  return (text, what = 'Texto') => copyText(text).then(() => toast(`${what} copiado`, 'ok'));
}

/* ---------- Player ---------- */
function Player({ clip, sel, setSel, exportLabel }) {
  const keys = Object.keys(clip.exports || {}).sort((a, b) => (a === 'preview' ? -1 : b === 'preview' ? 1 : 0));
  const ex = clip.exports?.[sel];
  const ratio = (ex?.aspect || '9:16').replace(':', ' / ');
  return (
    <div className="player-col">
      <div className="player" style={{ aspectRatio: ratio, background: !ex && clip.demo_gradient ? clip.demo_gradient : undefined }}>
        {ex?.url ? (
          <video key={ex.url} src={mediaUrl(ex.url)} poster={mediaUrl(ex.thumb) || undefined} controls playsInline preload="metadata" />
        ) : (
          <div className="player-empty">
            {clip.demo_gradient ? <Play size={40} /> : <Film size={36} />}
            <span>{clip.demo_gradient ? 'Vídeo no disponible en modo demostración' : 'Sin vista previa — expórtalo'}</span>
          </div>
        )}
      </div>
      {keys.length > 1 && (
        <div className="chips chips-sm">
          {keys.map((k) => (
            <button key={k} className={`chip ${sel === k ? 'on' : ''}`} onClick={() => setSel(k)}>{exportLabel(k)}</button>
          ))}
        </div>
      )}
    </div>
  );
}

/* ---------- Scores ---------- */
function ScoreBreakdown({ clip }) {
  const ex = clip.explanations || {};
  const game = !!ex.tipo;
  const dims = game
    ? [['gancho', 'Acción en pantalla'], ['fluidez', 'Volumen / grito'], ['valor', 'Reacción en voz']]
    : DIMS;
  return (
    <section className="d-section">
      <div className="d-score-head">
        <ScoreBadge score={clip.score} size="lg" />
        <div>
          <h3>{game ? 'Puntuación de momento' : 'Puntuación viral'}</h3>
          <span className="muted small">
            {game ? ex.tipo : 'Estimación de ClipForge según gancho, fluidez, valor y tendencia'}
          </span>
        </div>
      </div>
      <div className="bars">
        {dims.map(([k, label]) => {
          const v = Math.round(clip.scores?.[k] ?? 0);
          return (
            <div className="bar-item" key={k}>
              <div className="bar-head">
                <strong>{label}</strong>
                {k === 'tendencia' && <span className="tag-est">Estimada · sin datos reales</span>}
                <span className="bar-val">{v}</span>
              </div>
              <div className="bar-track"><div className={`bar-fill tone-${scoreTone(v)}`} style={{ width: `${v}%` }} /></div>
              {ex[k] && <p className="muted small">{ex[k]}</p>}
            </div>
          );
        })}
      </div>
      {clip.context_note && (
        <div className="note note-info"><Info size={16} /><div><strong>Contexto añadido</strong><p>{clip.context_note}</p></div></div>
      )}
      {ex.aprendizaje && (
        <div className="note note-learn"><GraduationCap size={16} /><div><strong>Aprendido de tus descartes</strong><p>{ex.aprendizaje}</p></div></div>
      )}
    </section>
  );
}

/* ---------- Editable texts ---------- */
function TextsEditor({ clip, onSave }) {
  const copy = useCopy();
  const [title, setTitle] = useState(clip.title || '');
  const [desc, setDesc] = useState(clip.description || '');
  const [tags, setTags] = useState(hashtagsToText(clip.hashtags));
  const [saving, setSaving] = useState(false);
  const dirty = title !== (clip.title || '') || desc !== (clip.description || '') || tags !== hashtagsToText(clip.hashtags);
  const all = [title, desc, textToHashtags(tags).join(' ')].filter(Boolean).join('\n\n');

  async function save() {
    setSaving(true);
    await onSave({ title: title.trim(), description: desc.trim(), hashtags: textToHashtags(tags) }, 'Textos guardados');
    setSaving(false);
  }

  const CopyBtn = ({ text, what }) => (
    <button type="button" className="icon-btn" title={`Copiar ${what.toLowerCase()}`} onClick={() => copy(text, what)}><Copy size={15} /></button>
  );

  return (
    <section className="d-section">
      <div className="d-title-row">
        <h3>Textos para publicar</h3>
        <button className="btn btn-ghost btn-sm" onClick={() => copy(all, 'Todo')}><Copy size={14} /> Copiar todo</button>
      </div>
      <label className="field-label">Título <CopyBtn text={title} what="Título" /></label>
      <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} />
      <label className="field-label">Descripción <CopyBtn text={desc} what="Descripción" /></label>
      <textarea className="input" rows={3} value={desc} onChange={(e) => setDesc(e.target.value)} />
      <label className="field-label">Hashtags <CopyBtn text={textToHashtags(tags).join(' ')} what="Hashtags" /></label>
      <input className="input" value={tags} onChange={(e) => setTags(e.target.value)} placeholder="#ejemplo #otro" />
      {dirty && (
        <button className="btn btn-primary btn-sm" disabled={saving} onClick={save}>
          {saving ? <Spinner size={14} /> : <Save size={14} />} Guardar cambios
        </button>
      )}
    </section>
  );
}

/* ---------- Export ---------- */
function ExportPanel({ clip, onReload, onWatch, exportLabel }) {
  const { options, notify, toast } = useApp();
  const pv = clip.exports?.preview;
  const [aspect, setAspect] = useState('9:16');
  const [style, setStyle] = useState(pv?.style || 'impacto');
  const [layout, setLayout] = useState(clip.layout || 'auto');
  const [job, setJob] = useState(null);

  const running = job && !['listo', 'error'].includes(job.status);
  useEffect(() => {
    if (!running) return undefined;
    const t = setInterval(async () => {
      try {
        const j = await api.job(job.id);
        setJob({ ...j, id: job.id });
        if (j.status === 'listo') { toast('Exportación lista', 'ok'); onReload(); }
        if (j.status === 'error') toast(j.error || 'La exportación ha fallado', 'error');
      } catch (e) { notify(e); }
    }, 1500);
    return () => clearInterval(t);
  }, [running, job?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  async function start() {
    try {
      const r = await api.exportClip(clip.id, { aspect, style, layout });
      setJob({ id: r.job_id, status: 'en cola', progress: 0 });
    } catch (e) { notify(e); }
  }

  // Descarga fiable: se baja el archivo y se guarda desde la propia página (el atributo
  // «download» lo ignoran los navegadores entre orígenes distintos, p. ej. la web de GitHub).
  async function save(href, name) {
    const safe = name.replace(/[\\/:*?"<>|¿¡]/g, '').slice(0, 90) || 'clip.mp4';
    toast('Preparando la descarga…', 'ok');
    try {
      const r = await fetch(href);
      if (!r.ok) throw new Error(`Error ${r.status}`);
      const url = URL.createObjectURL(await r.blob());
      const a = document.createElement('a');
      a.href = url; a.download = safe;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (e) { toast(`No se pudo descargar: ${e.message}`, 'error'); }
  }
  const reveal = (key) => async () => {
    try {
      const r = await fetch(`${getApiBase()}/api/clips/${clip.id}/reveal?key=${encodeURIComponent(key)}`, { method: 'POST' });
      if (!r.ok) throw new Error((await r.json()).detail || `Error ${r.status}`);
      toast('Abierto en el Explorador de Windows', 'ok');
    } catch (e) { toast(e.message, 'error'); }
  };

  const result = job?.status === 'listo' ? job.result || {} : null;
  const resultHref = result ? (result.key ? downloadUrl(clip.id, result.key) : mediaUrl(result.url)) : null;
  const exportsList = Object.entries(clip.exports || {});

  return (
    <section className="d-section">
      <h3>Exportar</h3>
      <label className="field-label">Formato</label>
      <Chips items={(options.aspects || ['9:16', '1:1', '16:9']).map((a) => [a, a])} value={aspect} onChange={setAspect} />
      <label className="field-label">Subtítulos</label>
      <StylePicker styles={options.styles} value={style} onChange={setStyle} />
      <label className="field-label">Diseño</label>
      <Chips items={Object.entries(options.layouts || {})} value={layout} onChange={setLayout} />

      <button className="btn btn-primary btn-block" disabled={running} onClick={start}>
        {running ? <Spinner size={16} /> : <Download size={16} />} Exportar MP4 1080p
      </button>
      {running && <ProgressBar value={job.progress} label={`${job.status === 'en cola' ? 'En cola' : 'Renderizando'} · ${Math.round((job.progress || 0) * 100)}%`} />}
      {result && resultHref && (
        <button className="btn btn-ok btn-block" onClick={() => save(resultHref, `${clip.title || 'clip'}.mp4`)}>
          <Download size={16} /> Descargar MP4
        </button>
      )}
      {job?.status === 'error' && <p className="error-text">{job.error || 'La exportación ha fallado'}</p>}

      {exportsList.length > 0 && (
        <div className="exports-list">
          <span className="field-label">Exportaciones</span>
          {exportsList.map(([key, e]) => (
            <div className="export-row" key={key}>
              <div>
                <strong>{exportLabel(key)}</strong>
                <span className="muted small">{fmtDate(e.created, true)}</span>
              </div>
              <button className="icon-btn" title="Ver" onClick={() => onWatch(key)}><Eye size={16} /></button>
              <button className="icon-btn" title="Descargar" onClick={() => save(downloadUrl(clip.id, key), `${clip.title || 'clip'} (${e.aspect}).mp4`)}><Download size={16} /></button>
              <button className="icon-btn" title="Mostrar en la carpeta del PC" onClick={reveal(key)}><FolderOpen size={16} /></button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

/* ---------- Views ---------- */
function ViewsPanel({ clip, onPatched }) {
  const { notify, toast } = useApp();
  const [platform, setPlatform] = useState('TikTok');
  const [views, setViews] = useState('');
  const [date, setDate] = useState(todayISO());
  const list = clip.views || [];
  const total = list.reduce((a, v) => a + (Number(v.views) || 0), 0);

  async function add(e) {
    e.preventDefault();
    const n = parseInt(views, 10);
    if (!(n >= 0)) return toast('Indica un número de visitas válido', 'error');
    const entry = { platform, views: n, date };
    try {
      const res = await api.addViews(clip.id, entry);
      const next = Array.isArray(res) ? res : Array.isArray(res?.views) ? res.views : [...list, entry];
      onPatched({ views: next });
      setViews('');
      toast('Visitas añadidas', 'ok');
    } catch (err) { notify(err); }
  }

  return (
    <section className="d-section">
      <div className="d-title-row">
        <h3>Rendimiento real</h3>
        {total > 0 && <span className="pill">{fmtNum(total)} visitas</span>}
      </div>
      <p className="muted small">Apunta cuántas visitas consiguió al publicarlo: así ClipForge comprueba si sus puntuaciones aciertan.</p>
      <form className="views-form" onSubmit={add}>
        <select className="input" value={platform} onChange={(e) => setPlatform(e.target.value)}>
          {PLATFORMS.map((p) => <option key={p}>{p}</option>)}
        </select>
        <input className="input" type="number" min="0" inputMode="numeric" placeholder="Visitas" value={views} onChange={(e) => setViews(e.target.value)} />
        <input className="input" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        <button className="btn btn-ghost" type="submit"><Plus size={16} /> Añadir</button>
      </form>
      {list.length > 0 && (
        <ul className="views-list">
          {list.map((v, i) => (
            <li key={i}><strong>{v.platform}</strong><span>{fmtNum(v.views)}</span><span className="muted small">{fmtDate(v.date)}</span></li>
          ))}
        </ul>
      )}
    </section>
  );
}

/* ---------- Main ---------- */
export default function ClipDetail({ clip, onClose, onPatched, onReload }) {
  const { options, notify, toast } = useApp();
  const copy = useCopy();
  const keys = Object.keys(clip.exports || {});
  const [sel, setSel] = useState(keys.includes('preview') ? 'preview' : keys[0]);
  const [picking, setPicking] = useState(false);
  const [reason, setReason] = useState(null);
  const [busy, setBusy] = useState(false);
  const reasons = options.discard_reasons || {};

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    document.body.classList.add('no-scroll');
    return () => { window.removeEventListener('keydown', onKey); document.body.classList.remove('no-scroll'); };
  }, [onClose]);
  useEffect(() => { if (!sel && keys.length) setSel(keys.includes('preview') ? 'preview' : keys[0]); }, [keys.join()]); // eslint-disable-line

  const exportLabel = (key) => {
    if (key === 'preview') return 'Vista previa 9:16';
    if (key === 'editado') return 'Clip editado';
    const e = clip.exports?.[key] || {};
    return [e.aspect, options.styles?.[e.style] || e.style, options.layouts?.[e.layout] || e.layout].filter(Boolean).join(' · ') || key;
  };

  async function patch(body, msg) {
    setBusy(true);
    try {
      const res = await api.patchClip(clip.id, body);
      onPatched({ ...body, ...(res && typeof res === 'object' && res.id ? res : {}) });
      if (msg) toast(msg, 'ok');
      return true;
    } catch (e) { notify(e); return false; } finally { setBusy(false); }
  }

  async function confirmDiscard() {
    if (!reason) return;
    if (await patch({ status: 'descartado', discard_reason: reason }, 'Clip descartado. ClipForge tomará nota.')) {
      setPicking(false);
      setReason(null);
    }
  }

  const st = clip.status;
  const kw = Array.isArray(clip.keywords) ? clip.keywords : String(clip.keywords || '').split(',').map((s) => s.trim()).filter(Boolean);

  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={clip.title}>
        <header className="modal-head">
          <button className="icon-btn show-mobile" onClick={onClose} aria-label="Volver"><ArrowLeft size={20} /></button>
          <div className="modal-title">
            <strong className="clamp-1">{clip.title}</strong>
            <span className="muted small">
              {fmtTime(clip.start)} – {fmtTime(clip.end)} · {fmtTime(clip.duration ?? clip.end - clip.start)}
              {st === 'aprobado' && ' · Aprobado'}{st === 'descartado' && ` · Descartado: ${reasons[clip.discard_reason] || clip.discard_reason || ''}`}
            </span>
          </div>
          <button className="icon-btn hide-mobile" onClick={onClose} aria-label="Cerrar"><X size={20} /></button>
        </header>

        <div className="modal-body">
          <Player clip={clip} sel={sel} setSel={setSel} exportLabel={exportLabel} />

          <div className="info-col">
            <div className="action-bar">
              {st === 'descartado' ? (
                <button className="btn btn-ghost" disabled={busy} onClick={() => patch({ status: 'nuevo', discard_reason: null }, 'Clip restaurado')}>
                  <RotateCcw size={16} /> Restaurar
                </button>
              ) : (
                <>
                  <button className={`btn ${st === 'aprobado' ? 'btn-ok' : 'btn-primary'}`} disabled={busy || st === 'aprobado'} onClick={() => patch({ status: 'aprobado' }, 'Clip aprobado')}>
                    <Check size={16} /> {st === 'aprobado' ? 'Aprobado' : 'Aprobar'}
                  </button>
                  <button className="btn btn-ghost danger" disabled={busy} onClick={() => setPicking((v) => !v)}>
                    <Ban size={16} /> Descartar
                  </button>
                  {st === 'aprobado' && (
                    <button className="btn btn-ghost" disabled={busy} onClick={() => patch({ status: 'nuevo' }, 'Aprobación retirada')}>
                      <RotateCcw size={16} /> Deshacer
                    </button>
                  )}
                </>
              )}
            </div>

            {picking && (
              <div className="reason-picker card">
                <strong>¿Por qué lo descartas?</strong>
                <span className="muted small">Es obligatorio: ClipForge aprende de tus motivos para puntuar mejor.</span>
                <div className="reason-grid">
                  {Object.entries(reasons).map(([k, label]) => (
                    <button key={k} className={`chip ${reason === k ? 'on' : ''}`} onClick={() => setReason(k)}>{label}</button>
                  ))}
                </div>
                <div className="row">
                  <button className="btn btn-ghost btn-sm" onClick={() => { setPicking(false); setReason(null); }}>Cancelar</button>
                  <button className="btn btn-danger btn-sm" disabled={!reason || busy} onClick={confirmDiscard}>Descartar clip</button>
                </div>
              </div>
            )}

            <ScoreBreakdown clip={clip} />
            <TextsEditor clip={clip} onSave={patch} />

            <section className="d-section">
              <div className="d-title-row">
                <h3>Transcripción</h3>
                <button className="icon-btn" title="Copiar transcripción" onClick={() => copy(clip.text || '', 'Transcripción')}><Copy size={15} /></button>
              </div>
              {clip.hook_start != null && clip.hook_end != null && (
                <span className="muted small">Gancho: {fmtTime(clip.hook_start)} – {fmtTime(clip.hook_end)}</span>
              )}
              <p className="transcript">{clip.text || 'Sin transcripción.'}</p>
              {kw.length > 0 && <div className="kw">{kw.map((k) => <span className="pill" key={k}>{k}</span>)}</div>}
            </section>

            <div className="row gap wrap">
              <Link to={`/editor/${clip.id}`} className="btn btn-primary btn-sm"><Scissors size={15} /> Editar este clip</Link>
              <Link to={`/calendario?clip=${clip.id}&key=${clip.exports?.editado ? 'editado' : 'preview'}`} className="btn btn-ghost btn-sm"><CalendarPlus size={15} /> Programar publicación</Link>
            </div>
            <ExportPanel clip={clip} onReload={onReload} onWatch={setSel} exportLabel={exportLabel} />
            <ViewsPanel clip={clip} onPatched={onPatched} />
          </div>
        </div>
      </div>
    </div>
  );
}
