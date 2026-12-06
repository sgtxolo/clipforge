"""Calendario de publicaciones y subida a YouTube y TikTok con sus APIs OFICIALES.

Reglas:
  - Nada se publica sin que lo APRUEBES antes (estado «aprobado»).
  - Máximo 1 clip al día por plataforma.
  - Si una subida falla se marca «error», sale un aviso en la app y puedes reintentar.

Qué necesita cada plataforma (las claves van en .env, nunca en el código):
  - YouTube: un proyecto en Google Cloud con «YouTube Data API v3» y credenciales OAuth (tipo Web) con la
    redirección  http://127.0.0.1:8000/api/auth/youtube/callback . Mientras la app de Google no esté
    verificada, YouTube deja los vídeos subidos por API en PRIVADO.
  - TikTok: una app en developers.tiktok.com con «Content Posting API». Mientras la app no pase su auditoría,
    TikTok solo permite publicar en privado («solo yo»).
  - Simulación: no publica nada; sirve para probar el calendario completo sin cuentas.
"""
from __future__ import annotations

import json
import threading
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

import httpx

from . import config, db

BASE = "http://127.0.0.1:8000"
TOKENS = config.DATA_DIR / "tokens.json"
_lock = threading.Lock()

PLATFORMS = {"youtube": "YouTube Shorts", "tiktok": "TikTok", "simulado": "Simulación (no publica)"}


# --------------------------------------------------------------- credenciales
CREDS = config.DATA_DIR / "credentials.json"
CRED_KEYS = {"youtube": ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "YOUTUBE_PRIVACY"),
             "tiktok": ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_PRIVACY")}


def _cred(name: str, default: str = "") -> str:
    """Claves guardadas desde la propia app (credentials.json); si no hay, las del archivo .env."""
    try:
        v = json.loads(CREDS.read_text("utf-8")).get(name)
    except Exception:  # noqa: BLE001
        v = None
    return v or config._get(name, default)


def save_creds(platform: str, client_id: str, secret: str | None, privacy: str | None) -> None:
    idk, sk, pk = CRED_KEYS[platform]
    try:
        d = json.loads(CREDS.read_text("utf-8"))
    except Exception:  # noqa: BLE001
        d = {}
    d[idk] = client_id.strip()
    if secret:                      # vacío = conservar la que ya hay
        d[sk] = secret.strip()
    if privacy:
        d[pk] = privacy
    with _lock:
        CREDS.write_text(json.dumps(d), "utf-8")


def creds_view() -> dict:
    out = {}
    for p, (idk, sk, pk) in CRED_KEYS.items():
        cid = _cred(idk)
        out[p] = {"client_id": cid, "has_secret": bool(_cred(sk)), "privacy": _privacy(p),
                  "redirect": f"{BASE}/api/auth/{p}/callback"}
    return out


