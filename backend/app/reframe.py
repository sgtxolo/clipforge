"""Análisis de caras con MediaPipe y plan de encuadre que sigue a quien habla.

Diseños:
  follow     -> una persona: el encuadre sigue al hablante activo (corte limpio al cambiar)
  split      -> dos personas: una arriba y otra abajo
  screencam  -> pantalla + cámara: pantalla arriba, cara abajo
  fit        -> sin caras: vídeo completo con fondo desenfocado
"""
from __future__ import annotations

import subprocess

import numpy as np

from .media import NO_WINDOW, which

ANALYSIS_W = 640
SAMPLE_FPS = 5


def _frames(src: str, start: float, dur: float, w: int, h: int, fps: float):
    cmd = [which("ffmpeg"), "-v", "error", "-ss", f"{start:.3f}", "-i", src, "-t", f"{dur:.3f}",
           "-vf", f"fps={fps},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    size = w * h * 3
    i = 0
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield start + i / fps, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            i += 1
    finally:
        p.kill()


def _mediapipe_ok() -> bool:
    try:
        import mediapipe  # noqa: F401  (requiere CPU con AVX2)
        return True
    except Exception:
        return False


def detector_name() -> str:
    return "MediaPipe" if _mediapipe_ok() else "OpenCV (MediaPipe no compatible con esta CPU)"


def _detect_mediapipe(frames):
    import mediapipe as mp
    mesh = mp.solutions.face_mesh.FaceMesh(static_image_mode=False, max_num_faces=3,
                                           min_detection_confidence=0.4, min_tracking_confidence=0.4)
    try:
        for t, img in frames:
            faces = []
            r = mesh.process(img)
            for lm in r.multi_face_landmarks or []:
                xs = [p.x for p in lm.landmark]; ys = [p.y for p in lm.landmark]
                x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
                fh = max(1e-3, y1 - y0)
                faces.append({"x": (x0 + x1) / 2, "y": (y0 + y1) / 2, "w": x1 - x0, "h": fh,
                              "mouth": abs(lm.landmark[14].y - lm.landmark[13].y) / fh})
            yield t, faces
    finally:
        mesh.close()


def _detect_opencv(frames):
    """Caras con cascadas de OpenCV (frontal + perfil) y actividad de boca por diferencia
    de píxeles en la zona de la boca entre muestras consecutivas."""
    import cv2
    front = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    prof = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_profileface.xml")
    prev: list[dict] = []
    for t, img in frames:
        gray = cv2.equalizeHist(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY))
        H, W = gray.shape
        ms = (int(W * 0.06), int(W * 0.06))
        boxes = list(front.detectMultiScale(gray, 1.15, 6, minSize=ms))
        if len(boxes) < 2:
            boxes += list(prof.detectMultiScale(gray, 1.15, 6, minSize=ms))
            flipped = prof.detectMultiScale(cv2.flip(gray, 1), 1.15, 6, minSize=ms)
            boxes += [(W - x - w, y, w, h) for x, y, w, h in flipped]
        # quitar duplicados solapados
        boxes = sorted(boxes, key=lambda b: -b[2] * b[3])
        keep = []
        for b in boxes:
            cx = b[0] + b[2] / 2
            if all(abs(cx - (k[0] + k[2] / 2)) > max(b[2], k[2]) * 0.6 for k in keep):
                keep.append(b)
        faces = []
        for x, y, w, h in keep[:3]:
            my0, my1 = y + int(h * 0.62), min(H, y + int(h * 0.95))
            mx0, mx1 = x + int(w * 0.25), x + int(w * 0.75)
            patch = cv2.resize(gray[my0:my1, mx0:mx1], (24, 12)).astype(np.float32)
            f = {"x": (x + w / 2) / W, "y": (y + h / 2) / H, "w": w / W, "h": h / H,
                 "mouth": 0.0, "_p": patch}
            near = min(prev, key=lambda p: abs(p["x"] - f["x"]), default=None)
            if near is not None and abs(near["x"] - f["x"]) < 0.08:
                f["mouth"] = float(np.mean(np.abs(patch - near["_p"]))) / 255.0
            faces.append(f)
        prev = faces
        yield t, [{k: v for k, v in f.items() if k != "_p"} for f in faces]


def analyze(src: str, start: float, end: float, vw: int, vh: int) -> list[dict]:
    """Devuelve muestras {t, faces:[{x,y,w,h,mouth}]} en coordenadas normalizadas 0..1."""
    aw = ANALYSIS_W
    ah = int(round(vh * aw / vw / 2) * 2)
    frames = _frames(src, start, end - start, aw, ah, SAMPLE_FPS)
    det = _detect_mediapipe if _mediapipe_ok() else _detect_opencv
    samples = []
    for t, faces in det(frames):
        faces = [f for f in faces if f["w"] > 0.03]
        samples.append({"t": t, "faces": sorted(faces, key=lambda f: f["x"])})
    return _clean(samples)


