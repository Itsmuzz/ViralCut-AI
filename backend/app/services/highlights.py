"""AI highlight detection. The LLM only proposes timestamps; every candidate is validated
against the transcript/video duration and snapped to real segment boundaries. Nothing is invented."""
import json
import re

from pydantic import BaseModel, Field

from app.providers.base import ProviderConfig, chat_json
from app.services.transcript import Segment, to_prompt_text

DEFAULT_WEIGHTS = {"hook": 0.2, "engagement": 0.15, "emotion": 0.1, "information": 0.15,
                   "completeness": 0.15, "surprise": 0.1, "clarity": 0.1, "standalone": 0.05}
CATEGORIES = {"educational", "entertainment", "emotional", "surprising", "other"}
SCORE_DISCLAIMER = "AI-generated estimate of clip quality. It is not a prediction of views or virality."

SYSTEM = """You select the best self-contained short-form clips from a timestamped transcript.
Return ONLY JSON: {"clips":[{"title","start","end","hook","description","reason","caption","social_title",
"category":"educational|entertainment|emotional|surprising|other",
"scores":{"hook","engagement","emotion","information","completeness","surprise","clarity","standalone"}}]}
Rules: start/end are seconds copied from the transcript timestamps, never guessed. Scores are 0-100.
Each clip must start on a strong hook and end on a complete thought."""


class Scores(BaseModel):
    hook: float = Field(0, ge=0, le=100)
    engagement: float = Field(0, ge=0, le=100)
    emotion: float = Field(0, ge=0, le=100)
    information: float = Field(0, ge=0, le=100)
    completeness: float = Field(0, ge=0, le=100)
    surprise: float = Field(0, ge=0, le=100)
    clarity: float = Field(0, ge=0, le=100)
    standalone: float = Field(0, ge=0, le=100)


class RawClip(BaseModel):
    title: str = ""
    start: float
    end: float
    hook: str = ""
    description: str = ""
    reason: str = ""
    caption: str = ""
    social_title: str = ""
    category: str = "other"
    scores: Scores = Scores()


def viral_score(scores: Scores, weights: dict[str, float] | None = None) -> int:
    w = weights or DEFAULT_WEIGHTS
    total = sum(w.values()) or 1
    return round(sum(getattr(scores, k, 0) * v for k, v in w.items()) / total)


def extract_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise ValueError("Model did not return JSON")
        return json.loads(m.group(0))


def validate_clips(raw: dict, segs: list[Segment], video_duration: float | None = None,
                   min_len: float = 8, max_len: float = 90, weights: dict | None = None,
                   snap_tolerance: float = 2.0) -> tuple[list[dict], list[str]]:
    """Return (valid clips, rejection reasons). Timestamps must fall inside the transcript/video and are
    snapped to the nearest segment boundary within tolerance; otherwise the clip is rejected."""
    limit = video_duration if video_duration else max(s.end for s in segs)
    starts = [s.start for s in segs]
    ends = [s.end for s in segs]
    out, rejected = [], []
    for i, item in enumerate(raw.get("clips", [])):
        try:
            c = RawClip(**item)
        except Exception as e:
            rejected.append(f"clip {i}: malformed ({type(e).__name__})")
            continue
        if c.start < 0 or c.end > limit + 0.5 or c.end <= c.start:
            rejected.append(f"clip {i}: timestamps outside video (0-{limit:.1f}s)")
            continue
        s0 = min(starts, key=lambda x: abs(x - c.start))
        e0 = min(ends, key=lambda x: abs(x - c.end))
        if abs(s0 - c.start) > snap_tolerance or abs(e0 - c.end) > snap_tolerance:
            rejected.append(f"clip {i}: timestamps do not match any transcript boundary")
            continue
        dur = e0 - s0
        if not (min_len <= dur <= max_len):
            rejected.append(f"clip {i}: duration {dur:.1f}s outside {min_len}-{max_len}s")
            continue
        out.append({
            "title": c.title or "Untitled clip", "start": round(s0, 2), "end": round(e0, 2),
            "duration": round(dur, 2), "hook": c.hook, "description": c.description, "reason": c.reason,
            "caption": c.caption, "social_title": c.social_title or c.title,
            "category": c.category if c.category in CATEGORIES else "other",
            "scores": c.scores.model_dump(), "viral_score": viral_score(c.scores, weights),
            "score_note": SCORE_DISCLAIMER, "selected": False,
        })
    return dedupe(out), rejected


def dedupe(clips: list[dict], overlap: float = 0.6) -> list[dict]:
    """Drop heavily overlapping candidates, keeping the higher score."""
    kept: list[dict] = []
    for c in sorted(clips, key=lambda x: -x["viral_score"]):
        dup = False
        for k in kept:
            inter = min(c["end"], k["end"]) - max(c["start"], k["start"])
            if inter > 0 and inter / min(c["duration"], k["duration"]) >= overlap:
                dup = True
                break
        if not dup:
            kept.append(c)
    return kept


SORTS = {
    "score": lambda c: -c["viral_score"],
    "shortest": lambda c: c["duration"],
    "longest": lambda c: -c["duration"],
    "hook": lambda c: -c["scores"]["hook"],
}


def sort_clips(clips: list[dict], by: str) -> list[dict]:
    if by in SORTS:
        return sorted(clips, key=SORTS[by])
    if by in ("educational", "entertainment", "emotional"):
        return sorted(clips, key=lambda c: (c["category"] != by, -c["viral_score"]))
    return clips


async def analyze(cfg: ProviderConfig, model: str, segs: list[Segment], video_duration: float | None = None,
                  max_clips: int = 8, weights: dict | None = None, client=None) -> dict:
    user = f"Find up to {max_clips} clips (10-60s ideal).\n\nTRANSCRIPT:\n{to_prompt_text(segs)}"
    text = await chat_json(cfg, model, SYSTEM, user, client)
    clips, rejected = validate_clips(extract_json(text), segs, video_duration, weights=weights)
    return {"clips": sort_clips(clips, "score")[:max_clips], "rejected": rejected, "disclaimer": SCORE_DISCLAIMER}
