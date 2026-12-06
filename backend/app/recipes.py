"""Recetas: un conjunto de ajustes que se aplica solo a cada clip, como las «recetas» de Opus Clip.

Una receta no es más que una plantilla para el EDITOR: `build_edit` convierte la receta en la edición
(cortes, hook, zooms, sonidos, color, logo…) de cada clip, que luego puedes retocar a mano en el editor.

Qué hace cada ajuste (todo en local y gratis):
  subtitles   -> estilo de subtítulos animados
  hook        -> titular al principio del clip (4 estilos)
  voice_clean -> quita muletillas («eh», «mmm») y pausas largas (en gameplay sólo muletillas)
  denoise     -> reduce ruido de fondo
  auto_zoom   -> zoom en el momento clave (kill/pico) o en palabras fuertes
  sfx         -> sonidos generados (golpe grave en el zoom, whoosh en el titular)
  color_fix   -> corrección automática de contraste/saturación
  logo        -> marca de agua del kit de marca
No disponibles (necesitan IA de pago o modelos que no se pueden ejecutar gratis aquí): B-roll con IA,
gráficos en movimiento, corrección de contacto visual, doblaje de voz, traducción de subtítulos, emojis.
"""
from __future__ import annotations

import json
import re

from . import config, editor

RECIPES_FILE = config.DATA_DIR / "recipes.json"

BASE = {
    "subtitles": {"on": True, "style": "impacto", "pos": "low"},
    "hook": {"on": True, "style": "atardecer"},
    "voice_clean": {"on": False, "mode": "fillers"},   # fillers | pauses | both
    "denoise": False,
    "auto_zoom": False,
    "sfx": False,
    "color_fix": False,
    "emojis": False,
    "motion": False,
    "translate": {"on": False, "lang": "en"},
    "dub": {"on": False, "lang": "en"},
    "broll": False,
    "logo": {"on": False, "file": None, "pos": "tr", "size": 0.14},
    "aspect": "9:16", "layout": "auto",
    "max_clips": 12,
}


