import asyncio
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.deps import current_user
from app.core import db
from app.core.config import get_settings
from app.core.security import (create_token, decrypt_secret, encrypt_secret, extract_youtube_id, mask_secret,
                               sign_download, verify_download)
from app.media import ffmpeg as media
from app.media.captions import TEMPLATES, build_ass, style_from
from app.providers import base as prov
from app.services import highlights as hl
from app.services.transcript import Segment, parse_transcript, to_srt

router = APIRouter(prefix="/api")


def _dirs() -> Path:
    d = get_settings().data_dir
    for sub in ("uploads", "exports"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    return d


def _owned(table: str, id: str, user: str) -> dict:
    row = db.get(table, id, user)
    if not row:
        raise HTTPException(404, "Not found")  # same response for missing and not-yours
    return row


# ---------------- health / auth ----------------
@router.get("/health")
def health():
    return {"status": "ok", "ffmpeg": shutil.which(get_settings().ffmpeg_bin) is not None}


class DevLogin(BaseModel):
    user_id: str = Field(min_length=1, max_length=64, pattern=r"^[\w.-]+$")


@router.post("/auth/dev-login")
def dev_login(body: DevLogin):
    """Development convenience only. In production, tokens are issued by Supabase Auth."""
    if get_settings().is_production:
        raise HTTPException(404, "Not found")
    return {"token": create_token(body.user_id)}


# ---------------- projects ----------------
class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn, user: str = Depends(current_user)):
    return db.insert("projects", user, {"name": body.name, "status": "draft", "source": None, "transcript": [],
                                        "clips": [], "settings": {}, "provider_id": None, "exports": []})


@router.get("/projects")
def list_projects(user: str = Depends(current_user)):
    return db.list_("projects", user)


@router.get("/projects/{pid}")
def get_project(pid: str, user: str = Depends(current_user)):
    return _owned("projects", pid, user)


@router.patch("/projects/{pid}")
def rename_project(pid: str, body: ProjectIn, user: str = Depends(current_user)):
    _owned("projects", pid, user)
    return db.update("projects", pid, user, {"name": body.name})


@router.post("/projects/{pid}/duplicate", status_code=201)
def duplicate_project(pid: str, user: str = Depends(current_user)):
    p = _owned("projects", pid, user)
    copy = {k: v for k, v in p.items() if k not in ("id", "created_at", "updated_at")}
    copy.update(name=f"{p['name']} (copy)", exports=[])
    return db.insert("projects", user, copy)


@router.delete("/projects/{pid}", status_code=204)
def delete_project(pid: str, user: str = Depends(current_user)):
    _owned("projects", pid, user)
    db.delete("projects", pid, user)


class SettingsIn(BaseModel):
    settings: dict


@router.put("/projects/{pid}/settings")
def save_settings(pid: str, body: SettingsIn, user: str = Depends(current_user)):
    _owned("projects", pid, user)
    return db.update("projects", pid, user, {"settings": body.settings})


# ---------------- video import ----------------
@router.post("/videos/upload", status_code=201)
async def upload_video(project_id: str, file: UploadFile = File(...), user: str = Depends(current_user)):
    s = get_settings()
    _owned("projects", project_id, user)
    ext = Path(file.filename or "").suffix.lower()
    if ext not in s.ext_list:
        raise HTTPException(415, f"Unsupported file type. Allowed: {', '.join(s.ext_list)}")
    vid = uuid.uuid4().hex
    dest = _dirs() / "uploads" / f"{vid}{ext}"
    limit, size = s.max_upload_mb * 1024 * 1024, 0
    try:
        with dest.open("wb") as f:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, f"File exceeds {s.max_upload_mb} MB limit")
                f.write(chunk)
        info = await asyncio.to_thread(media.probe, dest)  # content check, not just extension
    except media.MediaError as e:
        dest.unlink(missing_ok=True)
        raise HTTPException(422, str(e))
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise
    db.insert("videos", user, {"project_id": project_id, "path": str(dest), "original_name": Path(file.filename).name,
                               "size": size, **info}, id=vid)
    db.update("projects", project_id, user, {"source": {"type": "upload", "video_id": vid, "name": Path(file.filename).name, **info},
                                             "status": "imported"})
    return {"video_id": vid, "size": size, **info}


