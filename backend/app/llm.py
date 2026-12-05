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
