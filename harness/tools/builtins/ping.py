from __future__ import annotations

from typing import Any

async def ping_tool(action_input: dict[str, Any]) -> dict[str, Any]:
    msg = action_input.get("message", "ping")
    return {"echo": msg, "final": True, "observation": f"ping: {msg}"}