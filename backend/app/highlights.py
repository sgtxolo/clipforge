"""Detección de momentos destacados para GAMEPLAY (y vídeos de acción).

No depende de que alguien hable: mide el vídeo y el audio de verdad.
  - Audio: picos de volumen sobre el nivel normal (gritos, risas, explosiones).
  - Imagen: cambios visuales bruscos (disparos, muertes, pantallas de kill, cortes).
  - Voz: palabras de reacción («no puede ser», «jajaja», «me ha matado»…).
Combina las tres curvas, busca los picos y recorta cada uno con su antes y su después.

Límite honesto: NO reconoce qué juego es ni lee el marcador. «Posible muerte/kill»
es una suposición a partir de señales (pico + palabras), no una certeza.
"""
from __future__ import annotations

import subprocess
import wave
from collections import Counter

import numpy as np

from . import media
from .select_clips import DURATIONS, norm, strip_accents

STEP = 0.5  # segundos por punto de la curva
VIDEO_FPS = 4

LAUGH = ("jaja", "jeje", "jiji", "ajaj", "hahah", "haha", "lol", "xd")
KILL = {"muerto", "muerta", "muerte", "mate", "mato", "mataron", "matado", "matar", "kill", "kills",
        "dead", "died", "clutch", "ace", "headshot", "eliminado", "eliminada", "caer", "cayo", "baja",
        "quitado", "tumbado", "reventado", "destrozado", "pentakill", "killed", "dies", "win", "ganamos"}
SHOCK = {"no puede ser", "que", "wow", "madre", "dios", "increible", "locura", "loco", "brutal", "mira",
         "cuidado", "corre", "ayuda", "nooo", "noo", "socorro", "vamos", "vamoo", "gg", "joder", "hostia",
         "omg", "bro", "wtf", "what", "no way", "oh", "ostras", "puta", "mierda", "aaa", "aah", "ahh"}


def _audio_curve(wav_path: str) -> tuple[np.ndarray, np.ndarray]:
    """(nivel en dB por punto, pico absoluto por punto)."""
    with wave.open(wav_path, "rb") as w:
        sr = w.getframerate()
        raw = w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    n = int(sr * STEP)
    m = len(x) // n
    if m == 0:
        return np.zeros(1), np.zeros(1)
    blocks = x[: m * n].reshape(m, n)
    rms = np.sqrt((blocks ** 2).mean(axis=1) + 1e-10)
    peak = np.abs(blocks).max(axis=1)
    return 20 * np.log10(rms + 1e-6), peak


def detect_region(src: str, start: float, end: float) -> tuple[float, float, float, float] | None:
    """Zona del fotograma donde de verdad pasa algo (x, y, w, h normalizados).

    Muchos directos/gameplays llevan paneles fijos (logo, cámara, chat). Se miden ~60 fotogramas
    repartidos por el vídeo y se queda con el bloque que más cambia. None = todo el fotograma."""
    w, h = 160, 96
    n = 60
    cmd = [media.which("ffmpeg"), "-v", "error", "-ss", str(start), "-t", str(end - start), "-i", src, "-an",
           "-vf", f"fps={n}/{max(1.0, end - start)},scale={w}:{h},format=gray", "-frames:v", str(n),
           "-f", "rawvideo", "-"]
    r = subprocess.run(cmd, capture_output=True, creationflags=media.NO_WINDOW)
    arr = np.frombuffer(r.stdout, dtype=np.uint8)
    k = len(arr) // (w * h)
    if k < 12:
        return None
    sd = arr[: k * w * h].reshape(k, h, w).astype(np.float32).std(axis=0)

    def longest(profile: np.ndarray) -> tuple[int, int]:
        on = profile > 0.55 * np.percentile(profile, 90)
        best, cur, s0 = (0, 0), 0, 0
        for i, v in enumerate(list(on) + [False]):
            if v and cur == 0:
                s0 = i
            cur = cur + 1 if v else 0
            if not v and i > 0 and on[i - 1] and (i - s0) > best[1] - best[0]:
                best = (s0, i)
        return best

    y0, y1 = longest(np.convolve(sd.mean(axis=1), np.ones(3) / 3, mode="same"))
    x0, x1 = longest(np.convolve(sd[y0:y1].mean(axis=0), np.ones(3) / 3, mode="same"))
    if y1 <= y0 or x1 <= x0:
        return None
    reg = (x0 / w, y0 / h, (x1 - x0) / w, (y1 - y0) / h)
    if reg[2] * reg[3] > 0.85 or reg[2] < 0.3 or reg[3] < 0.2:  # casi todo el cuadro: no recortar
        return None
    # margen mínimo para no cortar justo al borde
    x, y = max(0, reg[0] - 0.005), max(0, reg[1] - 0.005)
    return (round(x, 4), round(y, 4), round(min(1 - x, reg[2] + 0.01), 4), round(min(1 - y, reg[3] + 0.01), 4))


