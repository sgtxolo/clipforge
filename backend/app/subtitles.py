"""Subtítulos animados ASS con la palabra actual resaltada."""
from __future__ import annotations

STYLES = {
    # nombre: (fuente, tamaño relativo, color base, color resaltado, contorno, mayúsculas, animación)
    "impacto": {"label": "Impacto", "font": "Arial Black", "size": 0.062, "base": "FFFFFF",
                "hi": "00E5FF", "outline": 6, "upper": True, "pop": True, "box": False},
    "neon": {"label": "Neón", "font": "Segoe UI Black", "size": 0.058, "base": "FFFFFF",
             "hi": "39FF14", "outline": 4, "upper": False, "pop": True, "box": False, "glow": True},
    "karaoke": {"label": "Karaoke", "font": "Arial Black", "size": 0.056, "base": "9A9A9A",
                "hi": "FFFFFF", "outline": 4, "upper": True, "pop": False, "box": False},
    "caja": {"label": "Caja", "font": "Segoe UI Semibold", "size": 0.052, "base": "FFFFFF",
             "hi": "FFD400", "outline": 0, "upper": False, "pop": False, "box": True},
    "minimal": {"label": "Minimal", "font": "Segoe UI", "size": 0.046, "base": "FFFFFF",
                "hi": "FFFFFF", "outline": 2, "upper": False, "pop": False, "box": False, "under": True},
    "ninguno": {"label": "Sin subtítulos"},
}


def _bgr(hex_rgb: str) -> str:
    r, g, b = hex_rgb[0:2], hex_rgb[2:4], hex_rgb[4:6]
    return f"&H00{b}{g}{r}".upper()


def _ts(t: float) -> str:
    t = max(0.0, t)
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _esc(t: str) -> str:
    return t.replace("\\", "").replace("{", "(").replace("}", ")")


def chunk(words: list[dict], max_words: int = 3, max_chars: int = 18) -> list[list[dict]]:
    out, cur = [], []
    for w in words:
        cur.append(w)
        text = " ".join(x["w"] for x in cur)
        brk = w["w"][-1:] in ".?!,;:"
        if len(cur) >= max_words or len(text) >= max_chars or brk:
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def build_ass(words: list[dict], style: str, W: int, H: int, pos: str = "low",
              max_words: int = 3) -> str:
    st = STYLES.get(style, STYLES["impacto"])
    if style == "ninguno" or not words:
        return ""
    size = int(H * st["size"]) if H >= W else int(H * st["size"] * 1.5)
    align, mv = (2, int(H * 0.2)) if pos == "low" else (5, 0)
    border_style = 3 if st.get("box") else 1
    back = "&H64000000" if st.get("box") else "&H80000000"
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{st['font']},{size},{_bgr(st['base'])},{_bgr(st['hi'])},&H00000000,{back},-1,0,0,0,100,100,0,0,{border_style},{st['outline'] if not st.get('box') else 12},{2 if not st.get('box') else 0},{align},{int(W*0.06)},{int(W*0.06)},{mv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    hi = _bgr(st["hi"])
    base = _bgr(st["base"])
    posx = f"\\pos({W // 2},{H - mv})" if pos == "low" else f"\\pos({W // 2},{int(H * (0.5 if pos == 'mid' else 0.56))})"
    for grp in chunk(words, max_words):
        for i, w in enumerate(grp):
            s = w["s"]
            e = grp[i + 1]["s"] if i + 1 < len(grp) else w["e"] + 0.15
            parts = []
            for j, x in enumerate(grp):
                txt = _esc(x["w"].upper() if st.get("upper") else x["w"])
                if j == i:
                    tag = f"{{\\c&H00000000&\\3c{hi}" if st.get("box") else f"{{\\c{hi}"
                    if st.get("pop"):
                        tag += "\\fscx112\\fscy112\\t(0,90,\\fscx122\\fscy122)\\t(90,180,\\fscx112\\fscy112)"
                    if st.get("glow"):
                        tag += f"\\3c{hi}\\blur3"
                    if st.get("under"):
                        tag += "\\u1"
                    parts.append(tag + "}" + txt + f"{{\\c{base}\\fscx100\\fscy100\\u0\\blur0\\3c&H00000000&}}")
                elif j < i and style == "karaoke":
                    parts.append(f"{{\\c{hi}}}{txt}{{\\c{base}}}")
                else:
                    parts.append(txt)
            lines.append(f"Dialogue: 0,{_ts(s)},{_ts(e)},Main,,0,0,0,,{{\\an{align}{posx}}}" + " ".join(parts))
    return header + "\n".join(lines) + "\n"


def remap_words(words: list[dict], segments: list[tuple[float, float]]) -> list[dict]:
    """Pasa tiempos del vídeo original a la línea de tiempo del clip (con gancho inicial)."""
    out, off = [], 0.0
    for s, e in segments:
        for w in words:
            if w["s"] >= s - 0.05 and w["e"] <= e + 0.05:
                out.append({**w, "s": round(w["s"] - s + off, 3), "e": round(min(w["e"], e) - s + off, 3)})
        off += e - s
    return out
