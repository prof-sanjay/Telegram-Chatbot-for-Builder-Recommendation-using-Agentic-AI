"""Hybrid retrieval: SQL filter search + pgvector semantic search + RRF fusion.

Three retrieval modes:
  sql_search      — structured filters (BHK, budget, location, builder, status)
  semantic_search — pgvector cosine similarity on query embedding
  comparison_fetch — fetch exactly the named projects for comparison

RRF (Reciprocal Rank Fusion) combines ranked lists from SQL and semantic modes.
k=60 is the standard RRF constant that prevents high ranks from dominating.
"""

from __future__ import annotations

from typing import Optional

import structlog
from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agent.intent import SearchFilters
from app.models.properties import (
    Builder,
    Project,
    ProjectAmenity,
    Unit,
    Amenity,
)

log = structlog.get_logger(__name__)

RRF_K = 60
DEFAULT_TOP_K = 5


# ── Public retrieval functions ─────────────────────────────────────────────────

async def hybrid_search(
    session: AsyncSession,
    query: str,
    filters: SearchFilters,
    top_k: int = DEFAULT_TOP_K,
) -> list[dict]:
    """Main retrieval function: SQL + semantic → RRF fused results."""
    sql_ids = await _sql_search_ids(session, filters, top_k * 3)
    semantic_ids = await _semantic_search_ids(session, query, top_k * 3)

    if not sql_ids and not semantic_ids:
        # Fallback: return most recent projects
        return await _fallback_recent(session, top_k)

    fused_ids = _reciprocal_rank_fusion(sql_ids, semantic_ids, top_k)
    return await _load_projects(session, fused_ids)


async def fetch_by_names(
    session: AsyncSession,
    project_names: list[str],
) -> list[dict]:
    """Fetch specific projects by name for comparison queries.

    Uses pg_trgm similarity when an exact name match fails.
    """
    results: list[dict] = []
    seen_ids: set[int] = set()

    for name in project_names:
        project = await _find_project_by_name(session, name)
        if project and project.id not in seen_ids:
            seen_ids.add(project.id)
            results.append(await _project_to_dict(session, project))

    return results


async def market_data(session: AsyncSession) -> list[dict]:
    """Fetch micro-market scores, computing them on-the-fly if the table is empty."""
    from app.models.properties import MicroMarketScore
    result = await session.execute(
        select(MicroMarketScore).order_by(MicroMarketScore.composite_score.desc())
    )
    rows = result.scalars().all()
    if rows:
        return [_score_to_dict(r) for r in rows]

    # Table empty — compute from project data and persist
    computed = await _compute_and_store_market_scores(session)
    return computed


# ── SQL retrieval ──────────────────────────────────────────────────────────────

async def _sql_search_ids(
    session: AsyncSession,
    filters: SearchFilters,
    limit: int,
) -> list[int]:
    """Return ordered list of project IDs matching the structured filters."""
    stmt = select(Project.id).join(Builder)

    conditions = []

    # BHK filter — project must have at least one matching unit
    if filters.bedrooms:
        bed_sub = select(Unit.project_id).where(Unit.bedrooms.in_(filters.bedrooms))
        conditions.append(Project.id.in_(bed_sub))

    # Price filter — at least one unit within budget
    if filters.price_max:
        price_sub = select(Unit.project_id).where(Unit.total_price <= filters.price_max)
        conditions.append(Project.id.in_(price_sub))
    if filters.price_min:
        price_sub = select(Unit.project_id).where(Unit.total_price >= filters.price_min)
        conditions.append(Project.id.in_(price_sub))

    # Location (fuzzy ILIKE)
    if filters.locality:
        loc = filters.locality
        conditions.append(
            or_(
                Project.locality.ilike(f"%{loc}%"),
                Project.micro_market.ilike(f"%{loc}%"),
            )
        )
    if filters.micro_market:
        conditions.append(Project.micro_market.ilike(f"%{filters.micro_market}%"))

    # Builder
    if filters.builder_slugs:
        conditions.append(Builder.slug.in_(filters.builder_slugs))

    # Status
    if filters.status:
        conditions.append(Project.status == filters.status)

    # Project type
    if filters.project_type:
        conditions.append(Project.project_type == filters.project_type)

    if conditions:
        for cond in conditions:
            stmt = stmt.where(cond)

    stmt = stmt.limit(limit)
    result = await session.execute(stmt)
    return [row[0] for row in result.fetchall()]


