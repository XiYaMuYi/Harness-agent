from __future__ import annotations

import os
from typing import Any, Callable

from harness.observability.langsmith_meta import is_smith_enabled

_PREVIEW = 4000


def _t(s: str, limit: int = _PREVIEW) -> str:
    s = s or ""
    return s if len(s) <= limit else s[:limit] + "…"


def _smith_background() -> bool:
    return os.getenv("HARNESS_SMITH_BACKGROUND", "true").lower() in ("1", "true", "yes")


async def run_llm_trace(
    gateway: Any,
    system: str,
    user: str,
    *,
    prompt_name: str | None = None,
) -> str:
    if not is_smith_enabled():
        return await gateway.complete(system, user)

    model = getattr(gateway, "model", "mock")
    llm_inputs = {
        "system_prompt": _t(system, 3000),
        "user_message": _t(user, 2000),
        "model": model,
        "prompt_name": prompt_name or "harness-supervisor-dialogue",
    }
    tags = ["harness", "llm"]
    if prompt_name:
        tags.append(f"prompt:{prompt_name}")
    try:
        from langsmith.run_trees import RunTree

        run = RunTree(
            name=f"harness.llm.{model}",
            run_type="llm",
            inputs=llm_inputs,
            tags=tags,
            extra={"metadata": {"harness.prompt_name": prompt_name or ""}},
        )
        run.post()
        try:
            text = await gateway.complete(system, user)
            run.end(
                outputs={
                    "assistant_message": _t(text, 4000),
                    "assistant_message_chars": len(text or ""),
                }
            )
            return text
        except Exception as e:
            run.end(error=str(e))
            raise
        finally:
            if _smith_background():
                run.patch()
            else:
                run.wait()
    except Exception:
        return await gateway.complete(system, user)


async def trace_turn_root(
    graph: Any,
    state: Any,
    invoke_config: dict[str, Any],
) -> Any:
    from harness.observability.smith_io import turn_root_inputs, turn_root_outputs

    if not is_smith_enabled():
        return await graph.ainvoke(state, config=invoke_config)

    turn_inputs = turn_root_inputs(state)
    run_name = invoke_config.get("run_name", "harness.turn")

    # LangGraph uses full state as run input → Smith list shows "1.0" (schema_version).
    # Parent RunTree owns the readable Input/Output columns.
    inner_config = dict(invoke_config)
    inner_config.pop("run_name", None)

    try:
        from langsmith.run_trees import RunTree

        parent = RunTree(
            name=run_name,
            run_type="chain",
            inputs=turn_inputs,
            tags=list(invoke_config.get("tags") or ["harness", "harness.turn"]),
            extra={"metadata": dict(invoke_config.get("metadata") or {})},
        )
        parent.post()
        try:
            # RunTree has no tracing_context() in some langsmith versions; graph traces separately as child/sibling.
            final = await graph.ainvoke(state, config=inner_config)
            parent.end(outputs=turn_root_outputs(final))
            return final
        except Exception as e:
            parent.end(error=str(e))
            raise
        finally:
            if _smith_background():
                parent.patch()
            else:
                parent.wait()
    except Exception:
        return await graph.ainvoke(state, config=invoke_config)


async def run_tool_trace(
    tool_id: str,
    action_input: dict[str, Any],
    coro_factory: Callable[[], Any],
) -> Any:
    if not is_smith_enabled():
        return await coro_factory()
    try:
        from langsmith.run_trees import RunTree

        run = RunTree(
            name=f"harness.tool.{tool_id}",
            run_type="tool",
            inputs={"tool_input": action_input, "tool_id": tool_id},
            tags=["harness", "tool", f"tool:{tool_id}"],
        )
        run.post()
        try:
            result = await coro_factory()
            run.end(outputs={"result": result})
            return result
        except Exception as e:
            run.end(error=str(e))
            raise
        finally:
            if _smith_background():
                run.patch()
            else:
                run.wait()
    except Exception:
        return await coro_factory()