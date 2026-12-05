"""Transcripción con faster-whisper y tiempos por palabra."""
import os
import site
import sys
from pathlib import Path

from . import config

_model = None
_device = None


def _add_cuda_dlls() -> None:
    """Las ruedas nvidia-cublas/cudnn dejan las DLL en site-packages/nvidia/*/bin."""
    if os.name != "nt":
        return
    for base in site.getsitepackages() + [site.getusersitepackages()]:
        nv = Path(base) / "nvidia"
        if nv.exists():
            for b in nv.glob("*/bin"):
                os.add_dll_directory(str(b))
                os.environ["PATH"] = str(b) + os.pathsep + os.environ["PATH"]


def _load():
    global _model, _device
    if _model is not None:
        return _model
    _add_cuda_dlls()
    from faster_whisper import WhisperModel

    tries = []
    if config.WHISPER_DEVICE in ("auto", "cuda"):
        tries.append(("cuda", "int8"))  # GTX 10xx: int8 va bien, float16 es lento
    tries.append(("cpu", "int8"))
    last = None
    for dev, ct in tries:
        try:
            m = WhisperModel(config.WHISPER_MODEL, device=dev, compute_type=ct,
                             cpu_threads=max(2, (os.cpu_count() or 4) - 1))
            if dev == "cuda":  # comprobación real: falla aquí si faltan DLL de CUDA
                list(m.transcribe(_silence(), language="es", vad_filter=True)[0])
            _model, _device = m, dev
            print(f"[whisper] modelo {config.WHISPER_MODEL} en {dev}/{ct}", file=sys.stderr)
            return m
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"[whisper] {dev} no disponible: {e}", file=sys.stderr)
    raise RuntimeError(f"No se pudo cargar Whisper: {last}")


def _silence():
    import numpy as np
    return np.zeros(16000, dtype="float32")


def device() -> str:
    return _device or "sin cargar"


def transcribe(wav: str, language: str | None, offset: float, on_progress=None) -> dict:
    model = _load()
    lang = None if not language or language == "auto" else language
    segments, info = model.transcribe(wav, language=lang, word_timestamps=True, vad_filter=True,
                                      vad_parameters={"min_silence_duration_ms": 400},
                                      beam_size=5, condition_on_previous_text=False)
    words, segs = [], []
    total = info.duration or 1
    for s in segments:
        segs.append({"start": s.start + offset, "end": s.end + offset, "text": s.text.strip()})
        for w in s.words or []:
            t = w.word.strip()
            if t:
                words.append({"w": t, "s": round(w.start + offset, 3), "e": round(w.end + offset, 3),
                              "p": round(w.probability, 3)})
        if on_progress:
            on_progress(min(1.0, s.end / total))
    return {"language": info.language, "words": words, "segments": segs}