def _tokens() -> dict:
    try:
        return json.loads(TOKENS.read_text("utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _save_tokens(t: dict) -> None:
    with _lock:
        TOKENS.write_text(json.dumps(t), "utf-8")


def configured(platform: str) -> bool:
    if platform == "youtube":
        return bool(_cred("GOOGLE_CLIENT_ID") and _cred("GOOGLE_CLIENT_SECRET"))
    if platform == "tiktok":
        return bool(_cred("TIKTOK_CLIENT_KEY") and _cred("TIKTOK_CLIENT_SECRET"))
    return platform == "simulado"


def connected(platform: str) -> bool:
    return platform == "simulado" or bool(_tokens().get(platform, {}).get("refresh_token")
                                          or _tokens().get(platform, {}).get("access_token"))


def status() -> dict:
    return {p: {"label": l, "configured": configured(p), "connected": connected(p),
                "privacy": _privacy(p)} for p, l in PLATFORMS.items()}


def _privacy(platform: str) -> str:
    if platform == "youtube":
        return _cred("YOUTUBE_PRIVACY", "private")
    if platform == "tiktok":
        return _cred("TIKTOK_PRIVACY", "SELF_ONLY")
    return "-"


def auth_url(platform: str, state: str) -> str:
    redirect = f"{BASE}/api/auth/{platform}/callback"
    if platform == "youtube":
        q = {"client_id": _cred("GOOGLE_CLIENT_ID"), "redirect_uri": redirect, "response_type": "code",
             "scope": "https://www.googleapis.com/auth/youtube.upload", "access_type": "offline",
             "prompt": "consent", "state": state}
        return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(q)
    if platform == "tiktok":
        q = {"client_key": _cred("TIKTOK_CLIENT_KEY"), "scope": "user.info.basic,video.publish,video.upload",
             "response_type": "code", "redirect_uri": redirect, "state": state}
        return "https://www.tiktok.com/v2/auth/authorize/?" + urlencode(q)
    raise ValueError("Plataforma no admitida")


def finish_auth(platform: str, code: str) -> None:
    redirect = f"{BASE}/api/auth/{platform}/callback"
    if platform == "youtube":
        r = httpx.post("https://oauth2.googleapis.com/token", data={
            "code": code, "client_id": _cred("GOOGLE_CLIENT_ID"),
            "client_secret": _cred("GOOGLE_CLIENT_SECRET"), "redirect_uri": redirect,
            "grant_type": "authorization_code"}, timeout=30)
    else:
        r = httpx.post("https://open.tiktokapis.com/v2/oauth/token/", data={
            "client_key": _cred("TIKTOK_CLIENT_KEY"), "client_secret": _cred("TIKTOK_CLIENT_SECRET"),
            "code": code, "grant_type": "authorization_code", "redirect_uri": redirect}, timeout=30)
    d = r.json()
    if r.status_code != 200 or "access_token" not in d:
        raise RuntimeError(f"{PLATFORMS[platform]} rechazó la conexión: {str(d)[:300]}")
    t = _tokens()
    t[platform] = {"access_token": d["access_token"], "refresh_token": d.get("refresh_token"),
                   "expires_at": time.time() + int(d.get("expires_in", 3600)) - 60}
    _save_tokens(t)


def disconnect(platform: str) -> None:
    t = _tokens()
    t.pop(platform, None)
    _save_tokens(t)


def _access(platform: str) -> str:
    t = _tokens().get(platform) or {}
    if not t.get("access_token"):
        raise RuntimeError(f"{PLATFORMS[platform]} no está conectado. Conéctalo en Ajustes.")
    if time.time() < t.get("expires_at", 0):
        return t["access_token"]
    if not t.get("refresh_token"):
        raise RuntimeError(f"La sesión de {PLATFORMS[platform]} ha caducado: vuelve a conectarlo en Ajustes.")
    if platform == "youtube":
        r = httpx.post("https://oauth2.googleapis.com/token", data={
            "client_id": _cred("GOOGLE_CLIENT_ID"), "client_secret": _cred("GOOGLE_CLIENT_SECRET"),
            "refresh_token": t["refresh_token"], "grant_type": "refresh_token"}, timeout=30)
    else:
        r = httpx.post("https://open.tiktokapis.com/v2/oauth/token/", data={
            "client_key": _cred("TIKTOK_CLIENT_KEY"), "client_secret": _cred("TIKTOK_CLIENT_SECRET"),
            "grant_type": "refresh_token", "refresh_token": t["refresh_token"]}, timeout=30)
    d = r.json()
    if "access_token" not in d:
        raise RuntimeError(f"No se pudo renovar la sesión de {PLATFORMS[platform]}: {str(d)[:200]}")
    t.update(access_token=d["access_token"], expires_at=time.time() + int(d.get("expires_in", 3600)) - 60,
             refresh_token=d.get("refresh_token", t["refresh_token"]))
    all_t = _tokens()
    all_t[platform] = t
    _save_tokens(all_t)
    return t["access_token"]


# -------------------------------------------------------------------- subida
def _video_path(item: dict) -> Path:
    c = db.get("clips", item["clip_id"])
    e = (c["exports"] or {}).get(item["export_key"])
    if not e:
        raise RuntimeError("Ese vídeo ya no está exportado: vuelve a exportarlo.")
    p = config.DATA_DIR / e["url"].split("?")[0].removeprefix("/media/")
    if not p.exists():
        raise RuntimeError(f"No encuentro el archivo {p.name}")
    return p


def _tags(item: dict) -> list[str]:
    return [h.lstrip("#") for h in (item.get("hashtags") or [])]


def upload_youtube(item: dict, path: Path) -> str:
    token = _access("youtube")
    tags = _tags(item)
    desc = (item.get("description") or "") + "\n\n" + " ".join("#" + t for t in tags) + " #Shorts"
    meta = {"snippet": {"title": (item["title"] or "Clip")[:99], "description": desc[:4900], "tags": tags[:15],
                        "categoryId": "20"},
            "status": {"privacyStatus": item.get("privacy") or _privacy("youtube"), "selfDeclaredMadeForKids": False}}
    size = path.stat().st_size
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
         "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}
    r = httpx.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                   headers=h, content=json.dumps(meta), timeout=60)
    if r.status_code != 200:
        raise RuntimeError(f"YouTube no aceptó el vídeo ({r.status_code}): {r.text[:300]}")
    with open(path, "rb") as f:
        up = httpx.put(r.headers["Location"], content=f, headers={"Content-Type": "video/mp4",
                                                                  "Content-Length": str(size)},
                       timeout=httpx.Timeout(60, read=900, write=900))
    if up.status_code not in (200, 201):
        raise RuntimeError(f"Fallo al subir a YouTube ({up.status_code}): {up.text[:300]}")
    return f"https://youtube.com/shorts/{up.json().get('id')}"


def upload_tiktok(item: dict, path: Path) -> str:
    token = _access("tiktok")
    size = path.stat().st_size
    chunk = size if size <= 64_000_000 else 32_000_000
    n = (size + chunk - 1) // chunk
    title = ((item["title"] or "") + " " + " ".join("#" + t for t in _tags(item)))[:2000]
    body = {"post_info": {"title": title, "privacy_level": item.get("privacy") or _privacy("tiktok"),
                          "disable_comment": False, "disable_duet": False, "disable_stitch": False},
            "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk,
                            "total_chunk_count": n}}
    r = httpx.post("https://open.tiktokapis.com/v2/post/publish/video/init/",
                   headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                   json=body, timeout=60)
    d = r.json()
    if r.status_code != 200 or (d.get("error") or {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok no aceptó el vídeo: {str(d)[:300]}")
    url, pid = d["data"]["upload_url"], d["data"]["publish_id"]
    with open(path, "rb") as f:
        for i in range(n):
            part = f.read(chunk)
            a, b = i * chunk, i * chunk + len(part) - 1
            u = httpx.put(url, content=part, timeout=httpx.Timeout(60, read=600, write=600),
                          headers={"Content-Type": "video/mp4", "Content-Length": str(len(part)),
                                   "Content-Range": f"bytes {a}-{b}/{size}"})
            if u.status_code not in (200, 201, 206):
                raise RuntimeError(f"Fallo al subir a TikTok ({u.status_code}): {u.text[:300]}")
    return f"tiktok:publish_id={pid}"


def upload_sim(item: dict, path: Path) -> str:
    time.sleep(2)
    return f"simulado://{path.name}"


UPLOADERS = {"youtube": upload_youtube, "tiktok": upload_tiktok, "simulado": upload_sim}


# ---------------------------------------------------------------- calendario
def _day(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def day_taken(platform: str, ts: float, ignore_id: str | None = None) -> bool:
    for s in db.query("SELECT * FROM schedule WHERE platform=? AND status NOT IN ('cancelado','error')", (platform,)):
        if s["id"] != ignore_id and _day(s["when_ts"]) == _day(ts):
            return True
    return False


def next_free_slot(platform: str, hour: int = 18) -> float:
    d = datetime.now().replace(hour=hour, minute=0, second=0, microsecond=0)
    if d.timestamp() < time.time() + 600:
        d += timedelta(days=1)
    while day_taken(platform, d.timestamp()):
        d += timedelta(days=1)
    return d.timestamp()


def publish_item(sid: str) -> None:
    item = db.get("schedule", sid)
    if not item or item["status"] != "publicando":
        return
    try:
        path = _video_path(item)
        url = UPLOADERS[item["platform"]](item, path)
        db.update("schedule", sid, status="publicado", url=url, error=None)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        db.update("schedule", sid, status="error", error=str(e)[:600], attempts=(item.get("attempts") or 0) + 1)


def _loop() -> None:
    while True:
        try:
            due = db.query("SELECT id FROM schedule WHERE status='aprobado' AND when_ts<=?", (time.time(),))
            for d in due:
                db.update("schedule", d["id"], status="publicando")
                threading.Thread(target=publish_item, args=(d["id"],), daemon=True).start()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        time.sleep(20)


def start() -> None:
    # Si el servidor se cerró a mitad de una subida NO se repite sola (podría duplicarse): se avisa
    for s in db.query("SELECT id FROM schedule WHERE status='publicando'"):
        db.update("schedule", s["id"], status="error",
                  error="Se interrumpió al cerrarse ClipForge. Comprueba en la plataforma si se publicó y, si no, reintenta.")
    threading.Thread(target=_loop, daemon=True).start()
