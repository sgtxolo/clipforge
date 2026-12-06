import { useState } from 'react';
import { ChevronDown, Lock, Upload } from 'lucide-react';
import { api } from '../api.js';
import { useApp } from '../context.js';
import StylePicker from './StylePicker.jsx';

const HOOKS = [['atardecer', 'Atardecer'], ['clasico', 'Clásico'], ['enunciado', 'Enunciado'], ['editorial', 'Editorial']];
const VOICE = [['fillers', 'Solo muletillas'], ['pauses', 'Solo pausas largas'], ['both', 'Muletillas y pausas']];
const SOON = [['Corrección del contacto visual', 'Necesita un modelo de vídeo con IA que no se puede ejecutar aquí']];
const LANGS = [['en', 'Inglés'], ['es', 'Español'], ['fr', 'Francés'], ['pt', 'Portugués'], ['de', 'Alemán'], ['it', 'Italiano']];

function Switch({ on, onChange, disabled }) {
  return (
    <button type="button" role="switch" aria-checked={on} disabled={disabled}
      className={`switch ${on ? 'on' : ''}`} onClick={() => onChange(!on)}><i /></button>
  );
}

function Row({ title, hint, on, onChange, children }) {
  return (
    <div className="rp-row">
      <div className="rp-head">
        <span><strong>{title}</strong>{hint && <span className="muted small">{hint}</span>}</span>
        <Switch on={on} onChange={onChange} />
      </div>
      {on && children && <div className="rp-body">{children}</div>}
    </div>
  );
}

