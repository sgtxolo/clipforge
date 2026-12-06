"""Capa opcional de IA de texto para revisar candidatos.

LLM_PROVIDER=none      -> solo reglas (gratis, por defecto)
LLM_PROVIDER=ollama    -> modelo local con Ollama (gratis)
LLM_PROVIDER=anthropic -> Claude API (de pago, requiere ANTHROPIC_API_KEY)

Si la IA falla, se usan las puntuaciones por reglas sin interrumpir el proceso.
"""
import json
import re
import sys

import httpx

from . import config

PROMPT = """Eres editor de vídeos cortos para redes sociales. Tipo de vídeo: {vtype}. Idioma: {lang}.
Palabras clave del creador: {kws}.
Revisa estos fragmentos candidatos de una transcripción. Para cada uno decide:
- "standalone": true si se entiende sin haber visto el resto del vídeo; false si depende de algo anterior.
- puntuaciones 0-100: "gancho" (primeros 3 segundos), "fluidez", "valor", "tendencia".
  No tienes datos reales de tendencias: la nota de tendencia es una estimación y debes decirlo.
- una explicación breve (una frase) por puntuación, en español.
- "title" (máx. 70 caracteres, atractivo, sin clickbait falso), "description" (1-2 frases) y
  "hashtags" (5-8, con #).
Responde SOLO con JSON: {{"clips":[{{"id":..., "standalone":..., "scores":{{...}},
"explanations":{{...}}, "title":..., "description":..., "hashtags":[...]}}]}}

Candidatos:
{items}"""


def available() -> bool:
    if config.LLM_PROVIDER == "anthropic":
        return bool(config.ANTHROPIC_API_KEY)
    if config.LLM_PROVIDER == "ollama":
        try:
            return httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=2).status_code == 200
        except Exception:
            return False
    return False


def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else {}


