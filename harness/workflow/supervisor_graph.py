from __future__ import annotations

from langgraph.graph import END, StateGraph

from harness.observability.tracing import traced_node
from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps
from harness.workflow.edges import (
    increment_retry,
    route_after_plan,
    route_after_sandbox,
    route_after_verify,
)
from harness.workflow.nodes.memory_recall import memory_recall
from harness.workflow.nodes.memory_write import memory_write
from harness.workflow.nodes.observe_emit import observe_emit
from harness.workflow.nodes.perceive import perceive
from harness.workflow.nodes.plan import plan_node
from harness.workflow.nodes.tool_execute import tool_execute_direct
from harness.workflow.nodes.respond import respond
from harness.workflow.nodes.self_check_node import self_check_node
from harness.workflow.nodes.worker_dispatch import worker_dispatch
from harness.verify.sandbox_gate import sandbox_gate
from harness.workflow.react_subgraph import build_react_subgraph
from harness.workflow.rag_subgraph import build_rag_subgraph


def build_supervisor(deps: WorkflowDeps):
    react_graph = build_react_subgraph(deps)
    rag_graph = build_rag_subgraph(deps)
    graph = StateGraph(HarnessState)

    @traced_node("perceive", deps.emitter)
    async def n_perceive(state: HarnessState) -> dict:
        return await perceive(state)

    @traced_node("memory_recall", deps.emitter)
    async def n_recall(state: HarnessState) -> dict:
        return await memory_recall(state, deps)

    @traced_node("plan", deps.emitter)
    async def n_plan(state: HarnessState) -> dict:
        partial = await plan_node(state, deps)
        obs = state.get("obs") or {}
        meta = state.get("meta") or {}
        pl = partial.get("plan") or {}
        deps.emitter.emit(
            "harness.plan.result",
            trace_id=obs.get("trace_id", ""),
            run_id=meta.get("run_id"),
            route=pl.get("chosen_route"),
            tool_id=pl.get("tool_id"),
            worker_id=pl.get("worker_id"),
            multi_step=pl.get("multi_step"),
        )
        return partial

    @traced_node("tool_execute", deps.emitter)
    async def n_tool_execute(state: HarnessState) -> dict:
        return await tool_execute_direct(state, deps)

    @traced_node("respond", deps.emitter)
    async def n_respond(state: HarnessState) -> dict:
        return await respond(state, deps)

    @traced_node("worker_dispatch", deps.emitter)
    async def n_worker(state: HarnessState) -> dict:
        return await worker_dispatch(state, deps)

    @traced_node("self_check", deps.emitter)
    async def n_verify(state: HarnessState) -> dict:
        return await self_check_node(state, deps)

    @traced_node("sandbox_gate", deps.emitter)
    async def n_sandbox(state: HarnessState) -> dict:
        return await sandbox_gate(state)

    @traced_node("memory_write", deps.emitter)
    async def n_mem_write(state: HarnessState) -> dict:
        return await memory_write(state, deps)

    @traced_node("observe_emit", deps.emitter)
    async def n_observe(state: HarnessState) -> dict:
        return await observe_emit(state, deps)

    @traced_node("increment_retry", deps.emitter)
    async def n_retry(state: HarnessState) -> dict:
        return increment_retry(state)

    graph.add_node("perceive", n_perceive)
    graph.add_node("memory_recall", n_recall)
    graph.add_node("plan", n_plan)
    graph.add_node("respond", n_respond)
    graph.add_node("react", react_graph)
    graph.add_node("rag_agent", rag_graph)
    graph.add_node("tool_execute", n_tool_execute)
    graph.add_node("worker", n_worker)
    graph.add_node("self_check", n_verify)
    graph.add_node("sandbox_gate", n_sandbox)
    graph.add_node("memory_write", n_mem_write)
    graph.add_node("observe_emit", n_observe)
    graph.add_node("increment_retry", n_retry)

    graph.set_entry_point("perceive")
    graph.add_edge("perceive", "memory_recall")
    graph.add_edge("memory_recall", "plan")
    graph.add_conditional_edges(
        "plan",
        route_after_plan,
        {
            "respond": "respond",
            "react": "react",
            "rag_agent": "rag_agent",
            "tool_execute": "tool_execute",
            "worker": "worker",
        },
    )
    graph.add_edge("respond", "self_check")
    graph.add_edge("tool_execute", "respond")
    graph.add_edge("react", "respond")
    graph.add_edge("rag_agent", "respond")
    graph.add_edge("worker", "self_check")
    graph.add_conditional_edges(
        "self_check",
        route_after_verify,
        {
            "memory_write": "memory_write",
            "memory_write_fail": "memory_write",
            "retry_plan": "increment_retry",
            "sandbox": "sandbox_gate",
        },
    )
    graph.add_edge("increment_retry", "plan")
    graph.add_conditional_edges(
        "sandbox_gate",
        route_after_sandbox,
        {"memory_write": "memory_write"},
    )
    graph.add_edge("memory_write", "observe_emit")
    graph.add_edge("observe_emit", END)
    return graph.compile()