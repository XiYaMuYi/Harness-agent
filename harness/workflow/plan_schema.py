from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

Route = Literal["dialogue_only", "need_tools", "delegate"]


class PlanResult(BaseModel):
    """Structured Plan output (PydanticAI / JSON parse target)."""

    route: Route = "dialogue_only"
    tool_id: str | None = None
    tool_args: dict[str, Any] = Field(default_factory=dict)
    worker_id: str | None = None
    multi_step: bool = False
    rationale: str = ""
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    intent_label: str = "chat"

    @field_validator("tool_id", "worker_id", mode="before")
    @classmethod
    def empty_str_to_none(cls, v: Any) -> Any:
        if v == "" or v == "null":
            return None
        return v


def plan_result_to_state_slice(result: PlanResult) -> dict[str, Any]:
    steps: list[str] = []
    if result.rationale:
        steps.append(result.rationale[:200])
    if result.route == "need_tools" and result.tool_id:
        steps.append(f"tool:{result.tool_id}")
    if result.route == "delegate" and result.worker_id:
        steps.append(f"worker:{result.worker_id}")
    return {
        "chosen_route": result.route,
        "tool_id": result.tool_id,
        "tool_args": dict(result.tool_args or {}),
        "worker_id": result.worker_id,
        "multi_step": result.multi_step,
        "stop_tools": not result.multi_step,
        "intent_label": result.intent_label,
        "confidence": result.confidence,
        "plan_steps": steps,
        "plan_rationale": result.rationale,
    }