def _ask(prompt: str) -> str:
    if config.LLM_PROVIDER == "ollama":
        r = httpx.post(f"{config.OLLAMA_URL}/api/chat", timeout=600, json={
            "model": config.OLLAMA_MODEL, "format": "json", "stream": False,
            "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        return r.json()["message"]["content"]
    import anthropic
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    kwargs = {}
    if config.ANTHROPIC_MODEL in ("claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2"):
        # Si el modelo rechaza la petición, la API la reintenta en un modelo alternativo
        kwargs = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        resp = client.beta.messages.create(model=config.ANTHROPIC_MODEL, max_tokens=16000,
                                           output_config={"effort": "low"},
                                           messages=[{"role": "user", "content": prompt}], **kwargs)
    else:
        resp = client.messages.create(model=config.ANTHROPIC_MODEL, max_tokens=16000,
                                      messages=[{"role": "user", "content": prompt}])
    if resp.stop_reason == "refusal":
        raise RuntimeError("La IA rechazó la petición")
    return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")


def review(cands: list[dict], settings: dict) -> list[dict]:
    """Devuelve los candidatos enriquecidos. Elimina los que la IA considera no autónomos."""
    if not cands or not available():
        return cands
    items = "\n\n".join(f'id={i} ({c["end"] - c["start"]:.0f}s): "{c["text"][:1500]}"'
                        for i, c in enumerate(cands))
    prompt = PROMPT.format(vtype=settings.get("video_type", "podcast"),
                           lang=settings.get("language", "es"),
                           kws=settings.get("keywords") or "ninguna", items=items)
    try:
        data = _extract_json(_ask(prompt))
    except Exception as e:  # noqa: BLE001
        print(f"[llm] fallo, sigo solo con reglas: {e}", file=sys.stderr)
        return cands
    out = []
    by_id = {int(x.get("id", -1)): x for x in data.get("clips", []) if str(x.get("id", "")).lstrip("-").isdigit()}
    for i, c in enumerate(cands):
        x = by_id.get(i)
        if not x:
            out.append(c)
            continue
        if x.get("standalone") is False:
            continue
        sc = x.get("scores") or {}
        ex = x.get("explanations") or {}
        for k in ("gancho", "fluidez", "valor", "tendencia"):
            if isinstance(sc.get(k), (int, float)):
                c["scores"][k] = int(round((c["scores"][k] + float(sc[k])) / 2))
            if ex.get(k):
                c["explanations"][k] += f" IA: {ex[k]}"
        c["explanations"]["tendencia"] += " (Sigue siendo una estimación: sin datos reales.)"
        s = c["scores"]
        c["score"] = int(round(0.35 * s["gancho"] + 0.2 * s["fluidez"] + 0.3 * s["valor"] + 0.15 * s["tendencia"]))
        c["title"] = (x.get("title") or c["title"])[:90]
        c["description"] = x.get("description") or c["description"]
        if x.get("hashtags"):
            c["hashtags"] = [h if h.startswith("#") else "#" + h for h in x["hashtags"]][:10]
        c["ai"] = True
        out.append(c)
    out.sort(key=lambda c: c["score"], reverse=True)
    return out


# ------------------------------------------------------------------ revisión visual con Claude
AI_FILE = config.DATA_DIR / "ai.json"


def _ai_cfg() -> dict:
    try:
        return json.loads(AI_FILE.read_text("utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def save_ai(key: str | None, model: str | None, pexels: str | None = None) -> None:
    c = _ai_cfg()
    if pexels:
        c["pexels_key"] = pexels.strip()
    if key:
        c["key"] = key.strip()
    if model:
        c["model"] = model.strip()
    AI_FILE.write_text(json.dumps(c), "utf-8")


def ai_view() -> dict:
    c = _ai_cfg()
    return {"has_key": bool(c.get("key") or config.ANTHROPIC_API_KEY), "has_pexels": bool(c.get("pexels_key")),
            "model": c.get("model") or "claude-sonnet-5-5"}


def vision_available() -> bool:
    return ai_view()["has_key"]


VPROMPT = """Eres un editor experto de clips de Fortnite para TikTok/Shorts. Te paso candidatos a clip: para cada uno,
fotogramas en orden temporal (con su segundo relativo) y la transcripción. Decide si es una jugada REALMENTE buena
(eliminación, duelo, clutch, victoria, momento muy divertido o reacción fuerte) o relleno (lobby, loot, menús,
caminar, nada pasa). Responde SOLO JSON:
{"clips":[{"id":N,"keep":true/false,"score":0-100,"motivo":"una frase en español","tipo":"kill|victoria|gracioso|accion|relleno",
"trim_start":segundos a recortar del inicio (>=0),"trim_end":segundos a recortar del final (>=0),
"title":"título corto gancho sin comillas"}]}
Sé exigente: score alto solo si hay algo que un espectador querría ver. No inventes lo que no se ve."""


def review_visual(cands: list[dict], src: str, settings: dict, region=None, on_progress=None) -> list[dict]:
    """Claude mira fotogramas + transcripción de cada candidato: descarta relleno, reajusta cortes y títulos."""
    import base64
    import subprocess
    import tempfile

    from .media import which
    cfg = _ai_cfg()
    key = cfg.get("key") or config.ANTHROPIC_API_KEY
    if not cands or not key:
        return cands
    import anthropic
    client = anthropic.Anthropic(api_key=key)
    model = cfg.get("model") or "claude-sonnet-5-5"
    out = []
    for i, c in enumerate(cands):
        if on_progress:
            on_progress(i / len(cands))
        dur = c["end"] - c["start"]
        n = 8
        content = []
        try:
            with tempfile.TemporaryDirectory() as td:
                for k in range(n):
                    t = c["start"] + dur * (k + 0.5) / n
                    fp = f"{td}/f{k}.jpg"
                    vf = "scale=512:-2"
                    if region:
                        rx, ry, rw, rh = region
                        vf = f"crop=iw*{rw:.4f}:ih*{rh:.4f}:iw*{rx:.4f}:ih*{ry:.4f},scale=512:-2"
                    subprocess.run([which("ffmpeg"), "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", src,
                                    "-frames:v", "1", "-vf", vf, "-q:v", "5", fp], check=False, timeout=60)
                    try:
                        data = base64.b64encode(open(fp, "rb").read()).decode()
                    except OSError:
                        continue
                    content.append({"type": "text", "text": f"Fotograma a {t - c['start']:.1f}s:"})
                    content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}})
            content.append({"type": "text", "text": f"Candidato id=0, dura {dur:.0f}s. Título actual: {c['title']}. "
                            f"Transcripción: {c['text'][:800] or '(sin voz)'}"})
            resp = client.messages.create(model=model, max_tokens=800, system=VPROMPT,
                                          messages=[{"role": "user", "content": content}])
            data = _extract_json("".join(b.text for b in resp.content if getattr(b, "type", "") == "text"))
            x = (data.get("clips") or [{}])[0]
        except Exception as e:  # noqa: BLE001
            print(f"[llm] revisión visual fallida en clip {i}: {e}", file=sys.stderr)
            out.append(c)
            continue
        if x.get("keep") is False or x.get("tipo") == "relleno":
            continue
        ts = max(0.0, min(float(x.get("trim_start") or 0), dur * 0.3))
        te = max(0.0, min(float(x.get("trim_end") or 0), dur * 0.3))
        if dur - ts - te >= 8:
            c["start"] += ts
            c["end"] -= te
        if isinstance(x.get("score"), (int, float)):
            c["score"] = int(round(0.4 * c["score"] + 0.6 * float(x["score"])))
        if x.get("title"):
            c["title"] = str(x["title"])[:90]
        if x.get("motivo"):
            c.setdefault("explanations", {})["claude"] = x["motivo"]
        c["ai"] = True
        out.append(c)
    out.sort(key=lambda c: c["score"], reverse=True)
    return out