import { useState } from 'react';
import { Server, PlugZap, Save, RotateCcw, CheckCircle2, XCircle, Terminal } from 'lucide-react';
import { api, DEFAULT_SERVER, getApiBase, getStoredApi, isLocalHost, setApiBase } from '../api.js';
import { useApp } from '../context.js';
import { Spinner } from '../components/ui.jsx';

function HealthInfo({ h }) {
  const rows = [
    ['Aplicación', h.app],
    ['Modelo Whisper', h.whisper_model],
    ['Dispositivo', h.whisper_device ? (/cuda|gpu/i.test(h.whisper_device) ? `GPU (${h.whisper_device})` : `CPU (${h.whisper_device})`) : null],
    ['Codificador de vídeo', h.encoder],
    ['IA', h.llm || 'Solo reglas (sin IA local)'],
  ];
  return (
    <dl className="health">
      {rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v || '—'}</dd></div>)}
    </dl>
  );
}

export default function Settings() {
  const { conn, recheck, toast } = useApp();
  const stored = getStoredApi();
  const [addr, setAddr] = useState(stored ?? (isLocalHost() ? '' : DEFAULT_SERVER));
  const [test, setTest] = useState(null); // {ok, health?, error?} | 'loading'

  async function probe() {
    setTest('loading');
    try { setTest({ ok: true, health: await api.health(addr) }); } catch (e) { setTest({ ok: false, error: e.message }); }
  }
  async function save() {
    setApiBase(addr);
    toast('Dirección guardada', 'ok');
    await recheck();
  }
  async function reset() {
    setApiBase(null);
    setAddr(isLocalHost() ? '' : DEFAULT_SERVER);
    setTest(null);
    toast('Dirección restablecida', 'ok');
    await recheck();
  }

  const current = getApiBase() || `${location.origin} (mismo origen)`;

  return (
    <div className="page narrow">
      <h1 className="page-title">Ajustes</h1>

      <section className="card">
        <h2 className="panel-title"><Server size={18} /> Servidor local</h2>
        <p className="muted small">Usando ahora: <code>{current}</code></p>
        <label className="field-label">Dirección del servidor</label>
        <input
          className="input" value={addr} onChange={(e) => { setAddr(e.target.value); setTest(null); }}
          placeholder={isLocalHost() ? 'Vacío = mismo origen' : DEFAULT_SERVER} spellCheck={false}
        />
        <div className="row wrap">
          <button className="btn btn-ghost" onClick={probe} disabled={test === 'loading'}>
            {test === 'loading' ? <Spinner size={16} /> : <PlugZap size={16} />} Probar conexión
          </button>
          <button className="btn btn-primary" onClick={save}><Save size={16} /> Guardar</button>
          {stored !== null && <button className="btn btn-ghost" onClick={reset}><RotateCcw size={16} /> Restablecer</button>}
        </div>
        {test && test !== 'loading' && (
          <div className={`note ${test.ok ? 'note-ok' : 'note-err'}`}>
            {test.ok ? <CheckCircle2 size={16} /> : <XCircle size={16} />}
            <div>
              <strong>{test.ok ? 'Conexión correcta' : 'No responde'}</strong>
              {test.ok ? <HealthInfo h={test.health} /> : <p>{test.error}</p>}
            </div>
          </div>
        )}
      </section>

      <section className="card">
        <h2 className="panel-title">
          <span className={`dot-state ${conn.state === 'online' ? 'on' : 'off'}`} />
          {conn.state === 'online' ? 'Conectado' : 'Desconectado (modo demostración)'}
        </h2>
        {conn.health ? <HealthInfo h={conn.health} /> : <p className="muted">Arranca el servidor local para ver el modelo de transcripción, el dispositivo y la IA disponibles.</p>}
        <button className="btn btn-ghost btn-sm" onClick={recheck}><RotateCcw size={14} /> Volver a comprobar</button>
      </section>

      <section className="card">
        <h2 className="panel-title"><Terminal size={18} /> Cómo iniciar el servidor local</h2>
        <ol className="help-list">
          <li>Abre la carpeta de ClipForge en tu ordenador.</li>
          <li>Haz doble clic en <code>iniciar.bat</code> y deja abierta la ventana negra.</li>
          <li>Cuando ponga que el servidor está en marcha, abre <code>{DEFAULT_SERVER}</code> o recarga esta página.</li>
        </ol>
        <p className="muted small">
          Si usas ClipForge desde GitHub Pages, la página se conecta a tu ordenador en <code>{DEFAULT_SERVER}</code>.
          Tus vídeos nunca salen de tu equipo.
        </p>
      </section>
    </div>
  );
}
