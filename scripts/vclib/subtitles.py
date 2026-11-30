"""Stage 6: animated ASS subtitles from word timestamps.

Styles
  bold     big uppercase words, current word highlighted + popped, keywords in keyword colour
  minimal  smaller sentence-case words, thin outline, current word tinted, no animation
  karaoke  the whole 1-3 word group shown, a colour fill sweeps across words as they are spoken
"""
from __future__ import annotations

import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

from .common import info, warn
from .moments import STOPWORDS, clean_word

EMOJI = {
    "money": "💰", "cash": "💰", "rich": "💰", "million": "💰", "billion": "💰", "dollars": "💵",
    "love": "❤️", "heart": "❤️", "fire": "🔥", "hot": "🔥", "crazy": "🤯", "insane": "🤯", "mind": "🤯",
    "laugh": "😂", "funny": "😂", "joke": "😂", "dead": "💀", "died": "💀", "secret": "🤫", "truth": "👀",
    "win": "🏆", "winner": "🏆", "best": "🏆", "fail": "❌", "wrong": "❌", "never": "🚫", "stop": "🛑",
    "time": "⏰", "fast": "⚡", "power": "⚡", "brain": "🧠", "smart": "🧠", "think": "🤔", "why": "🤔",
    "happy": "😄", "sad": "😢", "angry": "😡", "scared": "😱", "shock": "😱", "food": "🍔", "work": "💼",
    "rocket": "🚀", "grow": "📈", "growth": "📈", "data": "📊", "phone": "📱", "world": "🌍",
}


