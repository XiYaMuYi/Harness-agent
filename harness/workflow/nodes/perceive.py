from __future__ import annotations

from harness.state.schema import HarnessState


async def perceive(state: HarnessState) -> dict:
    perception = dict(state.get("perception") or {})
    raw = perception.get("last_user_message") or ""
    perception["normalized_input"] = " ".join(raw.split())
    return {"perception": perception}