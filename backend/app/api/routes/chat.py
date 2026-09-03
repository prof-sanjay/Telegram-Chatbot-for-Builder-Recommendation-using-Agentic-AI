"""Chat endpoints: REST (full response) + WebSocket (streaming tokens).

REST:   POST /api/chat          → ChatResponse
Stream: GET  /api/chat/stream   → text/event-stream (SSE)
WS:     WS   /ws/chat           → WebSocket token stream
"""

from __future__ import annotations

import json

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse

from app.agent.graph import run_agent, stream_agent
from app.api.schemas.chat import ChatRequest, ChatResponse, SourceCitation

log = structlog.get_logger(__name__)

router = APIRouter(tags=["chat"])


# ── REST endpoint (full response) ─────────────────────────────────────────────

@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Run the property agent and return the complete response.

    Suitable for simple integrations where streaming isn't needed.
    """
    log.info("chat.request", query=request.query[:80], cid=request.conversation_id)
    result = await run_agent(
        query=request.query,
        conversation_id=request.conversation_id,
        history=request.history,
    )
    sources = [
        SourceCitation(id=s.get("id"), name=s.get("name", ""))
        for s in result.get("sources", [])
    ]
    return ChatResponse(
        response=result.get("response", ""),
        intent=result.get("intent", "direct"),
        sources=sources,
        conversation_id=request.conversation_id,
    )


# ── SSE streaming endpoint (POST) ────────────────────────────────────────────

@router.post("/chat/stream")
async def chat_stream_post(request: ChatRequest) -> StreamingResponse:
    """Server-Sent Events streaming for the chat agent (POST version).

    Streams token-by-token. Final chunk is a 'done' event with intent + sources.

    Frontend usage:
        const resp = await fetch('/api/chat/stream', { method: 'POST', ... });
        const reader = resp.body.getReader();
        // read SSE lines from the stream
    """
    log.info("chat.stream_request", query=request.query[:80], cid=request.conversation_id)

    async def event_generator():
        async for chunk in stream_agent(
            request.query, request.conversation_id, request.history
        ):
            if chunk.startswith('{"type": "__done__"'):
                meta = json.loads(chunk)
                meta.pop("type", None)
                yield f"event: done\ndata: {json.dumps(meta)}\n\n"
            else:
                yield f"event: token\ndata: {json.dumps(chunk)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ── SSE streaming endpoint (GET, legacy) ─────────────────────────────────────

@router.get("/chat/stream")
async def chat_stream_get(
    query: str,
    conversation_id: str = "default",
) -> StreamingResponse:
    async def event_generator():
        async for chunk in stream_agent(query, conversation_id):
            if chunk.startswith('{"type": "__done__"'):
                meta = json.loads(chunk)
                meta.pop("type", None)
                yield f"event: done\ndata: {json.dumps(meta)}\n\n"
            else:
                yield f"event: token\ndata: {json.dumps(chunk)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── WebSocket streaming endpoint ──────────────────────────────────────────────

@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket) -> None:
    """Real-time streaming chat via WebSocket.

    Client sends:
        {"query": "...", "conversation_id": "...", "history": [...]}

    Server sends token chunks:
        {"type": "token", "content": "..."}

    Server sends completion:
        {"type": "done", "intent": "...", "sources": [...]}

    Server sends errors:
        {"type": "error", "message": "..."}
    """
    await websocket.accept()
    log.info("ws.connected", client=str(websocket.client))

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_text(
                    json.dumps({"type": "error", "message": "Invalid JSON"})
                )
                continue

            query = data.get("query", "").strip()
            if not query:
                await websocket.send_text(
                    json.dumps({"type": "error", "message": "query is required"})
                )
                continue

            cid = data.get("conversation_id", "default")
            history = data.get("history", [])

            log.info("ws.query", query=query[:80], cid=cid)

            try:
                async for chunk in stream_agent(query, cid, history):
                    if chunk.startswith('{"type": "__done__"'):
                        meta = json.loads(chunk)
                        meta["type"] = "done"
                        await websocket.send_text(json.dumps(meta))
                    else:
                        await websocket.send_text(
                            json.dumps({"type": "token", "content": chunk})
                        )
            except Exception as exc:
                log.error("ws.agent_error", error=str(exc))
                await websocket.send_text(
                    json.dumps({"type": "error", "message": str(exc)})
                )

    except WebSocketDisconnect:
        log.info("ws.disconnected")
    except Exception as exc:
        log.error("ws.unexpected_error", error=str(exc))
        try:
            await websocket.send_text(
                json.dumps({"type": "error", "message": "Internal server error"})
            )
        except Exception:
            pass
