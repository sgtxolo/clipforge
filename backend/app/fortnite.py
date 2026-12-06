"""Eventos de Fortnite leídos de la pantalla con OCR (gratis, en local).

Fortnite avisa de lo importante con texto: «Eliminaste a …», «Derribaste a …», «Victoria Magistral»,
«Has sido eliminado por …». Se muestrea el vídeo (1 fotograma cada 2 s por defecto), se lee el texto
de la zona de juego y se buscan esas frases. Un evento de eliminación vale mucho más que un pico de ruido.

Límite honesto: depende de que el HUD esté en español o inglés y de que el texto se vea nítido
(la compresión fuerte o los vídeos muy pequeños lo estropean). Si no lee texto, el análisis sigue
funcionando con audio + imagen + voz como en el modo gameplay normal.
"""
from __future__ import annotations

import re
import subprocess
import unicodedata

import numpy as np

from . import media

_ocr = None
SAMPLE_EVERY = 1.0   # segundos entre fotogramas leídos
W = 640              # ancho al que se reduce el fotograma para leerlo (más ancho = más lento)

# (tipo, patrón ya sin tildes, en mayúsculas). Se busca como subcadena del texto leído.
PATTERNS = [
    ("victoria", r"VICTORIA|VICTORY ROYALE|#1\b|MAGISTRAL"),
    ("muerte", r"HAS SIDO ELIMINAD|ELIMINADO POR|ELIMINADA POR|FUISTE ELIMINAD|YOU WERE ELIMINATED|ELIMINATED BY|HAS CAIDO"),
    ("kill", r"ELIMINASTE|HAS ELIMINADO|YOU ELIMINATED|ELIMINATED\b|ELIMINACION|ELIMINACIONES \+|"
             r"DERRIBASTE|HAS DERRIBADO|KNOCKED|ELIMINADO A\b"),
    ("lobby", r"ESPERANDO A JUGADORES|WAITING FOR PLAYERS|PREPARANDO|COMIENZA EN|STARTING IN"),
]
LABEL = {"kill": "Eliminación", "muerte": "Eliminado", "victoria": "Victoria", "lobby": "Lobby"}


def _engine():
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    return _ocr


def available() -> bool:
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.upper())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def classify(text: str) -> tuple[str, str] | None:
    """(tipo, fragmento) del primer patrón que encaja, por orden de importancia."""
    n = _norm(text)
    for kind, pat in PATTERNS:
        if kind == "victoria" and ("CORONA" in n.replace(" ", "") or "COLECCION" in n):
            continue  # «Corona de la victoria» es un objeto del juego, no una victoria
        m = re.search(pat, n)
        if m:
            return kind, text.strip()[:60]
    return None


def read_frame(img: np.ndarray) -> list[str]:
    res, _ = _engine()(img)
    return [r[1] for r in (res or []) if len(r) > 2 and float(r[2]) > 0.55]


def scan(src: str, t0: float, t1: float, region=None, on_progress=None,
         every: float = SAMPLE_EVERY) -> list[dict]:
    """Eventos [{t, kind, text}] con t absoluto (segundos del vídeo)."""
    crop = (f"crop=iw*{region[2]}:ih*{region[3]}:iw*{region[0]}:ih*{region[1]}," if region else "")
    cmd = [media.which("ffmpeg"), "-v", "error", "-ss", str(t0), "-t", str(t1 - t0), "-i", src, "-an",
           "-vf", f"{crop}fps=1/{every},scale={W}:-2", "-f", "image2pipe", "-c:v", "bmp", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=media.NO_WINDOW)
    buf = p.stdout.read()
    p.wait()
    import cv2
    frames, i = [], 0
    while i + 14 < len(buf) and buf[i:i + 2] == b"BM":
        size = int.from_bytes(buf[i + 2:i + 6], "little")
        if size <= 0:
            break
        frames.append(buf[i:i + size])
        i += size
    out, total = [], max(1, len(frames))
    for k, raw in enumerate(frames):
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            continue
        hit = None
        for line in read_frame(img):
            h = classify(line)
            if h and (hit is None or [x[0] for x in PATTERNS].index(h[0]) < [x[0] for x in PATTERNS].index(hit[0])):
                hit = h
        if hit:
            out.append({"t": t0 + k * every, "kind": hit[0], "text": hit[1]})
        if on_progress and k % 10 == 0:
            on_progress((k + 1) / total)
    return out


