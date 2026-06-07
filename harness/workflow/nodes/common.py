"""Shared node helpers."""

from __future__ import annotations

from typing import Any

from harness.state.schema import HarnessState


def bump_step(state: HarnessState) -> dict[str, Any]:
    control = dict(state.get("control", {}))
    control["step_count"] = int(control.get("step_count", 0)) + 1
    return {"control": control}


def get_emitter(state: HarnessState):
    return state.get("_emitter")