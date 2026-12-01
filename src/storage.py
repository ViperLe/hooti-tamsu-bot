from __future__ import annotations

import pathlib
import sqlite3
import time
from typing import Any


class SessionStore:
    """SQLite store tracking active 24-hour confession/topic threads and lobby channels."""

    def __init__(self, db_path: pathlib.Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS guild_lobbies (
                    guild_id INTEGER PRIMARY KEY,
                    channel_id INTEGER NOT NULL,
                    panel_msg_id INTEGER
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    thread_id INTEGER PRIMARY KEY,
                    guild_id INTEGER NOT NULL,
                    lobby_channel_id INTEGER NOT NULL,
                    lobby_invite_msg_id INTEGER,
                    owner_id INTEGER NOT NULL,
                    mode TEXT NOT NULL,
                    topic_title TEXT DEFAULT '',
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    warned INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    thread_id INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_messages_thread ON messages(thread_id, id);
                """
            )

    def set_lobby(self, guild_id: int, channel_id: int, panel_msg_id: int | None = None) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO guild_lobbies (guild_id, channel_id, panel_msg_id)
                VALUES (?, ?, ?)
                ON CONFLICT(guild_id) DO UPDATE SET
                    channel_id = excluded.channel_id,
                    panel_msg_id = COALESCE(excluded.panel_msg_id, guild_lobbies.panel_msg_id)
                """,
                (guild_id, channel_id, panel_msg_id),
            )

    def get_lobby(self, guild_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM guild_lobbies WHERE guild_id = ?", (guild_id,)
            ).fetchone()
            return dict(row) if row else None

    def is_lobby_channel(self, channel_id: int) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM guild_lobbies WHERE channel_id = ?", (channel_id,)
            ).fetchone()
            return row is not None

    def create_session(
        self,
        thread_id: int,
        guild_id: int,
        lobby_channel_id: int,
        owner_id: int,
        mode: str,
        ttl_seconds: int = 86400,
        topic_title: str = "",
        lobby_invite_msg_id: int | None = None,
    ) -> int:
        now = int(time.time())
        expires_at = now + ttl_seconds
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO sessions
                (thread_id, guild_id, lobby_channel_id, lobby_invite_msg_id, owner_id, mode, topic_title, created_at, expires_at, warned)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    thread_id,
                    guild_id,
                    lobby_channel_id,
                    lobby_invite_msg_id,
                    owner_id,
                    mode,
                    topic_title,
                    now,
                    expires_at,
                ),
            )
        return expires_at

    def update_lobby_invite_msg(self, thread_id: int, msg_id: int) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE sessions SET lobby_invite_msg_id = ? WHERE thread_id = ?",
                (msg_id, thread_id),
            )

    def get_session(self, thread_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE thread_id = ?", (thread_id,)
            ).fetchone()
            return dict(row) if row else None

    def recent_topic_titles(self, guild_id: int, limit: int = 10) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT topic_title FROM sessions
                WHERE guild_id = ? AND topic_title != ''
                ORDER BY created_at DESC LIMIT ?
                """,
                (guild_id, limit),
            ).fetchall()
            return [str(r["topic_title"]) for r in rows]

    def add_message(self, thread_id: int, role: str, content: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO messages (thread_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (thread_id, role, content, int(time.time())),
            )

    def get_history(self, thread_id: int, limit: int = 24) -> list[dict[str, str]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT role, content FROM (
                    SELECT id, role, content FROM messages
                    WHERE thread_id = ?
                    ORDER BY id DESC LIMIT ?
                ) ORDER BY id ASC
                """,
                (thread_id, limit),
            ).fetchall()
            return [{"role": str(r["role"]), "content": str(r["content"])} for r in rows]

    def get_due_warnings(self, now_ts: int, warn_before_sec: int = 900) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM sessions
                WHERE warned = 0 AND expires_at > ? AND (expires_at - ?) <= ?
                """,
                (now_ts, now_ts, warn_before_sec),
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_warned(self, thread_id: int) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE sessions SET warned = 1 WHERE thread_id = ?", (thread_id,))

    def get_expired_sessions(self, now_ts: int) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM sessions WHERE expires_at <= ?", (now_ts,)
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_session(self, thread_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM messages WHERE thread_id = ?", (thread_id,))
            conn.execute("DELETE FROM sessions WHERE thread_id = ?", (thread_id,))
