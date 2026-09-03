"""Scraper runner — orchestrates a full scrape + normalise + embed pipeline.

Phase 2 flow (replaces Phase 1's basic inline normalisation):
  1. Open a shared BrowserSession.
  2. For each builder: scrape_all() → list[ProjectDetails]
  3. For each ProjectDetails:
       a. NormalisationPipeline.process()  → NormalisedProject
       b. write_normalised_project()       → Project (DB record)
       c. index_project()                  → embedding vectors in pgvector
  4. Write ScrapeRun audit record.

Usage:
    python -m app.scrapers.runner --builders brigade,prestige
    python -m app.scrapers.runner --builders brigade --no-embed
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from datetime import datetime, timezone
from typing import Optional

import structlog
from sqlalchemy import select

from app.config import get_settings
from app.database import get_session
from app.embeddings.indexer import index_project
from app.models.properties import Builder, ScrapeRun, ScrapeStatus
from app.normalizer.db_writer import write_normalised_project
from app.normalizer.pipeline import NormalisationPipeline
from app.scrapers.base import BrowserSession
from app.scrapers.brigade import BrigadeScraper
from app.scrapers.prestige import PrestigeScraper

log = structlog.get_logger(__name__)

SCRAPER_MAP = {
    "brigade": BrigadeScraper,
    "prestige": PrestigeScraper,
}

BUILDER_SEEDS: dict[str, dict] = {
    "brigade": {
        "name": "Brigade Group",
        "website_url": "https://www.brigadegroup.com",
        "city": "Bengaluru",
        "rera_registered": True,
        "reputation_score": 4.5,
    },
    "prestige": {
        "name": "Prestige Group",
        "website_url": "https://www.prestigeconstructions.com",
        "city": "Bengaluru",
        "rera_registered": True,
        "reputation_score": 4.6,
    },
    "sobha": {
        "name": "Sobha Limited",
        "website_url": "https://www.sobha.com",
        "city": "Bengaluru",
        "rera_registered": True,
        "reputation_score": 4.7,
    },
    "confident": {
        "name": "Confident Group",
        "website_url": "https://www.confidentgroup.com",
        "city": "Bengaluru",
        "rera_registered": True,
        "reputation_score": 4.0,
    },
    "provident": {
        "name": "Provident Housing",
        "website_url": "https://www.providenthousing.com",
        "city": "Bengaluru",
        "rera_registered": True,
        "reputation_score": 4.1,
    },
}


# ── Builder helpers ────────────────────────────────────────────────────────────

async def ensure_builder(slug: str) -> Builder:
    """Return existing Builder row or create it from seed data."""
    async with get_session() as session:
        result = await session.execute(select(Builder).where(Builder.slug == slug))
        builder = result.scalar_one_or_none()
        if builder:
            return builder

        seed = BUILDER_SEEDS.get(slug, {"name": slug.title(), "city": "Bengaluru"})
        builder = Builder(slug=slug, **seed)
        session.add(builder)
        await session.flush()
        # Return a detached copy with the ID set
        builder_id = builder.id
        builder_slug = builder.slug
        builder_name = builder.name

    # Re-fetch in a clean session to avoid detached-instance issues
    async with get_session() as session:
        result = await session.execute(select(Builder).where(Builder.slug == slug))
        return result.scalar_one()


# ── Per-project processing ─────────────────────────────────────────────────────

async def process_one(
    details,
    builder: Builder,
    run_embeddings: bool,
) -> tuple[bool, int, Optional[str]]:
    """Normalise + write + embed a single ProjectDetails.

    Returns (success, vectors_stored, error_message_or_None).
    """
    try:
        async with get_session() as session:
            pipeline = NormalisationPipeline(session, builder.id)
            normalised = await pipeline.process(details)
            project, created, counts = await write_normalised_project(
                session, normalised, builder.id
            )
            log.info(
                "runner.project_saved",
                name=project.name,
                created=created,
                units=counts["units_inserted"],
                amenities=counts["amenities_linked"],
                llm=normalised.llm_enriched,
            )

        vectors = 0
        if run_embeddings:
            async with get_session() as session:
                # Re-fetch project so it's bound to this session
                result = await session.execute(
                    select(from_app_models()).where(from_app_models().id == project.id)
                )
                # Use a fresh session-bound project object
                from app.models.properties import Project as ProjectModel
                result2 = await session.execute(
                    select(ProjectModel).where(ProjectModel.id == project.id)
                )
                db_project = result2.scalar_one()
                vectors = await index_project(session, db_project, normalised)

        return True, vectors, None

    except Exception as exc:
        log.error("runner.project_error", name=details.name, error=str(exc))
        return False, 0, str(exc)


def from_app_models():
    from app.models.properties import Project
    return Project


# ── Main run function ──────────────────────────────────────────────────────────

async def run_scrapers(
    builder_slugs: list[str],
    run_embeddings: bool = True,
) -> dict[str, dict]:
    """Run the full scrape + normalise + embed pipeline for each builder."""
    summary: dict[str, dict] = {}

    async with BrowserSession() as browser_session:
        for slug in builder_slugs:
            scraper_cls = SCRAPER_MAP.get(slug)
            if not scraper_cls:
                log.warning("runner.unknown_builder", slug=slug)
                continue

            log.info("runner.starting", builder=slug)

            # Create ScrapeRun audit record
            async with get_session() as session:
                run = ScrapeRun(
                    builder_slug=slug,
                    status=ScrapeStatus.running,
                    started_at=datetime.now(timezone.utc),
                )
                session.add(run)
                await session.flush()
                run_id = run.id

            builder = await ensure_builder(slug)
            projects_found = 0
            projects_saved = 0
            total_vectors = 0
            errors: list[str] = []

            try:
                scraper = scraper_cls(browser_session)
                all_details = await scraper.scrape_all()
                projects_found = len(all_details)
                log.info("runner.scraped", builder=slug, count=projects_found)

                for details in all_details:
                    ok, vectors, err = await process_one(details, builder, run_embeddings)
                    if ok:
                        projects_saved += 1
                        total_vectors += vectors
                    elif err:
                        errors.append(f"{details.name}: {err}")

                final_status = ScrapeStatus.success if not errors else ScrapeStatus.partial

            except Exception as exc:
                final_status = ScrapeStatus.failed
                errors.append(str(exc))
                log.error("runner.scrape_failed", builder=slug, error=str(exc))

            # Update ScrapeRun record
            async with get_session() as session:
                result = await session.execute(
                    select(ScrapeRun).where(ScrapeRun.id == run_id)
                )
                run = result.scalar_one_or_none()
                if run:
                    run.status = final_status
                    run.projects_found = projects_found
                    run.projects_updated = projects_saved
                    run.errors = {"messages": errors} if errors else None
                    run.completed_at = datetime.now(timezone.utc)

            summary[slug] = {
                "status": final_status.value,
                "projects_found": projects_found,
                "projects_saved": projects_saved,
                "vectors_stored": total_vectors,
                "errors": errors,
            }

            log.info(
                "runner.complete",
                builder=slug,
                found=projects_found,
                saved=projects_saved,
                vectors=total_vectors,
                errors=len(errors),
            )

    return summary


# ── CLI ────────────────────────────────────────────────────────────────────────

def configure_logging(level: str = "INFO") -> None:
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
    )
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, level.upper(), logging.INFO),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Indian RE scrapers (Phase 2 pipeline)")
    parser.add_argument(
        "--builders",
        type=str,
        default=get_settings().scraper_builders,
        help="Comma-separated builder slugs: brigade,prestige",
    )
    parser.add_argument(
        "--no-embed",
        action="store_true",
        help="Skip embedding generation (useful when OPENAI_API_KEY is not set)",
    )
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    configure_logging(args.log_level)
    slugs = [s.strip() for s in args.builders.split(",") if s.strip()]

    log.info("runner.cli_start", builders=slugs, embeddings=not args.no_embed)

    result = asyncio.run(run_scrapers(slugs, run_embeddings=not args.no_embed))

    print("\n" + "═" * 60)
    for slug, info in result.items():
        print(f"\n  Builder  : {slug.upper()}")
        print(f"  Status   : {info['status']}")
        print(f"  Scraped  : {info['projects_found']} projects")
        print(f"  Saved    : {info['projects_saved']} projects")
        print(f"  Vectors  : {info['vectors_stored']} embeddings")
        if info["errors"]:
            print(f"  Errors   : {len(info['errors'])}")
            for e in info["errors"][:3]:
                print(f"    - {e}")
    print("\n" + "═" * 60 + "\n")
