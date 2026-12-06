"""ASS subtitle generation with templates and karaoke-style active-word highlighting."""
from dataclasses import dataclass, replace

from app.services.transcript import Segment


@dataclass
class CaptionStyle:
    font: str = "DejaVu Sans"
    size: int = 64
    color: str = "#FFFFFF"
    highlight: str = "#A855F7"
    outline_color: str = "#000000"
    outline: int = 3
    bg_color: str | None = None  # box behind text
    bold: bool = True
    position: str = "bottom"  # top | middle | bottom
    uppercase: bool = False
    highlight_words: bool = True


TEMPLATES = {
    "minimal": CaptionStyle(size=52, bold=False, outline=2, highlight_words=False),
    "bold_creator": CaptionStyle(size=76, uppercase=True, highlight="#FACC15", outline=5, position="middle"),
    "podcast": CaptionStyle(size=54, highlight="#22D3EE", outline=2, bg_color="#000000"),
    "gaming": CaptionStyle(size=70, uppercase=True, highlight="#22C55E", outline=4, color="#E5E7EB"),
    "documentary": CaptionStyle(size=48, bold=False, outline=1, highlight_words=False, bg_color="#000000"),
    "cinematic": CaptionStyle(size=50, bold=False, color="#F5F5DC", outline=2, highlight="#F59E0B"),
    "social_media": CaptionStyle(size=68, highlight="#A855F7", outline=4, position="middle"),
}


def style_from(template: str | None, overrides: dict | None = None) -> CaptionStyle:
    base = TEMPLATES.get(template or "bold_creator", TEMPLATES["bold_creator"])
    allowed = {k: v for k, v in (overrides or {}).items() if k in CaptionStyle.__dataclass_fields__}
    return replace(base, **allowed)


def _ass_color(hex_: str, alpha: int = 0) -> str:
    h = hex_.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def _ts(t: float) -> str:
    cs = round(max(t, 0) * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def _escape(text: str) -> str:
    return text.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def chunk_words(words: list[dict], max_words: int = 4) -> list[list[dict]]:
    return [words[i:i + max_words] for i in range(0, len(words), max_words)]


def build_ass(segs: list[Segment], style: CaptionStyle, width: int, height: int,
              clip_start: float = 0.0, clip_end: float | None = None,
              words: list[dict] | None = None) -> str:
    """Segments/words use source-video time; output is shifted so the clip starts at 0.
    `words` = [{"start","end","text"}] enables word-level highlighting; otherwise sentence-level."""
    align = {"top": 8, "middle": 5, "bottom": 2}[style.position]
    margin_v = int(height * 0.12)
    border_style = 3 if style.bg_color else 1
    outline_col = _ass_color(style.bg_color, 0x40) if style.bg_color else _ass_color(style.outline_color)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{style.font},{style.size},{_ass_color(style.color)},{_ass_color(style.highlight)},{outline_col},{_ass_color('#000000', 0x80)},{-1 if style.bold else 0},0,0,0,100,100,0,0,{border_style},{style.outline},0,{align},60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    end_limit = clip_end if clip_end is not None else float("inf")
    fmt = (lambda t: t.upper()) if style.uppercase else (lambda t: t)

    if words and style.highlight_words:
        # Karaoke: SecondaryColour is the "not yet spoken" colour in ASS, so swap so spoken words highlight.
        for group in chunk_words([w for w in words if clip_start <= w["start"] < end_limit]):
            g0, g1 = group[0]["start"], min(group[-1]["end"], end_limit)
            parts = []
            for w in group:
                dur_cs = max(1, round((w["end"] - w["start"]) * 100))
                parts.append(f"{{\\k{dur_cs}}}{_escape(fmt(w['text']))}")
            lines.append(f"Dialogue: 0,{_ts(g0 - clip_start)},{_ts(g1 - clip_start)},Default,,0,0,0,,"
                         f"{{\\1c{_ass_color(style.highlight)}\\2c{_ass_color(style.color)}}}{' '.join(parts)}")
    else:
        for s in segs:
            if s.end <= clip_start or s.start >= end_limit:
                continue
            a, b = max(s.start, clip_start), min(s.end, end_limit)
            lines.append(f"Dialogue: 0,{_ts(a - clip_start)},{_ts(b - clip_start)},Default,,0,0,0,,{_escape(fmt(s.text))}")
    return header + "\n".join(lines) + "\n"