def _clean(samples: list[dict]) -> list[dict]:
    """Descarta detecciones sueltas (falsos positivos) que no se repiten en muestras vecinas."""
    out = []
    for i, s in enumerate(samples):
        neigh = samples[max(0, i - 3):i] + samples[i + 1:i + 4]
        good = [f for f in s["faces"]
                if sum(1 for n in neigh for g in n["faces"] if abs(g["x"] - f["x"]) < 0.06) >= 2]
        out.append({"t": s["t"], "faces": good})
    return out


def suggest_layout(samples: list[dict]) -> str:
    if not samples:
        return "fit"
    counts = [len(s["faces"]) for s in samples]
    with_face = [s for s in samples if s["faces"]]
    if len(with_face) < 0.3 * len(samples):
        return "fit"
    two = sum(1 for c in counts if c >= 2) / len(counts)
    if two > 0.6:
        xs = [s["faces"][1]["x"] - s["faces"][0]["x"] for s in samples if len(s["faces"]) >= 2]
        if np.median(xs) > 0.25:
            return "split"
    sizes = [max(f["w"] for f in s["faces"]) for s in with_face]
    if np.median(sizes) < 0.12:
        return "screencam"
    return "follow"


def _tracks(samples: list[dict]) -> tuple[list, list]:
    """Separa en pista izquierda/derecha (por posición x) para dos personas."""
    left, right = [], []
    for s in samples:
        f = s["faces"]
        if len(f) >= 2:
            left.append((s["t"], f[0])); right.append((s["t"], f[-1]))
        elif len(f) == 1:
            (left if f[0]["x"] < 0.5 else right).append((s["t"], f[0]))
    return left, right


def _speaker_timeline(samples: list[dict]) -> list[tuple[float, float]]:
    """Para cada muestra, x del hablante activo (mayor movimiento de boca, con histéresis)."""
    out = []
    cur = None
    hold = 0
    win = int(SAMPLE_FPS * 1.0)
    for i, s in enumerate(samples):
        f = s["faces"]
        if not f:
            out.append((s["t"], cur["x"] if cur else 0.5)); continue
        if len(f) == 1:
            cand = f[0]
        else:
            # varianza de apertura de boca en la última ventana, por cara (izq/der)
            def act(idx):
                vals = []
                for ss in samples[max(0, i - win):i + 1]:
                    if len(ss["faces"]) >= 2:
                        vals.append(ss["faces"][0 if idx == 0 else -1]["mouth"])
                return float(np.std(vals)) if len(vals) > 2 else 0.0
            a0, a1 = act(0), act(1)
            cand = f[0] if a0 >= a1 else f[-1]
        if cur is None or abs(cand["x"] - cur["x"]) < 0.08:
            cur, hold = cand, 0
        else:
            hold += 1
            if hold >= int(SAMPLE_FPS * 0.8):  # cambio sostenido ~0,8 s
                cur, hold = cand, 0
        out.append((s["t"], cur["x"]))
    return out


def _piecewise(series: list[tuple[float, float]], dead: float = 0.07) -> list[tuple[float, float]]:
    """Encuadre estable: solo se mueve si el sujeto se aleja más de la zona muerta."""
    if not series:
        return [(0, 0.5)]
    out = [series[0]]
    cur = series[0][1]
    for t, x in series[1:]:
        if abs(x - cur) > dead:
            cur = x
            out.append((t, x))
    return out


def plan(samples: list[dict], layout: str, start: float) -> dict:
    """Plan independiente de resolución: posiciones normalizadas en el tiempo."""
    if layout == "split":
        left, right = _tracks(samples)
        med = lambda tr, d: (float(np.median([f["x"] for _, f in tr])), float(np.median([f["y"] for _, f in tr])),
                            float(np.median([f["h"] for _, f in tr]))) if tr else d
        return {"layout": "split", "a": med(left, (0.25, 0.4, 0.3)), "b": med(right, (0.75, 0.4, 0.3))}
    if layout == "screencam":
        tr = [f for s in samples for f in s["faces"][:1]]
        if tr:
            return {"layout": "screencam", "face": (float(np.median([f["x"] for f in tr])),
                                                     float(np.median([f["y"] for f in tr])),
                                                     float(np.median([f["h"] for f in tr])))}
        return {"layout": "fit"}
    if layout == "fit":
        return {"layout": "fit"}
    series = _speaker_timeline(samples) if samples else [(start, 0.5)]
    ys = [f["y"] for s in samples for f in s["faces"]]
    return {"layout": "follow", "keys": _piecewise(series), "y": float(np.median(ys)) if ys else 0.45}


def x_at(keys: list[tuple[float, float]], t: float, ease: float = 0.25) -> float:
    """Posición x en el instante t con transición suave de `ease` segundos."""
    prev = keys[0][1]
    for i, (kt, kx) in enumerate(keys):
        if t < kt:
            break
        if i == 0:
            prev = kx
            continue
        p0 = keys[i - 1][1]
        a = min(1.0, (t - kt) / ease)
        a = a * a * (3 - 2 * a)
        prev = p0 + (kx - p0) * a
    return prev
