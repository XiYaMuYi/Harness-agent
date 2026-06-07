from __future__ import annotations

import uuid
from pathlib import Path

import aiosqlite

from harness.memory.ports import SessionMessage


class SQLiteSessionStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    async def _conn(self) -> aiosqlite.Connection:
        conn = await aiosqlite.connect(self.db_path)
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        await conn.commit()
        return conn

    async def create_session(self, user_id: str | None = None) -> str:
        return str(uuid.uuid4())

    async def append_message(self, session_id: str, role: str, content: str) -> None:
        conn = await self._conn()
        try:
            await conn.execute(
                "INSERT INTO agent_messages (session_id, role, content) VALUES (?, ?, ?)",
                (session_id, role, content),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def get_messages(self, session_id: str, limit: int = 50) -> list[SessionMessage]:
        conn = await self._conn()
        try:
            cursor = await conn.execute(
                """
                SELECT role, content FROM agent_messages
                WHERE session_id = ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (session_id, limit),
            )
            rows = await cursor.fetchall()
            return [SessionMessage(r[0], r[1]) for r in rows]
        finally:
            await conn.close()