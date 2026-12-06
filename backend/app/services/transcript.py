"""Transcript parsing: SRT, WebVTT, plain 'timestamp text' lines, and JSON segments."""
import json
import re
from dataclasses import dataclass, asdict

TS = r"(?:(\d+):)?(\d{1,2}):(\d{2})(?:[.,](\d{1,3}))?"
_RANGE = re.compile(rf"{TS}\s*-->\s*{TS}")
_LINE = re.compile(rf"^\[?{TS}\]?\s+(.+)$")


@dataclass
class Segment:
    start: float
    end: float
    text: str
    speaker: str | None = None

    def dict(self) -> dict:
        return asdict(self)


def _secs(h, m, s, ms) -> float:
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + (int((ms or "0").ljust(3, "0")) / 1000)


def parse_srt_vtt(text: str) -> list[Segment]:
    segs: list[Segment] = []
    blocks = re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip())
    for b in blocks:
        lines = [l for l in b.split("\n") if l.strip()]
        for i, line in enumerate(lines):
            m = _RANGE.search(line)
            if m:
                g = m.groups()
                start, end = _secs(*g[:4]), _secs(*g[4:])
                body = " ".join(l.strip() for l in lines[i + 1:])
                body = re.sub(r"<[^>]+>", "", body).strip()
                if body:
                    segs.append(Segment(start, end, body))
                break
    return segs


def parse_timestamped_lines(text: str) -> list[Segment]:
    """'00:01:23 some text' lines; each segment ends where the next begins."""
    rows = []
    for line in text.replace("\r\n", "\n").split("\n"):
        m = _LINE.match(line.strip())
        if m:
            g = m.groups()
            rows.append((_secs(*g[:4]), g[4].strip()))
    segs = []
    for i, (start, body) in enumerate(rows):
        end = rows[i + 1][0] if i + 1 < len(rows) else start + 5
        segs.append(Segment(start, end, body))
    return segs


def parse_json_segments(text: str) -> list[Segment]:
    data = json.loads(text)
    items = data.get("segments", data) if isinstance(data, dict) else data
    segs = []
    for it in items:
        segs.append(Segment(float(it["start"]), float(it["end"]), str(it["text"]).strip(), it.get("speaker")))
    return segs


def parse_transcript(text: str) -> list[Segment]:
    text = text.strip().lstrip("﻿")
    if not text:
        raise ValueError("Transcript is empty")
    segs: list[Segment] = []
    if text.startswith(("[", "{")):
        try:
            segs = parse_json_segments(text)
        except (ValueError, KeyError, TypeError):
            segs = []
    if not segs and "-->" in text:
        segs = parse_srt_vtt(text)
    if not segs:
        segs = parse_timestamped_lines(text)
    if not segs:
        raise ValueError("No timestamped segments found. Provide SRT, VTT, JSON or 'mm:ss text' lines, "
                         "or run automatic transcription.")
    segs.sort(key=lambda s: s.start)
    for s in segs:
        if s.end < s.start:
            raise ValueError(f"Segment at {s.start}s ends before it starts")
    return segs


def to_srt(segs: list[Segment]) -> str:
    def f(t: float) -> str:
        ms = round(t * 1000)
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"

    return "\n".join(f"{i}\n{f(s.start)} --> {f(s.end)}\n{s.text}\n" for i, s in enumerate(segs, 1))


def to_prompt_text(segs: list[Segment]) -> str:
    return "\n".join(f"[{s.start:.1f}-{s.end:.1f}] {s.text}" for s in segs)
