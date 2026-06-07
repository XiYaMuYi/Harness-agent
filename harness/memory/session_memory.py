from __future__ import annotations

import uuid
from collections import defaultdict

from harness.memory.ports import SessionMessage


class InMemorySessionStore:
    """v1 in-process session store for tests and local dev."""

    def __init__(self) -> None:
        self._sessions: dict[str, list[SessionMessage]] = defaultdict(list)
        self._user: dict[str, str | None] = {}

    async def create_session(self, user_id: str | None = None) -> str:
        sid = str(uuid.uuid4())
        self._sessions[sid] = []
        self._user[sid] = user_id
        return sid

    async def append_message(self, session_id: str, role: str, content: str) -> None:
        self._sessions[session_id].append(SessionMessage(role, content))

    async def get_messages(self, session_id: str, limit: int = 50) -> list[SessionMessage]:
        msgs = self._sessions.get(session_id, [])
        return msgs[-limit:]