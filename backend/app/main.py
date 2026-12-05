"""API de ClipForge (FastAPI)."""
from __future__ import annotations

import shutil
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, db, llm, pipeline, select_clips, subtitles, transcribe

db.init()
app = FastAPI(title="ClipForge")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", *config.EXTRA_ORIGINS],
    allow_origin_regex=r"https://[a-z0-9-]+\.github\.io",
    allow_methods=["*"], allow_headers=["*"],
)


@app.middleware("http")
async def private_network(request: Request, call_next):
    # Permite que la web publicada (https) hable con este servidor local (Chrome PNA/LNA)
    resp = await call_next(request)
    resp.headers["Access-Control-Allow-Private-Network"] = "true"
    return resp


app.mount("/media", StaticFiles(directory=str(config.DATA_DIR)), name="media")


def _clip_out(c: dict) -> dict:
    c = dict(c)
    c.pop("words", None)
    c["duration"] = round(c["end"] - c["start"], 1)
    return c


@app.get("/api/health")
def health():
    from .media import encoder
    return {"ok": True, "app": "ClipForge", "whisper_model": config.WHISPER_MODEL,
            "whisper_device": transcribe.device(), "encoder": encoder(),
            "llm": config.LLM_PROVIDER if llm.available() else "reglas"}


@app.get("/api/options")
def options():
    return {
        "durations": {k: {"min": v[0], "max": v[1]} for k, v in select_clips.DURATIONS.items()},
        "styles": {k: v["label"] for k, v in subtitles.STYLES.items()},
        "discard_reasons": select_clips.DISCARD_REASONS,
        "layouts": {"auto": "Automático", "follow": "Una persona (sigue al que habla)",
                    "split": "Dos personas", "screencam": "Pantalla + cámara", "fit": "Vídeo completo"},
        "aspects": ["9:16", "1:1", "16:9"],
    }


def _settings(language, duration, video_type, keywords, hook, range_start, range_end, caption_style, layout):
    return {"language": language, "duration": duration, "video_type": video_type, "keywords": keywords,
            "hook": hook in (True, "true", "1", "si", "sí", "on"), "range_start": range_start,
            "range_end": range_end, "caption_style": caption_style, "layout": layout}


@app.post("/api/projects")
async def create_project(
    file: UploadFile | None = File(None), url: str = Form(""), name: str = Form(""),
    language: str = Form("es"), duration: str = Form("auto"), video_type: str = Form("podcast"),
    keywords: str = Form(""), hook: str = Form("true"), range_start: float = Form(0),
    range_end: float = Form(0), caption_style: str = Form("impacto"), layout: str = Form("auto"),
):
    if not file and not url.strip():
        raise HTTPException(400, "Sube un archivo o pega un enlace.")
    pid = db.new_id()
    video_path = None
    if file:
        d = config.UPLOADS / pid
        d.mkdir(parents=True, exist_ok=True)
        dst = d / ("source" + (Path(file.filename or "v.mp4").suffix or ".mp4"))
        with dst.open("wb") as f:
            shutil.copyfileobj(file.file, f, 1024 * 1024)
        video_path = str(dst)
    db.insert("projects", {
        "id": pid, "name": name or (file.filename if file else url.strip()), "source": url.strip() or file.filename,
        "video_path": video_path, "status": "en cola", "progress": 0, "message": "En cola…",
        "settings": _settings(language, duration, video_type, keywords, hook, range_start, range_end,
                              caption_style, layout),
    })
    pipeline.enqueue_project(pid)
    return db.get("projects", pid)


@app.get("/api/projects")
def list_projects():
    rows = db.query("SELECT id,name,status,progress,message,duration,created,settings FROM projects ORDER BY created DESC")
    for r in rows:
        r["clip_count"] = db.query("SELECT COUNT(*) n FROM clips WHERE project_id=?", (r["id"],))[0]["n"]
        top = db.query("SELECT exports FROM clips WHERE project_id=? ORDER BY score DESC LIMIT 1", (r["id"],))
        r["thumb"] = ((top[0]["exports"] or {}).get("preview") or {}).get("thumb") if top else None
    return rows


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    p = db.get("projects", pid)
    if not p:
        raise HTTPException(404, "Proyecto no encontrado")
    tr = p.pop("transcript", None) or {}
    p["transcript_info"] = {"language": tr.get("language"), "device": tr.get("device"),
                            "seconds": tr.get("seconds"), "words": len(tr.get("words", []))}
    p["clips"] = [_clip_out(c) for c in db.query(
        "SELECT * FROM clips WHERE project_id=? ORDER BY (status='descartado'), score DESC", (pid,))]
    p["video_url"] = pipeline.media_url(p["video_path"]) if p.get("video_path") else None
    return p


