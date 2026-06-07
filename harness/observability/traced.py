"""Node tracing decorator."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable, Awaitable

from harness.state.schema import HarnessState


def traced_node(
    name: str,
    emitter_getter: Callable[[HarnessState], Any] | None = None,
):
    def decorator(fn: Callable[[HarnessState], Awaitable[dict[str, Any]]]):
        @wraps(fn)
        async def wrapper(state: HarnessState) -> dict[str, Any]:
            emitter = None
            if emitter_getter and "_emitter" in state:
                emitter = state.get("_emitter")
            elif "_emitter" in state:
                emitter = state["_emitter"]
            if emitter:
                emitter.emit("harness.node.enter", {"node": name})
            result = await fn(state)
            if emitter:
                emitter.emit("harness.node.exit", {"node": name})
            return result

        return wrapper

    return decorator