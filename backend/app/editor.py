"""Editor de clips: recortes, cortes, cámara lenta, zoom, textos, subtítulos editables, música y color.

Todo se aplica en una sola pasada de ffmpeg sobre el vídeo original (sin degradar calidad por reexportar).
El estado de edición es un JSON guardado en el clip (`clips.edit`); la pantalla del editor lo modifica y
`render_edit` lo convierte en un MP4.

Tiempos:
  - start / end / cuts / slowmo[].s,e  -> segundos del VÍDEO ORIGINAL.
  - zoom[].t y texts[].t               -> segundos del CLIP EDITADO (lo que se ve en la línea de tiempo final).
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from . import subtitles
from .media import NO_WINDOW, encoder_args, run, which
from .render import OUT_FPS, SIZES

DEFAULTS = {
    "aspect": "9:16", "layout": "fit", "fill_x": 0.5, "use_region": True,
    "cuts": [], "slowmo": [], "speed": 1.0, "zoom": [], "texts": [],
    "words": None, "style": "impacto", "sub_pos": "low",
    "volume": 1.0, "music": None, "color": {"brightness": 0.0, "contrast": 1.0, "saturation": 1.0},
    "fade": True, "sfx": [], "denoise": False, "logo": None,
    "emojis": [], "motion": {"bar": False, "pop": False}, "dub": None, "broll": [],
}


def _num(v, lo, hi, default):
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return default


def clean(edit: dict | None, clip: dict, duration: float) -> dict:
    e = {**DEFAULTS, **(edit or {})}
    e["start"] = _num(e.get("start", clip["start"]), 0, duration, clip["start"])
    e["end"] = _num(e.get("end", clip["end"]), e["start"] + 0.5, duration, min(duration, clip["end"]))
    e["speed"] = _num(e["speed"], 0.25, 4, 1.0)
    e["volume"] = _num(e["volume"], 0, 3, 1.0)
    e["fill_x"] = _num(e["fill_x"], 0, 1, 0.5)
    e["cuts"] = [[_num(a, 0, duration, 0), _num(b, 0, duration, 0)] for a, b in e["cuts"] if b > a]
    e["slowmo"] = [{"s": _num(x["s"], 0, duration, 0), "e": _num(x["e"], 0, duration, 0),
                    "speed": _num(x.get("speed", 0.4), 0.1, 1, 0.4)} for x in e["slowmo"] if x["e"] > x["s"]]
    e["zoom"] = [{"t": _num(z["t"], 0, 3600, 0), "d": _num(z.get("d", 1.2), 0.2, 10, 1.2),
                  "scale": _num(z.get("scale", 1.3), 1.05, 3, 1.3)} for z in e["zoom"]]
    e["texts"] = [{"text": str(t.get("text", ""))[:200], "t": _num(t.get("t", 0), 0, 3600, 0),
                   "d": _num(t.get("d", 3), 0.3, 60, 3), "x": _num(t.get("x", 0.5), 0, 1, 0.5),
                   "y": _num(t.get("y", 0.2), 0, 1, 0.2), "size": _num(t.get("size", 60), 16, 200, 60),
                   "color": str(t.get("color", "#FFFFFF"))[:7], "box": bool(t.get("box", False)),
                   "bg": (str(t["bg"])[:7] if t.get("bg") else None)}
                  for t in e["texts"] if str(t.get("text", "")).strip()]
    e["sfx"] = [{"t": _num(s.get("t", 0), 0, 3600, 0), "kind": s.get("kind") if s.get("kind") in ("boom", "whoosh") else "boom"}
                for s in (e.get("sfx") or [])][:12]
    e["denoise"] = bool(e.get("denoise"))
    lg = e.get("logo")
    e["logo"] = ({"file": Path(str(lg.get("file", ""))).name, "pos": lg.get("pos") if lg.get("pos") in ("tl", "tr", "bl", "br") else "tr",
                  "size": _num(lg.get("size", 0.14), 0.05, 0.4, 0.14)} if lg and lg.get("file") else None)
    e["emojis"] = [{"t": _num(m.get("t", 0), 0, 3600, 0), "d": _num(m.get("d", 1.5), 0.3, 10, 1.5),
                    "emoji": str(m.get("emoji", ""))[:8], "x": _num(m.get("x", 0.5), 0, 1, 0.5),
                    "y": _num(m.get("y", 0.35), 0, 1, 0.35), "size": _num(m.get("size", 0.18), 0.05, 0.5, 0.18)}
                   for m in (e.get("emojis") or []) if str(m.get("emoji", "")).strip()][:12]
    mo = e.get("motion") or {}
    e["motion"] = {"bar": bool(mo.get("bar")), "pop": bool(mo.get("pop"))}
    dub = e.get("dub")
    e["dub"] = ({"on": True, "lang": str(dub.get("lang", "en"))[:5], "dir": Path(str(dub.get("dir", ""))).name,
                 "lines": [{"t": _num(x.get("t", 0), 0, 3600, 0), "d": _num(x.get("d", 1), 0.3, 60, 1),
                            "file": Path(str(x.get("file", ""))).name, "dur": _num(x.get("dur", 1), 0.1, 120, 1)}
                           for x in dub.get("lines", []) if x.get("file")]}
                if dub and dub.get("on") and dub.get("lines") else None)
    e["broll"] = [{"t": _num(b.get("t", 0), 0, 3600, 0), "d": _num(b.get("d", 2.5), 0.5, 8, 2.5),
                   "file": Path(str(b.get("file", ""))).name} for b in (e.get("broll") or []) if b.get("file")][:6]
    c = e.get("color") or {}
    e["color"] = {"brightness": _num(c.get("brightness", 0), -0.5, 0.5, 0.0),
                  "contrast": _num(c.get("contrast", 1), 0.5, 2, 1.0),
                  "saturation": _num(c.get("saturation", 1), 0, 3, 1.0)}
    return e


def pieces(e: dict) -> list[tuple[float, float, float]]:
    """Trozos (inicio, fin, velocidad) del original que se conservan, con cortes y cámara lenta aplicados."""
    cur, kept = e["start"], []
    for cs, ce in sorted(e["cuts"]):
        if ce <= cur or cs >= e["end"]:
            continue
        if cs > cur:
            kept.append((cur, min(cs, e["end"])))
        cur = max(cur, ce)
    if cur < e["end"]:
        kept.append((cur, e["end"]))
    out = []
    for s, en in kept:
        pts = sorted({s, en, *[p for sm in e["slowmo"] for p in (sm["s"], sm["e"]) if s < p < en]})
        for a, b in zip(pts, pts[1:]):
            if b - a < 0.05:
                continue
            mid = (a + b) / 2
            sp = next((sm["speed"] for sm in e["slowmo"] if sm["s"] <= mid <= sm["e"]), 1.0)
            out.append((a, b, sp * e["speed"]))
    return out


def out_duration(e: dict) -> float:
    return sum((b - a) / sp for a, b, sp in pieces(e))


def remap(words: list[dict], pcs: list[tuple[float, float, float]]) -> list[dict]:
    """Palabras del original -> línea de tiempo del clip editado."""
    out, off = [], 0.0
    for a, b, sp in pcs:
        for w in words:
            if w["s"] >= a - 0.05 and w["e"] <= b + 0.05:
                out.append({**w, "s": round(off + (w["s"] - a) / sp, 3),
                            "e": round(off + (min(w["e"], b) - a) / sp, 3)})
        off += (b - a) / sp
    return out


def _atempo(sp: float) -> str:
    parts = []
    while sp < 0.5:
        parts.append("atempo=0.5"); sp /= 0.5
    while sp > 2.0:
        parts.append("atempo=2.0"); sp /= 2.0
    parts.append(f"atempo={sp:.4f}")
    return ",".join(parts)


POP = "\\fscx55\\fscy55\\t(0,170,\\fscx115\\fscy115)\\t(170,300,\\fscx100\\fscy100)"


def _text_events(texts: list[dict], W: int, H: int, pop: bool = False) -> tuple[str, str]:
    """(línea de estilo, eventos) ASS para los textos superpuestos."""
    style = ("Style: Txt,Arial Black,60,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,5,0,5,"
             "20,20,20,1")
    ev = []
    for t in texts:
        col = subtitles._bgr((t["color"].lstrip("#") + "FFFFFF")[:6])
        size = int(H * t["size"] / 1920 * (1 if H >= W else 1.4))
        tag = f"\\an5\\pos({int(W * t['x'])},{int(H * t['y'])})\\fs{size}\\c{col}\\fad(150,150)" + (POP if pop else "")
        if t.get("bg"):
            bc = subtitles._bgr((t["bg"].lstrip("#") + "000000")[:6])
            tag += f"\\bord16\\3c{bc}\\4c{bc}\\shad0"
        elif t["box"]:
            tag += "\\bord14\\3c&H96000000&\\4c&H96000000&"
        txt = subtitles._esc(t["text"]).replace("\n", "\\N")
        ev.append(f"Dialogue: 1,{subtitles._ts(t['t'])},{subtitles._ts(t['t'] + t['d'])},Txt,,0,0,0,,{{{tag}}}{txt}")
    return style, "\n".join(ev)


def build_ass(e: dict, words: list[dict], W: int, H: int) -> str:
    base = subtitles.build_ass(words, e["style"], W, H, e["sub_pos"]) if words else ""
    if not e["texts"]:
        return base
    style, events = _text_events(e["texts"], W, H, e["motion"]["pop"])
    if not base:
        base = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n"
                "ScaledBorderAndShadow: yes\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, "
                "SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, "
                "Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
                "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    base = base.replace("\n\n[Events]", f"\n{style}\n\n[Events]", 1)
    return base.rstrip("\n") + "\n" + events + "\n"


def render_edit(src: str, clip: dict, edit: dict, out: Path, info: dict, region=None,
                words: list[dict] | None = None, music_path: str | None = None, logo_path: str | None = None,
                on_progress=None) -> dict:
    e = clean(edit, clip, info["duration"])
    OW, OH = SIZES.get(e["aspect"], SIZES["9:16"])
    pcs = pieces(e)
    if not pcs:
        raise RuntimeError("No queda nada del clip: revisa los cortes.")
    total = sum((b - a) / sp for a, b, sp in pcs)
    base = min(a for a, _, _ in pcs)
    last = max(b for _, b, _ in pcs)
    has_a = info["has_audio"]
    n = len(pcs)

    fc = ""
    for i, (a, b, sp) in enumerate(pcs):
        fc += f"[0:v]trim={a - base:.3f}:{b - base:.3f},setpts=(PTS-STARTPTS)/{sp:.4f},fps={OUT_FPS}[v{i}];"
        if has_a:
            fc += f"[0:a]atrim={a - base:.3f}:{b - base:.3f},asetpts=PTS-STARTPTS,{_atempo(sp)}[a{i}];"
    fc += "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vc];"
    if region and e["use_region"]:
        fc += (f"[vc]crop=trunc(iw*{region[2]}/2)*2:trunc(ih*{region[3]}/2)*2:"
               f"iw*{region[0]}:ih*{region[1]}[vc];")
    if e["layout"] == "fill":
        fc += (f"[vc]scale=-2:{OH}:force_original_aspect_ratio=increase,"
               f"crop={OW}:{OH}:(iw-{OW})*{e['fill_x']:.3f}:(ih-{OH})/2[vo];")
    else:
        fc += (f"[vc]split[x][y];[x]scale={OW}:{OH}:force_original_aspect_ratio=increase,crop={OW}:{OH},"
               f"boxblur=24:6,eq=brightness=-0.18[bg];"
               f"[y]scale={OW}:{OH}:force_original_aspect_ratio=decrease:flags=bicubic[fg];"
               f"[bg][fg]overlay=(W-w)/2:(H-h)/2[vo];")
    chain = []
    if e["zoom"]:
        z = "1" + "".join(
            f"+{zz['scale'] - 1:.3f}*gte(t,{zz['t']:.2f})*lte(t,{zz['t'] + zz['d']:.2f})"
            f"*sin(PI*clip((t-{zz['t']:.2f})/{zz['d']:.2f},0,1))" for zz in e["zoom"])
        chain.append(f"scale=w='trunc({OW}*({z})/2)*2':h='trunc({OH}*({z})/2)*2':eval=frame,crop={OW}:{OH}")
    c = e["color"]
    if (c["brightness"], c["contrast"], c["saturation"]) != (0.0, 1.0, 1.0):
        chain.append(f"eq=brightness={c['brightness']:.2f}:contrast={c['contrast']:.2f}:saturation={c['saturation']:.2f}")
    if e["fade"]:
        chain.append(f"fade=t=in:st=0:d=0.25,fade=t=out:st={max(0, total - 0.3):.2f}:d=0.3")
    sub_words = e["words"] if e["words"] is not None else remap(words or clip.get("words") or [], pcs)
    ass = build_ass(e, sub_words, OW, OH)
    ass_path = out.with_suffix(".ass")
    ass_f = None
    if ass:
        ass_path.write_text(ass, encoding="utf-8")
        ass_f = f"ass={ass_path.name}"
    cmd = [which("ffmpeg"), "-y", "-v", "error", "-progress", "pipe:1", "-nostats", "-ss", f"{max(0, base):.3f}",
           "-t", f"{last - base:.3f}", "-i", src]
    idx = 1  # siguiente número de entrada de ffmpeg

    from . import config as _cfg
    from . import extras
    cur = "p0"
    fc += f"[vo]{','.join(chain) if chain else 'null'}[p0];"
    nl = 0

    def nxt() -> str:
        nonlocal nl
        nl += 1
        return f"o{nl}"

    # B-roll de stock: tapa la imagen unos segundos (el audio sigue)
    for b in e["broll"]:
        bp = extras.BROLL_DIR / b["file"]
        if not bp.exists():
            continue
        cmd += ["-t", f"{b['d']:.2f}", "-i", str(bp)]
        lab = nxt()
        fc += (f"[{idx}:v]scale={OW}:{OH}:force_original_aspect_ratio=increase,crop={OW}:{OH},fps={OUT_FPS},"
               f"setpts=PTS-STARTPTS+{b['t']:.2f}/TB[br{idx}];"
               f"[{cur}][br{idx}]overlay=enable='between(t,{b['t']:.2f},{b['t'] + b['d']:.2f})':eof_action=pass[{lab}];")
        cur, idx = lab, idx + 1
    # Emojis
    for m in e["emojis"]:
        ep = extras.emoji_png(m["emoji"])
        if not ep:
            continue
        w = int(OW * m["size"])
        cmd += ["-framerate", str(OUT_FPS), "-loop", "1", "-t", f"{total:.2f}", "-i", str(ep)]
        lab = nxt()
        cx, cy = int(OW * m["x"]), int(OH * m["y"])
        fc += (f"[{idx}:v]scale={w}:-1,format=rgba[em{idx}];"
               f"[{cur}][em{idx}]overlay=x={cx}-w/2:y='{cy}-h/2-{int(OH * 0.012)}*sin(PI*clip((t-{m['t']:.2f})/{m['d']:.2f},0,1))':"
               f"enable='between(t,{m['t']:.2f},{m['t'] + m['d']:.2f})'[{lab}];")
        cur, idx = lab, idx + 1
    # Subtítulos y textos (por encima de B-roll y emojis)
    if ass_f:
        lab = nxt()
        fc += f"[{cur}]{ass_f}[{lab}];"
        cur = lab
    # Logo
    lg = e["logo"]
    if lg and logo_path:
        cmd += ["-i", logo_path]
        lw = int(OW * lg["size"])
        m = int(OW * 0.04)
        ox = f"{m}" if lg["pos"] in ("tl", "bl") else f"W-w-{m}"
        oy = f"{m + int(OH * 0.04)}" if lg["pos"] in ("tl", "tr") else f"H-h-{m + int(OH * 0.1)}"
        lab = nxt()
        fc += f"[{idx}:v]scale={lw}:-1[lg];[{cur}][lg]overlay={ox}:{oy}[{lab}];"
        cur, idx = lab, idx + 1
    # Gráfico en movimiento: barra de progreso que avanza durante el clip
    if e["motion"]["bar"]:
        bh = max(6, int(OH * 0.006))
        cmd += ["-f", "lavfi", "-i", f"color=c=0xC6FF3D:s={OW}x{bh}:r={OUT_FPS}:d={total:.2f}"]
        fc += f"[{cur}][{idx}:v]overlay=x='-w+w*t/{total:.2f}':y=H-h-{int(OH * 0.045)}[vout]"
        idx += 1
    else:
        fc += f"[{cur}]null[vout]"

    maps = ["-map", "[vout]"]
    mix_labels: list[str] = []
    fa = ""
    if has_a:
        dn = "afftdn=nf=-28," if e["denoise"] else ""
        vol = e["volume"] * (0.12 if e["dub"] else 1.0)  # con doblaje, la voz original queda de fondo
        fa += "".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1,{dn}volume={vol:.2f}[am];"
        mix_labels.append("am")
    if e["dub"]:
        for k, ln in enumerate(e["dub"]["lines"]):
            dp = extras.DUB_DIR / e["dub"]["dir"] / ln["file"]
            if not dp.exists():
                continue
            fit = max(1.0, min(1.7, ln["dur"] / ln["d"]))
            ms = int(ln["t"] * 1000)
            cmd += ["-i", str(dp)]
            fa += f"[{idx}:a]aresample=48000,{_atempo(fit)},volume=1.6,adelay={ms}|{ms}[db{k}];"
            mix_labels.append(f"db{k}")
            idx += 1
    if music_path:
        mv = _num((e.get("music") or {}).get("volume", 0.2), 0, 2, 0.2)
        cmd += ["-stream_loop", "-1", "-i", music_path]
        fa += f"[{idx}:a]volume={mv:.2f},atrim=0:{total:.2f}[mu];"
        mix_labels.append("mu")
        idx += 1
    for k, s in enumerate(e["sfx"]):
        if s["kind"] == "whoosh":
            src_f = "anoisesrc=d=0.55:c=pink:a=0.6:r=48000,highpass=f=600,afade=t=in:d=0.25,afade=t=out:st=0.25:d=0.3,volume=0.7"
        else:
            src_f = "aevalsrc='0.95*sin(2*PI*(95-70*t)*t)*exp(-7*t)':d=0.6:s=48000"
        cmd += ["-f", "lavfi", "-i", src_f]
        ms = int(max(0, s["t"] - 0.05) * 1000)
        fa += f"[{idx}:a]adelay={ms}|{ms}[sx{k}];"
        mix_labels.append(f"sx{k}")
        idx += 1
    if mix_labels:
        if len(mix_labels) > 1:
            fa += "".join(f"[{x}]" for x in mix_labels) + \
                  f"amix=inputs={len(mix_labels)}:duration={'first' if has_a else 'longest'}:normalize=0[mix];"
            last_lab = "mix"
        else:
            last_lab = mix_labels[0]
        fa += f"[{last_lab}]loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
        fc += ";" + fa
        maps += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    cmd += ["-filter_complex", fc, *maps, "-t", f"{total:.3f}", *encoder_args(), "-movflags", "+faststart", out.name]

    errf = out.with_suffix(".log")
    with open(errf, "wb") as ef:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=ef, cwd=str(out.parent), creationflags=NO_WINDOW)
        for line in p.stdout:
            if line.startswith(b"out_time_us=") and on_progress:
                try:
                    on_progress(min(0.99, int(line.split(b"=")[1]) / 1e6 / total))
                except ValueError:
                    pass
        rc = p.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg no pudo generar el clip editado: {errf.read_text(errors='replace')[-1200:]}")
    errf.unlink(missing_ok=True)
    thumb = out.with_suffix(".jpg")
    run([which("ffmpeg"), "-y", "-v", "error", "-ss", f"{min(1.5, total / 3):.2f}", "-i", str(out),
         "-frames:v", "1", "-vf", "scale=360:-2", str(thumb)])
    return {"path": str(out), "thumb": str(thumb), "layout": e["layout"], "aspect": e["aspect"],
            "style": e["style"], "duration": round(total, 2)}
