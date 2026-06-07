from __future__ import annotations

import importlib
from typing import Any, Awaitable, Callable

from harness.capabilities.loader import load_capabilities
from harness.capabilities.schema import CapabilitiesDocument
from harness.skills.registry import SkillRegistry
from harness.tools.registry import ToolRegistry

ToolFn = Callable[[dict[str, Any]], Awaitable[Any]]
SkillFn = Callable[[Any], Awaitable[dict[str, Any]]]


def _import_callable(module_path: str) -> Callable[..., Any]:
    mod_name, _, attr = module_path.partition(":")
    if not attr:
        raise ValueError(f"Invalid module path (need module:attr): {module_path}")
    mod = importlib.import_module(mod_name)
    return getattr(mod, attr)


def _bind_config(fn: Callable[..., Any], config: dict[str, Any]) -> ToolFn:
    async def wrapped(action_input: dict[str, Any]) -> Any:
        return await fn(action_input, config)

    return wrapped


def apply_capabilities(
    tools: ToolRegistry,
    skills: SkillRegistry,
    doc: CapabilitiesDocument | None = None,
) -> CapabilitiesDocument:
    doc = doc or load_capabilities()
    for spec in doc.tools:
        if not spec.enabled:
            continue
        fn = _import_callable(spec.module)
        if config := spec.config:
            # Tool impl may be (action_input) or (action_input, config)
            import inspect

            sig = inspect.signature(fn)
            if len(sig.parameters) >= 2:
                tool_fn = _bind_config(fn, config)
            else:
                tool_fn = fn  # type: ignore[assignment]
        else:
            tool_fn = fn  # type: ignore[assignment]
        tools.register(
            spec.id,
            tool_fn,
            description=spec.description,
            requires_sandbox=spec.requires_sandbox,
        )
    for spec in doc.skills:
        if not spec.enabled:
            continue
        skill_fn = _import_callable(spec.module)
        skills.register(spec.id, skill_fn)
    return doc


def get_plan_markers(doc: CapabilitiesDocument | None = None) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Returns (tool_markers with default tool id hint, skill markers with worker id)."""
    doc = doc or load_capabilities()
    tool_m: list[tuple[str, str]] = []
    for t in doc.tools:
        if not t.enabled:
            continue
        for m in t.plan_markers:
            tool_m.append((m.lower(), t.id))
    skill_m: list[tuple[str, str]] = []
    for s in doc.skills:
        if not s.enabled:
            continue
        for m in s.plan_markers:
            skill_m.append((m.lower(), s.id))
    return tool_m, skill_m