"""A tiny SQLite-backed key/value cache with TTL.

Used to avoid re-hitting letterboxd.com and TMDB. Safe to delete
``cache.sqlite3`` at any time.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from typing import Any


class Cache:
    def __init__(self, path: str, default_ttl: float = 3600.0) -> None:
        self.path = path
        self.default_ttl = default_ttl
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS kv (
                key        TEXT PRIMARY KEY,
                value      TEXT NOT NULL,
                expires_at REAL NOT NULL,
                created_at REAL NOT NULL
            )
            """
        )
        self._conn.commit()

    def get(self, key: str) -> Any | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT value, expires_at FROM kv WHERE key = ?", (key,)
            ).fetchone()
        if not row:
            return None
        value, expires_at = row
        if expires_at < time.time():
            self.delete(key)
            return None
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return None

    def set(self, key: str, value: Any, ttl: float | None = None) -> None:
        ttl = self.default_ttl if ttl is None else ttl
        now = time.time()
        payload = json.dumps(value, ensure_ascii=False)
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO kv (key, value, expires_at, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    expires_at = excluded.expires_at,
                    created_at = excluded.created_at
                """,
                (key, payload, now + ttl, now),
            )
            self._conn.commit()

    def delete(self, key: str) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM kv WHERE key = ?", (key,))
            self._conn.commit()

    def purge_expired(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM kv WHERE expires_at < ?", (time.time(),))
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()


_cache: Cache | None = None
_cache_lock = threading.Lock()


def get_cache(path: str, default_ttl: float = 3600.0) -> Cache:
    """Return a process-wide shared cache instance."""
    global _cache
    with _cache_lock:
        if _cache is None:
            _cache = Cache(path, default_ttl=default_ttl)
        return _cache
