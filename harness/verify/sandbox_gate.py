from __future__ import annotations

from harness.state.schema import HarnessState

async def sandbox_gate(state: HarnessState) -> dict:
    verify = dict(state.get("verify") or {})
    if not verify.get("sandbox_required"):
        verify["sandbox_skipped"] = True
        return {"verify": verify}
    verify["sandbox_result"] = {"status": "skipped", "reason": "v1_stub"}
    verify["sandbox_skipped"] = True
    return {"verify": verify}