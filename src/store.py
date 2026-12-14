"""Where the app keeps what it learns at run time: work orders, alerts, the Telegram chat, AI spend.

By default these are small JSON files in state/. On Streamlit Cloud those files are wiped whenever the app
restarts, so if a DATABASE_URL secret is set (any Postgres, e.g. a free Neon or Supabase database) every
value is also kept there, as one row per name, and read back from there first.
"""
from __future__ import annotations

import json
import ssl
import threading
from urllib.parse import unquote, urlparse

from .config import STATE_DIR, secret

_lock = threading.RLock()
_conn = None
_db_broken = False   # after a failed connect we stay on files instead of retrying on every call


def _connect():
    import pg8000.dbapi as pg

    u = urlparse(secret("DATABASE_URL"))
    conn = pg.connect(user=unquote(u.username or ""), password=unquote(u.password or ""), host=u.hostname,
                      port=u.port or 5432, database=(u.path or "/postgres").lstrip("/") or "postgres",
                      ssl_context=ssl.create_default_context(), timeout=15)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS app_state (name TEXT PRIMARY KEY, value TEXT NOT NULL, "
                "updated TIMESTAMPTZ NOT NULL DEFAULT now())")
    return conn


def _run(sql: str, args: tuple = ()):
    """Run one statement on the database; reconnect once if the connection dropped. None = no database."""
    global _conn, _db_broken
    if _db_broken or not secret("DATABASE_URL"):
        return None
    for attempt in (1, 2):
        try:
            if _conn is None:
                _conn = _connect()
            cur = _conn.cursor()
            cur.execute(sql, args)
            return cur.fetchall() if cur.description else []
        except Exception:
            _conn = None
            if attempt == 2:
                _db_broken = True
    return None


def using_database() -> bool:
    with _lock:
        return _run("SELECT 1") is not None


def read(name: str, default, path=None):
    """The saved value for name (database first, then the local file), or default."""
    with _lock:
        rows = _run("SELECT value FROM app_state WHERE name = %s", (name,))
        if rows:
            try:
                return json.loads(rows[0][0])
            except Exception:
                pass
        f = path or STATE_DIR / f"{name}.json"
        if f.exists():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                pass
        return default


def write(name: str, value, path=None) -> None:
    """Save value under name: always to the local file, and to the database when there is one."""
    text = json.dumps(value, indent=2, ensure_ascii=False)
    with _lock:
        (path or STATE_DIR / f"{name}.json").write_text(text, encoding="utf-8")
        _run("INSERT INTO app_state (name, value, updated) VALUES (%s, %s, now()) "
             "ON CONFLICT (name) DO UPDATE SET value = EXCLUDED.value, updated = now()", (name, text))
