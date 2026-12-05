import { useEffect, useState } from 'react';
import { BarChart3, GraduationCap, TrendingUp } from 'lucide-react';
import { api } from '../api.js';
import { useApp } from '../context.js';
import { Empty, Spinner } from '../components/ui.jsx';
import { fmtCompact, fmtNum, scoreTone } from '../util.js';

function interpret(r, n) {
  if (r === null || r === undefined || isNaN(r)) {
    return { label: 'Sin datos suficientes', text: `Necesitas visitas en al menos 3 clips para calcularla (ahora tienes ${n}).` };
  }
  const a = Math.abs(r);
  if (r >= 0.5) return { label: 'Relación fuerte', text: 'Las puntuaciones aciertan: los clips mejor puntuados suelen conseguir bastantes más visitas.' };
  if (r >= 0.2) return { label: 'Relación moderada', text: 'Hay pista: los clips con más nota tienden a ir algo mejor, aunque con excepciones.' };
  if (a < 0.2) return { label: 'Sin relación clara', text: 'Por ahora la puntuación no predice tus visitas. Sigue anotando datos y descartando con motivo.' };
  return { label: 'Relación inversa', text: 'Curioso: tus clips con menos nota están funcionando mejor. Revisa qué tienen en común.' };
}

function Scatter({ points }) {
  const W = 640, H = 340, L = 56, R = 16, T = 16, B = 40;
  const logs = points.map((p) => Math.log10(Math.max(1, p.views)));
  let lo = Math.floor(Math.min(...logs)), hi = Math.ceil(Math.max(...logs));
  if (hi <= lo) hi = lo + 1;
  const x = (s) => L + (Math.max(0, Math.min(100, s)) / 100) * (W - L - R);
  const y = (v) => T + (1 - (Math.log10(Math.max(1, v)) - lo) / (hi - lo)) * (H - T - B);
  const yTicks = Array.from({ length: hi - lo + 1 }, (_, i) => 10 ** (lo + i));

  return (
    <svg className="scatter" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Puntuación frente a visitas">
      {[0, 20, 40, 60, 80, 100].map((s) => (
        <g key={s}>
          <line x1={x(s)} x2={x(s)} y1={T} y2={H - B} className="grid" />
          <text x={x(s)} y={H - B + 18} textAnchor="middle" className="axis">{s}</text>
        </g>
      ))}
      {yTicks.map((v) => (
        <g key={v}>
          <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="grid" />
          <text x={L - 8} y={y(v) + 4} textAnchor="end" className="axis">{fmtCompact(v)}</text>
        </g>
      ))}
      <text x={(L + W - R) / 2} y={H - 4} textAnchor="middle" className="axis-title">Puntuación</text>
      <text x={14} y={(T + H - B) / 2} textAnchor="middle" className="axis-title" transform={`rotate(-90 14 ${(T + H - B) / 2})`}>Visitas (escala log)</text>
      {points.map((p) => (
        <circle key={p.id} cx={x(p.score)} cy={y(p.views)} r={7} className={`dot tone-${scoreTone(p.score)}`}>
          <title>{`${p.title}\nPuntuación ${Math.round(p.score)} · ${fmtNum(p.views)} visitas`}</title>
        </circle>
      ))}
    </svg>
  );
}

export default function Insights() {
  const { notify, options } = useApp();
  const [data, setData] = useState(null);
  useEffect(() => { api.insights().then(setData).catch((e) => { notify(e); setData({ points: [], discards: {} }); }); }, [notify]);

  if (!data) return <div className="center-load"><Spinner size={28} /></div>;
  const points = data.points || [];
  const discards = Object.entries(data.discards || {}).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]);
  const totalDisc = discards.reduce((a, [, n]) => a + n, 0);
  const maxDisc = Math.max(1, ...discards.map(([, n]) => n));
  const info = interpret(data.correlation, points.length);
  const reasons = options.discard_reasons || {};

  return (
    <div className="page">
      <h1 className="page-title">Resultados</h1>
      <p className="muted">Comprueba si las puntuaciones de ClipForge aciertan con las visitas reales de tus clips.</p>

      {points.length === 0 ? (
        <Empty icon={TrendingUp} title="Todavía no hay visitas registradas">
          Abre cualquier clip publicado y, en «Rendimiento real», apunta la plataforma, las visitas y la fecha.
          Con unos pocos datos verás aquí si la puntuación predice el éxito.
        </Empty>
      ) : (
        <div className="insights-grid">
          <div className="card">
            <h2 className="panel-title"><BarChart3 size={18} /> Puntuación frente a visitas</h2>
            <Scatter points={points} />
            <div className="legend">
              <span><i className="tone-hi" /> 80+</span><span><i className="tone-mid" /> 60–79</span><span><i className="tone-lo" /> &lt;60</span>
            </div>
          </div>
          <div className="card corr-card">
            <span className="muted small">Correlación</span>
            <div className="corr-value">{data.correlation == null ? '—' : data.correlation.toFixed(2).replace('.', ',')}</div>
            <strong>{info.label}</strong>
            <p className="muted">{info.text}</p>
            <span className="muted small">{points.length} clips con visitas</span>
          </div>
        </div>
      )}

      <section className="card discards-card">
        <h2 className="panel-title"><GraduationCap size={18} /> Así aprende ClipForge de tus descartes</h2>
        {discards.length === 0 ? (
          <p className="muted">Cuando descartes clips indicando el motivo, ClipForge ajustará sus puntuaciones para evitar esos fallos.</p>
        ) : (
          <>
            <p className="muted small">{totalDisc} descartes. Los motivos más repetidos pesan más al puntuar nuevos clips.</p>
            <div className="hbars">
              {discards.map(([k, n]) => (
                <div className="hbar" key={k}>
                  <span className="hbar-label">{reasons[k] || k}</span>
                  <div className="hbar-track"><div className="hbar-fill" style={{ width: `${(n / maxDisc) * 100}%` }} /></div>
                  <span className="hbar-val">{n} <small className="muted">· {Math.round((n / totalDisc) * 100)}%</small></span>
                </div>
              ))}
            </div>
          </>
        )}
      </section>
    </div>
  );
}
