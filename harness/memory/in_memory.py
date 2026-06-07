"""In-memory session store for v1."""

from __future__ import annotations

import uuid
from collections import defaultdict

from harness.memory.ports import SessionMessage


class InMemorySessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, list[SessionMessage]] = defaultdict(list)
        self._user_by_session: dict[str, str | None] = {}

    async def create_session(self, user_id: str | None = None) -> str:
        sid = str(uuid.uuid4())
        self._sessions[sid] = []
        self._user_by_session[sid] = user_id
        return sid

    async def append_message(self, session_id: str, role: str, content: str) -> None:
        self._sessions[session_id].append(SessionMessage(role=role, content=content))

    async def get_messages(self, session_id: str, limit: int = 50) -> list[SessionMessage]:
        msgs = self._sessions.get(session_id, [])
        return msgs[-limit:]

    def format_for_prompt(self, session_id: str, limit: int = 20) -> str:
        lines: list[str] = []
        for m in self._sessions.get(session_id, [])[-limit:]:
            role = "用户" if m.role == "user" else "助手"
            lines.append(f"{role}: {m.content}")
        return "\n".join(lines)