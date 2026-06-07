from __future__ import annotations

from langgraph.graph import END, StateGraph

from harness.observability.tracing import traced_node
from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps
from harness.workflow.edges import react_should_continue
from harness.workflow.nodes.react_nodes import (
    react_action_select,
    react_observation,
    react_thought,
    react_tool_execute,
)


def build_react_subgraph(deps: WorkflowDeps):
    graph = StateGraph(HarnessState)

    @traced_node("react_thought", deps.emitter)
    async def n_thought(state: HarnessState) -> dict:
        return await react_thought(state, deps)

    @traced_node("react_action_select", deps.emitter)
    async def n_action(state: HarnessState) -> dict:
        return await react_action_select(state, deps)

    @traced_node("react_tool_execute", deps.emitter)
    async def n_tool(state: HarnessState) -> dict:
        return await react_tool_execute(state, deps)

    @traced_node("react_observation", deps.emitter)
    async def n_obs(state: HarnessState) -> dict:
        return await react_observation(state, deps)

    graph.add_node("thought", n_thought)
    graph.add_node("action_select", n_action)
    graph.add_node("tool_execute", n_tool)
    graph.add_node("observation", n_obs)

    graph.set_entry_point("thought")
    graph.add_edge("thought", "action_select")
    graph.add_edge("action_select", "tool_execute")
    graph.add_edge("tool_execute", "observation")
    graph.add_conditional_edges(
        "observation",
        react_should_continue,
        {"continue": "thought", "end": END},
    )
    return graph.compile()