@router.get("/videos/{vid}/preview-url")
def preview_url(vid: str, user: str = Depends(current_user)):
    _owned("videos", vid, user)
    s = sign_download(f"v:{vid}", user, ttl=3600)
    return {"url": f"/api/videos/{vid}/stream?u={user}&exp={s['exp']}&sig={s['sig']}"}


@router.get("/videos/{vid}/stream")
def stream_video(vid: str, u: str, exp: int, sig: str):
    """Signed, time-limited URL so a <video> tag (which cannot send headers) can play the owner's upload."""
    if not verify_download(f"v:{vid}", u, exp, sig):
        raise HTTPException(403, "Link expired or invalid")
    v = _owned("videos", vid, u)
    if not Path(v["path"]).exists():
        raise HTTPException(404, "File not available")
    return FileResponse(v["path"], media_type="video/mp4")


class YouTubeIn(BaseModel):
    url: str = Field(max_length=300)


@router.post("/videos/youtube/inspect")
async def youtube_inspect(body: YouTubeIn, user: str = Depends(current_user)):
    """Validates the URL and reads public oEmbed metadata only. It never downloads media server-side:
    users upload a video they are authorised to use, and may paste a transcript."""
    try:
        vid = extract_youtube_id(body.url)
    except ValueError as e:
        raise HTTPException(422, str(e))
    import httpx

    meta = {"video_id": vid, "thumbnail": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", "title": None, "channel": None,
            "duration": None, "note": "Duration is unavailable from public metadata; it is detected after you upload the file."}
    try:
        async with httpx.AsyncClient(timeout=10) as c:  # fixed, allowlisted host; user URL is never fetched
            r = await c.get("https://www.youtube.com/oembed", params={"url": f"https://www.youtube.com/watch?v={vid}", "format": "json"})
        if r.status_code == 200:
            j = r.json()
            meta.update(title=j.get("title"), channel=j.get("author_name"))
        else:
            meta["note"] = "Metadata unavailable (video may be private or restricted). You can still upload your own copy."
    except httpx.HTTPError:
        meta["note"] = "Could not reach YouTube for metadata."
    return meta


# ---------------- transcripts ----------------
class TranscriptIn(BaseModel):
    project_id: str
    text: str = Field(max_length=2_000_000)


@router.post("/transcription/import")
def import_transcript(body: TranscriptIn, user: str = Depends(current_user)):
    _owned("projects", body.project_id, user)
    try:
        segs = parse_transcript(body.text)
    except ValueError as e:
        raise HTTPException(422, str(e))
    db.update("projects", body.project_id, user, {"transcript": [s.dict() for s in segs]})
    return {"segments": len(segs)}


class TranscriptEdit(BaseModel):
    segments: list[dict]


@router.put("/projects/{pid}/transcript")
def edit_transcript(pid: str, body: TranscriptEdit, user: str = Depends(current_user)):
    _owned("projects", pid, user)
    try:
        segs = [Segment(float(s["start"]), float(s["end"]), str(s["text"]), s.get("speaker")) for s in body.segments]
    except (KeyError, ValueError, TypeError):
        raise HTTPException(422, "Each segment needs start, end and text")
    return db.update("projects", pid, user, {"transcript": [s.dict() for s in segs]})


@router.get("/projects/{pid}/transcript.srt")
def transcript_srt(pid: str, user: str = Depends(current_user)):
    from fastapi.responses import PlainTextResponse
    p = _owned("projects", pid, user)
    return PlainTextResponse(to_srt([Segment(**s) for s in p["transcript"]]), media_type="application/x-subrip")


class TranscribeIn(BaseModel):
    project_id: str
    language: str | None = None  # None = auto-detect
    provider_id: str | None = None  # Whisper-compatible API config; omit for local faster-whisper