# ── Semantic retrieval ─────────────────────────────────────────────────────────

async def _semantic_search_ids(
    session: AsyncSession,
    query: str,
    limit: int,
) -> list[int]:
    """Return ordered list of project IDs by pgvector cosine similarity."""
    from app.embeddings.generator import embed_single

    embedding = await embed_single(query)
    if not embedding:
        return []

    vec_str = "[" + ",".join(f"{x:.6f}" for x in embedding) + "]"

    try:
        result = await session.execute(
            text(
                """
                SELECT project_id,
                       1 - (embedding <=> CAST(:vec AS vector)) AS similarity
                FROM project_embeddings
                WHERE 1 - (embedding <=> CAST(:vec AS vector)) > 0.2
                ORDER BY embedding <=> CAST(:vec AS vector)
                LIMIT :lim
                """
            ),
            {"vec": vec_str, "lim": limit},
        )
        rows = result.fetchall()
        # Deduplicate: same project may appear in multiple chunks
        seen: set[int] = set()
        ids: list[int] = []
        for row in rows:
            if row.project_id not in seen:
                seen.add(row.project_id)
                ids.append(row.project_id)
        return ids
    except Exception as exc:
        log.warning("retriever.semantic_failed", error=str(exc))
        return []


# ── RRF fusion ────────────────────────────────────────────────────────────────

def _reciprocal_rank_fusion(
    list_a: list[int],
    list_b: list[int],
    top_k: int,
    k: int = RRF_K,
) -> list[int]:
    scores: dict[int, float] = {}
    for rank, pid in enumerate(list_a):
        scores[pid] = scores.get(pid, 0.0) + 1.0 / (k + rank + 1)
    for rank, pid in enumerate(list_b):
        scores[pid] = scores.get(pid, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores, key=lambda p: scores[p], reverse=True)[:top_k]


# ── Project loading ────────────────────────────────────────────────────────────

async def _load_projects(session: AsyncSession, ids: list[int]) -> list[dict]:
    if not ids:
        return []
    result = await session.execute(
        select(Project)
        .where(Project.id.in_(ids))
        .options(
            selectinload(Project.builder),
            selectinload(Project.units),
            selectinload(Project.project_amenities).selectinload(ProjectAmenity.amenity),
        )
    )
    projects = {p.id: p for p in result.scalars().all()}
    # Preserve RRF order
    return [
        await _project_to_dict(session, projects[pid])
        for pid in ids
        if pid in projects
    ]


async def _fallback_recent(session: AsyncSession, limit: int) -> list[dict]:
    result = await session.execute(
        select(Project)
        .options(
            selectinload(Project.builder),
            selectinload(Project.units),
            selectinload(Project.project_amenities).selectinload(ProjectAmenity.amenity),
        )
        .order_by(Project.created_at.desc())
        .limit(limit)
    )
    projects = result.scalars().all()
    return [await _project_to_dict(session, p) for p in projects]


async def _find_project_by_name(session: AsyncSession, name: str) -> Optional[Project]:
    """Find a project by exact or fuzzy name match."""
    # Exact first
    result = await session.execute(
        select(Project)
        .options(
            selectinload(Project.builder),
            selectinload(Project.units),
            selectinload(Project.project_amenities).selectinload(ProjectAmenity.amenity),
        )
        .where(Project.name.ilike(f"%{name}%"))
        .limit(1)
    )
    project = result.scalar_one_or_none()
    if project:
        return project

    # pg_trgm fallback
    try:
        id_result = await session.execute(
            text(
                "SELECT id FROM projects WHERE similarity(name, :name) > 0.3 "
                "ORDER BY similarity(name, :name) DESC LIMIT 1"
            ),
            {"name": name},
        )
        row = id_result.first()
        if row:
            result = await session.execute(
                select(Project)
                .where(Project.id == row[0])
                .options(
                    selectinload(Project.builder),
                    selectinload(Project.units),
                    selectinload(Project.project_amenities).selectinload(ProjectAmenity.amenity),
                )
            )
            return result.scalar_one_or_none()
    except Exception:
        pass
    return None


