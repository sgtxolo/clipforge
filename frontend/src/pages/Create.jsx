import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  UploadCloud, Link2, Mic, Video, GraduationCap, ShoppingBag, FileVideo, X, Wand2,
  User, Users, MonitorPlay, Sparkles, Film, ChevronRight, Gamepad2,
} from 'lucide-react';
import { api, mediaUrl } from '../api.js';
import { useApp } from '../context.js';
import { Chips, ProgressBar, Spinner, Empty } from '../components/ui.jsx';
import StylePicker from '../components/StylePicker.jsx';
import RecipePanel from '../components/RecipePanel.jsx';
import { LANGUAGES, fmtDate, fmtTime, isProcessing, parseTime, STATUS_LABEL } from '../util.js';

const DURATIONS = [['auto', 'Auto'], ['corto', '<30s'], ['medio', '30–60s'], ['largo', '60–90s'], ['extra', '90s+']];
const TYPES = [['podcast', 'Podcast', Mic], ['vlog', 'Vlog', Video], ['tutorial', 'Tutorial', GraduationCap], ['producto', 'Producto', ShoppingBag], ['fortnite', 'Fortnite · kills y jugadas', Gamepad2], ['gameplay', 'Otro gameplay', Gamepad2]];
const LAYOUTS = [['auto', 'Automático', Sparkles], ['follow', 'Una persona', User], ['split', 'Dos personas', Users], ['screencam', 'Pantalla + cámara', MonitorPlay]];

const fmtSize = (b) => (b > 1e9 ? `${(b / 1e9).toFixed(2)} GB` : `${(b / 1e6).toFixed(1)} MB`);