@app.delete("/api/projects/{pid}")
def delete_project(pid: str):
    for c in db.query("SELECT id FROM clips WHERE project_id=?", (pid,)):
        db.delete("clips", c["id"])
    db.delete("projects", pid)
    for d in (config.UPLOADS / pid, config.WORK / pid, config.CLIPS / pid):
        shutil.rmtree(d, ignore_errors=True)
    return {"ok": True}


@app.get("/api/clips/{cid}")
def get_clip(cid: str):
    c = db.get("clips", cid)
    if not c:
        raise HTTPException(404, "Clip no encontrado")
    return c


class ClipPatch(BaseModel):
    title: str | None = None
    description: str | None = None
    hashtags: list[str] | None = None
    status: str | None = None
    discard_reason: str | None = None


@app.patch("/api/clips/{cid}")
def patch_clip(cid: str, body: ClipPatch):
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    if fields.get("status") == "descartado" and fields.get("discard_reason") not in select_clips.DISCARD_REASONS:
        raise HTTPException(400, "Indica un motivo de descarte válido.")
    if fields.get("status") == "nuevo":
        fields["discard_reason"] = None
    if "discard_reason" in fields and fields["discard_reason"] is None:
        db.update("clips", cid, discard_reason=None)
        fields.pop("discard_reason")
    db.update("clips", cid, **fields)
    return _clip_out(db.get("clips", cid))


class ViewEntry(BaseModel):
    platform: str
    views: int
    date: str


@app.post("/api/clips/{cid}/views")
def add_views(cid: str, v: ViewEntry):
    c = db.get("clips", cid)
    views = (c["views"] or []) + [v.model_dump()]
    db.update("clips", cid, views=views)
    return {"views": views}


@app.get("/api/insights")
def insights():
    """Compara la nota de cada clip con sus visitas reales."""
    rows = [c for c in db.query("SELECT id,title,score,views,project_id FROM clips") if c["views"]]
    pts = []
    for c in rows:
        best = {}
        for v in c["views"]:
            best[v["platform"]] = max(best.get(v["platform"], 0), int(v["views"]))
        pts.append({"id": c["id"], "title": c["title"], "score": c["score"], "views": sum(best.values())})
    corr = None
    if len(pts) >= 3:
        import numpy as np
        xs = np.array([p["score"] for p in pts], float)
        ys = np.log10(np.array([p["views"] for p in pts], float) + 1)
        if xs.std() > 0 and ys.std() > 0:
            corr = round(float(np.corrcoef(xs, ys)[0, 1]), 2)
    discards = db.query("SELECT discard_reason, COUNT(*) n FROM clips WHERE status='descartado' GROUP BY discard_reason")
    return {"points": pts, "correlation": corr,
            "discards": {d["discard_reason"] or "otro": d["n"] for d in discards}}


class ExportReq(BaseModel):
    aspect: str = "9:16"
    style: str = "impacto"
    layout: str = "auto"
    manual_x: float | None = None


@app.post("/api/clips/{cid}/export")
def export(cid: str, r: ExportReq):
    if not db.get("clips", cid):
        raise HTTPException(404, "Clip no encontrado")
    return {"job_id": pipeline.enqueue_export(cid, r.aspect, r.style, r.layout, r.manual_x)}


@app.get("/api/jobs/{jid}")
def job(jid: str):
    j = pipeline.JOBS.get(jid)
    if not j:
        raise HTTPException(404, "Trabajo no encontrado")
    return j


@app.get("/api/clips/{cid}/download")
def download(cid: str, key: str = "preview"):
    c = db.get("clips", cid)
    e = (c["exports"] or {}).get(key)
    if not e:
        raise HTTPException(404, "Ese formato aún no se ha exportado")
    path = config.DATA_DIR / e["url"].removeprefix("/media/")
    safe = "".join(ch for ch in c["title"] if ch.isalnum() or ch in " -_")[:60].strip() or "clip"
    return FileResponse(path, filename=f"{safe} ({e['aspect'].replace(':', 'x')}).mp4", media_type="video/mp4")


@app.post("/api/clips/{cid}/reveal")
def reveal(cid: str, request: Request, key: str = "preview"):
    """Abre el Explorador de Windows con el MP4 seleccionado (solo desde el propio PC)."""
    import os
    import subprocess
    if not request.client or request.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Solo disponible desde el ordenador donde corre ClipForge")
    c = db.get("clips", cid)
    e = (c["exports"] or {}).get(key)
    if not e:
        raise HTTPException(404, "Ese formato aún no se ha exportado")
    path = (config.DATA_DIR / e["url"].removeprefix("/media/")).resolve()
    if os.name != "nt" or not path.exists():
        raise HTTPException(404, "No se puede abrir la carpeta")
    subprocess.Popen(["explorer", "/select,", str(path)])
    return {"ok": True, "path": str(path)}


# Interfaz compilada (frontend/dist) servida en la misma dirección
DIST = config.ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        f = DIST / full_path
        if full_path and f.is_file():
            return FileResponse(f)
        return FileResponse(DIST / "index.html")
