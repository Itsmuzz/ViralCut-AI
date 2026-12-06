"""Transcription abstraction: local faster-whisper, or any Whisper-compatible HTTP API (OpenAI, Groq, custom)."""
import tempfile
from pathlib import Path

import httpx

from app.core import db
from app.core.security import decrypt_secret
from app.media.ffmpeg import extract_audio
from app.providers.base import build_config


def _segments_from_verbose(data: dict) -> tuple[list[dict], list[dict], str | None]:
    segs = [{"start": s["start"], "end": s["end"], "text": s["text"].strip(), "speaker": None} for s in data.get("segments", [])]
    words = [{"start": w["start"], "end": w["end"], "text": w["word"].strip()} for w in data.get("words", [])]
    return segs, words, data.get("language")


def transcribe_api(audio: Path, cfg, model: str, language: str | None) -> tuple[list[dict], list[dict], str | None]:
    data = {"model": model, "response_format": "verbose_json", "timestamp_granularities[]": ["segment", "word"]}
    if language:
        data["language"] = language
    with audio.open("rb") as f:
        r = httpx.post(f"{cfg.base_url}/audio/transcriptions", headers={"Authorization": f"Bearer {cfg.api_key}"},
                       data=data, files={"file": (audio.name, f, "audio/wav")}, timeout=600)
    if r.status_code != 200:
        raise RuntimeError(f"Transcription API returned {r.status_code}")
    return _segments_from_verbose(r.json())


def transcribe_local(audio: Path, language: str | None) -> tuple[list[dict], list[dict], str | None]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise RuntimeError("faster-whisper is not installed. Run `pip install -r requirements-worker.txt` on the worker "
                           "or configure a Whisper-compatible API provider.") from e
    model = WhisperModel("small", device="cpu", compute_type="int8")
    it, info = model.transcribe(str(audio), language=language, word_timestamps=True, vad_filter=True)
    segs, words = [], []
    for s in it:
        segs.append({"start": s.start, "end": s.end, "text": s.text.strip(), "speaker": None})
        words += [{"start": w.start, "end": w.end, "text": w.word.strip()} for w in (s.words or [])]
    return segs, words, info.language


def transcribe_project(user: str, project_id: str, language: str | None, provider_id: str | None):
    p = db.get("projects", project_id, user)
    video = db.get("videos", p["source"]["video_id"], user)
    with tempfile.TemporaryDirectory() as tmp:
        audio = extract_audio(Path(video["path"]), Path(tmp) / "audio.wav")
        if provider_id:
            row = db.get("providers", provider_id, user)
            if not row:
                raise RuntimeError("Provider not found")
            cfg = build_config(row["provider"], decrypt_secret(row["api_key_enc"]), row.get("base_url"))
            model = (row.get("models") or {}).get("transcription") or "whisper-1"
            return transcribe_api(audio, cfg, model, language)
        return transcribe_local(audio, language)
