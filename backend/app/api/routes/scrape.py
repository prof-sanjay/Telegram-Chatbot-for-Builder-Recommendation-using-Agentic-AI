"""Scrape trigger endpoint — POST /api/scrape

Allows triggering the full scrape + normalise + embed pipeline via REST.
Used by the Telegram bot and any CI/scheduled job.

Runs in a background task; returns a job_id immediately for polling.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.config import get_settings

log = structlog.get_logger(__name__)

router = APIRouter(tags=["scrape"])

# In-memory job registry — resets on restart, fine for internal tooling
_jobs: dict[str, dict] = {}


async def _run_scrape_job(job_id: str, builder_slugs: list[str], run_embeddings: bool) -> None:
    from app.scrapers.runner import run_scrapers

    log.info("scrape_job.starting", job_id=job_id, builders=builder_slugs)
    try:
        summary = await run_scrapers(builder_slugs, run_embeddings=run_embeddings)
        _jobs[job_id].update(
            {
                "status": "done",
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "summary": summary,
            }
        )
        log.info("scrape_job.done", job_id=job_id)
    except Exception as exc:
        _jobs[job_id].update(
            {
                "status": "error",
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "error": str(exc),
            }
        )
        log.error("scrape_job.error", job_id=job_id, error=str(exc))


@router.post("/scrape")
async def trigger_scrape(
    background_tasks: BackgroundTasks,
    builders: str = "all",
    run_embeddings: bool = True,
) -> dict:
    """Trigger a scrape + normalise + embed run in the background.

    Query params:
      builders: comma-separated slugs or "all"  (default: all configured builders)
      run_embeddings: generate & store vectors   (default: true)

    Returns a job_id you can poll with GET /api/scrape/{job_id}.
    """
    settings = get_settings()
    if builders == "all":
        slugs = settings.builder_list
    else:
        slugs = [s.strip() for s in builders.split(",") if s.strip()]

    job_id = str(uuid.uuid4())[:8]
    _jobs[job_id] = {
        "job_id": job_id,
        "status": "running",
        "builders": slugs,
        "started_at": datetime.now(timezone.utc).isoformat(),
    }

    background_tasks.add_task(_run_scrape_job, job_id, slugs, run_embeddings)
    log.info("scrape_job.queued", job_id=job_id, builders=slugs)

    return {
        "job_id": job_id,
        "status": "running",
        "builders": slugs,
        "message": f"Scraping started for: {', '.join(slugs)}",
    }


@router.get("/scrape/{job_id}")
async def scrape_status(job_id: str) -> dict:
    """Poll scrape job status by job_id."""
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
    return job


@router.get("/scrape")
async def list_scrape_jobs() -> dict:
    """List all scrape jobs (most recent first, capped at 20)."""
    jobs = sorted(_jobs.values(), key=lambda j: j["started_at"], reverse=True)[:20]
    return {"jobs": jobs, "total": len(_jobs)}