export default function Create() {
  const { options, notify, toast, demo } = useApp();
  const navigate = useNavigate();
  const inputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [url, setUrl] = useState('');
  const [drag, setDrag] = useState(false);
  const [f, setF] = useState({
    name: '', language: 'es', duration: 'auto', video_type: 'podcast', keywords: '',
    range_start: '', range_end: '', hook: true, caption_style: 'impacto', layout: 'auto',
  });
  const [upload, setUpload] = useState(null); // null | 0..1
  const [recipes, setRecipes] = useState([]);
  const [recipeId, setRecipeId] = useState(null);
  const [rcfg, setRcfg] = useState(null);
  useEffect(() => {
    if (demo) return;
    api.recipes().then((rs) => { setRecipes(rs); if (rs[0]) pickRecipe(rs[0]); }).catch(() => {});
  }, [demo]); // eslint-disable-line react-hooks/exhaustive-deps
  function pickRecipe(r) {
    setRecipeId(r.id); setRcfg(JSON.parse(JSON.stringify(r.config)));
    setF((s) => ({ ...s, video_type: r.video_type, duration: r.duration, caption_style: r.config.subtitles.style, layout: r.config.layout }));
  }
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v?.target ? v.target.value : v }));

  const pick = (fl) => {
    if (!fl) return;
    if (!fl.type.startsWith('video/') && !/\.(mp4|mov|mkv|webm|avi|m4v)$/i.test(fl.name)) {
      toast('Ese archivo no parece un vídeo', 'error');
      return;
    }
    setFile(fl);
    setUrl('');
    if (!f.name) setF((s) => ({ ...s, name: fl.name.replace(/\.[^.]+$/, '') }));
  };

  async function submit(e) {
    e.preventDefault();
    if (!file && !url.trim()) return toast('Sube un vídeo o pega un enlace', 'error');
    const start = parseTime(f.range_start), end = parseTime(f.range_end);
    if (isNaN(start) || isNaN(end)) return toast('El tramo debe tener el formato mm:ss', 'error');
    if (end > 0 && end <= start) return toast('El fin del tramo debe ser posterior al inicio', 'error');

    const fd = new FormData();
    if (file) fd.append('file', file);
    else fd.append('url', url.trim());
    fd.append('name', f.name.trim() || (file ? file.name.replace(/\.[^.]+$/, '') : 'Vídeo enlazado'));
    ['language', 'duration', 'video_type', 'keywords', 'caption_style', 'layout'].forEach((k) => fd.append(k, f[k]));
    fd.append('hook', f.hook ? 'true' : 'false');
    fd.append('ai_review', f.ai_review ? 'true' : 'false');
    if (rcfg) fd.append('recipe', JSON.stringify(rcfg));
    fd.append('range_start', String(start));
    fd.append('range_end', String(end));

    setUpload(0);
    try {
      const p = await api.createProject(fd, setUpload);
      toast('Proyecto creado. ¡A forjar clips!', 'ok');
      navigate(`/proyecto/${p.id}`);
    } catch (err) {
      notify(err);
      setUpload(null);
    }
  }

  const busy = upload !== null;

  return (
    <div className="page">
      <section className="hero">
        <h1>Convierte un vídeo largo en <span className="hl">clips que enganchan</span></h1>
        <p className="muted">Sube tu vídeo, elige cómo lo quieres y ClipForge encontrará los mejores momentos, los puntuará y les pondrá subtítulos. Todo en tu ordenador.</p>
      </section>

      <form className="create-grid" onSubmit={submit}>
        <div className="create-main">
          <div
            className={`dropzone ${drag ? 'drag' : ''} ${file ? 'has-file' : ''}`}
            onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files?.[0]); }}
            onClick={() => !file && !busy && inputRef.current?.click()}
            role="button" tabIndex={0}
            onKeyDown={(e) => e.key === 'Enter' && !file && inputRef.current?.click()}
          >
            <input ref={inputRef} type="file" accept="video/*,.mkv" hidden onChange={(e) => pick(e.target.files?.[0])} />
            {file ? (
              <div className="file-pill">
                <FileVideo size={28} />
                <div>
                  <strong>{file.name}</strong>
                  <span className="muted">{fmtSize(file.size)}</span>
                </div>
                {!busy && (
                  <button type="button" className="icon-btn" aria-label="Quitar archivo" onClick={(e) => { e.stopPropagation(); setFile(null); }}>
                    <X size={18} />
                  </button>
                )}
              </div>
            ) : (
              <>
                <div className="drop-icon"><UploadCloud size={36} /></div>
                <strong>Arrastra tu vídeo aquí</strong>
                <span className="muted">o haz clic para elegirlo · MP4, MOV, MKV, WEBM · sin límite de tamaño</span>
              </>
            )}
          </div>

          <label className="check" style={{ display: 'flex', gap: 8, margin: '12px 0' }}>
            <input type="checkbox" checked={!!f.ai_review} onChange={(e) => setF({ ...f, ai_review: e.target.checked })} />
            <span><strong>Revisar con Claude</strong> — mira cada jugada (imagen + voz), descarta el relleno y ajusta cortes y títulos. Necesita tu clave en Ajustes; usa tu saldo de la API.</span>
          </label>
          {rcfg && <RecipePanel recipes={recipes} recipeId={recipeId} onPick={pickRecipe} cfg={rcfg} setCfg={setRcfg} />}

          <div className="or"><span>o pega un enlace</span></div>
          <label className="field link-field">
            <Link2 size={18} />
            <input
              type="url" placeholder="https://…" value={url} disabled={!!file || busy}
              onChange={(e) => setUrl(e.target.value)}
            />
          </label>
          <p className="hint">Solo vídeos tuyos o con permiso.</p>

          {busy && (
            <div className="card upload-card">
              <div className="row"><Spinner /> <strong>{file ? 'Subiendo vídeo…' : 'Enviando enlace…'}</strong></div>
              <ProgressBar value={upload} />
              {file && <span className="muted small">{fmtSize(file.size * upload)} de {fmtSize(file.size)}</span>}
            </div>
          )}
        </div>

        <aside className="card options-panel">
          <h2 className="panel-title"><Wand2 size={18} /> Opciones</h2>

          <label className="field-label">Nombre del proyecto</label>
          <input className="input" value={f.name} onChange={set('name')} placeholder="Ej. Podcast episodio 12" />

          <label className="field-label">Idioma</label>
          <select className="input" value={f.language} onChange={set('language')}>
            {Object.entries(LANGUAGES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>

          <label className="field-label">Duración de los clips</label>
          <Chips items={DURATIONS} value={f.duration} onChange={set('duration')} />

          <label className="field-label">Tipo de vídeo</label>
          <Chips className="chips-grid" items={TYPES} value={f.video_type} onChange={set('video_type')} />

          <label className="field-label">Palabras clave <span className="muted">(opcional)</span></label>
          <input className="input" value={f.keywords} onChange={set('keywords')} placeholder="dinero, productividad, viajes" />

          <label className="field-label">Tramo a analizar <span className="muted">(vacío = todo)</span></label>
          <div className="range-row">
            <input className="input" value={f.range_start} onChange={set('range_start')} placeholder="Inicio 00:00" inputMode="numeric" />
            <span className="muted">→</span>
            <input className="input" value={f.range_end} onChange={set('range_end')} placeholder="Fin mm:ss" inputMode="numeric" />
          </div>

          <label className="toggle-row">
            <span>
              <strong>Gancho inicial</strong>
              <span className="muted small">Abre cada clip con su frase más potente</span>
            </span>
            <button
              type="button" role="switch" aria-checked={f.hook}
              className={`switch ${f.hook ? 'on' : ''}`} onClick={() => set('hook')(!f.hook)}
            ><i /></button>
          </label>

          <label className="field-label">Estilo de subtítulos</label>
          <StylePicker styles={options.styles} value={f.caption_style} onChange={set('caption_style')} />

          <label className="field-label">Diseño</label>
          <Chips className="chips-grid" items={LAYOUTS} value={f.layout} onChange={set('layout')} />

          <button className="btn btn-primary btn-lg btn-block" disabled={busy} type="submit">
            {busy ? <Spinner /> : <Sparkles size={18} />} Generar clips
          </button>
          {demo && <p className="hint center">En modo demostración no se pueden crear proyectos.</p>}
        </aside>
      </form>

      <RecentProjects />
    </div>
  );
}