def hex_to_ass(color: str, alpha: int = 0) -> str:
    c = color.lstrip("#")
    if len(c) != 6:
        c = "FFFFFF"
    r, g, b = c[0:2], c[2:4], c[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def _color_tag(color: str) -> str:
    c = color.lstrip("#")
    return f"&H{c[4:6]}{c[2:4]}{c[0:2]}&".upper()


@lru_cache(maxsize=1)
def _installed_families() -> tuple[str, ...]:
    if not shutil.which("fc-list"):
        return tuple()
    try:
        out = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return tuple()
    fams = set()
    for line in out.splitlines():
        for f in line.split(","):
            fams.add(f.strip().lower())
    return tuple(sorted(fams))


def _dir_families(fonts_dir: Path) -> list[str]:
    fams = []
    if not fonts_dir.is_dir() or not shutil.which("fc-scan"):
        return fams
    for f in sorted(fonts_dir.glob("*")):
        if f.suffix.lower() in (".ttf", ".otf"):
            try:
                out = subprocess.run(["fc-scan", "--format", "%{family}\n", str(f)], capture_output=True,
                                     text=True, timeout=10).stdout
                fams += [x.strip() for x in out.split(",") if x.strip()]
            except Exception:
                pass
    return fams


def resolve_font(cfg: dict) -> tuple[str, Path | None]:
    sc = cfg["subtitles"]
    fonts_dir = Path(sc.get("fonts_dir") or "fonts")
    fonts_dir = fonts_dir if fonts_dir.is_dir() else None
    want = sc.get("font") or "auto"
    local = [f.lower() for f in _dir_families(fonts_dir)] if fonts_dir else []
    installed = set(_installed_families()) | set(local)
    if want != "auto":
        if installed and want.lower() not in installed:
            warn(f"font '{want}' not found; libass will substitute the closest match")
        return want, fonts_dir
    for f in sc.get("font_preferences") or []:
        if f.lower() in installed:
            return f, fonts_dir
    return "Sans", fonts_dir


def _esc(text: str) -> str:
    return text.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def group_words(words: list[dict], max_words: int) -> list[list[dict]]:
    groups, cur = [], []
    for w in words:
        if cur:
            gap = w["s"] - cur[-1]["e"]
            chars = sum(len(x["w"]) + 1 for x in cur) + len(w["w"])
            if len(cur) >= max_words or gap > 0.35 or chars > 18 or re.search(r"[.!?,;:]$", cur[-1]["w"]):
                groups.append(cur)
                cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    return groups


def _fmt(t: float) -> str:
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def build_ass(moment: dict, all_words: list[dict], cfg: dict, out_path: Path) -> list[float]:
    """Write the .ass file. Returns relative times (s) of emphasized keywords, for SFX placement."""
    sc = cfg["subtitles"]
    style = sc["style"]
    ow, oh = int(cfg["export"]["width"]), int(cfg["export"]["height"])
    start, end = moment["start"], moment["end"]
    words = []
    for w in all_words[moment["w0"]:moment["w1"] + 1]:
        s, e = w["s"] - start, min(w["e"], end) - start
        if e > 0 and s < end - start:
            words.append({"w": w["w"], "s": max(0.0, s), "e": max(s + 0.05, e)})
    font, _ = resolve_font(cfg)
    upper = bool(sc.get("uppercase", True)) and style != "minimal"
    size = int(sc.get("font_size", 96))
    outline = float(sc.get("outline", 7))
    if style == "minimal":
        size, outline = int(size * 0.72), max(2.0, outline * 0.45)
    elif style == "karaoke":
        size = int(size * 0.9)
    primary, hl = sc.get("primary_color", "#FFFFFF"), sc.get("highlight_color", "#FFE100")
    kw_color, oc = sc.get("keyword_color", "#00E5FF"), sc.get("outline_color", "#000000")
    keyset = set(moment.get("keywords_for_sfx") or []) | set(moment.get("emphasis_words") or [])
    pos_y = int(oh * float(sc.get("position_y", 0.68)))
    pos = f"\\an5\\pos({ow // 2},{pos_y})"

    if style == "karaoke":
        prim_style, sec_style = hex_to_ass(hl), hex_to_ass(primary)
    else:
        prim_style, sec_style = hex_to_ass(primary), hex_to_ass(hl)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {ow}
PlayResY: {oh}
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{font},{size},{prim_style},{sec_style},{hex_to_ass(oc)},{hex_to_ass('#000000', 0x60)},-1,0,0,0,100,100,1,0,1,{outline:.1f},{float(sc.get('shadow', 2)):.1f},5,90,90,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    kw_times: list[float] = []
    groups = group_words(words, int(sc.get("words_per_line", 3)))
    for gi, g in enumerate(groups):
        g_end = g[-1]["e"] + 0.25
        if gi + 1 < len(groups):
            g_end = min(g_end, groups[gi + 1][0]["s"])
        g_end = min(g_end, end - start)

        def render(w):
            t = w["w"].upper() if upper else w["w"]
            cw = clean_word(w["w"])
            emoji = ""
            if sc.get("emoji") and cw in EMOJI and cw in keyset:
                emoji = " " + EMOJI[cw]
            return _esc(t) + emoji, cw

        if style == "karaoke":
            parts = []
            for i, w in enumerate(g):
                nxt = g[i + 1]["s"] if i + 1 < len(g) else w["e"]
                dur_cs = max(1, int(round((nxt - w["s"]) * 100)))
                txt, cw = render(w)
                if cw in keyset:
                    kw_times.append(w["s"])
                lead = ""
                if i == 0 and w["s"] > g[0]["s"]:
                    lead = f"{{\\k{int((w['s'] - g[0]['s']) * 100)}}}"
                parts.append(f"{lead}{{\\kf{dur_cs}}}{txt}")
            events.append((g[0]["s"], g_end, f"{{{pos}\\fad(60,60)}}" + " ".join(parts)))
            continue

        for i, w in enumerate(g):
            ev_end = g[i + 1]["s"] if i + 1 < len(g) else g_end
            if ev_end <= w["s"]:
                ev_end = w["s"] + 0.05
            pieces = []
            for j, x in enumerate(g):
                txt, cw = render(x)
                if j == i:
                    if style == "bold":
                        pieces.append(f"{{\\c{_color_tag(hl)}\\fscx112\\fscy112}}{txt}{{\\r}}")
                    else:
                        pieces.append(f"{{\\c{_color_tag(hl)}}}{txt}{{\\r}}")
                elif cw in keyset:
                    pieces.append(f"{{\\c{_color_tag(kw_color)}}}{txt}{{\\r}}")
                else:
                    pieces.append(txt)
            anim = ""
            if style == "bold" and i == 0:
                anim = "\\fscx70\\fscy70\\t(0,90,\\fscx100\\fscy100)"
            cwi = clean_word(w["w"])
            if cwi in keyset:
                kw_times.append(w["s"])
            # {\r} resets to style; re-apply position on every event
            events.append((w["s"], ev_end, f"{{{pos}{anim}}}" + " ".join(pieces)))

    lines = [header]
    for s, e, txt in events:
        lines.append(f"Dialogue: 0,{_fmt(s)},{_fmt(e)},Main,,0,0,0,,{txt}")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # keep one time per keyword occurrence, sorted
    return sorted(set(round(t, 2) for t in kw_times))


def detect_emphasis(moment: dict, all_words: list[dict]) -> None:
    """If no keywords were supplied, emphasise numbers and long, rare words."""
    if moment.get("keywords_for_sfx") or moment.get("emphasis_words"):
        return
    words = [clean_word(w["w"]) for w in all_words[moment["w0"]:moment["w1"] + 1]]
    cands = [w for w in words if w and w not in STOPWORDS and (len(w) >= 7 or w.isdigit())]
    moment["emphasis_words"] = list(dict.fromkeys(cands))[:6]
