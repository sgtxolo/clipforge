import { useEffect, useState } from 'react';
import { Server, PlugZap, Save, RotateCcw, CheckCircle2, XCircle, Terminal, Share2 } from 'lucide-react';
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

function Accounts() {
  const { conn, notify, toast } = useApp();
  const [st, setSt] = useState(null);
  const load = () => api.connections().then(setSt).catch(() => setSt(null));
  useEffect(() => { if (conn.state === 'online') load(); }, [conn.state]); // eslint-disable-line
  if (conn.state !== 'online') return null;
  const connect = (p) => { window.open(`${getApiBase()}/api/auth/${p}/start`, '_blank'); toast('Termina el permiso en la pestaña nueva y vuelve aquí', 'ok'); };
  const off = async (p) => { try { await api.disconnect(p); load(); } catch (e) { notify(e); } };
  return (
    <section className="card">
      <h2 className="panel-title"><Share2 size={18} /> Cuentas para publicar</h2>
      <p className="muted small">ClipForge solo usa las APIs oficiales y nunca publica sin tu aprobación en el calendario.</p>
      {st && ['youtube', 'tiktok'].map((p) => (
        <div key={p} className="acct">
          <div><strong>{st[p].label}</strong>
            <span className="muted small">{st[p].connected ? 'Conectado' : st[p].configured ? 'Listo para conectar' : 'Faltan las claves en el archivo .env'}</span>
            <span className="muted small">Visibilidad al subir: {st[p].privacy}</span></div>
          {st[p].connected
            ? <button className="btn btn-ghost btn-sm" onClick={() => off(p)}>Desconectar</button>
            : <button className="btn btn-primary btn-sm" disabled={!st[p].configured} onClick={() => connect(p)}>Conectar</button>}
        </div>
      ))}
      <ol className="help-list">
        <li><strong>YouTube:</strong> crea un proyecto en Google Cloud, activa «YouTube Data API v3» y crea credenciales OAuth (aplicación web) con la redirección <code>http://127.0.0.1:8000/api/auth/youtube/callback</code>. Pon <code>GOOGLE_CLIENT_ID</code> y <code>GOOGLE_CLIENT_SECRET</code> en <code>.env</code>. Hasta que Google verifique la app, los vídeos subidos por API quedan en privado.</li>
        <li><strong>TikTok:</strong> crea una app en developers.tiktok.com con «Content Posting API» y la redirección <code>http://127.0.0.1:8000/api/auth/tiktok/callback</code>. Pon <code>TIKTOK_CLIENT_KEY</code> y <code>TIKTOK_CLIENT_SECRET</code> en <code>.env</code>. Hasta que TikTok audite la app, solo permite publicar en privado.</li>
        <li>Reinicia ClipForge después de editar <code>.env</code>.</li>
      </ol>
    </section>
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

      <Accounts />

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
