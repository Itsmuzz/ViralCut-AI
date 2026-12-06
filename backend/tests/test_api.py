import json
import time

import httpx
import pytest

from app.providers import base as prov
from tests.conftest import SRT


def upload(client, h, pid, path, name="sample.mp4"):
    with open(path, "rb") as f:
        return client.post(f"/api/videos/upload?project_id={pid}", headers=h, files={"file": (name, f, "video/mp4")})


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_auth_required(client):
    assert client.get("/api/projects").status_code == 401
    assert client.get("/api/projects", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_project_crud_and_isolation(client, alice, bob):
    p = client.post("/api/projects", headers=alice, json={"name": "A"}).json()
    assert client.get(f"/api/projects/{p['id']}", headers=alice).status_code == 200
    # another user sees 404, can't list, rename, delete or duplicate
    assert client.get(f"/api/projects/{p['id']}", headers=bob).status_code == 404
    assert client.get("/api/projects", headers=bob).json() == []
    assert client.patch(f"/api/projects/{p['id']}", headers=bob, json={"name": "x"}).status_code == 404
    assert client.delete(f"/api/projects/{p['id']}", headers=bob).status_code == 404
    assert client.post(f"/api/projects/{p['id']}/duplicate", headers=bob).status_code == 404
    d = client.post(f"/api/projects/{p['id']}/duplicate", headers=alice).json()
    assert d["name"] == "A (copy)"
    assert client.patch(f"/api/projects/{p['id']}", headers=alice, json={"name": "B"}).json()["name"] == "B"
    assert client.delete(f"/api/projects/{p['id']}", headers=alice).status_code == 204


def test_upload_validation(client, alice, tmp_path):
    p = client.post("/api/projects", headers=alice, json={"name": "A"}).json()
    bad_ext = tmp_path / "x.exe"
    bad_ext.write_bytes(b"MZ")
    assert upload(client, alice, p["id"], bad_ext, "x.exe").status_code == 415
    fake = tmp_path / "fake.mp4"
    fake.write_bytes(b"not a video at all")
    assert upload(client, alice, p["id"], fake, "fake.mp4").status_code == 422
    # path traversal names are only used for display, never for storage
    assert not list((tmp_path).glob("uploads/*fake*"))


def test_upload_size_limit(client, alice, tmp_path, monkeypatch):
    from app.core import config
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    config.get_settings.cache_clear()
    p = client.post("/api/projects", headers=alice, json={"name": "A"}).json()
    big = tmp_path / "big.mp4"
    big.write_bytes(b"\0" * (2 * 1024 * 1024))
    assert upload(client, alice, p["id"], big, "big.mp4").status_code == 413


def test_upload_other_users_project_rejected(client, alice, bob, sample_video):
    p = client.post("/api/projects", headers=alice, json={"name": "A"}).json()
    assert upload(client, bob, p["id"], sample_video).status_code == 404


def test_youtube_inspect_validation(client, alice):
    assert client.post("/api/videos/youtube/inspect", headers=alice, json={"url": "https://evil.com/x"}).status_code == 422
    assert client.post("/api/videos/youtube/inspect", headers=alice, json={"url": "http://169.254.169.254/"}).status_code == 422


def test_transcript_import_and_srt_export(client, alice):
    p = client.post("/api/projects", headers=alice, json={"name": "A"}).json()
    assert client.post("/api/transcription/import", headers=alice, json={"project_id": p["id"], "text": "nope"}).status_code == 422
    assert client.post("/api/transcription/import", headers=alice, json={"project_id": p["id"], "text": SRT}).json()["segments"] == 4
    assert "-->" in client.get(f"/api/projects/{p['id']}/transcript.srt", headers=alice).text


# ---- providers ----
def test_provider_keys_never_returned(client, alice):
    r = client.post("/api/providers", headers=alice, json={"provider": "openai", "api_key": "sk-supersecret-9999"})
    assert r.status_code == 201
    assert "supersecret" not in r.text and "api_key_enc" not in r.text and r.json()["key_hint"] == "••••9999"
    assert "supersecret" not in client.get("/api/providers", headers=alice).text


def test_provider_isolation_and_ssrf(client, alice, bob):
    assert client.post("/api/providers", headers=alice, json={"provider": "custom", "api_key": "abcd1234",
                                                              "base_url": "https://127.0.0.1/v1"}).status_code == 422
    assert client.post("/api/providers", headers=alice, json={"provider": "custom", "api_key": "abcd1234",
                                                              "base_url": "http://example.com/v1"}).status_code == 422
    pr = client.post("/api/providers", headers=alice, json={"provider": "groq", "api_key": "gsk-abcdef"}).json()
    assert client.post("/api/providers/test", headers=bob, json={"provider_id": pr["id"]}).status_code == 404
    assert client.delete(f"/api/providers/{pr['id']}", headers=bob).status_code == 404


@pytest.mark.asyncio
async def test_provider_adapters_openai_and_gemini():
    def handler(req: httpx.Request):
        if req.url.path.endswith("/models") and "generativelanguage" in req.url.host:
            return httpx.Response(200, json={"models": [{"name": "models/gemini-x", "supportedGenerationMethods": ["generateContent"]},
                                                        {"name": "models/embed", "supportedGenerationMethods": ["embedContent"]}]})
        if req.url.path.endswith("/models"):
            assert req.headers["authorization"] == "Bearer k"
            return httpx.Response(200, json={"data": [{"id": "m2"}, {"id": "m1"}]})
        if req.url.path.endswith("/chat/completions"):
            return httpx.Response(200, json={"choices": [{"message": {"content": '{"clips":[]}'}}]})
        if "generateContent" in req.url.path:
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"clips":[]}'}]}}]})
        return httpx.Response(401, json={"error": {"message": "bad key"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        oa = prov.ProviderConfig("openai", "k", "https://api.openai.com/v1", "openai")
        ge = prov.ProviderConfig("gemini", "k", "https://generativelanguage.googleapis.com/v1beta", "gemini")
        assert await prov.list_models(oa, c) == ["m1", "m2"]
        assert await prov.list_models(ge, c) == ["gemini-x"]
        assert json.loads(await prov.chat_json(oa, "m1", "s", "u", c)) == {"clips": []}
        assert json.loads(await prov.chat_json(ge, "gemini-x", "s", "u", c)) == {"clips": []}


@pytest.mark.asyncio
async def test_provider_error_does_not_leak_key():
    def handler(req):
        return httpx.Response(401, json={"error": {"message": "Invalid API key"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        cfg = prov.ProviderConfig("openai", "sk-leakme-123", "https://api.openai.com/v1", "openai")
        with pytest.raises(prov.ProviderError) as e:
            await prov.list_models(cfg, c)
        assert "leakme" not in str(e.value) and "401" in str(e.value)


# ---- full workflow: upload -> transcript -> AI analyze -> render -> download ----
def wait(client, h, eid, timeout=90):
    for _ in range(timeout * 4):
        e = client.get(f"/api/exports/{eid}", headers=h).json()
        if e["status"] in ("done", "failed"):
            return e
        time.sleep(0.25)
    raise AssertionError("render timed out")


def test_end_to_end(client, alice, bob, sample_video, monkeypatch):
    p = client.post("/api/projects", headers=alice, json={"name": "E2E"}).json()
    up = upload(client, alice, p["id"], sample_video)
    assert up.status_code == 201 and up.json()["width"] == 1280 and round(up.json()["duration"]) == 30
    client.post("/api/transcription/import", headers=alice, json={"project_id": p["id"], "text": SRT})

    # analyze without provider -> clear error
    assert client.post("/api/clips/analyze", headers=alice, json={"project_id": p["id"]}).status_code == 422

    pr = client.post("/api/providers", headers=alice, json={"provider": "openrouter", "api_key": "sk-or-abcdef"}).json()
    client.patch(f"/api/providers/{pr['id']}", headers=alice, json={"models": {"highlight_detection": "some/model"}})

    async def fake_chat(cfg, model, system, user, client=None):
        assert "TRANSCRIPT" in user and cfg.api_key == "sk-or-abcdef"  # server-side decrypted key
        return json.dumps({"clips": [
            {"title": "Real", "start": 1, "end": 14, "category": "educational", "scores": {"hook": 90, "engagement": 80}},
            {"title": "Invented", "start": 500, "end": 540}]})

    monkeypatch.setattr(prov, "chat_json", fake_chat)
    from app.services import highlights
    monkeypatch.setattr(highlights, "chat_json", fake_chat)
    r = client.post("/api/clips/analyze", headers=alice, json={"project_id": p["id"], "provider_id": pr["id"]})
    assert r.status_code == 200 and len(r.json()["clips"]) == 1 and len(r.json()["rejected"]) == 1

    # bob cannot read clips or render
    assert client.get(f"/api/clips/{p['id']}", headers=bob).status_code == 404
    assert client.post("/api/clips/render", headers=bob, json={"project_id": p["id"], "clip_index": 0}).status_code == 404

    # bad trim rejected
    assert client.post("/api/clips/render", headers=alice, json={"project_id": p["id"], "clip_index": 0, "trim_end": 999}).status_code == 422

    ex = client.post("/api/exports", headers=alice, json={"project_id": p["id"], "clip_index": 0, "aspect": "9:16",
                                                          "resolution": "720p", "fade_in": 0.3, "fade_out": 0.3,
                                                          "caption_template": "podcast"}).json()
    done = wait(client, alice, ex["id"])
    assert done["status"] == "done", done
    assert (done["result"]["width"], done["result"]["height"]) == (720, 1280) and round(done["result"]["duration"]) == 13

    # signed download: owner + valid signature only
    url = done["download"]
    r = client.get(url, headers=alice)
    assert r.status_code == 200 and r.headers["content-type"] == "video/mp4" and len(r.content) > 10_000
    assert client.get(url, headers=bob).status_code in (403, 404)
    assert client.get(url.replace("sig=", "sig=00"), headers=alice).status_code == 403
    assert client.get(url).status_code == 401
    assert client.get(f"/api/exports/{ex['id']}/captions.ass", headers=alice).status_code == 200
    assert client.get(f"/api/exports/{ex['id']}", headers=bob).status_code == 404
    assert "file" not in done  # server paths not exposed


def test_mock_mode_blocked_in_production(monkeypatch):
    from app.core import config
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("MOCK_MODE", "true")
    config.get_settings.cache_clear()
    with pytest.raises(RuntimeError):
        config.get_settings().validate_for_production()
    config.get_settings.cache_clear()


def test_rate_limit(client, monkeypatch):
    from app.core import config
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "3")
    config.get_settings.cache_clear()
    from tests.conftest import login
    h = login(client, "ratelimited")
    codes = [client.get("/api/projects", headers=h).status_code for _ in range(5)]
    assert codes[:3] == [200] * 3 and codes[-1] == 429


def test_personal_mode_needs_no_login(client, monkeypatch):
    from app.core import config
    monkeypatch.setenv("PERSONAL_MODE", "true")
    config.get_settings.cache_clear()
    created = client.post("/api/projects", json={"name": "My private project"})
    assert created.status_code == 201
    assert client.get("/api/projects").json()[0]["name"] == "My private project"
    config.get_settings.cache_clear()


def test_personal_mode_rejected_in_production(monkeypatch):
    from app.core import config
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("PERSONAL_MODE", "true")
    monkeypatch.setenv("JWT_SECRET", "a-strong-production-jwt-secret")
    monkeypatch.setenv("ENCRYPTION_KEY", "cGxlYXNlLW5vdC1hLXJlYWwta2V5LXN0cmluZw==")
    monkeypatch.setenv("DOWNLOAD_SIGNING_SECRET", "a-strong-production-download-secret")
    config.get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="PERSONAL_MODE"):
        config.get_settings().validate_for_production()
    config.get_settings.cache_clear()
