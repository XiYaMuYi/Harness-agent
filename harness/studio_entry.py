"""
LangGraph Studio / `langgraph dev` entry point.

Exposes the compiled supervisor graph for smith.langchain.com/studio
(baseUrl=http://127.0.0.1:8123 by default).

Studio Input: paste JSON matching HarnessState (minimal example in STUDIO.md),
or use keys: session_id, user_message — see studio_prepare node below.
"""
from __future__ import annotations

from harness.config import HarnessConfig
from harness.llm.gateway import build_llm
from harness.memory.session_memory import InMemorySessionStore
from harness.observability.events import EventEmitter
from harness.observability.sinks import FileJsonlSink
from harness.skills.registry import SkillRegistry, register_builtins as register_skills
from harness.state.schema import HarnessState, initial_state
from harness.tools.registry import ToolRegistry, register_builtins as register_tools
from harness.workflow.context import WorkflowDeps
from harness.workflow.supervisor_graph import build_supervisor


def _build_deps() -> WorkflowDeps:
    cfg = HarnessConfig.from_env()
    tools = ToolRegistry()
    register_tools(tools)
    skills = SkillRegistry()
    register_skills(skills)
    emitter = EventEmitter(FileJsonlSink(cfg.events_path))
    return WorkflowDeps(
        emitter=emitter,
        memory=InMemorySessionStore(),
        tools=tools,
        skills=skills,
        llm=build_llm(
            cfg.llm_provider,
            cfg.llm_model,
            base_url=cfg.llm_base_url,
            api_key=cfg.llm_api_key,
        ),
    )


# Default export name must match langgraph.json → harness_supervisor
_deps = _build_deps()
graph = build_supervisor(_deps)


def studio_input_to_state(payload: dict) -> HarnessState:
    """Map Studio-friendly input to HarnessState."""
    if payload.get("schema_version"):
        return payload  # type: ignore[return-value]
    session_id = payload.get("session_id") or "studio-session"
    user_message = payload.get("user_message") or ""
    if not user_message and payload.get("messages"):
        msgs = payload["messages"]
        if isinstance(msgs, list) and msgs:
            last = msgs[-1]
            if isinstance(last, dict):
                user_message = last.get("content", str(last))
            else:
                user_message = getattr(last, "content", str(last))
    return initial_state(session_id, user_message or "你好")