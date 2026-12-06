"""Extras de las recetas: emojis, traducción de subtítulos, doblaje, B-roll de stock.

- Emojis: se dibujan con la fuente «Segoe UI Emoji» de Windows (Pillow) y se pegan sobre el vídeo.
- Traducción: usa Claude (clave de la API en Ajustes). Sin clave no se traduce.
- Doblaje: voces instaladas en Windows (System.Speech). Suenan a voz sintética básica.
- B-roll: clips de stock de Pexels (clave gratuita en Ajustes).
Todo falla en silencio (se omite el extra) para no romper el clip.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import httpx

from . import config, llm
from .media import NO_WINDOW

LANGS = {"en": "inglés", "es": "español", "fr": "francés", "pt": "portugués", "de": "alemán", "it": "italiano"}
EMOJI_FONT = r"C:\Windows\Fonts\seguiemj.ttf"
EMOJI_DIR = config.DATA_DIR / "emoji"
BROLL_DIR = config.DATA_DIR / "broll"
DUB_DIR = config.DATA_DIR / "dub"


def _log(msg: str) -> None:
    print(f"[extras] {msg}", file=sys.stderr)


# ------------------------------------------------------------------ emojis
def emoji_png(ch: str) -> Path | None:
    """PNG transparente del emoji (se guarda en caché)."""
    EMOJI_DIR.mkdir(parents=True, exist_ok=True)
    p = EMOJI_DIR / ("-".join(f"{ord(c):x}" for c in ch) + ".png")
    if p.exists():
        return p
    try:
        from PIL import Image, ImageDraw, ImageFont
        f = ImageFont.truetype(EMOJI_FONT, 109)
        im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((100, 100), ch, font=f, embedded_color=True, anchor="mm")
        box = im.getbbox()
        if not box:
            return None
        im.crop(box).save(p)
        return p
    except Exception as e:  # noqa: BLE001
        _log(f"emoji {ch!r}: {e}")
        return None


WORD_EMOJI = {
    "jaja": "😂", "jajaja": "😂", "jajajaja": "😂", "gracioso": "😂", "increíble": "🤯", "increible": "🤯",
    "brutal": "🤯", "wow": "🤯", "fuego": "🔥", "muerto": "💀", "muerte": "💀", "mató": "💀", "mato": "💀",
    "gané": "🏆", "gane": "🏆", "ganamos": "🏆", "victoria": "🏆", "gg": "🏆", "miedo": "😨", "dinero": "💰",
    "no": "😱", "loco": "🤪", "ayuda": "🆘", "corre": "🏃", "rápido": "⚡", "rapido": "⚡", "amor": "❤️",
}


def auto_emojis(clip: dict, words_out: list[dict], total: float) -> list[dict]:
    """Emojis en el momento clave del clip y en palabras que los piden (reglas, sin IA)."""
    out: list[dict] = []
    tipo = ((clip.get("explanations") or {}).get("tipo") or "").lower()
    key = "🔥"
    if "elimin" in tipo:
        key = "💀"
    elif "victoria" in tipo:
        key = "🏆"
    elif "reacci" in tipo:
        key = "😱"
    if total > 4:
        out.append({"t": round(total * 0.56, 2), "d": 1.6, "emoji": key, "x": 0.5, "y": 0.34, "size": 0.2})
    last = -9.0
    for w in words_out:
        e = WORD_EMOJI.get(re.sub(r"[^\wáéíóúñ]", "", w["w"].lower()))
        if e and w["s"] - last >= 3.0 and w["s"] > 1.0 and len(out) < 6 and abs(w["s"] - total * 0.56) > 1.5:
            out.append({"t": round(w["s"], 2), "d": 1.2, "emoji": e, "x": 0.8, "y": 0.4, "size": 0.14})
            last = w["s"]
    return out


# ------------------------------------------------------------------ traducción
def phrases(words: list[dict], maxw: int = 7) -> list[list[dict]]:
    out, cur = [], []
    for w in words:
        if cur and (len(cur) >= maxw or w["s"] - cur[-1]["e"] > 0.7 or re.search(r"[.!?¿¡]$", cur[-1]["w"])):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def _claude_json(prompt: str) -> list:
    cfg = llm._ai_cfg()
    key = cfg.get("key") or config.ANTHROPIC_API_KEY
    if not key:
        raise RuntimeError("Falta la clave de Claude en Ajustes")
    import anthropic
    r = anthropic.Anthropic(api_key=key).messages.create(
        model=cfg.get("model") or "claude-sonnet-5-5", max_tokens=4000,
        messages=[{"role": "user", "content": prompt}])
    txt = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    m = re.search(r"\[.*\]", txt, re.S)
    return json.loads(m.group(0)) if m else []


def translate_phrases(texts: list[str], lang: str) -> list[str]:
    name = LANGS.get(lang, lang)
    arr = _claude_json(f"Traduce al {name} cada frase de esta lista de subtítulos de un vídeo de videojuegos, "
                       "con tono natural y breve. Responde SOLO con un array JSON de strings, del mismo tamaño y orden.\n"
                       + json.dumps(texts, ensure_ascii=False))
    if len(arr) != len(texts):
        raise RuntimeError("La traducción no tiene el mismo número de frases")
    return [str(x) for x in arr]


def translate_words(words: list[dict], lang: str) -> list[dict]:
    """Palabras traducidas con los tiempos repartidos dentro de cada frase."""
    ph = phrases(words)
    tr = translate_phrases([" ".join(w["w"] for w in p) for p in ph], lang)
    out: list[dict] = []
    for p, t in zip(ph, tr):
        toks = t.split()
        if not toks:
            continue
        s, e = p[0]["s"], p[-1]["e"]
        step = (e - s) / len(toks)
        for i, tok in enumerate(toks):
            out.append({"w": tok, "s": round(s + i * step, 3), "e": round(s + (i + 1) * step, 3)})
    return out


# ------------------------------------------------------------------ doblaje
def voices() -> list[tuple[str, str]]:
    ps = ("Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer)"
          ".GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture.Name }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                           timeout=30, creationflags=NO_WINDOW)
        return [tuple(x.strip().split("|", 1)) for x in r.stdout.splitlines() if "|" in x]
    except Exception:  # noqa: BLE001
        return []


def synth(lines: list[dict], lang: str, outdir: Path) -> list[dict]:
    """Genera un WAV por frase con la voz de Windows del idioma. Devuelve las frases con 'file' y 'dur'."""
    vs = [v for v in voices() if v[1].lower().startswith(lang)]
    if not vs:
        raise RuntimeError(f"No hay voz de Windows instalada para «{LANGS.get(lang, lang)}»")
    outdir.mkdir(parents=True, exist_ok=True)
    jobs = [{"voice": vs[0][0], "text": ln["text"], "path": str(outdir / f"l{i}.wav")} for i, ln in enumerate(lines)]
    jf = outdir / "jobs.json"
    jf.write_text(json.dumps(jobs, ensure_ascii=False), "utf-8")
    ps = ("Add-Type -AssemblyName System.Speech\n$s = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
          f"$j = @(Get-Content -Raw -Encoding UTF8 '{jf}' | ConvertFrom-Json)\n"
          "foreach ($x in $j) { $s.SelectVoice($x.voice); $s.SetOutputToWaveFile($x.path); $s.Speak($x.text); "
          "$s.SetOutputToNull() }\n")
    sf = outdir / "say.ps1"
    sf.write_text(ps, "utf-8-sig")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(sf)],
                       capture_output=True, text=True, timeout=600, creationflags=NO_WINDOW)
    if r.returncode != 0:
        _log(f"voz de Windows: {r.stderr[:300]}")
    res = []
    for ln, j in zip(lines, jobs):
        try:
            with wave.open(j["path"]) as wf:
                dur = wf.getnframes() / wf.getframerate()
            res.append({**ln, "file": Path(j["path"]).name, "dur": round(dur, 2)})
        except Exception:  # noqa: BLE001
            continue
    return res


def make_dub(words_out: list[dict], lang: str, clip_id: str) -> dict | None:
    ph = phrases(words_out)
    if not ph:
        return None
    texts = translate_phrases([" ".join(w["w"] for w in p) for p in ph], lang)
    lines = [{"t": round(p[0]["s"], 2), "d": round(max(0.8, p[-1]["e"] - p[0]["s"]), 2), "text": t}
             for p, t in zip(ph, texts)]
    d = DUB_DIR / clip_id
    return {"on": True, "lang": lang, "lines": synth(lines, lang, d), "dir": clip_id}


# ------------------------------------------------------------------ B-roll
def broll_clip(query: str) -> str | None:
    key = llm._ai_cfg().get("pexels_key")
    if not key:
        return None
    try:
        r = httpx.get("https://api.pexels.com/videos/search", params={"query": query, "per_page": 6, "orientation": "portrait"},
                      headers={"Authorization": key}, timeout=20)
        r.raise_for_status()
        for v in r.json().get("videos", []):
            fs = [f for f in v["video_files"] if f.get("file_type") == "video/mp4" and (f.get("width") or 0) <= 1080]
            if not fs:
                continue
            f = max(fs, key=lambda x: x.get("width") or 0)
            BROLL_DIR.mkdir(parents=True, exist_ok=True)
            dst = BROLL_DIR / f"{v['id']}.mp4"
            if not dst.exists():
                with httpx.stream("GET", f["link"], timeout=60, follow_redirects=True) as resp:
                    resp.raise_for_status()
                    with dst.open("wb") as fh:
                        for chunk in resp.iter_bytes(1 << 20):
                            fh.write(chunk)
            return dst.name
    except Exception as e:  # noqa: BLE001
        _log(f"b-roll «{query}»: {e}")
    return None
