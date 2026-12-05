"""Configuración de ClipForge. Todo se lee de .env (ver .env.example)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _get(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


DATA_DIR = Path(_get("CLIPFORGE_DATA_DIR", str(ROOT / "data"))).resolve()
UPLOADS = DATA_DIR / "uploads"
WORK = DATA_DIR / "work"
CLIPS = DATA_DIR / "clips"
DB_PATH = DATA_DIR / "clipforge.db"
for _d in (UPLOADS, WORK, CLIPS):
    _d.mkdir(parents=True, exist_ok=True)

# Transcripción
WHISPER_MODEL = _get("WHISPER_MODEL", "small")
WHISPER_DEVICE = _get("WHISPER_DEVICE", "auto")  # auto | cuda | cpu

# IA de texto: none (solo reglas) | ollama | anthropic
LLM_PROVIDER = _get("LLM_PROVIDER", "none").lower()
OLLAMA_URL = _get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = _get("OLLAMA_MODEL", "qwen2.5:3b")
ANTHROPIC_API_KEY = _get("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = _get("ANTHROPIC_MODEL", "claude-haiku-5-5")

# Render
VIDEO_ENCODER = _get("VIDEO_ENCODER", "auto")  # auto | h264_nvenc | libx264
AUTO_RENDER_TOP = int(_get("AUTO_RENDER_TOP", "8"))

# Orígenes web permitidos (GitHub Pages, etc.), separados por comas
EXTRA_ORIGINS = [o.strip() for o in _get("CORS_ORIGINS").split(",") if o.strip()]
