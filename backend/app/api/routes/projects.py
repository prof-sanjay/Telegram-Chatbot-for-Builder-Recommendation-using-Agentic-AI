"""Project list and detail endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import db_session
from app.api.schemas.projects import (
    AmenitySchema,
    ProjectDetailSchema,
    ProjectListResponse,
    ProjectSummarySchema,
    UnitSchema,
)
from app.models.properties import (
    Amenity,
    Builder,
    Project,
    ProjectAmenity,
    Unit,
)

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=ProjectListResponse)
async def list_projects(
    city: Optional[str] = Query(None),
    locality: Optional[str] = Query(None),
    micro_market: Optional[str] = Query(None),
    builder_slug: Optional[str] = Query(None),
    bedrooms: Optional[int] = Query(None),
    price_max: Optional[float] = Query(None, description="Max total price in rupees"),
    price_min: Optional[float] = Query(None),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(db_session),
) -> ProjectListResponse:
    """List projects with optional filters. All filters are AND-combined."""
    stmt = (
        select(Project)
        .join(Builder)
        .options(
            selectinload(Project.builder),
            selectinload(Project.units),
        )
    )

    if city:
        stmt = stmt.where(Project.city.ilike(f"%{city}%"))
    if locality:
        stmt = stmt.where(
            or_(
                Project.locality.ilike(f"%{locality}%"),
                Project.micro_market.ilike(f"%{locality}%"),
            )
        )
    if micro_market:
        stmt = stmt.where(Project.micro_market.ilike(f"%{micro_market}%"))
    if builder_slug:
        stmt = stmt.where(Builder.slug == builder_slug)
    if status:
        stmt = stmt.where(Project.status == status)

    # Bedroom / price filters via unit subquery
    if bedrooms is not None:
        sub = select(Unit.project_id).where(Unit.bedrooms == bedrooms)
        stmt = stmt.where(Project.id.in_(sub))
    if price_max is not None:
        sub = select(Unit.project_id).where(Unit.total_price <= price_max)
        stmt = stmt.where(Project.id.in_(sub))
    if price_min is not None:
        sub = select(Unit.project_id).where(Unit.total_price >= price_min)
        stmt = stmt.where(Project.id.in_(sub))

    # Count
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await session.execute(count_stmt)).scalar_one()

    # Paginate
    stmt = stmt.order_by(Project.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    result = await session.execute(stmt)
    projects = result.scalars().all()

    items = [_to_summary(p) for p in projects]
    return ProjectListResponse(total=total, page=page, page_size=page_size, items=items)


@router.get("/{project_id}", response_model=ProjectDetailSchema)
async def get_project(
    project_id: int,
    session: AsyncSession = Depends(db_session),
) -> ProjectDetailSchema:
    result = await session.execute(
        select(Project)
        .where(Project.id == project_id)
        .options(
            selectinload(Project.builder),
            selectinload(Project.units),
            selectinload(Project.project_amenities).selectinload(ProjectAmenity.amenity),
        )
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")

    return _to_detail(project)


# ── Serialisation helpers ─────────────────────────────────────────────────────

def _to_summary(p: Project) -> ProjectSummarySchema:
    unit_prices = [float(u.total_price) for u in p.units if u.total_price]
    configs = sorted({u.unit_type for u in p.units if u.unit_type})
    return ProjectSummarySchema(
        id=p.id,
        name=p.name,
        slug=p.slug,
        city=p.city,
        locality=p.locality,
        micro_market=p.micro_market,
        status=str(p.status) if p.status else None,
        project_type=str(p.project_type) if p.project_type else None,
        possession_date=p.possession_date,
        rera_number=p.rera_number,
        website_url=p.website_url,
        builder=p.builder,
        price_min=min(unit_prices) if unit_prices else None,
        price_max=max(unit_prices) if unit_prices else None,
        configurations=configs,
    )


def _to_detail(p: Project) -> ProjectDetailSchema:
    summary = _to_summary(p)
    units = [
        UnitSchema(
            id=u.id,
            unit_type=u.unit_type,
            bedrooms=u.bedrooms,
            bathrooms=u.bathrooms,
            carpet_area_sqft=float(u.carpet_area_sqft) if u.carpet_area_sqft else None,
            built_up_area_sqft=float(u.built_up_area_sqft) if u.built_up_area_sqft else None,
            super_built_up_area_sqft=float(u.super_built_up_area_sqft) if u.super_built_up_area_sqft else None,
            total_price=float(u.total_price) if u.total_price else None,
            price_per_sqft=float(u.price_per_sqft) if u.price_per_sqft else None,
            facing=u.facing,
            is_available=u.is_available,
            floor_plan_url=u.floor_plan_url,
        )
        for u in p.units
    ]
    amenities = [
        AmenitySchema(id=pa.amenity.id, name=pa.amenity.name, category=str(pa.amenity.category))
        for pa in p.project_amenities
        if pa.amenity
    ]
    return ProjectDetailSchema(
        **summary.model_dump(),
        description=p.description,
        total_units=p.total_units,
        brochure_url=p.brochure_url,
        latitude=float(p.latitude) if p.latitude else None,
        longitude=float(p.longitude) if p.longitude else None,
        units=units,
        amenities=amenities,
    )
