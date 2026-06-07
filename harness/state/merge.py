from __future__ import annotations

from typing import Any

from harness.state.schema import HarnessState


def deep_merge_slice(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge_slice(out[k], v)
        else:
            out[k] = v
    return out


def merge_state(state: HarnessState, partial: dict[str, Any]) -> HarnessState:
    """Shallow merge top-level keys; slice values are dict-merged."""
    result: dict[str, Any] = dict(state)
    for key, val in partial.items():
        if key in (
            "meta",
            "control",
            "perception",
            "plan",
            "react",
            "act",
            "verify",
            "memory_refs",
            "output",
            "obs",
            "eval",
        ) and isinstance(val, dict):
            existing = dict(result.get(key) or {})
            result[key] = deep_merge_slice(existing, val)
        else:
            result[key] = val
    return result  # type: ignore[return-value]


def bump_step(state: HarnessState) -> dict[str, Any]:
    control = dict(state.get("control") or {})
    control["step_count"] = int(control.get("step_count", 0)) + 1
    max_steps = int(control.get("max_steps", 32))
    if control["step_count"] >= max_steps:
        control["halt_reason"] = control.get("halt_reason") or "max_steps"
        control["phase"] = "done"
    return {"control": control}