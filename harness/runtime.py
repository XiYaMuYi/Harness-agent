from __future__ import annotations

from dataclasses import dataclass

from harness.config import HarnessConfig
from harness.llm.gateway import build_llm
from harness.memory.session_memory import InMemorySessionStore

from harness.observability.events import EventEmitter
from harness.observability.sinks import ConsoleSink, FileJsonlSink
from harness.skills.registry import SkillRegistry
from harness.state.schema import HarnessState, initial_state
from harness.state.merge import merge_state
from harness.capabilities.loader import load_capabilities
from harness.capabilities.registrar import apply_capabilities
from harness.tools.registry import ToolRegistry
from harness.observability.langsmith_meta import run_config_for_turn
from harness.observability.smith_spans import trace_turn_root
from harness.workflow.context import WorkflowDeps
from harness.workflow.supervisor_graph import build_supervisor


@dataclass
class TurnResult:
    session_id: str
    run_id: str
    trace_id: str
    assistant_message: str
    chosen_route: str | None
    halt_reason: str | None
    step_count: int
    events: list[dict]
    tool_id: str | None = None
    state_snapshot: dict | None = None


class HarnessRuntime:
    def __init__(
        self,
        *,
        config: HarnessConfig | None = None,
        memory=None,
        tools: ToolRegistry | None = None,
        skills: SkillRegistry | None = None,
        emitter: EventEmitter | None = None,
        graph_compiled=None,
        console_events: bool = False,
    ) -> None:
        self.config = config or HarnessConfig.from_env()
        self.tools = tools or ToolRegistry()
        self.skills = skills or SkillRegistry()
        cap_path = self.config.capabilities_path
        from pathlib import Path

        self.capabilities = apply_capabilities(
            self.tools,
            self.skills,
            load_capabilities(Path(cap_path) if cap_path else None),
        )
        sinks = [FileJsonlSink(self.config.events_path)]
        if console_events:
            sinks.append(ConsoleSink())

        class MultiSink:
            async def write(self, event: dict) -> None:
                for s in sinks:
                    await s.write(event)

        self.emitter = emitter or EventEmitter(MultiSink())
        if memory is not None:
            self.memory = memory
        else:
            try:
                from harness.memory.session_sqlite import SQLiteSessionStore

                self.memory = SQLiteSessionStore(self.config.db_path)
            except Exception:
                self.memory = InMemorySessionStore()
        self.llm = build_llm(
            self.config.llm_provider,
            self.config.llm_model,
            base_url=self.config.llm_base_url,
            api_key=self.config.llm_api_key,
        )
        deps = WorkflowDeps(
            emitter=self.emitter,
            memory=self.memory,
            tools=self.tools,
            skills=self.skills,
            llm=self.llm,
        )
        self._deps = deps
        self.graph = graph_compiled or build_supervisor(deps)

    async def create_session(self, user_id: str | None = None) -> str:
        return await self.memory.create_session(user_id)

    async def turn(self, session_id: str, user_message: str) -> TurnResult:
        self.emitter.clear_buffer()
        from harness.observability.sinks import ProgressBusSink

        bus_sink = ProgressBusSink(session_id)
        prev_sink = self.emitter._sink

        class _TurnSink:
            async def write(self, event: dict) -> None:
                await bus_sink.write(event)
                if prev_sink is not None:
                    await prev_sink.write(event)

        self.emitter._sink = _TurnSink()
        state = initial_state(
            session_id,
            user_message,
            config_max_steps=self.config.max_steps,
            config_max_react=self.config.max_react_turns,
            config_max_retries=self.config.max_retries,
        )
        meta = state.get("meta") or {}
        obs = state.get("obs") or {}
        self.emitter.emit(
            "harness.run.start",
            trace_id=obs.get("trace_id", ""),
            run_id=meta.get("run_id"),
            session_id=session_id,
            message_preview=user_message[:80],
        )
        invoke_config = run_config_for_turn(
            session_id=session_id,
            run_id=meta.get("run_id", ""),
            trace_id=obs.get("trace_id", ""),
            user_message=user_message,
            deps=self._deps,
        )
        try:
            final: HarnessState = await trace_turn_root(self.graph, state, invoke_config)
        finally:
            self.emitter._sink = prev_sink
        output = final.get("output") or {}
        control = final.get("control") or {}
        plan = final.get("plan") or {}
        msg = output.get("assistant_message", "")
        halt = control.get("halt_reason")
        if halt == "verify_failed" and not msg.strip():
            msg = "抱歉，本轮回复未通过自检，请换一种问法再试。"
        return TurnResult(
            session_id=session_id,
            run_id=meta.get("run_id", ""),
            trace_id=obs.get("trace_id", ""),
            assistant_message=msg,
            chosen_route=plan.get("chosen_route"),
            tool_id=plan.get("tool_id"),
            halt_reason=halt,
            step_count=int(control.get("step_count", 0)),
            events=self.emitter.buffer,
            state_snapshot=dict(final),
        )