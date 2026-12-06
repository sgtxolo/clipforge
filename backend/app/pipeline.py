"""Cola de trabajos: procesar proyectos y exportar clips (un trabajo cada vez)."""
from __future__ import annotations

import itertools
import queue
import threading
import time
import traceback
from pathlib import Path

from . import config, db, fortnite, highlights, llm, recipes, select_clips, transcribe
from .media import download, extract_audio, probe
from .render import render

_q: queue.PriorityQueue = queue.PriorityQueue()
_seq = itertools.count()
JOBS: dict[str, dict] = {}
# Prioridad: 0 = lo que pide el usuario (exportar), 1 = procesar proyecto, 2 = vistas previas automáticas
P_USER, P_PROJECT, P_AUTO = 0, 1, 2


def _put(prio: int, fn, args=()):
    _q.put((prio, next(_seq), fn, args))


def _worker():
    while True:
        _, _, fn, args = _q.get()
        try:
            fn(*args)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        finally:
            _q.task_done()


threading.Thread(target=_worker, daemon=True).start()


def media_url(path: str | Path) -> str | None:
    try:
        rel = Path(path).resolve().relative_to(config.DATA_DIR)
    except ValueError:  # archivo fuera de la carpeta de datos
        return None
    return "/media/" + rel.as_posix()


def _set(pid, **kw):
    db.update("projects", pid, **kw)


def enqueue_project(pid: str) -> None:
    _put(P_PROJECT, process_project, (pid,))


def process_project(pid: str) -> None:
    p = db.get("projects", pid)
    s = p["settings"] or {}
    work = config.WORK / pid
    work.mkdir(parents=True, exist_ok=True)
    try:
        src = p["video_path"]
        if not src:
            _set(pid, status="descargando", progress=0.02, message="Descargando el vídeo del enlace…")
            src = str(download(p["source"], config.UPLOADS / pid))
            _set(pid, video_path=src)
        info = probe(src)
        _set(pid, duration=info["duration"], width=info["width"], height=info["height"])
        if not info["has_audio"]:
            raise RuntimeError("El vídeo no tiene audio: no se puede transcribir.")

        r0 = float(s.get("range_start") or 0)
        r1 = float(s.get("range_end") or 0) or info["duration"]
        r1 = min(r1, info["duration"])
        if r1 - r0 < 10:
            raise RuntimeError("El tramo a analizar es demasiado corto (mínimo 10 s).")

        _set(pid, status="transcribiendo", progress=0.05, message="Extrayendo audio…")
        wav = work / "audio.wav"
        extract_audio(src, str(wav), r0, r1)
        _set(pid, message="Cargando el modelo de transcripción…")
        t0 = time.time()
        tr = transcribe.transcribe(str(wav), s.get("language"), r0,
                                   on_progress=lambda f: _set(pid, progress=0.08 + 0.5 * f,
                                                              message=f"Transcribiendo… {int(f * 100)} %"))
        tr["device"] = transcribe.device()
        tr["seconds"] = round(time.time() - t0, 1)
        _set(pid, transcript=tr)
        gameplay = s.get("video_type") in ("gameplay", "fortnite")
        if len(tr["words"]) < 20 and not gameplay:
            raise RuntimeError("Apenas se ha detectado voz en el vídeo.")

        _set(pid, status="analizando", progress=0.6, message="Buscando los mejores momentos…")
        s["detected_language"] = tr["language"]
        discarded = db.query("SELECT * FROM clips WHERE status='descartado'")
        learning = select_clips.learning_from_discards(discarded)
        if gameplay:
            _set(pid, message="Analizando imagen y audio para detectar la acción…")
            an = highlights.analyze(src, str(wav), r0, r1, tr["words"],
                                    on_progress=lambda f: _set(pid, progress=0.6 + 0.05 * f,
                                                               message=f"Analizando acción… {int(f * 100)} %"))
            s["game_region"] = an.get("region")
            events, forced = [], None
            if s.get("video_type") == "fortnite" and fortnite.available():
                _set(pid, message="Leyendo todo el vídeo en busca de eliminaciones y victorias…")
                events = fortnite.scan(src, r0, r1, an.get("region"),
                                       on_progress=lambda f: _set(pid, progress=0.65 + 0.05 * f,
                                                                  message=f"Leyendo avisos de Fortnite… {int(f * 100)} %"))
                forced = fortnite.cluster_times(events)
                s["fortnite_events"] = events
            cands = highlights.propose(an, tr["words"], s, learning, forced)
            if events:
                cands = fortnite.refine(cands, events, info["duration"])
            if s.get("ai_review") and llm.vision_available():
                _set(pid, progress=0.7, message="Claude está revisando cada jugada (fotogramas + voz)…")
                cands = llm.review_visual(cands, src, s, an.get("region"),
                                          on_progress=lambda f: _set(pid, progress=0.7 + 0.05 * f,
                                                                     message=f"Claude revisa jugadas… {int(f * 100)} %"))
        else:
            cands = select_clips.propose(tr["words"], s, learning)
            if llm.available():
                _set(pid, message="La IA está revisando los candidatos…")
                cands = llm.review(cands, s)
        if not cands:
            raise RuntimeError("No he encontrado momentos destacados. Prueba con otro tramo o duración."
                               if gameplay else
                               "No he encontrado momentos que se entiendan solos con esa duración. "
                               "Prueba con otra duración o un tramo más largo.")
        rc = s.get("recipe")
        if rc:
            cands = cands[: int(rc.get("max_clips") or 12)]
        ids = []
        edits = {}
        for c in cands:
            cid = db.new_id()
            ids.append(cid)
            if rc:  # la receta genera la edición automática de cada clip (se puede retocar en el editor)
                edits[cid] = recipes.build_edit({**c, "id": cid}, rc, {"settings": s}, info)
            db.insert("clips", {
                "id": cid, "project_id": pid, "start": c["start"], "end": c["end"],
                "hook_start": c.get("hook_start"), "hook_end": c.get("hook_end"),
                "score": c["score"], "scores": c["scores"], "explanations": c["explanations"],
                "context_note": c.get("context_note"), "title": c["title"],
                "description": c["description"], "hashtags": c["hashtags"], "text": c["text"],
                "words": c["words"], "keywords": c["keywords"], "layout": "auto", "exports": {},
                "status": "nuevo", "views": [], "edit": edits.get(cid),
            })
        _set(pid, settings={**s, "learning": {"count": learning["count"], "reasons": learning["reasons"],
                                             "ai": llm.available()}})

        # Los clips ya se pueden ver y exportar; las vistas previas se hacen después y con menos prioridad
        top = ids[: config.AUTO_RENDER_TOP]
        lay = s.get("layout") or "auto"
        if gameplay and lay == "auto":
            lay = "fit"
        _set(pid, status="listo", progress=1.0,
             message=f"{len(ids)} clips propuestos. Creando vista previa de los {len(top)} mejores en segundo plano…")
        for cid in top:
            def prev(cid=cid):
                try:
                    if cid in edits:
                        entry = edit_clip(cid, edits[cid])
                        cc = db.get("clips", cid)
                        ex = cc["exports"] or {}
                        ex["preview"] = entry
                        db.update("clips", cid, exports=ex)
                    else:
                        export_clip(cid, "9:16", s.get("caption_style") or "impacto", lay)
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
            _put(P_AUTO, prev)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        _set(pid, status="error", error=str(e), message=str(e))


