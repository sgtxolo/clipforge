"""Utilidades ffmpeg / ffprobe / yt-dlp."""
import json
import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

from . import config

NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def which(name: str) -> str:
    p = shutil.which(name)
    if p:
        return p
    # winget instala ffmpeg/yt-dlp en Links o Packages; búscalo si el PATH aún no se refrescó
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet"
    for cand in list((local / "Links").glob(f"{name}.exe")) + list((local / "Packages").rglob(f"{name}.exe")):
        return str(cand)
    raise RuntimeError(f"No encuentro '{name}'. Instálalo y reinicia la app.")


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       creationflags=NO_WINDOW, **kw)
    if r.returncode != 0:
        raise RuntimeError(f"{Path(cmd[0]).name} falló: {r.stderr[-1500:]}")
    return r


def probe(path: str) -> dict:
    r = run([which("ffprobe"), "-v", "error", "-print_format", "json", "-show_streams",
             "-show_format", path])
    info = json.loads(r.stdout)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if v is None:
        raise RuntimeError("El archivo no contiene vídeo.")
    num, den = (v.get("avg_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(sd["rotation"])
    w, h = int(v["width"]), int(v["height"])
    if abs(rot) in (90, 270):
        w, h = h, w
    return {"duration": float(info["format"].get("duration", 0)), "width": w, "height": h,
            "fps": fps or 30.0,
            "has_audio": any(s["codec_type"] == "audio" for s in info["streams"])}


def extract_audio(src: str, dst: str, start: float = 0, end: float | None = None) -> None:
    cmd = [which("ffmpeg"), "-y", "-ss", str(start), "-i", src]
    if end:
        cmd += ["-t", str(end - start)]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", dst]
    run(cmd)


def download(url: str, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    tmpl = str(out_dir / "source.%(ext)s")
    run([which("yt-dlp"), "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080]/b",
         "--merge-output-format", "mp4", "--no-playlist", "--ffmpeg-location",
         str(Path(which("ffmpeg")).parent), "-o", tmpl, url])
    files = [p for p in out_dir.glob("source.*") if p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov")]
    if not files:
        raise RuntimeError("No se pudo descargar el vídeo del enlace.")
    return files[0]


@lru_cache
def encoder() -> str:
    if config.VIDEO_ENCODER != "auto":
        return config.VIDEO_ENCODER
    try:
        # Prueba real: NVENC aparece en la lista aunque la GPU no lo soporte
        run([which("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "color=black:s=256x256:d=0.2",
             "-c:v", "h264_nvenc", "-f", "null", "-"])
        return "h264_nvenc"
    except Exception:
        return "libx264"


def encoder_args() -> list[str]:
    if encoder() == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "21", "-b:v", "8M",
                "-maxrate", "12M", "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
