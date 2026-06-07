from __future__ import annotations

from harness.state.schema import HarnessState

async def run(state: HarnessState) -> dict:
    msg = (state.get("perception") or {}).get("normalized_input", "")
    return {
        "act": {
            "worker_id": "echo_worker",
            "worker_output": {"echo": msg},
        },
        "output": {
            "assistant_message": f"[Worker echo_worker] {msg}",
        },
    }