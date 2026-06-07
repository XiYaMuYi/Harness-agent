from __future__ import annotations

from functools import wraps
from typing import Any, Callable, Awaitable

from harness.observability.langsmith_meta import (
    annotate_current_run,
    metadata_for_node,
    tags_for_node,
)
from harness.observability.smith_io import node_inputs, node_outputs
from harness.state.merge import bump_step, merge_state
from harness.state.schema import HarnessState


def traced_node(
    node_name: str,
    emitter: Any,
) -> Callable[[Callable[..., Awaitable[dict[str, Any]]]], Callable[..., Awaitable[dict[str, Any]]]]:
    def decorator(fn: Callable[..., Awaitable[dict[str, Any]]]) -> Callable[..., Awaitable[dict[str, Any]]]:
        @wraps(fn)
        async def wrapper(state: HarnessState, *args: Any, **kwargs: Any) -> dict[str, Any]:
            obs = state.get("obs") or {}
            meta = state.get("meta") or {}
            trace_id = obs.get("trace_id", "")
            emitter.emit(
                "harness.node.enter",
                trace_id=trace_id,
                run_id=meta.get("run_id"),
                session_id=meta.get("session_id"),
                node=node_name,
            )
            annotate_current_run(
                metadata_for_node(node_name, state, phase="enter"),
                tags=tags_for_node(node_name, state),
                inputs=node_inputs(node_name, state),
            )
            partial = await fn(state, *args, **kwargs)
            merged = merge_state(state, partial)
            step_patch = bump_step(merged)
            merged = merge_state(merged, step_patch)
            annotate_current_run(
                metadata_for_node(node_name, state, partial, phase="exit"),
                tags=tags_for_node(node_name, state, partial),
                outputs=node_outputs(node_name, state, partial),
            )
            emitter.emit(
                "harness.node.exit",
                trace_id=trace_id,
                run_id=meta.get("run_id"),
                session_id=meta.get("session_id"),
                node=node_name,
                keys=list(partial.keys()),
            )
            obs_patch = dict(merged.get("obs") or {})
            buf = list(obs_patch.get("events_buffer") or [])
            buf.append(emitter.buffer[-1] if emitter.buffer else {})
            obs_patch["events_buffer"] = [e for e in buf if e][-200:]
            return merge_state(merge_state(partial, step_patch), {"obs": obs_patch})

        return wrapper

    return decorator