def _motion_curve(src: str, start: float, end: float, total_bins: int, on_progress=None,
                  region=None) -> np.ndarray:
    """Diferencia media entre fotogramas (64x36, gris) a 4 fps, agregada por punto de la curva."""
    w, h = 64, 36
    crop = (f"crop=iw*{region[2]}:ih*{region[3]}:iw*{region[0]}:ih*{region[1]}," if region else "")
    cmd = [media.which("ffmpeg"), "-v", "error", "-ss", str(start), "-t", str(end - start), "-i", src,
           "-an", "-vf", f"{crop}fps={VIDEO_FPS},scale={w}:{h},format=gray", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=media.NO_WINDOW)
    size = w * h
    prev = None
    diffs: list[float] = []
    expected = max(1, int((end - start) * VIDEO_FPS))
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            f = np.frombuffer(buf, dtype=np.uint8).astype(np.float32)
            diffs.append(0.0 if prev is None else float(np.abs(f - prev).mean()))
            prev = f
            if on_progress and len(diffs) % 400 == 0:
                on_progress(min(1.0, len(diffs) / expected))
    finally:
        p.stdout.close()
        p.kill()
        p.wait()
    per = int(VIDEO_FPS * STEP)
    arr = np.array(diffs or [0.0], dtype=np.float32)
    m = max(1, len(arr) // per)
    out = arr[: m * per].reshape(m, per).max(axis=1) if len(arr) >= per else arr[:1]
    res = np.zeros(total_bins, dtype=np.float32)
    res[: min(total_bins, len(out))] = out[:total_bins]
    return res


def _z(x: np.ndarray, win: int = 120) -> np.ndarray:
    """Z-score robusto contra el nivel local (ventana ~60 s), sólo lo positivo."""
    if len(x) < 4:
        return np.zeros_like(x)
    k = min(win, len(x))
    base = np.convolve(np.pad(x, (k // 2, k - 1 - k // 2), mode="edge"), np.ones(k) / k, mode="valid")
    d = x - base
    mad = np.median(np.abs(d - np.median(d))) * 1.4826 + 1e-6
    return np.clip(d / mad, 0, 8)


def _smooth(x: np.ndarray, k: int) -> np.ndarray:
    return np.convolve(x, np.ones(k) / k, mode="same") if len(x) >= k else x


def _word_curve(words: list[dict], t0: float, n: int) -> tuple[np.ndarray, dict[int, list[str]]]:
    c = np.zeros(n, dtype=np.float32)
    hits: dict[int, list[str]] = {}
    toks = [(strip_accents(norm(w["w"])), w) for w in words]
    for i, (t, w) in enumerate(toks):
        if not t:
            continue
        val, label = 0.0, None
        if any(t.startswith(l) for l in LAUGH):
            val, label = 3.0, t
        elif t in KILL:
            val, label = 2.5, t
        elif t in SHOCK or (i + 1 < len(toks) and f"{t} {toks[i + 1][0]}" in SHOCK):
            val, label = 1.5, t
        elif w["w"].rstrip().endswith("!"):
            val, label = 1.0, t
        if val:
            b = int((w["s"] - t0) / STEP)
            if 0 <= b < n:
                c[b] += val
                hits.setdefault(b, []).append(label)
    return c, hits


def analyze(src: str, wav: str, t0: float, t1: float, words: list[dict], on_progress=None) -> dict:
    db, peak = _audio_curve(wav)
    n = len(db)
    region = detect_region(src, t0, t1)
    motion = _motion_curve(src, t0, t1, n, on_progress, region)
    wc, hits = _word_curve(words, t0, n)
    za, zm, zw = _z(db), _z(motion), _smooth(wc, 5) * 1.0
    # Pico de audio corto (disparo, explosión, grito) vale más que un volumen alto sostenido (música)
    onset = np.clip(np.diff(db, prepend=db[0]), 0, None)
    zo = _z(onset, 60)
    e = 0.30 * za + 0.15 * zo + 0.30 * zm + 0.25 * np.clip(zw * 2.0, 0, 8)
    return {"t0": t0, "n": n, "db": db, "motion": motion, "za": za, "zm": zm, "zw": np.clip(zw * 2, 0, 8),
            "e": _smooth(e, 5), "hits": hits, "peak": peak, "region": region}


def _mmss(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def propose(an: dict, words: list[dict], settings: dict, learning: dict | None = None,
            forced: list[float] | None = None) -> list[dict]:
    t0, n, e = an["t0"], an["n"], an["e"]
    lo, hi, ideal = DURATIONS.get(settings.get("duration") or "auto", DURATIONS["auto"])
    if (settings.get("duration") or "auto") == "auto":
        lo, hi, ideal = 12, 40, 26  # los momentos de gameplay funcionan cortos
    if learning and learning.get("max_len"):
        hi = max(lo + 4, min(hi, learning["max_len"]))
    total = n * STEP
    limit = max(3, min(12, int(total / 60 / 3) + 2))  # ~1 cada 3 min: pocos y buenos
    emax = float(e.max()) if len(e) else 1.0
    thr = max(float(np.mean(e) + 1.4 * np.std(e)), 0.55 * emax, 0.5)
    work = e.copy()
    gap = int(max(ideal * 0.8, 15) / STEP)
    picks: list[int] = []
    for ft in sorted(forced or []):  # momentos confirmados (OCR): entran siempre
        b = min(n - 1, max(0, int((ft - t0) / STEP)))
        if all(abs(b - p) > gap for p in picks):
            picks.append(b)
            work[max(0, b - gap): b + gap] = -1
    limit += len(picks)
    while len(picks) < limit:
        i = int(np.argmax(work))
        if work[i] < thr:
            break
        picks.append(i)
        work[max(0, i - gap): i + gap] = -1

    kws = [strip_accents(k.strip().lower()) for k in (settings.get("keywords") or "").split(",") if k.strip()]
    out = []
    for i in picks:
        peak_t = i * STEP
        pre, post = ideal * 0.62, ideal * 0.38
        s = max(0.0, peak_t - pre)
        en = min(total, peak_t + post)
        if en - s < lo:
            s, en = max(0.0, en - lo), min(total, max(en, s + lo))
        # Ajusta a los límites de palabras para no cortar a media frase
        for w in words:
            if w["s"] - t0 < s < w["e"] - t0:
                s = max(0.0, w["s"] - t0 - 0.1)
            if w["s"] - t0 < en < w["e"] - t0:
                en = min(total, w["e"] - t0 + 0.2)
        a, b = int(s / STEP), max(int(s / STEP) + 1, int(en / STEP))
        seg_words = [w for w in words if s <= w["s"] - t0 and w["e"] - t0 <= en]
        near = slice(max(0, i - 6), min(n, i + 7))
        za, zm, zw = float(an["za"][near].max()), float(an["zm"][near].max()), float(an["zw"][near].max())
        lab = [x for b_ in range(near.start, near.stop) for x in an["hits"].get(b_, [])]
        laugh = [x for x in lab if any(x.startswith(l) for l in LAUGH)]
        killw = [x for x in lab if x in KILL]
        db_up = float(an["db"][near].max() - np.median(an["db"]))
        mot_x = float(an["motion"][near].max() / (np.mean(an["motion"]) + 1e-6))
        text = " ".join(w["w"] for w in seg_words).strip()
        # Tipo de momento (suposición a partir de señales)
        if killw and (zm > 1.5 or za > 1.5):
            kind, emoji = "Posible kill / muerte", "💀"
        elif laugh:
            kind, emoji = "Momento divertido", "😂"
        elif zm >= za and zm > 1.5:
            kind, emoji = "Acción intensa", "🔥"
        elif za > 1.5:
            kind, emoji = "Reacción fuerte", "😱"
        else:
            kind, emoji = "Momento destacado", "⚡"
        kw_hit = [k for k in kws if k in strip_accents(text.lower())]
        # La nota refleja cuánto destaca frente al mejor momento del vídeo (para que el orden signifique algo)
        rel = float(e[i]) / (emax or 1.0)
        score = int(max(0, min(99, round(45 + 50 * rel ** 2 + (5 if kw_hit else 0)))))
        sc = lambda z, m=22, b=28: int(max(0, min(100, b + m * z)))  # noqa: E731
        expl = {
            "gancho": (f"Cambio visual {mot_x:.1f}× por encima de lo normal." if zm > 0.8
                       else "Poco movimiento: el momento se apoya más en el audio."),
            "fluidez": (f"Pico de volumen +{db_up:.0f} dB sobre el nivel habitual en {_mmss(peak_t + t0)}."
                        if za > 0.8 else "El volumen no sube apenas."),
            "valor": ((f"Palabras de reacción: «{'», «'.join(dict.fromkeys(lab[:4]))}»." if lab
                       else "No se detecta voz de reacción.")),
            "tendencia": "", "aprendizaje": "",
            "tipo": f"{kind}. Detectado por señales de audio/imagen/voz; no reconoce el juego, así que puede fallar.",
        }
        title_core = ""
        if seg_words:
            tail = [w["w"] for w in seg_words if peak_t - 3 <= w["s"] - t0 <= peak_t + 4][:9]
            title_core = " ".join(tail).strip(" ,.;:¿?¡!")
        title = f"{emoji} {kind}" + (f": «{title_core}»" if title_core else f" en el minuto {_mmss(peak_t + t0)}")
        tags = [f"#{strip_accents(k).replace(' ', '')}" for k in kws][:3] + ["#gaming", "#gameplay", "#clutch"
                if killw else "#momentazo", "#shorts", "#viral"]
        out.append({
            "start": t0 + s, "end": t0 + en, "score": score,
            "scores": {"gancho": sc(zm), "fluidez": sc(za), "valor": sc(zw, 28, 22), "tendencia": 0},
            "explanations": expl, "context_note": None,
            "text": text or f"({kind}: sin voz relevante)", "words": [dict(w) for w in seg_words],
            "keywords": [w for w, _ in Counter(strip_accents(norm(x["w"])) for x in seg_words
                                               if len(x["w"]) > 4).most_common(8)],
            "title": title, "description": f"{kind} a las {_mmss(peak_t + t0)}.\n\n👉 Sígueme para más gameplay.",
            "hashtags": list(dict.fromkeys(tags))[:10], "hook_start": None, "hook_end": None,
        })
    out.sort(key=lambda c: c["score"], reverse=True)
    return out
