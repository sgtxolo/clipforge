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

function CredForm({ p, view, onSaved }) {
  const { notify, toast } = useApp();
  const [id, setId] = useState(view?.client_id || '');
  const [secret, setSecret] = useState('');
  const [privacy, setPrivacy] = useState(view?.privacy || '');
  const opts = p === 'youtube' ? ['private', 'unlisted', 'public'] : ['SELF_ONLY', 'FOLLOWER_OF_CREATOR', 'MUTUAL_FOLLOW_FRIENDS', 'PUBLIC_TO_EVERYONE'];
  const save = async () => {
    try {
      await api.saveCredentials({ platform: p, client_id: id.trim(), client_secret: secret.trim() || undefined, privacy: privacy || undefined });
      setSecret(''); toast('Credenciales guardadas', 'ok'); onSaved();
    } catch (e) { notify(e); }
  };
  return (
    <details className="cred">
      <summary>{p === 'youtube' ? 'Credenciales de Google (YouTube)' : 'Credenciales de TikTok'}</summary>
      <label className="field-label">{p === 'youtube' ? 'ID de cliente' : 'Client key'}</label>
      <input className="input" value={id} onChange={(e) => setId(e.target.value)} spellCheck={false} />
      <label className="field-label">{p === 'youtube' ? 'Secreto de cliente' : 'Client secret'}</label>
      <input className="input" type="password" value={secret} onChange={(e) => setSecret(e.target.value)}
        placeholder={view?.has_secret ? 'Guardado (vacío = no cambiar)' : ''} autoComplete="off" />
      <label className="field-label">Visibilidad al subir</label>
      <select className="input" value={privacy} onChange={(e) => setPrivacy(e.target.value)}>
        <option value="">Por defecto</option>
        {opts.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
      <label className="field-label">URL de redirección (cópiala en la consola del proveedor)</label>
      <div className="row">
        <input className="input" readOnly value={view?.redirect || ''} />
        <button className="btn btn-ghost btn-sm" onClick={() => { navigator.clipboard?.writeText(view?.redirect || ''); toast('Copiada', 'ok'); }}>Copiar</button>
      </div>
      <button className="btn btn-primary btn-sm" onClick={save}><Save size={14} /> Guardar credenciales</button>
    </details>
  );
}

function Accounts() {
  const { conn, notify, toast } = useApp();
  const [st, setSt] = useState(null);
  const [cr, setCr] = useState(null);
  const load = () => {
    api.connections().then(setSt).catch(() => setSt(null));
    api.credentials().then(setCr).catch(() => setCr(null));
  };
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
            <span className="muted small">{st[p].connected ? 'Conectado' : st[p].configured ? 'Listo para conectar' : 'Faltan las credenciales: rellénalas abajo'}</span>
            <span className="muted small">Visibilidad al subir: {st[p].privacy}</span></div>
          {st[p].connected
            ? <button className="btn btn-ghost btn-sm" onClick={() => off(p)}>Desconectar</button>
            : <button className="btn btn-primary btn-sm" disabled={!st[p].configured} onClick={() => connect(p)}>Conectar</button>}
        </div>
      ))}
      {cr && ['youtube', 'tiktok'].map((p) => <CredForm key={p + (cr[p]?.client_id || '')} p={p} view={cr[p]} onSaved={load} />)}
      <ol className="help-list">
        <li><strong>YouTube:</strong> crea un proyecto en Google Cloud, activa «YouTube Data API v3» y crea credenciales OAuth (aplicación web) con la redirección <code>http://127.0.0.1:8000/api/auth/youtube/callback</code>. Pega el ID y el secreto en el formulario de arriba. Hasta que Google verifique la app, los vídeos subidos por API quedan en privado.</li>
        <li><strong>TikTok:</strong> crea una app en developers.tiktok.com con «Content Posting API» y la redirección <code>http://127.0.0.1:8000/api/auth/tiktok/callback</code>. Pega la client key y el secreto en el formulario de arriba. Hasta que TikTok audite la app, solo permite publicar en privado.</li>
        <li>Las credenciales se guardan solo en este equipo (carpeta de datos), no en el código. No hace falta reiniciar.</li>
      </ol>
    </section>
  );
}

function AiKey() {
  const { conn, notify, toast } = useApp();
  const [v, setV] = useState(null);
  const [key, setKey] = useState('');
  const load = () => api.ai().then(setV).catch(() => setV(null));
  useEffect(() => { if (conn.state === 'online') load(); }, [conn.state]); // eslint-disable-line
  if (conn.state !== 'online' || !v) return null;
  const [px, setPx] = useState('');
  const save = async () => {
    try { await api.saveAi({ api_key: key.trim() || undefined, pexels_key: px.trim() || undefined }); setKey(''); setPx(''); toast('Clave guardada', 'ok'); load(); } catch (e) { notify(e); }
  };
  return (
    <section className="card">
      <h2 className="panel-title">Claude (revisión de jugadas)</h2>
      <p className="muted small">{v.has_key ? 'Clave guardada.' : 'Sin clave.'} Modelo: {v.model}. La clave se guarda solo en este equipo y se usa únicamente al marcar «Revisar con Claude» en Crear. Se envían a Anthropic fotogramas pequeños y la transcripción de los candidatos, no el vídeo entero.</p>
      <input className="input" type="password" value={key} onChange={(e) => setKey(e.target.value)} placeholder="Clave de la API de Anthropic (sk-ant-…)" autoComplete="off" />
      <label className="field-label">Clave de Pexels para el B-roll (gratuita en pexels.com/api){v.has_pexels ? ' · guardada' : ''}</label>
      <input className="input" type="password" value={px} onChange={(e) => setPx(e.target.value)} placeholder="Clave de Pexels" autoComplete="off" />
      <button className="btn btn-primary btn-sm" onClick={save} disabled={!key.trim() && !px.trim()}><Save size={14} /> Guardar</button>
    </section>
  );
}

function Watch() {
  const { conn, notify, toast } = useApp();
  const [w, setW] = useState(null);
  const load = () => api.watch().then(setW).catch(() => setW(null));
  useEffect(() => { if (conn.state === 'online') load(); }, [conn.state]); // eslint-disable-line
  if (conn.state !== 'online' || !w) return null;
  const set = async (body) => {
    try { setW(await api.saveWatch({ on: w.on, recipe: w.recipe, ...body })); toast('Guardado', 'ok'); } catch (e) { notify(e); }
  };
  return (
    <section className="card">
      <h2 className="panel-title">Carpeta vigilada</h2>
      <p className="muted small">Si la activas, cada vídeo que copies a esta carpeta se analiza solo con la receta elegida (sin pulsar nada). Solo mira esta carpeta. Los resultados aparecen en Resultados.</p>
      <p className="small"><code>{w.folder}</code></p>
      <label className="check" style={{ display: 'flex', gap: 8, margin: '8px 0' }}>
        <input type="checkbox" checked={w.on} onChange={(e) => set({ on: e.target.checked })} />
        <span>Analizar automáticamente lo que llegue a la carpeta</span>
      </label>
      <select className="input" value={w.recipe} onChange={(e) => set({ recipe: e.target.value })}>
        <option value="juegos">Transmisiones de juegos (Fortnite)</option>
        <option value="largo">Cortar vídeo largo</option>
        <option value="hablado">Vídeos hablados</option>
        <option value="subtitulos">Solo subtítulos</option>
      </select>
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
      <AiKey />
      <Watch />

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
