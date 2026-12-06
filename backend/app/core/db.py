"""Small SQLite persistence layer (local/dev). Production: point the same repository
interface at Supabase PostgreSQL (see docs/DEPLOYMENT.md). Every query is scoped by user_id."""
import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.config import get_settings

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None
_conn_path: str | None = None

TABLES = {
    "projects": "id TEXT PRIMARY KEY, user_id TEXT, data TEXT, created_at TEXT, updated_at TEXT",
    "providers": "id TEXT PRIMARY KEY, user_id TEXT, data TEXT, created_at TEXT, updated_at TEXT",
    "jobs": "id TEXT PRIMARY KEY, user_id TEXT, data TEXT, created_at TEXT, updated_at TEXT",
    "exports": "id TEXT PRIMARY KEY, user_id TEXT, data TEXT, created_at TEXT, updated_at TEXT",
    "videos": "id TEXT PRIMARY KEY, user_id TEXT, data TEXT, created_at TEXT, updated_at TEXT",
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def conn() -> sqlite3.Connection:
    global _conn, _conn_path
    s = get_settings()
    path = s.database_url.replace("sqlite:///", "")
    if _conn is None or _conn_path != path:
        s.data_dir.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(path, check_same_thread=False)
        _conn_path = path
        for t, cols in TABLES.items():
            _conn.execute(f"CREATE TABLE IF NOT EXISTS {t} ({cols})")
        _conn.commit()
    return _conn


def reset() -> None:
    global _conn
    if _conn:
        _conn.close()
    _conn = None


def insert(table: str, user_id: str, data: dict[str, Any], id: str | None = None) -> dict[str, Any]:
    id = id or uuid.uuid4().hex
    ts = now()
    data = {**data, "id": id, "created_at": ts, "updated_at": ts}
    with _lock:
        conn().execute(
            f"INSERT INTO {table} (id,user_id,data,created_at,updated_at) VALUES (?,?,?,?,?)",
            (id, user_id, json.dumps(data), ts, ts),
        )
        conn().commit()
    return data


def get(table: str, id: str, user_id: str) -> dict[str, Any] | None:
    """Returns None when missing OR owned by another user (no existence leak)."""
    row = conn().execute(f"SELECT data FROM {table} WHERE id=? AND user_id=?", (id, user_id)).fetchone()
    return json.loads(row[0]) if row else None


def list_(table: str, user_id: str) -> list[dict[str, Any]]:
    rows = conn().execute(f"SELECT data FROM {table} WHERE user_id=? ORDER BY created_at DESC", (user_id,)).fetchall()
    return [json.loads(r[0]) for r in rows]


def update(table: str, id: str, user_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
    cur = get(table, id, user_id)
    if not cur:
        return None
    cur.update(patch)
    cur["updated_at"] = now()
    with _lock:
        conn().execute(
            f"UPDATE {table} SET data=?, updated_at=? WHERE id=? AND user_id=?",
            (json.dumps(cur), cur["updated_at"], id, user_id),
        )
        conn().commit()
    return cur


def delete(table: str, id: str, user_id: str) -> bool:
    with _lock:
        c = conn().execute(f"DELETE FROM {table} WHERE id=? AND user_id=?", (id, user_id))
        conn().commit()
    return c.rowcount > 0