@router.post("/transcription/start", status_code=202)
async def start_transcription(body: TranscribeIn, bg: BackgroundTasks, user: str = Depends(current_user)):
    p = _owned("projects", body.project_id, user)
    if not p.get("source"):
        raise HTTPException(422, "Upload a video first")
    job = db.insert("jobs", user, {"type": "transcription", "project_id": body.project_id, "status": "queued", "progress": 0, "error": None})
    bg.add_task(_run_transcription, job["id"], user, body)
    return job


def _run_transcription(job_id: str, user: str, body: TranscribeIn):
    from app.services.transcribe import transcribe_project
    db.update("jobs", job_id, user, {"status": "running"})
    try:
        segs, words, lang = transcribe_project(user, body.project_id, body.language, body.provider_id)
        db.update("projects", body.project_id, user, {"transcript": segs, "words": words, "language": lang})
        db.update("jobs", job_id, user, {"status": "done", "progress": 100})
    except Exception as e:  # noqa: BLE001 - surfaced as a job error, retried via POST again
        db.update("jobs", job_id, user, {"status": "failed", "error": str(e)[:300]})


@router.get("/transcription/{job_id}")
@router.get("/jobs/{job_id}")
def get_job(job_id: str, user: str = Depends(current_user)):
    return _owned("jobs", job_id, user)


# ---------------- providers ----------------
class ProviderIn(BaseModel):
    provider: str
    api_key: str = Field(min_length=4, max_length=500)
    base_url: str | None = None
    label: str | None = None


class ProviderUpdate(BaseModel):
    api_key: str | None = None
    active: bool | None = None
    label: str | None = None
    models: dict[str, str] | None = None  # task -> model id
    default_model: str | None = None
    fallback_model: str | None = None


def _public(p: dict) -> dict:
    """Never return the key, encrypted or otherwise."""
    return {k: v for k, v in p.items() if k not in ("api_key_enc",)} | {"key_hint": p.get("key_hint")}


@router.get("/providers")
def list_providers(user: str = Depends(current_user)):
    return {"presets": list(prov.PRESETS), "tasks": prov.TASKS, "items": [_public(p) for p in db.list_("providers", user)]}


@router.post("/providers", status_code=201)
def add_provider(body: ProviderIn, user: str = Depends(current_user)):
    try:
        prov.build_config(body.provider, body.api_key, body.base_url)
    except prov.ProviderError as e:
        raise HTTPException(422, str(e))
    row = db.insert("providers", user, {"provider": body.provider, "label": body.label or body.provider, "base_url": body.base_url,
                                        "api_key_enc": encrypt_secret(body.api_key), "key_hint": mask_secret(body.api_key),
                                        "active": True, "models": {}, "default_model": None, "fallback_model": None})
    return _public(row)


@router.patch("/providers/{prid}")
def update_provider(prid: str, body: ProviderUpdate, user: str = Depends(current_user)):
    _owned("providers", prid, user)
    patch = body.model_dump(exclude_none=True)
    if "api_key" in patch:
        key = patch.pop("api_key")
        patch.update(api_key_enc=encrypt_secret(key), key_hint=mask_secret(key))
    return _public(db.update("providers", prid, user, patch))


@router.delete("/providers/{prid}", status_code=204)
def delete_provider(prid: str, user: str = Depends(current_user)):
    _owned("providers", prid, user)
    db.delete("providers", prid, user)


def _cfg(row: dict) -> prov.ProviderConfig:
    return prov.build_config(row["provider"], decrypt_secret(row["api_key_enc"]), row.get("base_url"))


class TestIn(BaseModel):
    provider_id: str


@router.post("/providers/test")
async def test_provider(body: TestIn, user: str = Depends(current_user)):
    row = _owned("providers", body.provider_id, user)
    try:
        models = await prov.list_models(_cfg(row))
        db.update("providers", body.provider_id, user, {"last_test": {"ok": True, "models": len(models)}})
        return {"ok": True, "model_count": len(models)}
    except prov.ProviderError as e:
        db.update("providers", body.provider_id, user, {"last_test": {"ok": False, "error": str(e)}})
        return {"ok": False, "error": str(e)}


