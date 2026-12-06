import pytest

from app.core.security import (create_token, decrypt_secret, encrypt_secret, extract_youtube_id, mask_secret,
                               sign_download, validate_public_url, verify_download, verify_token)
from app.media.captions import build_ass, style_from
from app.media.ffmpeg import MediaError, output_size
from app.services import highlights as hl
from app.services.transcript import Segment, parse_transcript, to_srt
from tests.conftest import SRT


# ---- transcript parsing ----
def test_parse_srt():
    segs = parse_transcript(SRT)
    assert len(segs) == 4 and segs[0].start == 1.0 and segs[1].end == 14.0


def test_parse_vtt_and_lines_and_json():
    vtt = "WEBVTT\n\n00:01.000 --> 00:03.500\n<c>Hello</c> there\n"
    assert parse_transcript(vtt)[0].text == "Hello there"
    lines = parse_transcript("00:00:01 first\n00:00:05 second")
    assert lines[0].end == 5.0
    js = parse_transcript('[{"start":0,"end":2,"text":"hi","speaker":"A"}]')
    assert js[0].speaker == "A"


def test_parse_rejects_garbage():
    with pytest.raises(ValueError):
        parse_transcript("just some text with no times")
    with pytest.raises(ValueError):
        parse_transcript("   ")


def test_srt_roundtrip():
    assert len(parse_transcript(to_srt(parse_transcript(SRT)))) == 4


# ---- highlight validation ----
SEGS = parse_transcript(SRT)


def test_valid_clip_is_snapped_and_scored():
    raw = {"clips": [{"title": "t", "start": 1.4, "end": 13.6, "scores": {"hook": 90, "engagement": 80}}]}
    clips, rej = hl.validate_clips(raw, SEGS, 30)
    assert not rej and clips[0]["start"] == 1.0 and clips[0]["end"] == 14.0
    assert 0 <= clips[0]["viral_score"] <= 100 and "not a prediction" in clips[0]["score_note"]


def test_invented_timestamps_rejected():
    raw = {"clips": [{"start": 100, "end": 130}, {"start": 3.0, "end": 3.0}, {"start": 1, "end": 40},
                     {"start": 2.4, "end": 5.2}]}
    clips, rej = hl.validate_clips(raw, SEGS, 30)
    assert clips == [] and len(rej) == 4


def test_malformed_and_overlap():
    raw = {"clips": [{"title": "x"}, {"start": 1, "end": 14, "scores": {"hook": 90}}, {"start": 1, "end": 22, "scores": {"hook": 10}}]}
    clips, rej = hl.validate_clips(raw, SEGS, 30)
    assert len(rej) == 1 and len(clips) == 1 and clips[0]["scores"]["hook"] == 90


def test_extract_json_fenced():
    assert hl.extract_json('```json\n{"clips": []}\n```') == {"clips": []}
    with pytest.raises(ValueError):
        hl.extract_json("no json here")


def test_sorting():
    cs = [{"viral_score": 50, "duration": 30, "category": "emotional", "scores": {"hook": 10}},
          {"viral_score": 80, "duration": 10, "category": "educational", "scores": {"hook": 90}}]
    assert hl.sort_clips(cs, "score")[0]["viral_score"] == 80
    assert hl.sort_clips(cs, "longest")[0]["duration"] == 30
    assert hl.sort_clips(cs, "emotional")[0]["category"] == "emotional"


# ---- security ----
def test_jwt_roundtrip_and_tamper():
    t = create_token("u1")
    assert verify_token(t) == "u1"
    assert verify_token(t[:-2] + "xx") is None
    assert verify_token(create_token("u1", ttl=-10)) is None


def test_encryption_and_mask():
    enc = encrypt_secret("sk-secret-123456")
    assert "secret" not in enc and decrypt_secret(enc) == "sk-secret-123456"
    assert mask_secret("sk-secret-123456") == "••••3456"


def test_signed_url():
    s = sign_download("e1", "u1")
    assert verify_download("e1", "u1", s["exp"], s["sig"])
    assert not verify_download("e1", "u2", s["exp"], s["sig"])
    assert not verify_download("e1", "u1", s["exp"] - 10_000_000, s["sig"])


@pytest.mark.parametrize("url", ["http://example.com", "https://127.0.0.1/x", "https://10.0.0.5", "https://[::1]/",
                                 "https://169.254.169.254/latest", "https://user:pw@example.com"])
def test_ssrf_blocked(url):
    with pytest.raises(ValueError):
        validate_public_url(url, resolve=False)


def test_ssrf_allowlist():
    with pytest.raises(ValueError):
        validate_public_url("https://evil.com", allowed_hosts={"youtube.com"}, resolve=False)


def test_youtube_parsing():
    assert extract_youtube_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_youtube_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=5") == "dQw4w9WgXcQ"
    assert extract_youtube_id("https://youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    for bad in ["https://evil.com/watch?v=dQw4w9WgXcQ", "https://youtube.com/watch?v=short", "ftp://youtu.be/dQw4w9WgXcQ"]:
        with pytest.raises(ValueError):
            extract_youtube_id(bad)


# ---- media helpers ----
def test_output_size():
    assert output_size("9:16", "1080p", 1920, 1080) == (1080, 1920)
    assert output_size("16:9", "720p", 1920, 1080) == (1280, 720)
    assert output_size("1:1", "720p", 1920, 1080) == (720, 720)
    with pytest.raises(MediaError):
        output_size("2:1", "720p", 1, 1)


def test_ass_captions_sentence_and_word():
    segs = [Segment(2, 5, "Hello there"), Segment(20, 25, "outside")]
    ass = build_ass(segs, style_from("minimal"), 1080, 1920, clip_start=1, clip_end=10)
    assert "Hello there" in ass and "outside" not in ass and "0:00:01.00" in ass
    words = [{"start": 2, "end": 2.5, "text": "Hello"}, {"start": 2.5, "end": 3, "text": "there"}]
    ass2 = build_ass(segs, style_from("bold_creator"), 1080, 1920, 1, 10, words=words)
    assert "\\k50" in ass2 and "HELLO" in ass2
