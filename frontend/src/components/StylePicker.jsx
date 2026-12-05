import { Ban } from 'lucide-react';

/** Visual chips that preview each subtitle style with a highlighted word. */
export default function StylePicker({ styles, value, onChange }) {
  return (
    <div className="style-grid" role="radiogroup">
      {Object.entries(styles).map(([key, label]) => (
        <button
          type="button" key={key} role="radio" aria-checked={value === key}
          className={`style-chip ${value === key ? 'on' : ''}`} onClick={() => onChange(key)}
        >
          <span className={`cap-preview cap-${key}`}>
            {key === 'ninguno' ? <Ban size={22} /> : <>esto es <mark>clave</mark></>}
          </span>
          <span className="style-name">{label}</span>
        </button>
      ))}
    </div>
  );
}
