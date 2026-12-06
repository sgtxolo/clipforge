// Misma lógica que backend/app/editor.py, para que la vista previa coincida con lo que se exportará.

export function pieces(ed) {
  let cur = ed.start;
  const kept = [];
  [...ed.cuts].sort((a, b) => a[0] - b[0]).forEach(([cs, ce]) => {
    if (ce <= cur || cs >= ed.end) return;
    if (cs > cur) kept.push([cur, Math.min(cs, ed.end)]);
    cur = Math.max(cur, ce);
  });
  if (cur < ed.end) kept.push([cur, ed.end]);
  const out = [];
  kept.forEach(([s, e]) => {
    const pts = [...new Set([s, e, ...ed.slowmo.flatMap((m) => [m.s, m.e]).filter((p) => p > s && p < e)])].sort((a, b) => a - b);
    for (let i = 0; i < pts.length - 1; i += 1) {
      const a = pts[i], b = pts[i + 1];
      if (b - a < 0.05) continue;
      const mid = (a + b) / 2;
      const sm = ed.slowmo.find((m) => m.s <= mid && mid <= m.e);
      out.push([a, b, (sm ? sm.speed : 1) * ed.speed]);
    }
  });
  return out;
}

export const outDuration = (ed) => pieces(ed).reduce((t, [a, b, sp]) => t + (b - a) / sp, 0);

/** Segundo del vídeo original -> segundo del clip editado (null si está cortado). */
export function srcToOut(ed, t) {
  let off = 0;
  for (const [a, b, sp] of pieces(ed)) {
    if (t >= a && t <= b) return off + (t - a) / sp;
    off += (b - a) / sp;
  }
  return null;
}

/** Segundo del clip editado -> segundo del original. */
export function outToSrc(ed, t) {
  let off = 0;
  const ps = pieces(ed);
  for (const [a, b, sp] of ps) {
    const d = (b - a) / sp;
    if (t <= off + d) return a + (t - off) * sp;
    off += d;
  }
  return ps.length ? ps[ps.length - 1][1] : ed.start;
}

/** Palabras del original -> línea de tiempo del clip editado. */
export function remapWords(words, ed) {
  const out = [];
  let off = 0;
  pieces(ed).forEach(([a, b, sp]) => {
    words.forEach((w) => {
      if (w.s >= a - 0.05 && w.e <= b + 0.05) {
        out.push({ ...w, s: off + (w.s - a) / sp, e: off + (Math.min(w.e, b) - a) / sp });
      }
    });
    off += (b - a) / sp;
  });
  return out;
}

/** Agrupa palabras en líneas de subtítulo (≤ 5 palabras o frase terminada). */
export function lines(words) {
  const out = [];
  let cur = [];
  words.forEach((w) => {
    cur.push(w);
    if (cur.length >= 5 || /[.?!]$/.test(w.w)) { out.push(cur); cur = []; }
  });
  if (cur.length) out.push(cur);
  return out;
}

/** Sustituye el texto de una línea repartiendo los tiempos entre las palabras nuevas. */
export function setLineText(words, lineIdx, text) {
  const ls = lines(words);
  const ln = ls[lineIdx];
  const toks = text.trim().split(/\s+/).filter(Boolean);
  const s = ln[0].s, e = ln[ln.length - 1].e;
  const step = (e - s) / Math.max(1, toks.length);
  const repl = toks.map((w, i) => ({ w, s: s + i * step, e: s + (i + 1) * step, p: 1 }));
  const flat = ls.flatMap((l, i) => (i === lineIdx ? repl : l));
  return flat;
}

export const fmt = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}.${Math.floor((t % 1) * 10)}`;
