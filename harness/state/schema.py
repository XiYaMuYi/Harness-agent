from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, TypedDict


class MetaSlice(TypedDict, total=False):
    run_id: str
    session_id: str
    user_id: str | None
    created_at: str
    model_id: str | None


class ControlSlice(TypedDict, total=False):
    phase: str
    step_count: int
    max_steps: int
    react_turn: int
    max_react_turns: int
    retry_count: int
    max_retries: int
    halt_reason: str | None


class PerceptionSlice(TypedDict, total=False):
    last_user_message: str
    normalized_input: str
    attachments: list[dict[str, Any]]


class PlanSlice(TypedDict, total=False):
    intent_label: str
    chosen_route: str
    tool_id: str | None
    tool_args: dict
    worker_id: str | None
    plan_steps: list[str]
    stop_tools: bool
    multi_step: bool
    confidence: float | None
    plan_rationale: str


class RagSlice(TypedDict, total=False):
    round: int
    max_rounds: int
    catalog_candidates: list[dict[str, Any]]
    doc_path_filter: str | None
    rewritten_queries: list[str]
    active_query: str | None
    confidence: dict[str, Any]
    needs_clarification: bool
    status_messages: list[str]
    read_full_document: bool


class ReactSlice(TypedDict, total=False):
    thought: str
    action: str
    action_input: dict[str, Any]
    observation: str
    history: list[dict[str, Any]]


class ActSlice(TypedDict, total=False):
    worker_id: str | None
    worker_output: dict[str, Any] | None
    tool_calls: list[dict[str, Any]]


class VerifySlice(TypedDict, total=False):
    check_passed: bool
    check_issues: list[str]
    sandbox_required: bool
    sandbox_result: dict[str, Any] | None
    sandbox_skipped: bool


class MemoryRefsSlice(TypedDict, total=False):
    working_memory_id: str | None
    recalled_keys: list[str]
    summary_snapshot: str


class OutputSlice(TypedDict, total=False):
    assistant_message: str
    structured_payload: dict[str, Any]


class ObsSlice(TypedDict, total=False):
    trace_id: str
    events_buffer: list[dict[str, Any]]


class EvalSlice(TypedDict, total=False):
    expected_route: str | None
    labels: dict[str, Any]


class HarnessState(TypedDict, total=False):
    schema_version: str
    meta: MetaSlice
    control: ControlSlice
    perception: PerceptionSlice
    plan: PlanSlice
    rag: RagSlice
    react: ReactSlice
    act: ActSlice
    verify: VerifySlice
    memory_refs: MemoryRefsSlice
    output: OutputSlice
    obs: ObsSlice
    eval: EvalSlice


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def initial_state(
    session_id: str,
    user_message: str,
    *,
    user_id: str | None = None,
    trace_id: str | None = None,
    config_max_steps: int = 32,
    config_max_react: int = 8,
    config_max_retries: int = 2,
) -> HarnessState:
    run_id = str(uuid.uuid4())
    tid = trace_id or str(uuid.uuid4())
    return HarnessState(
        schema_version="1.0",
        meta={
            "run_id": run_id,
            "session_id": session_id,
            "user_id": user_id,
            "created_at": _now_iso(),
            "model_id": None,
        },
        control={
            "phase": "running",
            "step_count": 0,
            "max_steps": config_max_steps,
            "react_turn": 0,
            "max_react_turns": config_max_react,
            "retry_count": 0,
            "max_retries": config_max_retries,
            "halt_reason": None,
        },
        perception={
            "last_user_message": user_message,
            "normalized_input": user_message.strip(),
            "attachments": [],
        },
        plan={},
        rag={
            "round": 0,
            "max_rounds": int(__import__("os").getenv("HARNESS_RAG_MAX_ROUNDS", "2")),
            "status_messages": [],
        },
        react={"history": []},
        act={"tool_calls": [], "worker_id": None, "worker_output": None},
        verify={
            "check_passed": False,
            "check_issues": [],
            "sandbox_required": False,
            "sandbox_result": None,
            "sandbox_skipped": False,
        },
        memory_refs={
            "working_memory_id": None,
            "recalled_keys": [],
            "summary_snapshot": "",
        },
        output={"assistant_message": "", "structured_payload": {}},
        obs={"trace_id": tid, "events_buffer": []},
        eval={},
    )