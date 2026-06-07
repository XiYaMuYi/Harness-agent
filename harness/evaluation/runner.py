from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from harness.memory.session_memory import InMemorySessionStore
from harness.runtime import HarnessRuntime


@dataclass
class CaseResult:
    case_id: str
    passed: bool
    details: list[str]


async def run_fixture(path: str) -> list[CaseResult]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rt = HarnessRuntime(memory=InMemorySessionStore())
    results: list[CaseResult] = []
    for case in data:
        cid = case["id"]
        details: list[str] = []
        passed = True
        sid = await rt.create_session()
        turn = await rt.turn(sid, case["user_message"])
        if case.get("expect_route") and turn.chosen_route != case["expect_route"]:
            passed = False
            details.append(f"route: got {turn.chosen_route}, want {case['expect_route']}")
        if case.get("expect_tool_id") and turn.tool_id != case["expect_tool_id"]:
            passed = False
            details.append(f"tool_id: got {turn.tool_id}, want {case['expect_tool_id']}")
        if case.get("expect_assistant_nonempty") and not turn.assistant_message.strip():
            passed = False
            details.append("assistant_message empty")
        if case.get("expect_substring") and case["expect_substring"] not in turn.assistant_message:
            passed = False
            details.append(f"missing substring {case['expect_substring']!r}")
        if case.get("expect_event"):
            names = {e.get("name") for e in turn.events}
            if case["expect_event"] not in names:
                passed = False
                details.append(f"missing event {case['expect_event']}")
        results.append(CaseResult(case_id=cid, passed=passed, details=details))
    return results