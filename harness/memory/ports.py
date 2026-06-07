from __future__ import annotations

from typing import Protocol


class SessionMessage:
    def __init__(self, role: str, content: str) -> None:
        self.role = role
        self.content = content


class SessionMemoryStore(Protocol):
    async def create_session(self, user_id: str | None = None) -> str: ...

    async def append_message(self, session_id: str, role: str, content: str) -> None: ...

    async def get_messages(self, session_id: str, limit: int = 50) -> list[SessionMessage]: ...