function RecentProjects() {
  const { notify } = useApp();
  const [list, setList] = useState(null);
  const load = useCallback(() => api.projects().then(setList).catch((e) => { notify(e); setList([]); }), [notify]);
  useEffect(() => { load(); }, [load]);
  const anyBusy = list?.some((p) => isProcessing(p.status));
  useEffect(() => {
    if (!anyBusy) return undefined;
    const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, [anyBusy, load]);

  return (
    <section className="recent">
      <h2 className="section-title">Proyectos recientes</h2>
      {list === null ? (
        <div className="center-load"><Spinner /></div>
      ) : list.length === 0 ? (
        <Empty icon={Film} title="Aún no hay proyectos">Sube tu primer vídeo arriba y aparecerá aquí.</Empty>
      ) : (
        <div className="project-list">
          {list.map((p) => (
            <Link key={p.id} to={`/proyecto/${p.id}`} className="project-row card">
              <div className="project-thumb" style={p.demo_gradient && !p.thumb ? { background: p.demo_gradient } : undefined}>
                {p.thumb ? <img src={mediaUrl(p.thumb)} alt="" loading="lazy" /> : !p.demo_gradient && <Film size={22} />}
              </div>
              <div className="project-info">
                <strong className="clamp-1">{p.name}</strong>
                <span className="muted small">
                  {fmtDate(p.created)}{p.duration ? ` · ${fmtTime(p.duration)}` : ''}
                  {p.status === 'listo' ? ` · ${p.clip_count ?? 0} clips` : ''}
                </span>
                {isProcessing(p.status) && <ProgressBar value={p.progress} label={STATUS_LABEL[p.status] || p.status} />}
              </div>
              <span className={`status-tag st-${p.status === 'listo' ? 'ok' : p.status === 'error' ? 'err' : 'run'}`}>
                {STATUS_LABEL[p.status] || p.status}
              </span>
              <ChevronRight size={18} className="muted hide-mobile" />
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}
