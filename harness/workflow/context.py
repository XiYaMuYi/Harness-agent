from __future__ import annotations

from dataclasses import dataclass

from harness.llm.gateway import LLMGateway
from harness.memory.ports import SessionMemoryStore
from harness.observability.events import EventEmitter
from harness.skills.registry import SkillRegistry
from harness.tools.registry import ToolRegistry


@dataclass
class WorkflowDeps:
    emitter: EventEmitter
    memory: SessionMemoryStore
    tools: ToolRegistry
    skills: SkillRegistry
    llm: LLMGateway


def get_deps(config: dict | None) -> WorkflowDeps:
    if not config:
        raise RuntimeError("WorkflowDeps missing in config.configurable.deps")
    deps = config.get("configurable", {}).get("deps")
    if deps is None:
        raise RuntimeError("WorkflowDeps missing in config.configurable.deps")
    return deps