@router.post("/providers/models")
async def provider_models(body: TestIn, user: str = Depends(current_user)):
    row = _owned("providers", body.provider_id, user)
    try:
        return {"models": await prov.list_models(_cfg(row))}  # fetched live; enter an ID manually if listing is unsupported
    except prov.ProviderError as e:
        raise HTTPException(502, str(e))


# ---------------- clip analysis ----------------
class AnalyzeIn(BaseModel):
    project_id: str
    provider_id: str | None = None
    max_clips: int = Field(8, ge=1, le=20)
    weights: dict[str, float] | None = None


@router.post("/clips/analyze")
async def analyze_clips(body: AnalyzeIn, user: str = Depends(current_user)):
    p = _owned("projects", body.project_id, user)
    if not p["transcript"]:
        raise HTTPException(422, "No transcript. Import one or run automatic transcription first.")
    segs = [Segment(**s) for s in p["transcript"]]
    duration = (p.get("source") or {}).get("duration")
    s = get_settings()
    if s.mock_mode:
        if s.is_production:
            raise HTTPException(500, "Mock mode is not allowed in production")
        raw = {"clips": [{"title": "Mock clip", "start": segs[0].start, "end": segs[min(len(segs) - 1, 2)].end,
                          "scores": {"hook": 70, "engagement": 70}}]}
        clips, rejected = hl.validate_clips(raw, segs, duration, min_len=1)
        result = {"clips": clips, "rejected": rejected, "disclaimer": hl.SCORE_DISCLAIMER, "mock": True}
    else:
        pid = body.provider_id or p.get("provider_id")
        if not pid:
            raise HTTPException(422, "Choose an AI provider in the API Manager first")
        row = _owned("providers", pid, user)
        model = (row.get("models") or {}).get("highlight_detection") or row.get("default_model")
        if not model:
            raise HTTPException(422, "Select a model for highlight detection")
        candidates = [m for m in (model, row.get("fallback_model")) if m]
        last = None
        for m in candidates:
            try:
                result = await hl.analyze(_cfg(row), m, segs, duration, body.max_clips, body.weights)
                break
            except (prov.ProviderError, ValueError) as e:
                last = e
        else:
            raise HTTPException(502, f"Analysis failed: {last}")
    db.update("projects", body.project_id, user, {"clips": result["clips"], "provider_id": body.provider_id or p.get("provider_id"),
                                                   "status": "analyzed"})
    return result


@router.get("/clips/{project_id}")
def get_clips(project_id: str, sort: str = "score", user: str = Depends(current_user)):
    p = _owned("projects", project_id, user)
    return {"clips": hl.sort_clips(p["clips"], sort), "disclaimer": hl.SCORE_DISCLAIMER}


# ---------------- render / export ----------------
class RenderIn(BaseModel):
    project_id: str
    clip_index: int = Field(ge=0)
    aspect: str = "9:16"
    resolution: str = "720p"
    fps: int | None = Field(None, ge=15, le=60)
    quality: str = "medium"  # low | medium | high
    subtitles: bool = True
    caption_template: str = "bold_creator"
    caption_overrides: dict | None = None
    crop_x: float = Field(0.5, ge=0, le=1)
    zoom: float = Field(1.0, ge=1, le=2)
    fade_in: float = Field(0, ge=0, le=3)
    fade_out: float = Field(0, ge=0, le=3)
    volume: float = Field(1.0, ge=0, le=2)
    trim_start: float | None = None
    trim_end: float | None = None
    text_overlays: list[dict] | None = None


CRF = {"low": 29, "medium": 23, "high": 18}


