"""FastAPI application — Phase 3: REST + WebSocket + RAG agent.

Endpoints registered:
  /health                    liveness probe
  /ready                     readiness probe (DB connectivity)
  /api/projects              list projects with filters
  /api/projects/{id}         project detail
  /api/chat                  POST: full agent response
  /api/chat/stream           GET SSE: token-by-token streaming
  /ws/chat                   WebSocket: real-time streaming
  /api/market/scores         micro-market intelligence
  /api/loan/emi              EMI calculator
  /api/ads/generate          ad copy generator
  /docs                      Swagger UI
  /redoc                     ReDoc
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api.router import api_router
from app.api.routes.chat import router as ws_router
from app.config import get_settings
from app.database import dispose_engine, get_engine

log = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    log.info(
        "app.startup",
        environment=settings.environment,
        db=settings.database_url.split("@")[-1],
        llm=settings.llm_model,
    )
    get_engine()  # warm up connection pool
    # Pre-compile LangGraph agent on startup (avoids cold-start on first request)
    from app.agent.graph import get_agent_graph
    get_agent_graph()
    log.info("app.agent_graph_compiled")
    yield
    await dispose_engine()
    log.info("app.shutdown")


settings = get_settings()

app = FastAPI(
    title="Indian Real Estate Intelligence API",
    version="0.3.0",
    description=(
        "AI-powered property market intelligence for Indian real estate. "
        "Bengaluru-focused with Brigade and Prestige Group data."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost",
        "http://localhost:80",
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# REST + SSE routes under /api
app.include_router(api_router)

# WebSocket route at root level (not under /api to keep WS path clean)
app.include_router(ws_router)


@app.get("/health", tags=["infra"])
async def health() -> dict:
    return {"status": "ok", "version": "0.3.0"}


@app.get("/ready", tags=["infra"])
async def readiness() -> dict:
    """Readiness probe — verifies DB connectivity and pgvector extension."""
    from sqlalchemy import text
    from app.database import get_session

    try:
        async with get_session() as session:
            await session.execute(text("SELECT 1"))
            # Verify pgvector is installed
            result = await session.execute(
                text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
            )
            pgvector_ok = result.scalar_one_or_none() is not None

        return {
            "status": "ready",
            "db": "connected",
            "pgvector": "ok" if pgvector_ok else "missing",
        }
    except Exception as exc:
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail=f"DB not ready: {exc}")
