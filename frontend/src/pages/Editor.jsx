import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft, Play, Pause, Scissors, Gauge, ZoomIn, Type, Captions, Volume2, Palette, Crop, Save, Download,
  Plus, Trash2, CalendarPlus, Film, Music, RotateCcw,
} from 'lucide-react';
import { api, mediaUrl, downloadUrl } from '../api.js';
import { useApp } from '../context.js';
import { Spinner, ProgressBar, Empty } from '../components/ui.jsx';
import StylePicker from '../components/StylePicker.jsx';
import {
  pieces, outDuration, srcToOut, outToSrc, remapWords, lines, setLineText, fmt,
} from '../editorLib.js';

const TABS = [
  ['recorte', 'Recorte', Scissors], ['velocidad', 'Velocidad', Gauge], ['zoom', 'Zoom', ZoomIn],
  ['texto', 'Texto', Type], ['subs', 'Subtítulos', Captions], ['audio', 'Audio', Volume2],
  ['color', 'Color', Palette], ['formato', 'Formato', Crop],
];
const RATIO = { '9:16': 9 / 16, '1:1': 1, '16:9': 16 / 9 };

/* ---------------- Selector de clip ---------------- */
function Picker() {
  const { notify, demo } = useApp();
  const [items, setItems] = useState(null);
  useEffect(() => {
    (async () => {
      try {
        const ps = (await api.projects()).filter((p) => p.status === 'listo').slice(0, 6);
        const all = [];
        for (const p of ps) {
          const d = await api.project(p.id);
          (d.clips || []).slice(0, 12).forEach((c) => all.push({ ...c, project: p.name }));
        }
        setItems(all);
      } catch (e) { notify(e); setItems([]); }
    })();
  }, [notify]);
  if (demo) return <div className="page"><Empty title="El editor necesita el servidor local">Arranca ClipForge en tu PC para editar clips.</Empty></div>;
  if (!items) return <div className="center-load"><Spinner size={26} /></div>;
  return (
    <div className="page">
      <h1 className="page-title">Editor</h1>
      <p className="muted">Elige el clip que quieres editar.</p>
      {items.length === 0 ? <Empty title="Aún no hay clips">Genera clips desde un vídeo y vuelve aquí.</Empty> : (
        <div className="clip-grid">
          {items.map((c) => (
            <Link key={c.id} to={`/editor/${c.id}`} className="clip-card">
              <div className="clip-thumb">
                {c.exports?.preview?.thumb ? <img src={mediaUrl(c.exports.preview.thumb)} alt="" /> : <Film size={28} />}
              </div>
              <div className="clip-meta"><strong>{c.title}</strong><span className="muted small">{c.project} · {Math.round(c.duration)} s</span></div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

/* ---------------- Editor ---------------- */
export default function Editor() {
  const { clipId } = useParams();
  return clipId ? <EditorFor clipId={clipId} key={clipId} /> : <Picker />;
}

function EditorFor({ clipId }) {
  const { notify, toast, options } = useApp();
  const navigate = useNavigate();
  const vref = useRef(null);
  const [data, setData] = useState(null);
  const [ed, setEd] = useState(null);
  const [tab, setTab] = useState('recorte');
  const [t, setT] = useState(0);            // tiempo del vídeo original
  const [playing, setPlaying] = useState(false);
  const [cutFrom, setCutFrom] = useState(null);
  const [job, setJob] = useState(null);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    api.getEdit(clipId).then((d) => {
      setData(d); setEd(d.edit); setT(d.edit.start);
      if (vref.current) vref.current.currentTime = d.edit.start;
    }).catch(notify);
  }, [clipId, notify]);

  const upd = (patch) => { setEd((e) => ({ ...e, ...patch })); setDirty(true); };
  const pcs = useMemo(() => (ed ? pieces(ed) : []), [ed]);
  const total = ed ? outDuration(ed) : 0;
  const tOut = ed ? srcToOut(ed, t) : 0;

  // Reproducción: salta los cortes, respeta velocidades y para al final
  const onTime = useCallback(() => {
    const v = vref.current;
    if (!v || !ed) return;
    const ct = v.currentTime;
    const p = pcs.find(([a, b]) => ct >= a - 0.02 && ct < b);
    if (!p) {
      const next = pcs.find(([a]) => a > ct);
      if (next) v.currentTime = next[0]; else { v.pause(); setPlaying(false); v.currentTime = pcs[0]?.[0] ?? ed.start; }
    } else { v.playbackRate = p[2]; }
    setT(v.currentTime);
  }, [ed, pcs]);

  const seek = (s) => { const v = vref.current; if (v) { v.currentTime = s; setT(s); } };
  const toggle = () => {
    const v = vref.current; if (!v) return;
    if (v.paused) { if (srcToOut(ed, v.currentTime) === null) v.currentTime = pcs[0]?.[0] ?? ed.start; v.play(); setPlaying(true); }
    else { v.pause(); setPlaying(false); }
  };

  async function save() {
    try { await api.saveEdit(clipId, ed); setDirty(false); toast('Edición guardada', 'ok'); } catch (e) { notify(e); }
  }
  async function render() {
    try {
      const r = await api.renderEdit(clipId, ed);
      setJob({ id: r.job_id, status: 'en cola', progress: 0 }); setDirty(false);
    } catch (e) { notify(e); }
  }
  useEffect(() => {
    if (!job || ['listo', 'error'].includes(job.status)) return undefined;
    const i = setInterval(async () => {
      try {
        const j = await api.job(job.id); setJob(j);
        if (j.status === 'listo') toast('Clip editado listo', 'ok');
        if (j.status === 'error') toast(j.error || 'Falló la exportación', 'error');
      } catch (e) { notify(e); }
    }, 1500);
    return () => clearInterval(i);
  }, [job, notify, toast]);

  if (!ed || !data) return <div className="center-load"><Spinner size={26} /></div>;

  const winA = Math.max(0, data.clip.start - 40), winB = Math.min(data.duration, data.clip.end + 40);
  const pct = (s) => `${((s - winA) / (winB - winA)) * 100}%`;
  const wpct = (a, b) => `${((b - a) / (winB - winA)) * 100}%`;
  const subWords = ed.words ?? remapWords(data.clip.words, ed);
  const ratio = RATIO[ed.aspect] || 9 / 16;
  const curSub = subWords.length && tOut !== null ? subWords.find((w) => tOut >= w.s && tOut <= w.e + 0.1) : null;
  const zoomNow = tOut === null ? 1 : 1 + ed.zoom.reduce((s, z) => (tOut >= z.t && tOut <= z.t + z.d ? s + (z.scale - 1) * Math.sin(Math.PI * ((tOut - z.t) / z.d)) : s), 0);
  // Caja del vídeo dentro del escenario: replica «completo con fondo» / «rellenar» y el recorte de zona de juego
  const reg = data.region && ed.use_region ? data.region : [0, 0, 1, 1];
  const br = (data.width * reg[2]) / (data.height * reg[3]);
  const wide = br > ratio;
  const fill = ed.layout === 'fill';
  const bw = (fill ? !wide : wide) ? 100 : (fill ? (br / ratio) * 100 : (br / ratio) * 100);
  const bh = (fill ? !wide : wide) ? (ratio / br) * 100 : 100;
  const vbox = {
    width: `${bw}%`, height: `${bh}%`, top: `${(100 - bh) / 2}%`,
    left: fill ? `${(100 - bw) * ed.fill_x}%` : `${(100 - bw) / 2}%`,
    transform: `scale(${zoomNow})`,
    filter: `brightness(${1 + ed.color.brightness * 2}) contrast(${ed.color.contrast}) saturate(${ed.color.saturation})`,
  };
  const running = job && !['listo', 'error'].includes(job.status);
  const c = ed.color;

  return (
    <div className="page editor">
      <div className="ed-top">
        <Link to="/editor" className="btn btn-ghost btn-sm"><ArrowLeft size={16} /> Clips</Link>
        <strong className="ed-title">{data.clip.title}</strong>
        <div className="ed-actions">
          <button className="btn btn-ghost btn-sm" onClick={save} disabled={!dirty}><Save size={15} /> Guardar</button>
          <button className="btn btn-primary btn-sm" onClick={render} disabled={running}>
            {running ? <Spinner size={14} /> : <Download size={15} />} Exportar clip editado
          </button>
        </div>
      </div>

      <div className="ed-main">
        <div className="ed-stage-col">
          <div className="ed-stage" style={{ aspectRatio: ratio }}>
            <div className="ed-vbox" style={vbox}>
              <video
                ref={vref} src={mediaUrl(data.video)} playsInline preload="auto" onTimeUpdate={onTime}
                onPause={() => setPlaying(false)} onPlay={() => setPlaying(true)}
                style={{
                  left: `${-reg[0] / reg[2] * 100}%`, top: `${-reg[1] / reg[3] * 100}%`,
                  width: `${100 / reg[2]}%`, height: `${100 / reg[3]}%`,
                }}
              />
            </div>
            {ed.texts.filter((x) => tOut !== null && tOut >= x.t && tOut <= x.t + x.d).map((x, i) => (
              <div key={i} className={`ed-text ${x.box ? 'box' : ''}`}
                style={{ left: `${x.x * 100}%`, top: `${x.y * 100}%`, color: x.color, fontSize: `${x.size / 19.2}cqh` }}>{x.text}</div>
            ))}
            {ed.style !== 'ninguno' && curSub && <div className="ed-sub">{curSub.w}</div>}
          </div>
          <div className="ed-transport">
            <button className="btn btn-primary btn-sm" onClick={toggle}>{playing ? <Pause size={16} /> : <Play size={16} />}</button>
            <span className="muted small">{tOut === null ? 'cortado' : fmt(tOut)} / {fmt(total)}</span>
          </div>
        </div>

        <div className="ed-panel card">
          <div className="ed-tabs">
            {TABS.map(([k, l, I]) => (
              <button key={k} className={`ed-tab ${tab === k ? 'on' : ''}`} onClick={() => setTab(k)}><I size={16} /><span>{l}</span></button>
            ))}
          </div>

          {tab === 'recorte' && (
            <div className="ed-body">
              <label className="field-label">Inicio del clip: {fmt(ed.start)}</label>
              <input type="range" min={winA} max={ed.end - 1} step="0.1" value={ed.start} onChange={(e) => { upd({ start: +e.target.value }); seek(+e.target.value); }} />
              <label className="field-label">Final del clip: {fmt(ed.end)}</label>
              <input type="range" min={ed.start + 1} max={winB} step="0.1" value={ed.end} onChange={(e) => { upd({ end: +e.target.value }); seek(Math.max(ed.start, +e.target.value - 1)); }} />
              <label className="field-label">Cortar un trozo del medio</label>
              <div className="row gap">
                {cutFrom === null
                  ? <button className="btn btn-ghost btn-sm" onClick={() => setCutFrom(t)}><Scissors size={14} /> Empieza aquí ({fmt(t)})</button>
                  : <button className="btn btn-primary btn-sm" onClick={() => { if (t > cutFrom) upd({ cuts: [...ed.cuts, [cutFrom, t]] }); setCutFrom(null); }}>Termina aquí ({fmt(t)})</button>}
                {cutFrom !== null && <button className="btn btn-ghost btn-sm" onClick={() => setCutFrom(null)}>Cancelar</button>}
              </div>
              {ed.cuts.map((x, i) => (
                <div className="row gap item" key={i}>
                  <span>Corte {fmt(x[0])} → {fmt(x[1])}</span>
                  <button className="icon-btn" onClick={() => upd({ cuts: ed.cuts.filter((_, j) => j !== i) })}><Trash2 size={15} /></button>
                </div>
              ))}
              <p className="hint">Se quita ese trozo y el resto se une sin saltos de audio.</p>
            </div>
          )}

          {tab === 'velocidad' && (
            <div className="ed-body">
              <label className="field-label">Velocidad de todo el clip: {ed.speed.toFixed(2)}×</label>
              <input type="range" min="0.5" max="2" step="0.05" value={ed.speed} onChange={(e) => upd({ speed: +e.target.value })} />
              <label className="field-label">Cámara lenta en un momento</label>
              <button className="btn btn-ghost btn-sm" onClick={() => upd({ slowmo: [...ed.slowmo, { s: t, e: Math.min(ed.end, t + 2), speed: 0.4 }] })}>
                <Plus size={14} /> Añadir 2 s desde aquí ({fmt(t)})
              </button>
              {ed.slowmo.map((m, i) => (
                <div className="item" key={i}>
                  <div className="row gap"><span>{fmt(m.s)} → {fmt(m.e)} · {m.speed.toFixed(2)}×</span>
                    <button className="icon-btn" onClick={() => upd({ slowmo: ed.slowmo.filter((_, j) => j !== i) })}><Trash2 size={15} /></button></div>
                  <input type="range" min="0.1" max="1" step="0.05" value={m.speed} onChange={(e) => upd({ slowmo: ed.slowmo.map((x, j) => (j === i ? { ...x, speed: +e.target.value } : x)) })} />
                  <input type="range" min={ed.start} max={ed.end} step="0.1" value={m.e} onChange={(e) => upd({ slowmo: ed.slowmo.map((x, j) => (j === i ? { ...x, e: Math.max(x.s + 0.2, +e.target.value) } : x)) })} />
                </div>
              ))}
            </div>
          )}

          {tab === 'zoom' && (
            <div className="ed-body">
              <button className="btn btn-ghost btn-sm" onClick={() => upd({ zoom: [...ed.zoom, { t: Math.max(0, tOut ?? 0), d: 1.5, scale: 1.4 }] })}>
                <Plus size={14} /> Zoom en el momento actual ({tOut === null ? '—' : fmt(tOut)})
              </button>
              {ed.zoom.map((z, i) => (
                <div className="item" key={i}>
                  <div className="row gap"><span>Desde {fmt(z.t)} · {z.d.toFixed(1)} s · {z.scale.toFixed(2)}×</span>
                    <button className="icon-btn" onClick={() => upd({ zoom: ed.zoom.filter((_, j) => j !== i) })}><Trash2 size={15} /></button></div>
                  <input type="range" min="1.1" max="2.5" step="0.05" value={z.scale} onChange={(e) => upd({ zoom: ed.zoom.map((x, j) => (j === i ? { ...x, scale: +e.target.value } : x)) })} />
                  <input type="range" min="0.4" max="5" step="0.1" value={z.d} onChange={(e) => upd({ zoom: ed.zoom.map((x, j) => (j === i ? { ...x, d: +e.target.value } : x)) })} />
                </div>
              ))}
              <p className="hint">El zoom entra suave y sale solo. Ideal para el momento de la eliminación.</p>
            </div>
          )}

          {tab === 'texto' && (
            <div className="ed-body">
              <button className="btn btn-ghost btn-sm" onClick={() => upd({ texts: [...ed.texts, { text: 'Tu texto', t: Math.max(0, tOut ?? 0), d: 3, x: 0.5, y: 0.2, size: 70, color: '#FFD400', box: false }] })}>
                <Plus size={14} /> Añadir texto
              </button>
              {ed.texts.map((x, i) => {
                const set = (p) => upd({ texts: ed.texts.map((y, j) => (j === i ? { ...y, ...p } : y)) });
                return (
                  <div className="item" key={i}>
                    <div className="row gap">
                      <input className="input" value={x.text} onChange={(e) => set({ text: e.target.value })} />
                      <button className="icon-btn" onClick={() => upd({ texts: ed.texts.filter((_, j) => j !== i) })}><Trash2 size={15} /></button>
                    </div>
                    <div className="grid2">
                      <label className="small muted">Empieza ({fmt(x.t)})<input type="range" min="0" max={Math.max(1, total)} step="0.1" value={x.t} onChange={(e) => set({ t: +e.target.value })} /></label>
                      <label className="small muted">Dura ({x.d.toFixed(1)} s)<input type="range" min="0.5" max="15" step="0.1" value={x.d} onChange={(e) => set({ d: +e.target.value })} /></label>
                      <label className="small muted">Altura<input type="range" min="0.05" max="0.95" step="0.01" value={x.y} onChange={(e) => set({ y: +e.target.value })} /></label>
                      <label className="small muted">Tamaño<input type="range" min="30" max="160" step="2" value={x.size} onChange={(e) => set({ size: +e.target.value })} /></label>
                    </div>
                    <div className="row gap">
                      <input type="color" value={x.color} onChange={(e) => set({ color: e.target.value })} />
                      <label className="row gap small"><input type="checkbox" checked={x.box} onChange={(e) => set({ box: e.target.checked })} /> Fondo</label>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {tab === 'subs' && (
            <div className="ed-body">
              <label className="field-label">Estilo</label>
              <StylePicker styles={options.styles} value={ed.style} onChange={(v) => upd({ style: v })} />
              <label className="field-label">Posición</label>
              <div className="chips chips-sm">
                {[['low', 'Abajo'], ['mid', 'Centro']].map(([k, l]) => (
                  <button key={k} className={`chip ${ed.sub_pos === k ? 'on' : ''}`} onClick={() => upd({ sub_pos: k })}>{l}</button>
                ))}
              </div>
              <label className="field-label">Corregir texto</label>
              {lines(subWords).map((ln, i) => (
                <input key={i + ln[0].w} className="input sub-line" defaultValue={ln.map((w) => w.w).join(' ')}
                  onBlur={(e) => { const v = e.target.value.trim(); if (v && v !== ln.map((w) => w.w).join(' ')) upd({ words: setLineText(subWords, i, v) }); }} />
              ))}
              {ed.words && <button className="btn btn-ghost btn-sm" onClick={() => upd({ words: null })}><RotateCcw size={14} /> Volver a los subtítulos automáticos</button>}
              <p className="hint">Si cambias cortes o velocidad después de corregir, restablece los subtítulos para que cuadren.</p>
            </div>
          )}

          {tab === 'audio' && (
            <div className="ed-body">
              <label className="field-label">Volumen del vídeo: {Math.round(ed.volume * 100)} %</label>
              <input type="range" min="0" max="2" step="0.05" value={ed.volume} onChange={(e) => upd({ volume: +e.target.value })} />
              <label className="field-label">Música de fondo</label>
              <label className="btn btn-ghost btn-sm file-btn"><Music size={14} /> {ed.music ? ed.music.name : 'Subir música (mp3, wav…)'}
                <input type="file" accept="audio/*" hidden onChange={async (e) => {
                  const f = e.target.files?.[0]; if (!f) return;
                  try { const r = await api.uploadMusic(f); upd({ music: { file: r.file, name: r.name, volume: 0.2 } }); } catch (err) { notify(err); }
                }} />
              </label>
              {ed.music && (
                <>
                  <label className="field-label">Volumen de la música: {Math.round(ed.music.volume * 100)} %</label>
                  <input type="range" min="0.02" max="1" step="0.02" value={ed.music.volume} onChange={(e) => upd({ music: { ...ed.music, volume: +e.target.value } })} />
                  <button className="btn btn-ghost btn-sm" onClick={() => upd({ music: null })}><Trash2 size={14} /> Quitar música</button>
                </>
              )}
              <p className="hint">Usa solo música de la que tengas licencia: ClipForge no incluye ni descarga canciones.</p>
            </div>
          )}

          {tab === 'color' && (
            <div className="ed-body">
              {[['brightness', 'Brillo', -0.3, 0.3, 0.01], ['contrast', 'Contraste', 0.7, 1.6, 0.01], ['saturation', 'Saturación', 0, 2.5, 0.01]].map(([k, l, a, b, s]) => (
                <div key={k}><label className="field-label">{l}: {c[k].toFixed(2)}</label>
                  <input type="range" min={a} max={b} step={s} value={c[k]} onChange={(e) => upd({ color: { ...c, [k]: +e.target.value } })} /></div>
              ))}
              <button className="btn btn-ghost btn-sm" onClick={() => upd({ color: { brightness: 0, contrast: 1, saturation: 1 } })}><RotateCcw size={14} /> Restablecer</button>
              <label className="row gap small"><input type="checkbox" checked={ed.fade} onChange={(e) => upd({ fade: e.target.checked })} /> Fundido de entrada y salida</label>
            </div>
          )}

          {tab === 'formato' && (
            <div className="ed-body">
              <label className="field-label">Formato</label>
              <div className="chips chips-sm">
                {['9:16', '1:1', '16:9'].map((a) => <button key={a} className={`chip ${ed.aspect === a ? 'on' : ''}`} onClick={() => upd({ aspect: a })}>{a}</button>)}
              </div>
              <label className="field-label">Encuadre</label>
              <div className="chips chips-sm">
                {[['fit', 'Completo con fondo difuminado'], ['fill', 'Rellenar pantalla']].map(([k, l]) => (
                  <button key={k} className={`chip ${ed.layout === k ? 'on' : ''}`} onClick={() => upd({ layout: k })}>{l}</button>
                ))}
              </div>
              {ed.layout === 'fill' && (
                <>
                  <label className="field-label">Qué parte se ve (izquierda ↔ derecha)</label>
                  <input type="range" min="0" max="1" step="0.01" value={ed.fill_x} onChange={(e) => upd({ fill_x: +e.target.value })} />
                </>
              )}
              {data.region && (
                <label className="row gap small"><input type="checkbox" checked={ed.use_region} onChange={(e) => upd({ use_region: e.target.checked })} /> Quitar los paneles fijos (usar solo la zona de juego)</label>
              )}
              <p className="hint">La vista previa es aproximada; el MP4 exportado aplica el recorte de zona de juego exacto.</p>
            </div>
          )}
        </div>
      </div>

      <div className="ed-timeline">
        <div className="tl-bar" onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); seek(winA + ((e.clientX - r.left) / r.width) * (winB - winA)); }}>
          <div className="tl-keep" style={{ left: pct(ed.start), width: wpct(ed.start, ed.end) }} />
          {ed.cuts.map((x, i) => <div key={i} className="tl-cut" style={{ left: pct(x[0]), width: wpct(x[0], x[1]) }} />)}
          {ed.slowmo.map((x, i) => <div key={i} className="tl-slow" style={{ left: pct(x.s), width: wpct(x.s, x.e) }} />)}
          <div className="tl-head" style={{ left: pct(t) }} />
        </div>
        <div className="row between small muted"><span>{fmt(winA)}</span><span>Verde = clip · rojo = cortes · amarillo = cámara lenta</span><span>{fmt(winB)}</span></div>
      </div>

      {job && (
        <div className="card ed-result">
          {running && <ProgressBar value={job.progress} label={`${job.status === 'en cola' ? 'En cola' : 'Renderizando'} · ${Math.round((job.progress || 0) * 100)}%`} />}
          {job.status === 'error' && <p className="error-text">{job.error}</p>}
          {job.status === 'listo' && (
            <div className="row gap wrap">
              <strong>✅ Clip editado listo ({job.result.duration?.toFixed?.(1)} s)</strong>
              <a className="btn btn-ok btn-sm" href={downloadUrl(clipId, 'editado')} onClick={(e) => { e.preventDefault(); window.open(downloadUrl(clipId, 'editado')); }}><Download size={14} /> Descargar MP4</a>
              <button className="btn btn-primary btn-sm" onClick={() => navigate(`/calendario?clip=${clipId}&key=editado`)}><CalendarPlus size={14} /> Programar publicación</button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
