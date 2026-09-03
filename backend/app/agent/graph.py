"""LangGraph property agent.

Graph structure:
  START → classify → [extract_filters?] → retrieve → generate → END

Conditional routing:
  comparison → retrieve (fetch by name) → generate
  search     → extract_filters → retrieve (hybrid) → generate
  market     → retrieve (market data) → generate
  direct     → generate (no retrieval)

Streaming: graph.astream_events() yields token-by-token for WebSocket.
Non-streaming: graph.ainvoke() returns the full state for REST.
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator, TypedDict

import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from app.agent.intent import IntentResult, SearchFilters, classify_and_extract_with_llm
from app.agent.prompts import (
    COMPARISON_RESPONSE_PROMPT,
    CONVERSATIONAL_PROMPT,
    MARKET_RESPONSE_PROMPT,
    PROPERTY_AGENT_SYSTEM,
    SEARCH_RESPONSE_PROMPT,
    build_comparison_table,
)
from app.agent.retriever import fetch_by_names, hybrid_search, market_data
from app.config import get_settings

log = structlog.get_logger(__name__)


# ── State definition ───────────────────────────────────────────────────────────

class AgentState(TypedDict):
    query: str
    conversation_id: str
    history: list[dict]           # previous turns [{role, content}]
    intent: str
    project_names: list[str]
    filters: dict                 # SearchFilters as dict for TypedDict compat
    retrieved: list[dict]         # project dicts from retriever
    context: str                  # assembled text block for LLM
    response: str
    sources: list[dict]           # project name + id for citations
    error: str


# ── Node implementations ───────────────────────────────────────────────────────

async def node_classify(state: AgentState) -> dict:
    """Classify intent and extract filters."""
    intent_result: IntentResult = await classify_and_extract_with_llm(state["query"])
    log.info(
        "agent.classify",
        intent=intent_result.intent,
        via_llm=intent_result.via_llm,
    )
    return {
        "intent": intent_result.intent,
        "project_names": intent_result.project_names,
        "filters": _filters_to_dict(intent_result.filters),
    }


async def node_retrieve(state: AgentState) -> dict:
    """Retrieve relevant projects based on intent."""
    from app.database import get_session

    intent = state.get("intent", "direct")
    retrieved: list[dict] = []
    context = ""

    try:
        async with get_session() as session:
            if intent == "comparison":
                names = state.get("project_names", [])
                if names:
                    retrieved = await fetch_by_names(session, names)
                context = build_comparison_table(retrieved)

            elif intent == "market":
                scores = await market_data(session)
                retrieved = scores
                context = _format_market_context(scores)

            elif intent == "search":
                filters = _dict_to_filters(state.get("filters", {}))
                retrieved = await hybrid_search(session, state["query"], filters)
                context = _format_search_context(retrieved)

            else:
                # Direct: light semantic search for grounding
                filters = SearchFilters()
                retrieved = await hybrid_search(session, state["query"], filters, top_k=3)
                context = _format_search_context(retrieved)

    except Exception as exc:
        log.error("agent.retrieve_error", error=str(exc))
        context = ""

    sources = [{"id": p.get("id"), "name": p.get("name")} for p in retrieved if p.get("name")]
    return {"retrieved": retrieved, "context": context, "sources": sources}


async def node_generate(state: AgentState) -> dict:
    """Generate the final response using the LLM."""
    settings = get_settings()
    intent = state.get("intent", "direct")
    query = state["query"]
    context = state.get("context", "")

    # Build the user message based on intent
    if intent == "comparison":
        user_content = COMPARISON_RESPONSE_PROMPT.format(
            query=query, comparison_table=context
        )
    elif intent == "market":
        user_content = MARKET_RESPONSE_PROMPT.format(query=query, context=context)
    elif intent == "search":
        user_content = SEARCH_RESPONSE_PROMPT.format(query=query, context=context)
    else:
        user_content = CONVERSATIONAL_PROMPT.format(query=query, context=context)

    # Build message history
    messages = [SystemMessage(content=PROPERTY_AGENT_SYSTEM)]
    for turn in (state.get("history") or [])[-6:]:  # last 3 exchanges
        if turn["role"] == "user":
            messages.append(HumanMessage(content=turn["content"]))
        # assistant turns handled below
    messages.append(HumanMessage(content=user_content))

    response_text = await _call_llm(messages, settings)
    return {"response": response_text}


async def _call_llm(messages: list, settings) -> str:
    """Call LLM via OpenRouter (direct openai SDK)."""
    if not settings.openrouter_api_key:
        return (
            "I'm sorry — no LLM API key is configured. "
            "Please set OPENROUTER_API_KEY in your .env file."
        )
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(
            api_key=settings.openrouter_api_key,
            base_url=settings.openrouter_base_url,
        )
        # Convert LangChain message objects to OpenAI dicts
        oai_messages = []
        for m in messages:
            if hasattr(m, "type"):
                role = "system" if m.type == "system" else "user"
            else:
                role = "user"
            oai_messages.append({"role": role, "content": m.content})

        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=oai_messages,
            max_tokens=1024,
        )
        return response.choices[0].message.content or ""
    except Exception as exc:
        log.error("agent.llm_failed", error=str(exc))
        return f"Error generating response: {exc}"


# ── Conditional routing ────────────────────────────────────────────────────────

def route_after_classify(state: AgentState) -> str:
    intent = state.get("intent", "direct")
    if intent == "direct":
        return "retrieve"  # still retrieve for grounding
    return "retrieve"       # all paths go through retrieve


# ── Graph compilation ──────────────────────────────────────────────────────────

def build_agent_graph():
    """Compile and return the LangGraph agent."""
    graph = StateGraph(AgentState)

    graph.add_node("classify", node_classify)
    graph.add_node("retrieve", node_retrieve)
    graph.add_node("generate", node_generate)

    graph.set_entry_point("classify")
    graph.add_edge("classify", "retrieve")
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", END)

    return graph.compile()


# Singleton compiled graph (created once on first import)
_agent_graph = None


def get_agent_graph():
    global _agent_graph
    if _agent_graph is None:
        _agent_graph = build_agent_graph()
    return _agent_graph


# ── Public API ─────────────────────────────────────────────────────────────────

async def run_agent(
    query: str,
    conversation_id: str = "default",
    history: list[dict] | None = None,
) -> dict:
    """Run the agent and return the full result dict (non-streaming)."""
    graph = get_agent_graph()
    initial_state: AgentState = {
        "query": query,
        "conversation_id": conversation_id,
        "history": history or [],
        "intent": "",
        "project_names": [],
        "filters": {},
        "retrieved": [],
        "context": "",
        "response": "",
        "sources": [],
        "error": "",
    }
    result = await graph.ainvoke(initial_state)
    return result


async def stream_agent(
    query: str,
    conversation_id: str = "default",
    history: list[dict] | None = None,
) -> AsyncIterator[str]:
    """Stream agent tokens as they're generated.

    Yields string chunks. Sends a final JSON metadata chunk:
      {"type": "done", "intent": "...", "sources": [...]}
    """
    settings = get_settings()

    # Run classification + retrieval synchronously first
    intent_result = await classify_and_extract_with_llm(query)
    retrieved: list[dict] = []
    context = ""
    sources: list[dict] = []

    try:
        from app.database import get_session
        async with get_session() as session:
            if intent_result.intent == "comparison" and intent_result.project_names:
                retrieved = await fetch_by_names(session, intent_result.project_names)
                context = build_comparison_table(retrieved)
            elif intent_result.intent == "market":
                retrieved = await market_data(session)
                context = _format_market_context(retrieved)
            else:
                retrieved = await hybrid_search(
                    session, query, intent_result.filters, top_k=DEFAULT_TOP_K
                )
                context = _format_search_context(retrieved)
        sources = [{"id": p.get("id"), "name": p.get("name")} for p in retrieved if p.get("name")]
    except Exception as exc:
        log.error("agent.stream_retrieve_error", error=str(exc))

    # Build prompt
    if intent_result.intent == "comparison":
        user_content = COMPARISON_RESPONSE_PROMPT.format(query=query, comparison_table=context)
    elif intent_result.intent == "market":
        user_content = MARKET_RESPONSE_PROMPT.format(query=query, context=context)
    elif intent_result.intent == "search":
        user_content = SEARCH_RESPONSE_PROMPT.format(query=query, context=context)
    else:
        user_content = CONVERSATIONAL_PROMPT.format(query=query, context=context)

    messages = [SystemMessage(content=PROPERTY_AGENT_SYSTEM)]
    for turn in (history or [])[-6:]:
        if turn["role"] == "user":
            messages.append(HumanMessage(content=turn["content"]))
    messages.append(HumanMessage(content=user_content))

    # Stream LLM tokens via OpenRouter (direct openai SDK)
    if not settings.openrouter_api_key:
        yield "No LLM API key configured. Set OPENROUTER_API_KEY in .env."
    else:
        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(
                api_key=settings.openrouter_api_key,
                base_url=settings.openrouter_base_url,
            )
            oai_messages = []
            for m in messages:
                if hasattr(m, "type"):
                    role = "system" if m.type == "system" else "user"
                else:
                    role = "user"
                oai_messages.append({"role": role, "content": m.content})

            stream = await client.chat.completions.create(
                model=settings.llm_model,
                messages=oai_messages,
                max_tokens=1024,
                stream=True,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    yield delta
        except Exception as exc:
            log.error("agent.stream_failed", error=str(exc))
            yield f"[Error: {exc}]"

    # Final metadata chunk
    yield json.dumps({
        "type": "__done__",
        "intent": intent_result.intent,
        "sources": sources,
    })


# ── Context formatters ────────────────────────────────────────────────────────

DEFAULT_TOP_K = 5


def _format_search_context(projects: list[dict]) -> str:
    if not projects:
        return "No matching projects found in the database."
    from app.agent.prompts import _project_fact_block
    return "\n\n".join(_project_fact_block(p) for p in projects)


def _format_market_context(scores: list[dict]) -> str:
    if not scores:
        return "Market intelligence scores are not yet computed. Run a scrape first."
    lines = ["BENGALURU MICRO-MARKET INTELLIGENCE SCORES", "=" * 50]
    for s in scores:
        lines.append(
            f"\n{s['micro_market']}"
            f"\n  Composite Score  : {s['composite_score']:.1f}/10"
            f"\n  Demand Score     : {s['demand_score']:.1f}/10"
            f"\n  Infrastructure   : {s['infrastructure_score']:.1f}/10"
            f"\n  Price Momentum   : {s['price_momentum']:.1f}/10"
        )
    return "\n".join(lines)


# ── Dict helpers ──────────────────────────────────────────────────────────────

def _filters_to_dict(f: SearchFilters) -> dict:
    return {
        "bedrooms": f.bedrooms,
        "price_max": f.price_max,
        "price_min": f.price_min,
        "locality": f.locality,
        "micro_market": f.micro_market,
        "builder_slugs": f.builder_slugs,
        "status": f.status.value if f.status else None,
        "project_type": f.project_type.value if f.project_type else None,
    }


def _dict_to_filters(d: dict) -> SearchFilters:
    from app.models.properties import ProjectStatus, ProjectType
    filters = SearchFilters()
    filters.bedrooms = d.get("bedrooms")
    filters.price_max = d.get("price_max")
    filters.price_min = d.get("price_min")
    filters.locality = d.get("locality")
    filters.micro_market = d.get("micro_market")
    filters.builder_slugs = d.get("builder_slugs")
    if d.get("status"):
        try:
            filters.status = ProjectStatus(d["status"])
        except ValueError:
            pass
    return filters
