from __future__ import annotations

from langgraph.graph import END, StateGraph

from harness.observability.tracing import traced_node
from harness.state.schema import HarnessState
from harness.workflow.context import WorkflowDeps
from harness.workflow.edges_rag import route_after_rag_retrieve
from harness.workflow.nodes.rag_agent_nodes import (
    rag_catalog_node,
    rag_decide_node,
    rag_finalize_node,
    rag_retrieve_node,
    rag_rewrite_node,
)

def build_rag_subgraph(deps: WorkflowDeps):
    graph = StateGraph(HarnessState)

    @traced_node("rag_catalog", deps.emitter)
    async def n_catalog(state: HarnessState) -> dict:
        return await rag_catalog_node(state, deps)

    @traced_node("rag_decide", deps.emitter)
    async def n_decide(state: HarnessState) -> dict:
        return await rag_decide_node(state, deps)

    @traced_node("rag_rewrite", deps.emitter)
    async def n_rewrite(state: HarnessState) -> dict:
        return await rag_rewrite_node(state, deps)

    @traced_node("rag_retrieve", deps.emitter)
    async def n_retrieve(state: HarnessState) -> dict:
        return await rag_retrieve_node(state, deps)

    @traced_node("rag_finalize", deps.emitter)
    async def n_finalize(state: HarnessState) -> dict:
        return await rag_finalize_node(state, deps)

    graph.add_node("rag_catalog", n_catalog)
    graph.add_node("rag_decide", n_decide)
    graph.add_node("rag_rewrite", n_rewrite)
    graph.add_node("rag_retrieve", n_retrieve)
    graph.add_node("rag_finalize", n_finalize)

    graph.set_entry_point("rag_catalog")
    graph.add_edge("rag_catalog", "rag_decide")
    graph.add_edge("rag_decide", "rag_retrieve")
    graph.add_conditional_edges(
        "rag_retrieve",
        route_after_rag_retrieve,
        {"rewrite_retry": "rag_rewrite", "finalize": "rag_finalize"},
    )
    graph.add_edge("rag_rewrite", "rag_retrieve")
    graph.add_edge("rag_finalize", END)
    return graph.compile()