def cluster_times(events: list[dict], gap: float = 14.0) -> list[float]:
    """Centros de las rachas de eventos importantes (kills, victoria, muerte) para forzar clips en ellos."""
    ts = sorted(e["t"] for e in events if e["kind"] in ("kill", "victoria", "muerte"))
    out, cur = [], []
    for t in ts:
        if cur and t - cur[-1] > gap:
            out.append(sum(cur) / len(cur)); cur = []
        cur.append(t)
    if cur:
        out.append(sum(cur) / len(cur))
    return out


def refine(cands: list[dict], events: list[dict], duration: float) -> list[dict]:
    """Aplica los eventos leídos a cada candidato: sube kills/victorias, quita lobbies, recentra el corte."""
    out = []
    for c in sorted(cands, key=lambda c: c["score"], reverse=True):
        ev = [e for e in events if c["start"] - 2 <= e["t"] <= c["end"] + 2]
        kills = [e for e in ev if e["kind"] == "kill"]
        # varias lecturas seguidas del mismo aviso = una sola eliminación
        uniq = []
        for e in kills:
            if not uniq or e["t"] - uniq[-1]["t"] > 5:
                uniq.append(e)
        win = [e for e in ev if e["kind"] == "victoria"]
        dead = [e for e in ev if e["kind"] == "muerte"]
        lobby = [e for e in ev if e["kind"] == "lobby"]
        ex = c.setdefault("explanations", {})
        if lobby and not (uniq or win or dead):
            continue  # pantalla de espera: no es una jugada
        bonus, title, tags, anchor = 0, None, ["#fortnite", "#fortniteclips"], None
        if uniq:
            bonus += 18 * min(len(uniq), 3)
            nm = uniq[0]["text"]
            m = re.search(r"(?:ELIMINASTE|DERRIBASTE|HAS ELIMINADO|HAS DERRIBADO)\s*A\s+(.+)", _norm(nm))
            who = nm[m.start(1):].strip(" .!¡")[:24] if m else ""
            title = (f"💀 Racha de {len(uniq)} eliminaciones" if len(uniq) > 1
                     else (f"💀 Eliminaste a {who}" if who else "💀 Eliminación"))
            ex["tipo"] = (f"Fortnite: {len(uniq)} aviso(s) de eliminación leídos en pantalla («{nm}»). "
                          "Confirmado por OCR, no por audio.")
            tags += ["#kills", "#elimination"]
            anchor = uniq[0]["t"]
        if win:
            bonus += 25
            title = title or "🏆 Victoria Magistral"
            ex["tipo"] = (ex.get("tipo", "") if uniq else "Fortnite:") + " Victoria leída en pantalla."
            tags += ["#victoryroyale", "#win"]
            anchor = anchor or win[0]["t"]
        if dead and not (uniq or win):
            bonus += 8
            title = "😵 Te eliminan"
            ex["tipo"] = "Fortnite: aviso de que te eliminan leído en pantalla (momento de fail/susto)."
            tags += ["#fail"]
            anchor = dead[0]["t"]
        if bonus:
            c["score"] = int(min(99, c["score"] + bonus))
            if uniq:
                c["score"] = max(c["score"], 85)  # lo confirmado en pantalla va siempre arriba
            if win:
                c["score"] = max(c["score"], 90)
            c["title"] = title or c["title"]
            c["hashtags"] = list(dict.fromkeys(tags + c.get("hashtags", [])))[:10]
            dur = c["end"] - c["start"]
            ns = max(0.0, min(anchor - 0.6 * dur, duration - dur))  # el evento a ~60 % del clip
            c["start"], c["end"] = ns, min(duration, ns + dur)
        else:
            ex["tipo"] = (ex.get("tipo", "") + " No se ha leído ningún aviso de Fortnite aquí: puntuado solo por audio e imagen.").strip()
            if c["score"] < 80:
                continue  # sin aviso en pantalla y sin mucha fuerza: relleno
            c["score"] = min(72, c["score"] - 6)
        c["end"] = min(duration, c["end"] + 3.0)  # un par de segundos más para ver cómo acaba la jugada
        out.append(c)
    out.sort(key=lambda c: c["score"], reverse=True)
    return out