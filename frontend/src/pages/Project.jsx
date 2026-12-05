import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft, Clock, Languages, Cpu, Brain, GraduationCap, Trash2, AlertTriangle, Check,
  ChevronDown, Download, FileAudio, Search, Film, Clapperboard,
} from 'lucide-react';
import { api } from '../api.js';
import { useApp } from '../context.js';
import { ScoreBadge, Thumb, Duration, Spinner, ProgressBar, Empty } from '../components/ui.jsx';
import ClipDetail from '../components/ClipDetail.jsx';
import { fmtTime, isProcessing, langName, STATUS_LABEL } from '../util.js';

const STEPS = [
  { label: 'Descarga', icon: Download, states: ['en cola', 'descargando'] },
  { label: 'Transcripción', icon: FileAudio, states: ['transcribiendo'] },
  { label: 'Análisis', icon: Search, states: ['analizando'] },
  { label: 'Vistas previas', icon: Clapperboard, states: ['renderizando'] },
];

function Stepper({ project }) {
  const idx = project.status === 'listo' ? STEPS.length : STEPS.findIndex((s) => s.states.includes(project.status));
  return (
    <div className="card stepper-card">
      <ol className="stepper">
        {STEPS.map((s, i) => {
          const state = i < idx ? 'done' : i === idx ? 'now' : 'todo';
          const Icon = state === 'done' ? Check : s.icon;
          return (
            <li key={s.label} className={`step step-${state}`}>
              <span className="step-dot">{state === 'now' ? <Spinner size={16} /> : <Icon size={16} />}</span>
              <span className="step-label">{s.label}</span>
            </li>
          );
        })}
      </ol>
      <div className="stepper-status">
        <strong>{STATUS_LABEL[project.status] || project.status}</strong>
        {project.message && <span className="muted">{project.message}</span>}
      </div>
      <ProgressBar value={project.progress} />
      <p className="hint">Puedes cerrar esta página: el proceso sigue en tu ordenador.</p>
    </div>
  );
}

function InfoHeader({ p }) {
  const ti = p.transcript_info || {};
  const learning = p.settings?.learning || {};
  const ai = learning.ai;
  const aiText = typeof ai === 'string' && ai ? ai : ai ? 'IA local' : 'Solo reglas';
  const device = ti.device ? (/cuda|gpu/i.test(ti.device) ? 'GPU' : 'CPU') : null;
  const items = [
    [Clock, 'Duración', p.duration ? fmtTime(p.duration) : '—'],
    [Languages, 'Idioma detectado', langName(ti.language)],
    [Cpu, 'Transcripción', device ? `${device}${ti.seconds ? ` · ${Math.round(ti.seconds)} s` : ''}` : '—'],
    [Brain, 'Análisis', aiText],
    [GraduationCap, 'Descartes aprendidos', String(learning.count ?? 0)],
  ];
  return (
    <div className="info-grid">
      {items.map(([Icon, k, v]) => (
        <div className="info-item" key={k}>
          <Icon size={18} />
          <div><span className="muted small">{k}</span><strong>{v}</strong></div>
        </div>
      ))}
    </div>
  );
}

function ClipCard({ clip, onOpen, reasons }) {
  const discarded = clip.status === 'descartado';
  return (
    <button className={`clip-card ${discarded ? 'is-discarded' : ''}`} onClick={onOpen}>
      <Thumb clip={clip}>
        <span className="thumb-score"><ScoreBadge score={clip.score} /></span>
        <Duration s={clip.duration ?? clip.end - clip.start} />
        {clip.status === 'aprobado' && <span className="approved-tag"><Check size={14} /> Aprobado</span>}
      </Thumb>
      <div className="clip-meta">
        <strong className="clamp-2">{clip.title}</strong>
        {discarded && <span className="muted small">{reasons[clip.discard_reason] || 'Descartado'}</span>}
      </div>
    </button>
  );
}

