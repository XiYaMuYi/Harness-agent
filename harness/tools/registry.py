from __future__ import annotations

from typing import Any, Awaitable, Callable

ToolFn = Callable[[dict[str, Any]], Awaitable[Any]]


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolFn] = {}
        self._schemas: dict[str, dict[str, Any]] = {}

    def register(
        self,
        tool_id: str,
        fn: ToolFn,
        *,
        description: str = "",
        requires_sandbox: bool = False,
    ) -> None:
        self._tools[tool_id] = fn
        self._schemas[tool_id] = {
            "tool_id": tool_id,
            "description": description,
            "requires_sandbox": requires_sandbox,
        }

    def has(self, tool_id: str) -> bool:
        return tool_id in self._tools

    def list_ids(self) -> list[str]:
        return list(self._tools.keys())

    async def invoke(self, tool_id: str, action_input: dict[str, Any]) -> Any:
        return await self._invoke_traced(tool_id, action_input)

    async def _invoke_traced(self, tool_id: str, action_input: dict[str, Any]) -> Any:
        if tool_id not in self._tools:
            raise KeyError(f"Unknown tool: {tool_id}")
        from harness.observability.smith_spans import run_tool_trace

        return await run_tool_trace(
            tool_id,
            action_input,
            lambda: self._tools[tool_id](action_input),
        )

    def get_meta(self, tool_id: str) -> dict[str, Any] | None:
        return self._schemas.get(tool_id)


def register_builtins(registry: ToolRegistry) -> None:
    from harness.tools.builtins.ping import ping_tool

    registry.register("ping", ping_tool, description="Echo ping for harness smoke tests")