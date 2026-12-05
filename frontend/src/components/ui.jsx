import { Loader2 } from 'lucide-react';
import { mediaUrl } from '../api.js';
import { scoreTone, fmtTime } from '../util.js';

/** Original mark: a play triangle sliced by a spark cut. */
export function Logo({ size = 34, withText = true }) {
  return (
    <span className="logo">
      <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
        <rect width="64" height="64" rx="16" fill="var(--accent)" />
        <path d="M22 16 L50 32 L22 48 Z" fill="var(--bg)" />
        <path d="M14 44 L50 20" stroke="var(--accent)" strokeWidth="5" strokeLinecap="round" />
        <circle cx="50" cy="14" r="4" fill="var(--bg)" />
      </svg>
      {withText && <span className="logo-text">Clip<b>Forge</b></span>}
    </span>
  );
}

export function ScoreBadge({ score, size = 'md' }) {
  const s = Math.round(score ?? 0);
  return (
    <span className={`score score-${scoreTone(s)} score-${size}`} title={`Puntuación ${s} de 100`}>
      <b>{s}</b>
      {size !== 'sm' && <small>/100</small>}
    </span>
  );
}

export const Spinner = ({ size = 18 }) => <Loader2 className="spin" size={size} />;

export function ProgressBar({ value, label }) {
  const pct = Math.round(Math.max(0, Math.min(1, value || 0)) * 100);
  return (
    <div className="progress" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
      <div className="progress-track"><div className="progress-fill" style={{ width: `${pct}%` }} /></div>
      <span className="progress-pct">{label ?? `${pct}%`}</span>
    </div>
  );
}

/** Generic chip group. items: [[value, label, icon?]] */
export function Chips({ items, value, onChange, className = '' }) {
  return (
    <div className={`chips ${className}`} role="radiogroup">
      {items.map(([v, label, Icon]) => (
        <button
          type="button" key={v} role="radio" aria-checked={value === v}
          className={`chip ${value === v ? 'on' : ''}`} onClick={() => onChange(v)}
        >
          {Icon && <Icon size={16} />} {label}
        </button>
      ))}
    </div>
  );
}

/** 9:16 thumbnail: preview export thumb, demo gradient or placeholder. */
export function Thumb({ clip, children }) {
  const pv = clip.exports?.preview || Object.values(clip.exports || {})[0];
  const src = pv?.thumb ? mediaUrl(pv.thumb) : null;
  return (
    <div className="thumb" style={!src && clip.demo_gradient ? { background: clip.demo_gradient } : undefined}>
      {src ? (
        <img src={src} alt="" loading="lazy" />
      ) : clip.demo_gradient ? (
        <span className="thumb-caption">{clip.title.split(' ').slice(0, 4).join(' ')}</span>
      ) : (
        <span className="thumb-empty">Sin vista previa — expórtalo</span>
      )}
      {children}
    </div>
  );
}

export const Duration = ({ s }) => <span className="dur">{fmtTime(s)}</span>;

export function Empty({ icon: Icon, title, children }) {
  return (
    <div className="empty">
      {Icon && <div className="empty-icon"><Icon size={28} /></div>}
      <h3>{title}</h3>
      <div className="muted">{children}</div>
    </div>
  );
}
