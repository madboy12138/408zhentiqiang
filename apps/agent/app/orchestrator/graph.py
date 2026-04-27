from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from langgraph.graph import END, StateGraph

from app.orchestrator.checkpointer import open_checkpointer
from app.orchestrator.nodes.concept_enricher import concept_enricher_node
from app.orchestrator.nodes.conversation import conversation_node
from app.orchestrator.nodes.defer import defer_node
from app.orchestrator.nodes.generator_dispatch import generator_dispatch_node
from app.orchestrator.nodes.guard import guard_node
from app.orchestrator.nodes.immersion import immersion_check_node
from app.orchestrator.nodes.persist import persist_node
from app.orchestrator.nodes.router import router_node
from app.orchestrator.state import AgentState


def _route_kind(state: AgentState) -> str:
    route_kind = state.get("route_kind")
    if isinstance(route_kind, str) and route_kind:
        return route_kind
    route = state.get("route")
    if isinstance(route, dict):
        return str(route.get("route_kind") or route.get("kind") or route.get("route") or "noop")
    if isinstance(route, str) and route:
        return route
    return "noop"


def _after_router(state: AgentState) -> str:
    kind = _route_kind(state)
    if kind == "chat":
        return "conversation"
    if kind == "generate_card":
        if state.get("target_card_type") == "concept_explanation_card":
            return "concept_enricher"
        return "dispatch"
    if kind == "update_existing_card":
        if state.get("card_patch") is None and state.get("generator_input"):
            return "dispatch"
        return "guard"
    if kind == "push_chat_message":
        return "persist"
    if kind == "defer":
        return "defer"
    return "end"


def _after_conversation(state: AgentState) -> str:
    kind = _route_kind(state)
    if kind == "generate_card":
        return "dispatch"
    if kind == "update_existing_card":
        if state.get("card_patch") is None and state.get("generator_input"):
            return "dispatch"
        return "guard"
    if kind == "push_chat_message":
        return "persist"
    if kind == "defer":
        return "defer"
    return "end"


def _after_immersion(state: AgentState) -> str:
    return "defer" if state.get("deferred") else "router"


def build_agent_graph(*, checkpointer: Any | None = None):
    graph = StateGraph(AgentState)
    graph.add_node("immersion_check", immersion_check_node)
    graph.add_node("defer", defer_node)
    graph.add_node("router", router_node)
    graph.add_node("conversation", conversation_node)
    graph.add_node("concept_enricher", concept_enricher_node)
    graph.add_node("generator_dispatch", generator_dispatch_node)
    graph.add_node("guard", guard_node)
    graph.add_node("persist", persist_node)

    graph.set_entry_point("immersion_check")
    graph.add_conditional_edges(
        "immersion_check",
        _after_immersion,
        {
            "defer": "defer",
            "router": "router",
        },
    )
    graph.add_conditional_edges(
        "router",
        _after_router,
        {
            "conversation": "conversation",
            "concept_enricher": "concept_enricher",
            "dispatch": "generator_dispatch",
            "guard": "guard",
            "persist": "persist",
            "defer": "defer",
            "end": END,
        },
    )
    graph.add_conditional_edges(
        "conversation",
        _after_conversation,
        {
            "dispatch": "generator_dispatch",
            "guard": "guard",
            "persist": "persist",
            "defer": "defer",
            "end": END,
        },
    )
    graph.add_edge("concept_enricher", "generator_dispatch")
    graph.add_edge("generator_dispatch", "guard")
    graph.add_edge("guard", "persist")
    graph.add_edge("persist", END)
    graph.add_edge("defer", END)
    return graph.compile(checkpointer=checkpointer)


@contextmanager
def open_agent_graph(
    database_url: str | None = None,
    *,
    schema: str | None = None,
    setup: bool = True,
) -> Iterator[Any]:
    with open_checkpointer(database_url=database_url, schema=schema, setup=setup) as checkpointer:
        yield build_agent_graph(checkpointer=checkpointer)
