"""Deduplication: prevent inserting a project that already exists in the DB.

Uses two strategies in order:
1. Exact slug match (builder_id + slug) — handled by DB unique constraint.
2. pg_trgm fuzzy similarity: catches "Brigade Cornerstone" vs "Cornerstone" typos.
3. rapidfuzz in-memory fallback if pg_trgm is unavailable.

Returns the existing project ID if a duplicate is found, else None.
"""

from __future__ import annotations

from typing import Optional

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

log = structlog.get_logger(__name__)

# Minimum similarity score to consider two project names duplicates (0–1)
SIMILARITY_THRESHOLD = 0.72


async def find_duplicate(
    session: AsyncSession,
    name: str,
    builder_id: int,
    locality: Optional[str] = None,
) -> Optional[int]:
    """Return an existing project.id if a likely duplicate is found, else None.

    The search is scoped to the same builder to prevent false positives across
    different developers (e.g., both Prestige and Brigade can have a "Palm Grove").
    """
    # ── Strategy 1: pg_trgm similarity ───────────────────────────────────────
    try:
        result = await session.execute(
            text(
                """
                SELECT id, name, similarity(name, :name) AS sim
                FROM projects
                WHERE builder_id = :builder_id
                  AND similarity(name, :name) > :threshold
                ORDER BY sim DESC
                LIMIT 1
                """
            ),
            {
                "name": name,
                "builder_id": builder_id,
                "threshold": SIMILARITY_THRESHOLD,
            },
        )
        row = result.first()
        if row:
            log.info(
                "dedup.trgm_match",
                incoming=name,
                existing=row.name,
                similarity=round(row.sim, 3),
            )
            return int(row.id)

    except Exception as exc:
        # pg_trgm might not be enabled — fall through to rapidfuzz
        log.debug("dedup.trgm_unavailable", error=str(exc))

    # ── Strategy 2: rapidfuzz in-memory ──────────────────────────────────────
    return await _rapidfuzz_dedup(session, name, builder_id)


async def _rapidfuzz_dedup(
    session: AsyncSession,
    name: str,
    builder_id: int,
) -> Optional[int]:
    """Fetch all project names for this builder and fuzzy-match in Python."""
    try:
        from rapidfuzz import fuzz
    except ImportError:
        return None

    result = await session.execute(
        text("SELECT id, name FROM projects WHERE builder_id = :bid"),
        {"bid": builder_id},
    )
    rows = result.fetchall()
    if not rows:
        return None

    best_id: Optional[int] = None
    best_score = 0.0

    for row in rows:
        score = fuzz.token_sort_ratio(name.lower(), row.name.lower()) / 100.0
        if score > best_score:
            best_score = score
            best_id = int(row.id)

    if best_score >= SIMILARITY_THRESHOLD:
        log.info(
            "dedup.rapidfuzz_match",
            incoming=name,
            score=round(best_score, 3),
        )
        return best_id

    return None
