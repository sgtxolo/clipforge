import { useCallback, useEffect, useRef, useState } from 'react';
import { HashRouter, Link, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { BarChart3, CalendarDays, Scissors, Settings as SettingsIcon, Sparkles, WifiOff, RefreshCw } from 'lucide-react';
import { api, setDemoMode } from './api.js';
import * as demo from './demo.js';
import { Logo, Spinner } from './components/ui.jsx';
import Create from './pages/Create.jsx';
import Project from './pages/Project.jsx';
import Insights from './pages/Insights.jsx';
import Settings from './pages/Settings.jsx';
import Editor from './pages/Editor.jsx';
import Calendar from './pages/Calendar.jsx';
import { AppCtx } from './context.js';

const NAV = [
  { to: '/', label: 'Crear', icon: Sparkles, match: (p) => p === '/' || p.startsWith('/proyecto') },
  { to: '/resultados', label: 'Resultados', icon: BarChart3 },
  { to: '/editor', label: 'Editor', icon: Scissors },
  { to: '/calendario', label: 'Calendario', icon: CalendarDays, alert: true },
  { to: '/ajustes', label: 'Ajustes', icon: SettingsIcon },
];

function NavItems({ className, alerts }) {
  const { pathname } = useLocation();
  return NAV.map(({ to, label, icon: Icon, soon, match, alert }) => {
    const active = match ? match(pathname) : pathname.startsWith(to);
    return (
      <Link key={to} to={to} className={`${className} ${active ? 'active' : ''}`}>
        <Icon size={20} />
        <span>{label}</span>
        {soon && <em className="soon-dot" title="Próximamente">Pronto</em>}
        {alert && alerts > 0 && <em className="alert-dot" title="Publicaciones con error">{alerts}</em>}
      </Link>
    );
  });
}

function StatusPill({ conn }) {
  const on = conn.state === 'online';
  return (
    <Link to="/ajustes" className={`status-pill ${on ? 'on' : 'off'}`}>
      <i />{on ? 'Servidor conectado' : conn.state === 'checking' ? 'Conectando…' : 'Modo demostración'}
    </Link>
  );
}

export default function App() {
  const [conn, setConn] = useState({ state: 'checking', health: null });
  const [options, setOptions] = useState(demo.options);
  const [toasts, setToasts] = useState([]);
  const tid = useRef(0);
  const [alerts, setAlerts] = useState(0);

  const toast = useCallback((msg, tone = 'info') => {
    const id = ++tid.current;
    setToasts((t) => [...t, { id, msg, tone }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3500);
  }, []);
  const notify = useCallback((err) => toast(err?.message || String(err), err?.demo ? 'info' : 'error'), [toast]);

  const check = useCallback(async () => {
    try {
      const health = await api.health();
      setDemoMode(false);
      setConn({ state: 'online', health });
      try { setOptions({ ...demo.options, ...(await api.options()) }); } catch { /* keep defaults */ }
    } catch {
      setDemoMode(true);
      setOptions(demo.options);
      setConn({ state: 'demo', health: null });
    }
  }, []);

  const refreshAlerts = useCallback(() => { api.alerts().then((a) => setAlerts(a.length)).catch(() => {}); }, []);
  useEffect(() => { check(); }, [check]);
  useEffect(() => {
    if (conn.state !== 'online') { setAlerts(0); return undefined; }
    refreshAlerts();
    const i = setInterval(refreshAlerts, 30000);
    return () => clearInterval(i);
  }, [conn.state, refreshAlerts]);
  useEffect(() => {
    if (conn.state !== 'demo') return undefined;
    const t = setInterval(check, 20000);
    return () => clearInterval(t);
  }, [conn.state, check]);

  const ctx = { conn, demo: conn.state === 'demo', options, toast, notify, recheck: check, refreshAlerts };

  return (
    <AppCtx.Provider value={ctx}>
      <HashRouter>
        <div className="shell">
          <aside className="sidebar">
            <Link to="/" className="brand"><Logo /></Link>
            <nav className="side-nav"><NavItems className="side-link" alerts={alerts} /></nav>
            <StatusPill conn={conn} />
          </aside>

          <div className="main-col">
            <header className="mobile-top">
              <Link to="/"><Logo size={30} /></Link>
              <StatusPill conn={conn} />
            </header>
            {conn.state === 'demo' && (
              <div className="banner">
                <WifiOff size={18} />
                <span>Servidor local desconectado — mostrando modo demostración</span>
                <button className="btn btn-ghost btn-sm" onClick={check}><RefreshCw size={14} /> Reintentar</button>
              </div>
            )}
            <main className="content" key={conn.state}>
              {conn.state === 'checking' ? (
                <div className="center-load"><Spinner size={28} /><p className="muted">Buscando el servidor local…</p></div>
              ) : (
                <Routes>
                  <Route path="/" element={<Create />} />
                  <Route path="/proyecto/:id" element={<Project />} />
                  <Route path="/proyecto/:id/clip/:clipId" element={<Project />} />
                  <Route path="/resultados" element={<Insights />} />
                  <Route path="/ajustes" element={<Settings />} />
                  <Route path="/editor" element={<Editor />} />
                  <Route path="/editor/:clipId" element={<Editor />} />
                  <Route path="/calendario" element={<Calendar />} />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              )}
            </main>
          </div>

          <nav className="tabbar"><NavItems className="tab" alerts={alerts} /></nav>

          <div className="toasts" aria-live="polite">
            {toasts.map((t) => <div key={t.id} className={`toast toast-${t.tone}`}>{t.msg}</div>)}
          </div>
        </div>
      </HashRouter>
    </AppCtx.Provider>
  );
}
