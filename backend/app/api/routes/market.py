"""Market intelligence endpoints.

  GET /api/market/scores         — micro-market composite scores
  GET /api/market/summary        — aggregate stats (total projects, avg price, etc.)
  GET /api/market/builder-stats  — per-builder project/unit counts
  GET /api/market/price-trends   — avg price/sqft over last 6 months by micro-market
"""

from __future__ import annotations

from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.retriever import market_data
from app.api.deps import db_session
from app.api.schemas.market import (
    BuilderStatSchema,
    MarketScoresResponse,
    MarketSummaryResponse,
    MicroMarketScoreSchema,
    PriceTrendPoint,
    PriceTrendResponse,
)
from app.models.properties import Builder, Project, Unit

router = APIRouter(prefix="/market", tags=["market"])
log = structlog.get_logger(__name__)


@router.get("/scores", response_model=MarketScoresResponse)
async def get_market_scores(
    session: AsyncSession = Depends(db_session),
) -> MarketScoresResponse:
    """Micro-market intelligence scores. Computed on-the-fly if empty."""
    scores = await market_data(session)
    return MarketScoresResponse(
        city="Bengaluru",
        scores=[MicroMarketScoreSchema(**s) for s in scores],
    )


@router.get("/summary", response_model=MarketSummaryResponse)
async def get_market_summary(
    session: AsyncSession = Depends(db_session),
) -> MarketSummaryResponse:
    """Aggregate market statistics for the dashboard header."""
    # Total projects and active projects
    proj_result = await session.execute(
        text(
            """
            SELECT
                COUNT(*)                                                          AS total_projects,
                COUNT(CASE WHEN status IN ('under_construction','pre_launch') THEN 1 END) AS active_projects,
                COUNT(DISTINCT micro_market)                                      AS micro_markets
            FROM projects
            """
        )
    )
    pr = proj_result.first()

    # Total units and avg price/sqft
    unit_result = await session.execute(
        text(
            """
            SELECT
                COUNT(*)                  AS total_units,
                AVG(price_per_sqft)       AS avg_price_sqft,
                MIN(total_price)          AS min_price,
                MAX(total_price)          AS max_price
            FROM units
            WHERE total_price IS NOT NULL
            """
        )
    )
    ur = unit_result.first()

    # Top micro-market by composite score
    top_mm_result = await session.execute(
        text(
            "SELECT micro_market FROM micro_market_scores "
            "ORDER BY composite_score DESC LIMIT 1"
        )
    )
    top_row = top_mm_result.first()
    top_market = top_row[0] if top_row else "N/A"

    # Avg price/sqft per micro-market
    mm_price_result = await session.execute(
        text(
            """
            SELECT p.micro_market, AVG(u.price_per_sqft) AS avg_psqft
            FROM projects p
            JOIN units u ON u.project_id = p.id
            WHERE p.micro_market IS NOT NULL AND u.price_per_sqft IS NOT NULL
            GROUP BY p.micro_market
            ORDER BY avg_psqft DESC
            """
        )
    )
    mm_prices = {row.micro_market: round(float(row.avg_psqft)) for row in mm_price_result.fetchall()}

    return MarketSummaryResponse(
        total_projects=pr.total_projects if pr else 0,
        active_projects=pr.active_projects if pr else 0,
        micro_markets=pr.micro_markets if pr else 0,
        total_units=ur.total_units if ur else 0,
        avg_price_per_sqft=round(float(ur.avg_price_sqft)) if ur and ur.avg_price_sqft else None,
        min_price=float(ur.min_price) if ur and ur.min_price else None,
        max_price=float(ur.max_price) if ur and ur.max_price else None,
        top_micro_market=top_market,
        avg_price_per_sqft_by_market=mm_prices,
    )


@router.get("/builder-stats", response_model=list[BuilderStatSchema])
async def get_builder_stats(
    session: AsyncSession = Depends(db_session),
) -> list[BuilderStatSchema]:
    """Per-builder project and unit activity stats."""
    result = await session.execute(
        text(
            """
            SELECT
                b.name,
                b.slug,
                b.reputation_score,
                COUNT(DISTINCT p.id)                                              AS project_count,
                COALESCE(SUM(p.total_units), 0)                                  AS total_units_planned,
                COUNT(CASE WHEN p.status IN ('under_construction','pre_launch') THEN 1 END)
                                                                                  AS active_projects,
                COUNT(CASE WHEN p.status = 'ready_to_move' THEN 1 END)           AS ready_projects,
                ROUND(AVG(u.price_per_sqft)::numeric, 0)                         AS avg_price_per_sqft
            FROM builders b
            LEFT JOIN projects p ON p.builder_id = b.id
            LEFT JOIN units u    ON u.project_id  = p.id
            GROUP BY b.id, b.name, b.slug, b.reputation_score
            HAVING COUNT(DISTINCT p.id) > 0
            ORDER BY project_count DESC
            """
        )
    )
    rows = result.fetchall()
    return [
        BuilderStatSchema(
            name=r.name,
            slug=r.slug,
            reputation_score=float(r.reputation_score) if r.reputation_score else None,
            project_count=r.project_count,
            total_units_planned=r.total_units_planned or 0,
            active_projects=r.active_projects or 0,
            ready_projects=r.ready_projects or 0,
            avg_price_per_sqft=float(r.avg_price_per_sqft) if r.avg_price_per_sqft else None,
        )
        for r in rows
    ]


@router.get("/price-trends", response_model=list[PriceTrendResponse])
async def get_price_trends(
    micro_market: Optional[str] = Query(None, description="Filter to a single micro-market"),
    session: AsyncSession = Depends(db_session),
) -> list[PriceTrendResponse]:
    """Monthly avg price/sqft trend per micro-market (last 6 months).

    Pulls from price_history table joined to projects. The seed script
    pre-populates 6 months of price history for demo data.
    """
    where = "WHERE p.micro_market IS NOT NULL AND ph.avg_price_per_sqft IS NOT NULL"
    params: dict = {}
    if micro_market:
        where += " AND p.micro_market = :mm"
        params["mm"] = micro_market

    result = await session.execute(
        text(
            f"""
            SELECT
                p.micro_market,
                TO_CHAR(DATE_TRUNC('month', ph.recorded_at), 'Mon YY') AS month_label,
                DATE_TRUNC('month', ph.recorded_at)                     AS month_date,
                ROUND(AVG(ph.avg_price_per_sqft)::numeric, 0)           AS avg_price_sqft
            FROM price_history ph
            JOIN projects p ON p.id = ph.project_id
            {where}
            GROUP BY p.micro_market, DATE_TRUNC('month', ph.recorded_at)
            ORDER BY p.micro_market, month_date
            """
        ),
        params,
    )
    rows = result.fetchall()

    # Group by micro_market
    grouped: dict[str, list[PriceTrendPoint]] = {}
    for row in rows:
        mm = row.micro_market
        if mm not in grouped:
            grouped[mm] = []
        grouped[mm].append(
            PriceTrendPoint(
                month=row.month_label,
                avg_price_per_sqft=float(row.avg_price_sqft),
            )
        )

    return [
        PriceTrendResponse(micro_market=mm, points=points)
        for mm, points in grouped.items()
    ]