async def _project_to_dict(session: AsyncSession, project: Project) -> dict:
    """Serialise a Project ORM object to a plain dict for the agent context."""
    units = [
        {
            "unit_type": u.unit_type,
            "bedrooms": u.bedrooms,
            "super_built_up_area_sqft": float(u.super_built_up_area_sqft) if u.super_built_up_area_sqft else None,
            "total_price": float(u.total_price) if u.total_price else None,
            "price_per_sqft": float(u.price_per_sqft) if u.price_per_sqft else None,
        }
        for u in (project.units or [])
    ]
    amenities = [
        {"name": pa.amenity.name, "category": str(pa.amenity.category)}
        for pa in (project.project_amenities or [])
        if pa.amenity
    ]

    # Derive price range from units
    unit_prices = [u["total_price"] for u in units if u.get("total_price")]
    price_min = min(unit_prices) if unit_prices else None
    price_max = max(unit_prices) if unit_prices else None

    return {
        "id": project.id,
        "name": project.name,
        "builder_slug": project.builder.slug if project.builder else None,
        "builder_name": project.builder.name if project.builder else None,
        "city": project.city,
        "locality": project.locality,
        "micro_market": project.micro_market,
        "status": str(project.status) if project.status else None,
        "project_type": str(project.project_type) if project.project_type else None,
        "possession_date": project.possession_date,
        "rera_number": project.rera_number,
        "price_min": price_min,
        "price_max": price_max,
        "total_units": project.total_units,
        "description": project.description,
        "website_url": project.website_url,
        "units": units,
        "amenities": amenities,
    }


# ── Market score computation ───────────────────────────────────────────────────

# Hardcoded infrastructure scores for Bengaluru micro-markets (for demo)
_INFRA_SCORES: dict[str, float] = {
    "East Bengaluru": 8.2,    # ITPL, Whitefield metro
    "South Bengaluru": 7.8,   # Outer Ring Road, NICE Road
    "North Bengaluru": 9.1,   # Kempegowda Airport expansion, Aerospace Park
    "West Bengaluru": 6.5,    # Less developed
    "Central Bengaluru": 8.8, # Metro connectivity, CBD
}


async def _compute_and_store_market_scores(session: AsyncSession) -> list[dict]:
    """Compute micro-market scores from project data and persist them."""
    from app.models.properties import MicroMarketScore
    from datetime import datetime, timezone

    result = await session.execute(
        text(
            """
            SELECT micro_market,
                   COUNT(*) AS project_count,
                   AVG(CASE WHEN status = 'under_construction' THEN 1 ELSE 0 END) AS active_ratio
            FROM projects
            WHERE micro_market IS NOT NULL
            GROUP BY micro_market
            """
        )
    )
    rows = result.fetchall()

    if not rows:
        return []

    max_count = max(r.project_count for r in rows)
    scores_out: list[dict] = []

    for row in rows:
        demand = round((row.project_count / max_count) * 10, 2)
        supply = round(row.active_ratio * 10, 2)
        infra = _INFRA_SCORES.get(row.micro_market, 7.0)
        price_momentum = round(5.0 + (demand * 0.3), 2)  # proxy for demo
        composite = round((demand * 0.3 + supply * 0.2 + infra * 0.3 + price_momentum * 0.2), 2)

        score = MicroMarketScore(
            city="Bengaluru",
            micro_market=row.micro_market,
            demand_score=demand,
            supply_score=supply,
            price_momentum=price_momentum,
            infrastructure_score=infra,
            composite_score=composite,
            computed_at=datetime.now(timezone.utc),
        )
        session.add(score)
        scores_out.append(_score_to_dict(score))

    return sorted(scores_out, key=lambda x: x["composite_score"], reverse=True)


def _score_to_dict(score) -> dict:
    return {
        "city": score.city,
        "micro_market": score.micro_market,
        "demand_score": float(score.demand_score) if score.demand_score else 0.0,
        "supply_score": float(score.supply_score) if score.supply_score else 0.0,
        "price_momentum": float(score.price_momentum) if score.price_momentum else 0.0,
        "infrastructure_score": float(score.infrastructure_score) if score.infrastructure_score else 0.0,
        "composite_score": float(score.composite_score) if score.composite_score else 0.0,
        "computed_at": score.computed_at.isoformat() if score.computed_at else None,
    }