export default function RecipePanel({ recipes, recipeId, onPick, cfg, setCfg }) {
  const { options, notify } = useApp();
  const [open, setOpen] = useState(true);
  const set = (path, v) => setCfg((c) => {
    const n = JSON.parse(JSON.stringify(c));
    const ks = path.split('.');
    let o = n;
    ks.slice(0, -1).forEach((k) => { o = o[k]; });
    o[ks[ks.length - 1]] = v;
    return n;
  });

  return (
    <section className="card recipe">
      <h2 className="panel-title">Receta</h2>
      <div className="chips">
        {recipes.map((r) => (
          <button key={r.id} type="button" className={`chip ${recipeId === r.id ? 'on' : ''}`} onClick={() => onPick(r)}>{r.name}</button>
        ))}
      </div>
      <button type="button" className="link-btn" onClick={() => setOpen(!open)}>
        Configuración de la receta <ChevronDown size={15} style={{ transform: open ? 'rotate(180deg)' : 'none' }} />
      </button>
      {open && (
        <div className="rp">
          <p className="rp-group">Esenciales</p>
          <Row title="Subtítulos" hint="Animados, con la palabra actual resaltada" on={cfg.subtitles.on} onChange={(v) => set('subtitles.on', v)}>
            <StylePicker styles={options.styles} value={cfg.subtitles.style} onChange={(v) => set('subtitles.style', v)} />
          </Row>
          <Row title="Auto hook" hint="Titular al principio del clip" on={cfg.hook.on} onChange={(v) => set('hook.on', v)}>
            <div className="chips chips-sm">
              {HOOKS.map(([k, l]) => <button key={k} type="button" className={`chip ${cfg.hook.style === k ? 'on' : ''}`} onClick={() => set('hook.style', k)}>{l}</button>)}
            </div>
          </Row>

          <p className="rp-group">Suena agudo</p>
          <Row title="Limpieza de la voz" hint="Quita «eh», «mmm» y silencios" on={cfg.voice_clean.on} onChange={(v) => set('voice_clean.on', v)}>
            <div className="chips chips-sm">
              {VOICE.map(([k, l]) => <button key={k} type="button" className={`chip ${cfg.voice_clean.mode === k ? 'on' : ''}`} onClick={() => set('voice_clean.mode', k)}>{l}</button>)}
            </div>
            <p className="hint">En gameplay solo se quitan muletillas, para no cortar la acción.</p>
          </Row>
          <Row title="Reducir ruido de fondo" on={cfg.denoise} onChange={(v) => set('denoise', v)} />
          <Row title="Auto SFX" hint="Golpe grave en el zoom y «whoosh» en el titular (generados, sin derechos)" on={cfg.sfx} onChange={(v) => set('sfx', v)} />

          <p className="rp-group">Que quede bien</p>
          <Row title="Zoom automático" hint="En el momento clave (o en palabras fuertes)" on={cfg.auto_zoom} onChange={(v) => set('auto_zoom', v)} />
          <Row title="Corrección automática de color" on={cfg.color_fix} onChange={(v) => set('color_fix', v)} />
          <Row title="Emojis" hint="Emoji de color en el momento clave y en palabras como «jaja» o «increíble»" on={!!cfg.emojis} onChange={(v) => set('emojis', v)} />
          <Row title="Gráficos en movimiento" hint="Titular con rebote y barra de progreso animada" on={!!cfg.motion} onChange={(v) => set('motion', v)} />

          <p className="rp-group">Idiomas (necesitan la clave de Claude en Ajustes)</p>
          <Row title="Traducción de subtítulos" hint="Subtítulos en otro idioma" on={!!cfg.translate?.on} onChange={(v) => set('translate.on', v)}>
            <div className="chips chips-sm">
              {LANGS.map(([k, l]) => <button key={k} type="button" className={`chip ${cfg.translate?.lang === k ? 'on' : ''}`} onClick={() => set('translate.lang', k)}>{l}</button>)}
            </div>
          </Row>
          <Row title="Doblaje de voz" hint="Voz sintética de Windows en otro idioma; la voz original queda de fondo" on={!!cfg.dub?.on} onChange={(v) => set('dub.on', v)}>
            <div className="chips chips-sm">
              {LANGS.map(([k, l]) => <button key={k} type="button" className={`chip ${cfg.dub?.lang === k ? 'on' : ''}`} onClick={() => set('dub.lang', k)}>{l}</button>)}
            </div>
            <p className="hint">Solo funciona con los idiomas que tengan voz instalada en Windows (por defecto español e inglés). Suena a voz robótica.</p>
          </Row>
          <Row title="Auto B-roll" hint="Un plano de stock de Pexels unos segundos (clave gratuita en Ajustes)" on={!!cfg.broll} onChange={(v) => set('broll', v)} />

          <p className="rp-group">Kit de marca</p>
          <Row title="Logo en una esquina" hint="Marca de agua en todos los clips" on={cfg.logo.on} onChange={(v) => set('logo.on', v)}>
            <label className="btn btn-ghost btn-sm file-btn"><Upload size={14} /> {cfg.logo.file ? `Logo: ${cfg.logo.file}` : 'Subir logo (PNG)'}
              <input type="file" accept="image/*" hidden onChange={async (e) => {
                const f = e.target.files?.[0]; if (!f) return;
                try { const r = await api.uploadLogo(f); set('logo.file', r.file); } catch (err) { notify(err); }
              }} />
            </label>
            <div className="chips chips-sm">
              {[['tl', 'Arriba izq.'], ['tr', 'Arriba der.'], ['bl', 'Abajo izq.'], ['br', 'Abajo der.']].map(([k, l]) => (
                <button key={k} type="button" className={`chip ${cfg.logo.pos === k ? 'on' : ''}`} onClick={() => set('logo.pos', k)}>{l}</button>
              ))}
            </div>
          </Row>

          <p className="rp-group">Cantidad</p>
          <div className="rp-head">
            <span><strong>Máximo de clips</strong><span className="muted small">Se quedan los mejor puntuados</span></span>
            <input className="input rp-num" type="number" min="1" max="30" value={cfg.max_clips} onChange={(e) => set('max_clips', +e.target.value || 1)} />
          </div>

          <p className="rp-group">Todavía no disponible</p>
          {SOON.map(([t, why]) => (
            <div className="rp-head dim" key={t}>
              <span><strong><Lock size={13} /> {t}</strong><span className="muted small">{why}</span></span>
              <Switch on={false} disabled onChange={() => {}} />
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
