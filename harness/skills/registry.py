from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

from harness.state.schema import HarnessState

SkillFn = Callable[[HarnessState], Awaitable[Dict[str, Any]]]

class SkillRegistry:
    def __init__(self) -> None:
        self._skills: dict[str, SkillFn] = {}

    def register(self, skill_id: str, fn: SkillFn) -> None:
        self._skills[skill_id] = fn

    def get(self, skill_id: str) -> SkillFn | None:
        return self._skills.get(skill_id)

    async def run(self, skill_id: str, state: HarnessState) -> dict[str, Any]:
        fn = self.get(skill_id)
        if not fn:
            raise KeyError(skill_id)
        return await fn(state)

def register_builtins(registry: SkillRegistry) -> None:
    async def echo_worker(state: HarnessState) -> dict[str, Any]:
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

    registry.register("echo_worker", echo_worker)