@router.post("/clips/render", status_code=202)
@router.post("/exports", status_code=202)
async def render(body: RenderIn, bg: BackgroundTasks, user: str = Depends(current_user)):
    p = _owned("projects", body.project_id, user)
    if body.clip_index >= len(p["clips"]):
        raise HTTPException(404, "Clip not found")
    if not p.get("source") or body.aspect not in media.ASPECTS or body.resolution not in (*media.HEIGHTS, "source") \
            or body.quality not in CRF:
        raise HTTPException(422, "Invalid export options or no source video")
    clip = p["clips"][body.clip_index]
    start = body.trim_start if body.trim_start is not None else clip["start"]
    end = body.trim_end if body.trim_end is not None else clip["end"]
    if not (0 <= start < end <= p["source"]["duration"] + 0.5):
        raise HTTPException(422, "Trim range is outside the video")
    exp = db.insert("exports", user, {"project_id": body.project_id, "clip_index": body.clip_index, "status": "queued",
                                      "options": body.model_dump(), "start": start, "end": end, "file": None, "error": None})
    bg.add_task(_run_render, exp["id"], user, body, p, start, end)
    return exp


def _run_render(eid: str, user: str, body: RenderIn, p: dict, start: float, end: float):
    db.update("exports", eid, user, {"status": "rendering"})
    try:
        d = _dirs()
        vid = db.get("videos", p["source"]["video_id"], user)
        src = Path(vid["path"])
        info = media.probe(src)
        ass_path = None
        ow, oh = media.output_size(body.aspect, body.resolution, info["width"], info["height"])
        if body.subtitles and p["transcript"]:
            ass_path = d / "exports" / f"{eid}.ass"
            ass_path.write_text(build_ass([Segment(**s) for s in p["transcript"]], style_from(body.caption_template, body.caption_overrides),
                                          ow, oh, start, end, words=p.get("words")), encoding="utf-8")
        out = d / "exports" / f"{eid}.mp4"
        opts = media.RenderOptions(start=start, end=end, aspect=body.aspect, resolution=body.resolution, fps=body.fps,
                                   crf=CRF[body.quality], crop_x=body.crop_x, zoom=body.zoom, fade_in=body.fade_in,
                                   fade_out=body.fade_out, volume=body.volume, ass_path=ass_path, text_overlays=body.text_overlays)
        result = media.render_clip(src, out, opts)
        db.update("exports", eid, user, {"status": "done", "file": str(out), "ass": str(ass_path) if ass_path else None, "result": result})
    except Exception as e:  # noqa: BLE001
        db.update("exports", eid, user, {"status": "failed", "error": str(e)[:300]})


@router.get("/exports")
def list_exports(user: str = Depends(current_user)):
    return [{k: v for k, v in e.items() if k not in ("file", "ass")} | {"has_captions": bool(e.get("ass"))}
            for e in db.list_("exports", user)]


@router.get("/exports/{eid}")
def get_export(eid: str, user: str = Depends(current_user)):
    e = _owned("exports", eid, user)
    out = {k: v for k, v in e.items() if k not in ("file", "ass")}
    if e["status"] == "done":
        out["download"] = f"/api/exports/{eid}/download?" + "&".join(f"{k}={v}" for k, v in sign_download(eid, user).items())
    return out


@router.get("/exports/{eid}/download")
def download_export(eid: str, exp: int, sig: str, user: str = Depends(current_user)):
    """Requires both the owner's token and an unexpired signature."""
    if not verify_download(eid, user, exp, sig):
        raise HTTPException(403, "Link expired or invalid")
    e = _owned("exports", eid, user)
    if e["status"] != "done" or not e.get("file") or not Path(e["file"]).exists():
        raise HTTPException(404, "File not available")
    return FileResponse(e["file"], media_type="video/mp4", filename=f"clip-{eid[:8]}.mp4")


@router.get("/exports/{eid}/captions.ass")
def download_captions(eid: str, user: str = Depends(current_user)):
    e = _owned("exports", eid, user)
    if not e.get("ass") or not Path(e["ass"]).exists():
        raise HTTPException(404, "No captions for this export")
    return FileResponse(e["ass"], media_type="text/plain", filename=f"captions-{eid[:8]}.ass")


@router.get("/caption-templates")
def caption_templates(user: str = Depends(current_user)):
    return {"templates": list(TEMPLATES)}
