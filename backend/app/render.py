"""Render del clip: encuadre por fotograma (OpenCV) + subtítulos ASS + audio, con ffmpeg."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from . import reframe, subtitles
from .media import NO_WINDOW, encoder_args, probe, run, which

SIZES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "16:9": (1920, 1080)}
OUT_FPS = 30


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _crop(frame, cx, cy, ar, zoom_h=None):
    """Recorte con relación de aspecto `ar` centrado en (cx, cy) normalizados."""
    H, W = frame.shape[:2]
    if zoom_h:  # alto deseado en píxeles (para planos de cara)
        ch = int(_clamp(zoom_h, 80, H)); cw = int(ch * ar)
        if cw > W:
            cw = W; ch = int(W / ar)
    elif W / H > ar:
        ch, cw = H, int(H * ar)
    else:
        cw, ch = W, int(W / ar)
    x = int(_clamp(cx * W - cw / 2, 0, W - cw))
    y = int(_clamp(cy * H - ch * 0.42, 0, H - ch))
    return frame[y:y + ch, x:x + cw]


def _cover(img, w, h):
    ih, iw = img.shape[:2]
    s = max(w / iw, h / ih)
    r = cv2.resize(img, (max(w, int(iw * s)), max(h, int(ih * s))), interpolation=cv2.INTER_LINEAR)
    y = (r.shape[0] - h) // 2; x = (r.shape[1] - w) // 2
    return r[y:y + h, x:x + w]


def _contain_on_blur(img, w, h):
    small = _cover(cv2.resize(img, (max(16, img.shape[1] // 8), max(16, img.shape[0] // 8))), w // 8, h // 8)
    bg = cv2.GaussianBlur(small, (0, 0), 6)
    bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_LINEAR)
    bg = (bg * 0.55).astype(np.uint8)
    ih, iw = img.shape[:2]
    s = min(w / iw, h / ih)
    fw, fh = int(iw * s) // 2 * 2, int(ih * s) // 2 * 2
    fg = cv2.resize(img, (fw, fh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    y, x = (h - fh) // 2, (w - fw) // 2
    bg[y:y + fh, x:x + fw] = fg
    return bg


def compose(frame, plan: dict, t: float, OW: int, OH: int, manual_x: float | None = None):
    lay = plan["layout"]
    H, W = frame.shape[:2]
    if lay == "fit":
        return _contain_on_blur(frame, OW, OH)
    if lay == "follow":
        cx = manual_x if manual_x is not None else reframe.x_at(plan["keys"], t)
        return cv2.resize(_crop(frame, cx, plan.get("y", 0.45), OW / OH), (OW, OH),
                          interpolation=cv2.INTER_LINEAR)
    if lay == "split":
        hh = OH // 2
        out = np.empty((OH, OW, 3), np.uint8)
        for i, key in enumerate(("a", "b")):
            fx, fy, fh = plan[key]
            c = _crop(frame, fx, fy, OW / hh, zoom_h=fh * H * 3.0)
            out[i * hh:(i + 1) * hh] = cv2.resize(c, (OW, hh), interpolation=cv2.INTER_LINEAR)
        cv2.line(out, (0, hh), (OW, hh), (20, 20, 20), 4)
        return out
    if lay == "screencam":
        h1 = OH // 2
        top = _contain_on_blur(frame, OW, h1)
        fx, fy, fh = plan["face"]
        cam = _crop(frame, fx, fy, OW / (OH - h1), zoom_h=fh * H * 2.6)
        bot = cv2.resize(cam, (OW, OH - h1), interpolation=cv2.INTER_LINEAR)
        return np.vstack([top, bot])
    return _contain_on_blur(frame, OW, OH)


def get_analysis(src: str, clip: dict, work: Path, vw: int, vh: int) -> list[dict]:
    f = work / f"faces_{clip['id']}.json"
    if f.exists():
        return json.loads(f.read_text())
    s0 = min(clip["start"], clip.get("hook_start") or clip["start"])
    s = reframe.analyze(src, s0, clip["end"], vw, vh)
    f.write_text(json.dumps(s))
    return s


def render(src: str, clip: dict, out: Path, aspect: str = "9:16", style: str = "impacto",
           layout: str | None = None, words: list[dict] | None = None, work: Path | None = None,
           manual_x: float | None = None, on_progress=None) -> dict:
    info = probe(src)
    vw, vh = info["width"], info["height"]
    OW, OH = SIZES.get(aspect, SIZES["9:16"])
    work = work or out.parent
    work.mkdir(parents=True, exist_ok=True)
    samples = get_analysis(src, clip, work, vw, vh)
    lay = layout if layout and layout != "auto" else reframe.suggest_layout(samples)
    if aspect == "16:9" and vw / vh >= 1.6 and lay in ("follow", "split", "screencam"):
        lay = "fullframe"
    pl = reframe.plan(samples, "follow" if lay == "fullframe" else lay, clip["start"])
    if lay == "fullframe":
        pl = {"layout": "fit"}

    segs = []
    if clip.get("hook_start") is not None and clip.get("hook_end") is not None:
        segs.append((clip["hook_start"], clip["hook_end"]))
    segs.append((clip["start"], min(info["duration"], clip["end"] + 0.25)))
    total = sum(e - s for s, e in segs)

    ass_path = out.with_suffix(".ass")
    sub_words = subtitles.remap_words(words if words is not None else clip.get("words") or [], segs)
    pos = "mid" if pl["layout"] in ("split", "screencam") and aspect != "16:9" else "low"
    ass = subtitles.build_ass(sub_words, style, OW, OH, pos)
    vf = []
    if ass:
        ass_path.write_text(ass, encoding="utf-8")
        vf = ["-vf", f"ass={ass_path.name}"]

    a_parts = "".join(f"[1:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS[a{i}];" for i, (s, e) in enumerate(segs))
    a_cat = "".join(f"[a{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=0:a=1,loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
    enc = [which("ffmpeg"), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}",
           "-r", str(OUT_FPS), "-i", "-", "-i", src]
    if info["has_audio"]:
        enc += ["-filter_complex", a_parts + a_cat, "-map", "0:v", "-map", "[aout]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    else:
        enc += ["-map", "0:v"]
    enc += vf + encoder_args() + ["-movflags", "+faststart", "-shortest", out.name]
    p = subprocess.Popen(enc, stdin=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(out.parent),
                         creationflags=NO_WINDOW)

    done = 0.0
    try:
        for s, e in segs:
            dec = [which("ffmpeg"), "-v", "error", "-ss", f"{s:.3f}", "-i", src, "-t", f"{e - s:.3f}",
                   "-vf", f"fps={OUT_FPS}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
            d = subprocess.Popen(dec, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
            size = vw * vh * 3
            n = 0
            while True:
                buf = d.stdout.read(size)
                if len(buf) < size:
                    break
                frame = np.frombuffer(buf, np.uint8).reshape(vh, vw, 3)
                t = s + n / OUT_FPS
                p.stdin.write(np.ascontiguousarray(compose(frame, pl, t, OW, OH, manual_x)).tobytes())
                n += 1
                if on_progress and n % 15 == 0:
                    on_progress(min(0.99, (done + n / OUT_FPS) / total))
            d.wait()
            done += e - s
        p.stdin.close()
    except BrokenPipeError:
        pass
    err = p.stderr.read().decode("utf-8", "replace")
    if p.wait() != 0:
        raise RuntimeError(f"ffmpeg no pudo generar el clip: {err[-1200:]}")
    thumb = out.with_suffix(".jpg")
    run([which("ffmpeg"), "-y", "-v", "error", "-ss", f"{min(1.5, total / 3):.2f}", "-i", str(out),
         "-frames:v", "1", "-vf", "scale=360:-2", str(thumb)])
    return {"path": str(out), "thumb": str(thumb), "layout": lay, "aspect": aspect, "style": style}