def _merge(a: dict, b: dict) -> dict:
    out = json.loads(json.dumps(a))
    for k, v in (b or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


PRESETS = {
    "juegos": {"name": "Transmisiones de juegos con clips", "video_type": "fortnite", "duration": "auto",
               "config": {"subtitles": {"style": "impacto"}, "hook": {"on": True, "style": "atardecer"},
                          "voice_clean": {"on": True, "mode": "fillers"}, "auto_zoom": True, "sfx": True,
                          "color_fix": True, "denoise": False, "layout": "fit", "max_clips": 12,
                          "emojis": True, "motion": True}},
    "largo": {"name": "Cortar vídeo largo", "video_type": "podcast", "duration": "auto",
              "config": {"voice_clean": {"on": True, "mode": "both"}, "auto_zoom": True, "layout": "auto"}},
    "hablado": {"name": "Edición automática de vídeos hablados", "video_type": "vlog", "duration": "auto",
                "config": {"voice_clean": {"on": True, "mode": "both"}, "denoise": True, "auto_zoom": True,
                           "sfx": True, "color_fix": True, "hook": {"on": True, "style": "clasico"}}},
    "subtitulos": {"name": "Solo añadir subtítulos", "video_type": "podcast", "duration": "auto",
                   "config": {"hook": {"on": False}, "layout": "fit", "max_clips": 6}},
}


def load_all() -> dict:
    user = {}
    try:
        user = json.loads(RECIPES_FILE.read_text("utf-8"))
    except Exception:  # noqa: BLE001
        pass
    out = {}
    for rid, p in PRESETS.items():
        cfg = _merge(BASE, p["config"])
        if rid in user:
            cfg = _merge(cfg, user[rid])
        out[rid] = {"id": rid, "name": p["name"], "video_type": p["video_type"], "duration": p["duration"],
                    "config": cfg}
    return out


def save_override(rid: str, config_: dict) -> None:
    try:
        user = json.loads(RECIPES_FILE.read_text("utf-8"))
    except Exception:  # noqa: BLE001
        user = {}
    user[rid] = config_
    RECIPES_FILE.write_text(json.dumps(user, ensure_ascii=False), "utf-8")


# --------------------------------------------------------------- hook
HOOK_STYLES = {  # (color texto, fondo, caja, tamaño, y)
    "atardecer": ("#FFFFFF", "#FF2E93", True, 62, 0.12),
    "clasico": ("#111111", "#FFFFFF", True, 58, 0.12),
    "enunciado": ("#FFFFFF", None, False, 76, 0.14),
    "editorial": ("#FFE14D", None, False, 70, 0.14),
}
EMOJI = re.compile("[\U00010000-\U0010ffff☀-➿️]")


def headline(title: str) -> str:
    t = EMOJI.sub("", title or "").strip(" «»\"'·-—:,;.")
    t = re.sub(r"\s+", " ", t)
    if len(t) > 48:
        t = t[:46].rsplit(" ", 1)[0] + "…"
    return t.upper() if len(t) <= 34 else t


FILLERS_CUT = {"eh", "ehh", "em", "emm", "mmm", "mm", "hmm", "ah", "osea", "um", "uh", "uhm", "er"}


def _voice_cuts(words: list[dict], start: float, end: float, mode: str, gameplay: bool) -> list[list[float]]:
    cuts = []
    ws = [w for w in words if start <= w["s"] and w["e"] <= end]
    if mode in ("fillers", "both") or gameplay:
        for w in ws:
            if re.sub(r"[^\wáéíóúñ]", "", w["w"].lower()) in FILLERS_CUT:
                cuts.append([w["s"] - 0.02, w["e"] + 0.04])
    if mode in ("pauses", "both") and not gameplay:
        for a, b in zip(ws, ws[1:]):
            if b["s"] - a["e"] > 0.85:  # pausa larga: se deja un respiro
                cuts.append([a["e"] + 0.3, b["s"] - 0.2])
    return [c for c in cuts if c[1] - c[0] > 0.12]


def build_edit(clip: dict, recipe_cfg: dict, project: dict, info: dict | None = None) -> dict:
    """Edición (formato de editor.py) que resulta de aplicar la receta a un clip."""
    r = _merge(BASE, recipe_cfg or {})
    st = project.get("settings") or {}
    gameplay = st.get("video_type") in ("gameplay", "fortnite")
    words = clip.get("words") or []
    edit: dict = {"start": clip["start"], "end": clip["end"], "aspect": r["aspect"],
                  "layout": "fit" if r["layout"] == "auto" and gameplay else (r["layout"] if r["layout"] != "auto" else "fit"),
                  "style": r["subtitles"]["style"] if r["subtitles"]["on"] else "ninguno",
                  "sub_pos": r["subtitles"].get("pos", "low"), "use_region": True,
                  "cuts": [], "zoom": [], "texts": [], "sfx": [], "slowmo": []}

    if r["voice_clean"]["on"] and words:
        edit["cuts"] = _voice_cuts(words, clip["start"], clip["end"], r["voice_clean"]["mode"], gameplay)
    ed = editor.clean(edit, clip, info["duration"] if info else clip["end"] + 60)
    pcs = editor.pieces(ed)
    total = editor.out_duration(ed)

    if r["hook"]["on"] and total > 4:
        txt = headline(clip.get("title") or "")
        if txt:
            col, bg, box, size, y = HOOK_STYLES.get(r["hook"]["style"], HOOK_STYLES["atardecer"])
            edit["texts"].append({"text": txt, "t": 0.2, "d": min(3.2, total - 0.5), "x": 0.5, "y": y,
                                  "size": size, "color": col, "bg": bg, "box": box})
            if r["sfx"]:
                edit["sfx"].append({"t": 0.2, "kind": "whoosh"})

    if r["auto_zoom"] and total > 6:
        if gameplay:
            edit["zoom"].append({"t": max(1.0, total * 0.56), "d": 1.6, "scale": 1.35})
        else:
            hot = [w for w in editor_words_out(words, pcs) if re.sub(r"\W", "", w["w"].lower()) in _hot()]
            last = -99.0
            for w in hot:
                if w["s"] - last >= 8 and w["s"] > 1.5 and len(edit["zoom"]) < 3:
                    edit["zoom"].append({"t": w["s"] - 0.1, "d": 1.4, "scale": 1.22})
                    last = w["s"]
        if r["sfx"]:
            edit["sfx"] += [{"t": z["t"], "kind": "boom" if gameplay else "whoosh"} for z in edit["zoom"]]

    wout = editor_words_out(words, pcs) if words else []
    if r.get("emojis"):
        from . import extras
        edit["emojis"] = extras.auto_emojis(clip, wout, total)
    if r.get("motion"):
        edit["motion"] = {"bar": True, "pop": True}
    tr_on, dub_on = r["translate"]["on"], r["dub"]["on"]
    if (tr_on or dub_on) and wout:
        from . import extras
        try:
            if tr_on:
                edit["words"] = extras.translate_words(wout, r["translate"]["lang"])
            if dub_on:
                edit["dub"] = extras.make_dub(wout, r["dub"]["lang"], clip.get("id") or "clip")
        except Exception as ex:  # noqa: BLE001
            import sys
            print(f"[recipes] traducción/doblaje omitidos: {ex}", file=sys.stderr)
    if r.get("broll") and total > 8:
        from . import extras
        q = " ".join((clip.get("keywords") or [])[:2]) if isinstance(clip.get("keywords"), list) else ""
        fn = extras.broll_clip(q or ("gaming" if gameplay else "city"))
        if fn:
            edit["broll"] = [{"t": round(total * 0.25, 2), "d": 2.5, "file": fn}]

    if r["color_fix"]:
        edit["color"] = {"brightness": 0.02, "contrast": 1.08, "saturation": 1.15}
    edit["denoise"] = bool(r["denoise"])
    lg = r["logo"]
    if lg.get("on") and lg.get("file"):
        edit["logo"] = {"file": lg["file"], "pos": lg.get("pos", "tr"), "size": lg.get("size", 0.14)}
    return edit


def editor_words_out(words: list[dict], pcs) -> list[dict]:
    return editor.remap(words, pcs)


def _hot() -> set[str]:
    from .select_clips import HOOK_WORDS
    return {w.lower() for w in HOOK_WORDS}
