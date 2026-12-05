"""Selección y puntuación de clips.

1. Se divide la transcripción en frases (puntuación y pausas).
2. Se generan candidatos de frases completas dentro del rango de duración.
3. Si un candidato empieza dependiendo de algo anterior ("pero eso...", "y entonces..."),
   se añade la frase previa como contexto; si aun así no se entiende solo, se descarta.
4. Se puntúa gancho, fluidez, valor y tendencia (estimada: no hay datos reales) y se explica.
5. Se aplica lo aprendido de los descartes del usuario.
6. Se eliminan solapes y se devuelven los mejores.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

# ----------------------------------------------------------------- vocabulario
FILLERS = {
    "es": {"eh", "em", "emm", "mmm", "mm", "este", "o sea", "bueno", "pues", "vale", "en plan",
           "tipo", "digamos", "sabes", "vale?", "ehh", "ah", "osea"},
    "en": {"um", "uh", "uhm", "like", "you know", "i mean", "basically", "actually", "so", "er"},
}
DEPENDENT_START = {
    "es": ["y", "pero", "entonces", "pues", "porque", "así que", "asi que", "por eso", "además",
           "ademas", "también", "tambien", "eso", "esto", "esa", "ese", "esos", "esas", "ello",
           "él", "ella", "ellos", "ellas", "aquello", "como te decía", "como decía", "como decia",
           "sino", "ni", "aunque", "luego", "después", "despues", "en cambio", "sin embargo", "o sea",
           "lo que", "de hecho", "le", "les", "ahí", "ahi", "primero", "segundo", "tercero",
           "cuarto", "por último", "por ultimo", "finalmente", "en segundo lugar", "en tercer lugar"],
    "en": ["and", "but", "so", "because", "that", "this", "it", "they", "he", "she", "also",
           "then", "which", "those", "these", "or", "as i said", "anyway"],
}
STOP = set("""a al algo algunas algunos ante antes como con contra cual cuando de del desde donde
durante e el ella ellas ellos en entre era eran es esa esas ese eso esos esta estaba estado estan
estar este esto estos fue fueron ha hace hacer han hasta hay la las le les lo los mas me mi mis
mucho muy nada ni no nos nosotros o os otra otro para pero poco por porque que quien se sea ser
si sin sobre solo son su sus tambien te tengo tiene tienen todo todos tu tus un una uno unos y ya
yo voy vamos va así asi aquí aqui ahora entonces bueno pues vale cosa cosas decir dice digo creo
the a an and or but of to in on at for with is are was were be been it this that you i we they he
she my your our their me him her them so if not do does did have has had just really very can will
would there what when how why which who""".split())
HOOK_WORDS = {"secreto", "error", "errores", "nunca", "siempre", "nadie", "todos", "mejor", "peor",
              "truco", "trucos", "clave", "verdad", "problema", "increíble", "increible", "dinero",
              "gratis", "rápido", "rapido", "fácil", "facil", "imposible", "cambió", "cambio",
              "descubrí", "descubri", "deja", "dejar", "deberías", "deberias", "mito", "real",
              "nadie", "jamás", "jamas", "brutal", "loco", "locura", "atención", "ojo", "cuidado",
              "secret", "mistake", "never", "always", "nobody", "best", "worst", "truth", "free",
              "stop", "why", "how", "crazy", "insane"}
VALUE_WORDS = {"cómo", "como", "paso", "pasos", "consejo", "consejos", "truco", "clave", "error",
               "razón", "razon", "razones", "ejemplo", "dato", "datos", "porcentaje", "aprendí",
               "aprendi", "lección", "leccion", "método", "metodo", "estrategia", "funciona",
               "resultado", "resultados", "importante", "primero", "segundo", "tercero", "por qué",
               "step", "tip", "tips", "reason", "example", "learned", "strategy", "works", "result"}
TYPE_WORDS = {
    "podcast": {"opinión", "opinion", "historia", "creo", "pienso", "experiencia", "vida",
                "aprendí", "verdad", "sentí", "senti", "momento", "polémica", "debate"},
    "vlog": {"hoy", "fui", "fuimos", "vimos", "increíble", "viaje", "llegamos", "día", "dia",
             "mirad", "mira", "ciudad", "casa", "comida"},
    "tutorial": {"paso", "primero", "haz", "clic", "click", "configura", "abre", "selecciona",
                 "botón", "boton", "menú", "menu", "archivo", "pantalla", "herramienta", "atajo"},
    "producto": {"precio", "calidad", "funciona", "recomiendo", "característica", "batería",
                 "bateria", "diseño", "diseno", "comprar", "merece", "pena", "vale", "euros",
                 "oferta", "pros", "contras", "review"},
}
# Temas con interés sostenido. NO son datos reales de tendencias: es una heurística.
EVERGREEN = {"ia", "inteligencia", "artificial", "chatgpt", "dinero", "ahorro", "ahorrar",
             "invertir", "salud", "dieta", "productividad", "tecnología", "tecnologia", "móvil",
             "movil", "iphone", "android", "emprender", "negocio", "empresa", "trabajo", "fitness",
             "gimnasio", "receta", "viaje", "viajar", "relaciones", "pareja", "psicología",
             "psicologia", "motivación", "motivacion", "hábitos", "habitos", "redes", "tiktok",
             "youtube", "instagram", "crypto", "bitcoin", "casa", "alquiler", "sueldo", "ai",
             "money", "health", "business", "habits", "phone", "travel"}
EMOTION = {"increíble", "increible", "brutal", "miedo", "odio", "amo", "loco", "locura", "polémica",
           "polemica", "escándalo", "escandalo", "llorar", "risa", "gracioso", "sorpresa",
           "impactante", "shock", "crazy", "insane", "love", "hate"}

DURATIONS = {
    "auto": (15, 75, 45),
    "corto": (10, 30, 22),
    "medio": (30, 60, 45),
    "largo": (60, 90, 75),
    "extra": (90, 180, 120),
}
DISCARD_REASONS = {
    "gancho": "Gancho flojo",
    "contexto": "No se entiende solo",
    "valor": "Aburrido o poco valor",
    "tema": "El tema no me interesa",
    "largo": "Demasiado largo",
    "corto": "Demasiado corto",
    "calidad": "Mala calidad de audio o imagen",
    "otro": "Otro motivo",
}


def norm(t: str) -> str:
    t = t.lower().strip(" .,;:!?¡¿\"'()[]…-–—")
    return t


def strip_accents(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def kw_count(k: str, plain: str) -> int:
    return len(re.findall(rf"(?<!\w){re.escape(k)}(?!\w)", plain))


def content_tokens(text: str) -> list[str]:
    toks = [norm(w) for w in re.findall(r"[\wáéíóúüñÁÉÍÓÚÜÑ']+", text.lower())]
    return [t for t in toks if len(t) > 3 and t not in STOP and not t.isdigit()]


# ----------------------------------------------------------------- frases
def sentences(words: list[dict]) -> list[dict]:
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        gap = (nxt["s"] - w["e"]) if nxt else 99
        end_punct = w["w"].rstrip()[-1:] in ".?!…"
        too_long = cur[-1]["e"] - cur[0]["s"] > 20 and (w["w"].endswith(",") or gap > 0.35)
        if end_punct or gap > 0.9 or too_long:
            text = " ".join(x["w"] for x in cur).strip()
            out.append({"s": cur[0]["s"], "e": cur[-1]["e"], "text": text, "words": cur,
                        "q": "?" in text})
            cur = []
    if cur:
        out.append({"s": cur[0]["s"], "e": cur[-1]["e"], "text": " ".join(x["w"] for x in cur),
                    "words": cur, "q": False})
    return out


def starts_dependent(text: str, lang: str, strict: bool = False) -> bool:
    t = text.lower().lstrip("¿¡\"' ")
    lst = DEPENDENT_START.get(lang[:2], DEPENDENT_START["es"])
    for d in sorted(lst, key=len, reverse=True):
        if t == d or t.startswith(d + " ") or t.startswith(d + ","):
            return True
    first = [norm(x) for x in t.split()[:3]]
    # "Con estos tres pasos…", "Por eso…": demostrativos que remiten a algo ya dicho
    if not text.rstrip().endswith("?") and any(x in ANAPHORA for x in first[1:]):
        return True
    if strict:  # aprendido de descartes "no se entiende solo"
        first = [norm(x) for x in t.split()[:4]]
        if any(x in {"eso", "esto", "él", "ella", "lo", "le", "it", "that", "this"} for x in first):
            return True
    return False


ANAPHORA = {"estos", "estas", "eso", "esto", "esos", "esas", "aquello", "aquellos", "dicho",
            "dichos", "mismo", "anterior", "those", "these"}
HASHTAG_STOP = {"sabes", "primero", "segundo", "tercero", "empezar", "quería", "queria", "contaros",
                "decir", "hacer", "tener", "mucho", "mucha", "muchos", "siempre", "nunca", "porque",
                "comun", "común", "versión", "version", "final", "cosas", "gente", "mayoría", "mayoria",
                "semana", "cinco", "horas", "veces", "mejor", "manera", "forma", "mirad", "fuimos"}


TOPIC_END = ("otro día", "otro dia", "otro vídeo", "otro video", "cambiando de tema", "otra cosa",
             "siguiente tema", "pasemos a", "dicho esto", "next video", "another time")


def is_topic_break(prev_text: str, next_text: str) -> bool:
    p = prev_text.lower()
    n = next_text.lower()
    return any(x in p for x in TOPIC_END) or n.startswith(("cambiando de tema", "por otro lado",
                                                           "otra cosa", "bueno, pues"))


def ends_badly(text: str, lang: str) -> bool:
    last = norm(text.split()[-1]) if text.split() else ""
    return last in {"y", "pero", "que", "porque", "de", "el", "la", "un", "una", "o", "and", "but",
                    "the", "to", "of", "because"}


# ----------------------------------------------------------------- métricas
def _count_fillers(words: list[dict], lang: str) -> int:
    fl = FILLERS.get(lang[:2], FILLERS["es"])
    toks = [norm(w["w"]) for w in words]
    n = sum(1 for t in toks if t in fl)
    joined = " ".join(toks)
    n += sum(joined.count(f) for f in fl if " " in f)
    return n


def score_hook(first: dict, text_all: str, kws: set[str], lang: str) -> tuple[int, str]:
    t = first["text"]
    toks = [norm(x) for x in t.split()]
    s, why = 45, []
    if first["q"]:
        s += 15; why.append("empieza con una pregunta")
    if re.search(r"\d", t):
        s += 10; why.append("incluye una cifra")
    hw = [x for x in toks if x in HOOK_WORDS]
    if hw:
        s += min(20, 8 * len(hw)); why.append(f"palabras con fuerza ({', '.join(dict.fromkeys(hw))})")
    if any(x in {"tú", "tu", "te", "you", "your", "vosotros", "os"} for x in toks):
        s += 8; why.append("habla directamente al espectador")
    if kws and any(kw_count(k, strip_accents(t.lower())) for k in kws):
        s += 10; why.append("menciona tus palabras clave al inicio")
    n = len(toks)
    if n <= 14:
        s += 8; why.append("primera frase corta y directa")
    elif n > 30:
        s -= 12; why.append("la primera frase es larga y tarda en arrancar")
    if toks and toks[0] in FILLERS.get(lang[:2], FILLERS["es"]):
        s -= 15; why.append("arranca con una muletilla")
    if not why:
        why.append("arranque neutro, sin pregunta, cifra ni frase llamativa")
    return max(0, min(100, s)), "Gancho: " + "; ".join(why) + "."


def score_flow(words: list[dict], text: str, lang: str) -> tuple[int, str]:
    dur = max(0.1, words[-1]["e"] - words[0]["s"])
    rate = len(words) / dur
    fillers = _count_fillers(words, lang)
    gaps = sum(1 for a, b in zip(words, words[1:]) if b["s"] - a["e"] > 1.2)
    conf = sum(w.get("p", 0.9) for w in words) / len(words)
    s, why = 75, []
    if 2.2 <= rate <= 3.8:
        s += 10; why.append(f"ritmo ágil ({rate:.1f} palabras/s)")
    elif rate < 1.6:
        s -= 15; why.append(f"ritmo lento ({rate:.1f} palabras/s)")
    else:
        why.append(f"ritmo {rate:.1f} palabras/s")
    fr = fillers / max(1, len(words))
    if fr > 0.04:
        s -= min(25, int(fr * 300)); why.append(f"{fillers} muletillas")
    elif fillers == 0:
        s += 5; why.append("sin muletillas")
    if gaps:
        s -= min(20, gaps * 6); why.append(f"{gaps} pausa(s) largas")
    if ends_badly(text, lang):
        s -= 12; why.append("termina a mitad de idea")
    elif text.rstrip()[-1:] in ".!":
        s += 5; why.append("cierra la idea")
    if conf < 0.7:
        s -= 10; why.append("audio poco claro en algunos tramos")
    return max(0, min(100, s)), "Fluidez: " + "; ".join(why) + "."


def score_value(text: str, kws: set[str], vtype: str) -> tuple[int, str]:
    toks = [norm(x) for x in text.split()]
    plain = strip_accents(text.lower())
    s, why = 40, []
    vw = [t for t in toks if t in VALUE_WORDS]
    if vw:
        s += min(25, 5 * len(vw)); why.append(f"aporta contenido práctico ({', '.join(list(dict.fromkeys(vw))[:4])})")
    tw = [t for t in toks if t in TYPE_WORDS.get(vtype, set())]
    if tw:
        s += min(15, 4 * len(tw)); why.append(f"encaja con el tipo «{vtype}»")
    if kws:
        hits = sum(kw_count(k, plain) for k in kws)
        if hits:
            s += min(20, 7 * hits); why.append(f"{hits} mención(es) de tus palabras clave")
        else:
            s -= 10; why.append("no menciona tus palabras clave")
    ct = content_tokens(text)
    dens = len(set(ct)) / max(1, len(toks))
    if dens > 0.35:
        s += 8; why.append("vocabulario rico")
    elif dens < 0.18:
        s -= 8; why.append("bastante repetitivo")
    if re.search(r"\d", text):
        s += 5; why.append("da datos concretos")
    if not why:
        why.append("contenido general sin una idea práctica clara")
    return max(0, min(100, s)), "Valor: " + "; ".join(why) + "."


def score_trend(text: str, kws: set[str]) -> tuple[int, str]:
    toks = {strip_accents(norm(x)) for x in text.split()}
    ev = sorted({t for t in toks if t in {strip_accents(e) for e in EVERGREEN}})
    em = sorted({t for t in toks if t in {strip_accents(e) for e in EMOTION}})
    s = 40 + min(30, 10 * len(ev)) + min(20, 8 * len(em))
    parts = []
    if ev:
        parts.append(f"temas con interés sostenido ({', '.join(ev[:4])})")
    if em:
        parts.append(f"carga emocional ({', '.join(em[:3])})")
    if not parts:
        parts.append("ningún tema de interés amplio detectado")
    return min(100, s), ("Tendencia (ESTIMADA, sin datos reales de tendencias): "
                         + "; ".join(parts) + ".")


# ----------------------------------------------------------------- aprendizaje
def learning_from_discards(discarded: list[dict]) -> dict:
    reasons = Counter(d.get("discard_reason") or "otro" for d in discarded)
    w = {"hook": 0.35, "flow": 0.20, "value": 0.30, "trend": 0.15}
    w["hook"] += 0.02 * min(5, reasons["gancho"])
    w["value"] += 0.02 * min(5, reasons["valor"])
    w["flow"] += 0.01 * min(5, reasons["calidad"])
    tot = sum(w.values())
    w = {k: v / tot for k, v in w.items()}
    topic_sets = [set(d.get("keywords") or []) for d in discarded if d.get("discard_reason") == "tema"]
    longs = [d["end"] - d["start"] for d in discarded if d.get("discard_reason") == "largo"]
    shorts = [d["end"] - d["start"] for d in discarded if d.get("discard_reason") == "corto"]
    return {
        "weights": w,
        "strict_context": reasons["contexto"] > 0,
        "topics": topic_sets,
        "max_len": (min(longs) * 0.9) if longs else None,
        "min_len": (max(shorts) * 1.1) if shorts else None,
        "hook_floor": 40 + 4 * min(5, reasons["gancho"]) if reasons["gancho"] else 0,
        "count": len(discarded),
        "reasons": dict(reasons),
    }


def _overlap_sets(a: set, b: set) -> float:
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


# ----------------------------------------------------------------- principal
def propose(words: list[dict], settings: dict, learning: dict | None = None) -> list[dict]:
    lang = settings.get("language") or "es"
    if lang == "auto":
        lang = settings.get("detected_language") or "es"
    vtype = settings.get("video_type") or "podcast"
    lo, hi, ideal = DURATIONS.get(settings.get("duration") or "auto", DURATIONS["auto"])
    kws = {strip_accents(k.strip().lower()) for k in (settings.get("keywords") or "").split(",") if k.strip()}
    learning = learning or learning_from_discards([])
    if learning.get("max_len"):
        hi = max(lo + 5, min(hi, learning["max_len"]))
    if learning.get("min_len"):
        lo = min(hi - 5, max(lo, learning["min_len"]))
    W = learning["weights"]

    sents = sentences(words)
    if not sents:
        return []
    cands = []
    for i in range(len(sents)):
        context_note = None
        start_i = i
        if starts_dependent(sents[i]["text"], lang, learning.get("strict_context")):
            # Intentar incluir el contexto anterior (hasta 2 frases)
            ok = False
            for back in (1, 2):
                j = i - back
                if j < 0:
                    break
                if not starts_dependent(sents[j]["text"], lang, learning.get("strict_context")):
                    start_i, ok = j, True
                    context_note = (f"Incluye {back} frase(s) anteriores como contexto porque el momento "
                                    f"empieza con «{' '.join(sents[i]['text'].split()[:3])}…».")
                    break
            if not ok:
                continue  # descartado: depende de algo anterior y no se puede arreglar
        for k in range(start_i, len(sents)):
            if k > start_i and is_topic_break(sents[k - 1]["text"], sents[k]["text"]):
                break  # no mezclar dos temas en un clip
            dur = sents[k]["e"] - sents[start_i]["s"]
            if dur > hi * (1.1 if context_note else 1.0):
                break
            if dur < lo:
                continue
            if ends_badly(sents[k]["text"], lang) and k + 1 < len(sents):
                continue
            cands.append((start_i, k, context_note))

    scored = []
    for a, b, note in cands:
        seg = sents[a:b + 1]
        ws = [w for s in seg for w in s["words"]]
        text = " ".join(s["text"] for s in seg)
        h, he = score_hook(seg[0], text, kws, lang)
        f, fe = score_flow(ws, text, lang)
        v, ve = score_value(text, kws, vtype)
        t, te = score_trend(text, kws)
        dur = seg[-1]["e"] - seg[0]["s"]
        total = W["hook"] * h + W["flow"] * f + W["value"] * v + W["trend"] * t
        total -= abs(dur - ideal) / ideal * 6  # ligera preferencia por la duración ideal
        toks = {w for w, _ in Counter(content_tokens(text)).most_common(12)}
        adj = []
        if learning["topics"]:
            sim = max(_overlap_sets(toks, s) for s in learning["topics"])
            if sim >= 0.3:
                total -= 30 * sim
                adj.append(f"−{30 * sim:.0f} por parecerse a temas que descartaste")
        if learning.get("hook_floor") and h < learning["hook_floor"]:
            total -= 6
            adj.append("−6 porque has descartado clips con gancho flojo")
        scored.append({
            "start": seg[0]["s"], "end": seg[-1]["e"], "score": int(max(0, min(99, round(total)))),
            "scores": {"gancho": h, "fluidez": f, "valor": v, "tendencia": t},
            "explanations": {"gancho": he, "fluidez": fe, "valor": ve, "tendencia": te,
                             "aprendizaje": "; ".join(adj) if adj else ""},
            "context_note": note, "text": text, "words": ws, "sents": seg,
            "keywords": [w for w, _ in Counter(content_tokens(text)).most_common(12)],
        })

    scored.sort(key=lambda c: c["score"], reverse=True)
    picked: list[dict] = []
    total_dur = words[-1]["e"] - words[0]["s"]
    limit = max(3, min(20, int(total_dur / 60 * 1.2) + 2))
    for c in scored:
        if all(_overlap(c, p) < 0.25 for p in picked):
            picked.append(c)
        if len(picked) >= limit:
            break

    for c in picked:
        _metadata(c, kws, vtype)
        c["hook_start"], c["hook_end"] = _teaser(c, lang) if settings.get("hook") else (None, None)
        c.pop("sents", None)
    return picked


def _overlap(a: dict, b: dict) -> float:
    inter = max(0, min(a["end"], b["end"]) - max(a["start"], b["start"]))
    return inter / min(a["end"] - a["start"], b["end"] - b["start"])


def _teaser(c: dict, lang: str) -> tuple[float | None, float | None]:
    """Frase más potente del clip (que no sea la primera) para abrir como gancho."""
    best, bs = None, -1
    for s in c["sents"][1:]:
        d = s["e"] - s["s"]
        if 1.2 <= d <= 5:
            sc, _ = score_hook(s, c["text"], set(), lang)
            if sc > bs:
                best, bs = s, sc
    if best and bs >= 55:
        return best["s"], best["e"]
    return None, None


def _cap(t: str) -> str:
    t = t.strip(" ,.;:¿?¡!\"'")
    return (t[:1].upper() + t[1:]) if t else t


def _metadata(c: dict, kws: set[str], vtype: str) -> None:
    sents = c["sents"]
    # El título sale de una frase autónoma; el arranque del clip tiene preferencia
    pool = [s for s in sents[:4] if not starts_dependent(s["text"], "es") and len(s["text"].split()) >= 4]
    pool = pool or sents[:1]
    best = max(pool, key=lambda s: score_hook(s, "", kws, "es")[0] + (12 if s is sents[0] else 0))
    title = _cap(best["text"])
    if len(title) > 70:
        title = title[:67].rsplit(" ", 1)[0] + "…"
    if best["q"] and not title.endswith("?"):
        title = "¿" + title.lstrip("¿") + "?" if not title.endswith("…") else title
    c["title"] = title
    desc = " ".join(s["text"] for s in sents[:2])
    if len(desc) > 180:
        desc = desc[:177].rsplit(" ", 1)[0] + "…"
    c["description"] = desc + "\n\n👉 Sígueme para más."
    plain = strip_accents(c["text"].lower())
    tags = ["#" + strip_accents(k).replace(" ", "") for k in kws if kw_count(k, plain)][:3]
    base = [k for k in c["keywords"] if len(k) >= 5 and k not in HASHTAG_STOP
            and strip_accents(k) not in HASHTAG_STOP][:5]
    tags += ["#" + strip_accents(k).replace("'", "") for k in base]
    tags += {"podcast": ["#podcast"], "vlog": ["#vlog"], "tutorial": ["#tutorial", "#aprende"],
             "producto": ["#review", "#producto"]}.get(vtype, [])
    tags += ["#shorts", "#viral"]
    c["hashtags"] = list(dict.fromkeys(tags))[:10]