def export_clip(cid: str, aspect: str, style: str, layout: str = "auto", manual_x: float | None = None,
                job_id: str | None = None) -> dict:
    c = db.get("clips", cid)
    p = db.get("projects", c["project_id"])
    out_dir = config.CLIPS / p["id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    key = f"{aspect.replace(':', 'x')}_{style}_{layout}"
    out = out_dir / f"{cid}_{key}.mp4"

    def prog(f):
        if job_id:
            JOBS[job_id]["progress"] = f

    r = render(p["video_path"], c, out, aspect, style, layout, work=config.WORK / p["id"],
               manual_x=manual_x, on_progress=prog,
               region=(p["settings"] or {}).get("game_region"))
    entry = {"url": media_url(r["path"]), "thumb": media_url(r["thumb"]), "aspect": aspect,
             "style": style, "layout": r["layout"], "created": time.time()}
    c = db.get("clips", cid)
    ex = c["exports"] or {}
    ex[key] = entry
    if aspect == "9:16" and "preview" not in ex:
        ex["preview"] = entry
    db.update("clips", cid, exports=ex, layout=r["layout"] if c["layout"] == "auto" else c["layout"])
    return entry


def enqueue_export(cid: str, aspect: str, style: str, layout: str, manual_x: float | None = None) -> str:
    jid = db.new_id()
    JOBS[jid] = {"id": jid, "clip_id": cid, "status": "en cola", "progress": 0.0}

    def job():
        JOBS[jid]["status"] = "renderizando"
        try:
            JOBS[jid]["result"] = export_clip(cid, aspect, style, layout, manual_x, jid)
            JOBS[jid]["status"] = "listo"
            JOBS[jid]["progress"] = 1.0
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            JOBS[jid]["status"] = "error"
            JOBS[jid]["error"] = str(e)

    _put(P_USER, job)
    return jid

def edit_clip(cid: str, edit: dict, job_id: str | None = None) -> dict:
    from . import editor
    c = db.get("clips", cid)
    p = db.get("projects", c["project_id"])
    out_dir = config.CLIPS / p["id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{cid}_editado.mp4"
    info = probe(p["video_path"])
    mp = None
    m = (edit or {}).get("music")
    if m and m.get("file"):
        cand = config.DATA_DIR / "music" / Path(m["file"]).name
        mp = str(cand) if cand.exists() else None

    lp = None
    lg = (edit or {}).get("logo")
    if lg and lg.get("file"):
        cand = config.DATA_DIR / "brand" / Path(lg["file"]).name
        lp = str(cand) if cand.exists() else None

    def prog(f):
        if job_id:
            JOBS[job_id]["progress"] = f

    r = editor.render_edit(p["video_path"], c, edit, out, info, region=(p["settings"] or {}).get("game_region"),
                           words=c.get("words"), music_path=mp, logo_path=lp, on_progress=prog)
    entry = {"url": media_url(r["path"]) + f"?v={int(time.time())}", "thumb": media_url(r["thumb"]),
             "aspect": r["aspect"], "style": r["style"], "layout": r["layout"], "created": time.time(),
             "edited": True, "duration": r["duration"]}
    c = db.get("clips", cid)
    ex = c["exports"] or {}
    ex["editado"] = entry
    db.update("clips", cid, exports=ex, edit=edit)
    return entry


def enqueue_edit(cid: str, edit: dict) -> str:
    jid = db.new_id()
    JOBS[jid] = {"id": jid, "clip_id": cid, "status": "en cola", "progress": 0.0}

    def job():
        JOBS[jid]["status"] = "renderizando"
        try:
            JOBS[jid]["result"] = edit_clip(cid, edit, jid)
            JOBS[jid]["result"]["key"] = "editado"
            JOBS[jid]["status"] = "listo"
            JOBS[jid]["progress"] = 1.0
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            JOBS[jid]["status"] = "error"
            JOBS[jid]["error"] = str(e)

    _put(P_USER, job)
    return jid
