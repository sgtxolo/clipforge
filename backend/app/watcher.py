"""Carpeta vigilada (opcional): lo que sueltes en <datos>/entrada se analiza solo con la receta elegida.

Está apagada por defecto. Solo mira esa carpeta, nunca otras. El archivo se mueve a la carpeta de proyectos
cuando termina de copiarse (tamaño estable).
"""
from __future__ import annotations

import json
import shutil
import threading
import time
import traceback
from pathlib import Path

from . import config, db, pipeline, recipes

FOLDER = config.DATA_DIR / "entrada"
CFG = config.DATA_DIR / "watch.json"
EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi"}
_sizes: dict[str, int] = {}


def get() -> dict:
    try:
        c = json.loads(CFG.read_text("utf-8"))
    except Exception:  # noqa: BLE001
        c = {}
    return {"on": bool(c.get("on")), "recipe": c.get("recipe") or "juegos", "folder": str(FOLDER)}


def put(on: bool, recipe: str | None = None) -> dict:
    FOLDER.mkdir(parents=True, exist_ok=True)
    c = get()
    c["on"] = bool(on)
    if recipe in recipes.PRESETS:
        c["recipe"] = recipe
    CFG.write_text(json.dumps({"on": c["on"], "recipe": c["recipe"]}), "utf-8")
    return get()


def _create(f: Path, recipe_id: str) -> None:
    r = recipes.load_all()[recipe_id]
    pid = db.new_id()
    d = config.UPLOADS / pid
    d.mkdir(parents=True, exist_ok=True)
    dst = d / ("source" + f.suffix.lower())
    shutil.move(str(f), str(dst))
    st = {"language": "es", "duration": r["duration"], "video_type": r["video_type"], "keywords": "", "hook": True,
          "range_start": 0, "range_end": 0, "caption_style": "impacto", "layout": "auto", "recipe": r["config"],
          "ai_review": False}
    db.insert("projects", {"id": pid, "name": f.stem, "source": f.name, "video_path": str(dst), "status": "en cola",
                           "progress": 0, "message": "En cola (carpeta vigilada)…", "settings": st})
    pipeline.enqueue_project(pid)


def _loop() -> None:
    while True:
        time.sleep(30)
        try:
            c = get()
            if not c["on"] or not FOLDER.exists():
                _sizes.clear()
                continue
            for f in FOLDER.iterdir():
                if not f.is_file() or f.suffix.lower() not in EXT:
                    continue
                sz = f.stat().st_size
                if sz > 0 and _sizes.get(str(f)) == sz:  # no ha cambiado en 30 s: ya está copiado
                    _sizes.pop(str(f), None)
                    _create(f, c["recipe"])
                else:
                    _sizes[str(f)] = sz
        except Exception:  # noqa: BLE001
            traceback.print_exc()


def start() -> None:
    threading.Thread(target=_loop, daemon=True).start()
