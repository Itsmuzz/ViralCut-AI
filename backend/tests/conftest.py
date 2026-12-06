import subprocess

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/t.db")
    monkeypatch.setenv("APP_ENV", "development")
    from app.core import config, db
    config.get_settings.cache_clear()
    db.reset()
    from app.main import create_app
    with TestClient(create_app()) as c:
        yield c
    db.reset()
    config.get_settings.cache_clear()


def login(client, user="alice"):
    t = client.post("/api/auth/dev-login", json={"user_id": user}).json()["token"]
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture
def alice(client):
    return login(client, "alice")


@pytest.fixture
def bob(client):
    return login(client, "bob")


@pytest.fixture(scope="session")
def sample_video(tmp_path_factory):
    p = tmp_path_factory.mktemp("media") / "sample.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=duration=30:size=1280x720:rate=30",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=30", "-c:v", "libx264", "-c:a", "aac", "-shortest", str(p)],
                   check=True)
    return p


SRT = """1
00:00:01,000 --> 00:00:06,000
Here is the one mistake everyone makes.

2
00:00:06,000 --> 00:00:14,000
They never test their idea before building it, and that costs months.

3
00:00:14,000 --> 00:00:22,000
So here is a simple five minute test you can run today.

4
00:00:22,000 --> 00:00:28,000
Try it and tell me what happens.
"""
