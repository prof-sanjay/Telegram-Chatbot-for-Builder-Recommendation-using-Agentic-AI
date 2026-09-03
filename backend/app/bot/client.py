"""HTTP client — thin wrapper around the backend REST API.

Called by the Telegram bot to interact with the FastAPI backend.
All functions are async and use httpx under the hood.
"""

from __future__ import annotations

import httpx

from app.config import get_settings


def _base() -> str:
    return get_settings().backend_internal_url.rstrip("/")


async def chat(query: str, conversation_id: str = "default") -> dict:
    """POST /api/chat — full RAG agent response."""
    async with httpx.AsyncClient(timeout=90.0) as c:
        r = await c.post(
            f"{_base()}/api/chat",
            json={"query": query, "conversation_id": conversation_id, "history": []},
        )
        r.raise_for_status()
        return r.json()


async def market_summary() -> dict:
    """GET /api/market/summary."""
    async with httpx.AsyncClient(timeout=15.0) as c:
        r = await c.get(f"{_base()}/api/market/summary")
        r.raise_for_status()
        return r.json()


async def list_projects(page: int = 1, page_size: int = 5) -> dict:
    """GET /api/projects."""
    async with httpx.AsyncClient(timeout=15.0) as c:
        r = await c.get(
            f"{_base()}/api/projects",
            params={"page": page, "page_size": page_size},
        )
        r.raise_for_status()
        return r.json()


async def emi_compare(principal: int, tenure_years: int = 20) -> dict:
    """GET /api/loan/compare."""
    async with httpx.AsyncClient(timeout=10.0) as c:
        r = await c.get(
            f"{_base()}/api/loan/compare",
            params={"principal": principal, "tenure_years": tenure_years},
        )
        r.raise_for_status()
        return r.json()


async def trigger_scrape(builders: str = "all") -> dict:
    """POST /api/scrape — kick off background scraping."""
    async with httpx.AsyncClient(timeout=10.0) as c:
        r = await c.post(
            f"{_base()}/api/scrape",
            params={"builders": builders},
        )
        r.raise_for_status()
        return r.json()


async def scrape_status(job_id: str) -> dict:
    """GET /api/scrape/{job_id} — poll job status."""
    async with httpx.AsyncClient(timeout=10.0) as c:
        r = await c.get(f"{_base()}/api/scrape/{job_id}")
        r.raise_for_status()
        return r.json()


async def health() -> dict:
    """GET /health — liveness probe."""
    async with httpx.AsyncClient(timeout=5.0) as c:
        r = await c.get(f"{_base()}/health")
        r.raise_for_status()
        return r.json()