export default function Project() {
  const { id, clipId } = useParams();
  const navigate = useNavigate();
  const { notify, toast, options } = useApp();
  const [p, setP] = useState(null);
  const [err, setErr] = useState(null);
  const [filter, setFilter] = useState('todos');
  const [openDiscarded, setOpenDiscarded] = useState(false);

  const load = useCallback(async () => {
    try { setP(await api.project(id)); setErr(null); } catch (e) { setErr(e.message); }
  }, [id]);
  useEffect(() => { load(); }, [load]);

  const busy = p && isProcessing(p.status);
  useEffect(() => {
    if (!busy) return undefined;
    const t = setInterval(load, 2000);
    return () => clearInterval(t);
  }, [busy, load]);

  const patchLocal = useCallback((clipIdToPatch, data) => {
    setP((prev) => ({ ...prev, clips: prev.clips.map((c) => (c.id === clipIdToPatch ? { ...c, ...data } : c)) }));
  }, []);

  const sorted = useMemo(() => [...(p?.clips || [])].sort((a, b) => (b.score ?? 0) - (a.score ?? 0)), [p]);
  const active = sorted.filter((c) => c.status !== 'descartado');
  const discarded = sorted.filter((c) => c.status === 'descartado');
  const counts = {
    todos: active.length, nuevo: sorted.filter((c) => c.status === 'nuevo').length,
    aprobado: sorted.filter((c) => c.status === 'aprobado').length, descartado: discarded.length,
  };
  const shown = filter === 'todos' ? active : sorted.filter((c) => c.status === filter);
  const current = clipId && p ? p.clips.find((c) => String(c.id) === clipId) : null;
  const open = (c) => navigate(`/proyecto/${id}/clip/${c.id}`);

  async function remove() {
    if (!window.confirm(`¿Eliminar el proyecto «${p.name}» y todos sus clips? No se puede deshacer.`)) return;
    try {
      await api.deleteProject(id);
      toast('Proyecto eliminado', 'ok');
      navigate('/');
    } catch (e) { notify(e); }
  }

  if (err && !p) {
    return (
      <div className="page">
        <Link to="/" className="back-link"><ArrowLeft size={16} /> Volver</Link>
        <Empty icon={AlertTriangle} title="No se pudo cargar el proyecto">{err}</Empty>
      </div>
    );
  }
  if (!p) return <div className="center-load"><Spinner size={28} /></div>;

  const reasons = options.discard_reasons || {};

  return (
    <div className="page">
      <Link to="/" className="back-link"><ArrowLeft size={16} /> Proyectos</Link>
      <div className="project-head">
        <div>
          <h1 className="page-title">{p.name}</h1>
          <span className="muted small">{STATUS_LABEL[p.status] || p.status}{p.status === 'listo' ? ` · ${p.clips?.length || 0} clips` : ''}</span>
        </div>
        <button className="btn btn-ghost btn-sm danger" onClick={remove}><Trash2 size={16} /> Eliminar</button>
      </div>

      {p.status === 'error' && (
        <div className="card error-card">
          <AlertTriangle size={20} />
          <div><strong>Algo ha fallado al procesar el vídeo</strong><p className="muted">{p.error || p.message || 'Error desconocido'}</p></div>
        </div>
      )}
      {busy && <Stepper project={p} />}
      {p.status === 'listo' && <InfoHeader p={p} />}

      {sorted.length > 0 && (
        <>
          <div className="filter-bar">
            {[['todos', 'Todos'], ['nuevo', 'Nuevos'], ['aprobado', 'Aprobados'], ['descartado', 'Descartados']].map(([k, l]) => (
              <button key={k} className={`chip ${filter === k ? 'on' : ''}`} onClick={() => setFilter(k)}>
                {l} <span className="count">{counts[k]}</span>
              </button>
            ))}
            <span className="muted small sort-note">Ordenados por puntuación</span>
          </div>

          {shown.length ? (
            <div className="clip-grid">
              {shown.map((c) => <ClipCard key={c.id} clip={c} reasons={reasons} onOpen={() => open(c)} />)}
            </div>
          ) : (
            <Empty icon={Film} title="Nada por aquí">No hay clips en este filtro.</Empty>
          )}

          {filter === 'todos' && discarded.length > 0 && (
            <div className="discarded-block">
              <button className="collapse-btn" onClick={() => setOpenDiscarded((v) => !v)} aria-expanded={openDiscarded}>
                <ChevronDown size={18} className={openDiscarded ? 'rot' : ''} />
                Descartados <span className="count">{discarded.length}</span>
              </button>
              {openDiscarded && (
                <div className="clip-grid">
                  {discarded.map((c) => <ClipCard key={c.id} clip={c} reasons={reasons} onOpen={() => open(c)} />)}
                </div>
              )}
            </div>
          )}
        </>
      )}

      {p.status === 'listo' && sorted.length === 0 && (
        <Empty icon={Film} title="No se encontraron clips">Prueba con otra duración o sin tramo limitado.</Empty>
      )}

      {current && (
        <ClipDetail
          key={current.id}
          clip={current}
          onClose={() => navigate(`/proyecto/${id}`)}
          onPatched={(data) => patchLocal(current.id, data)}
          onReload={load}
        />
      )}
      {clipId && p && !current && !busy && (
        <div className="hint">Ese clip ya no existe.</div>
      )}
    </div>
  );
}
