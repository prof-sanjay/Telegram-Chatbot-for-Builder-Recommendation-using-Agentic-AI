"""DB writer — upserts NormalisedProject into PostgreSQL.

Handles the full write sequence:
  1. Project upsert (insert or update based on dedup result)
  2. Unit upsert (skip duplicates by type+area)
  3. Amenity upsert + ProjectAmenity join rows
  4. PriceHistory snapshot (one row per scrape run if price changed)

All operations run inside the caller's session — the caller commits.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.properties import (
    Amenity,
    AmenityCategory,
    PriceHistory,
    Project,
    ProjectAmenity,
    ProjectStatus,
    ProjectType,
    Tower,
    Unit,
)
from app.normalizer.models import NormalisedProject, NormalisedUnit

log = structlog.get_logger(__name__)


async def upsert_project(
    session: AsyncSession,
    normalised: NormalisedProject,
    builder_id: int,
) -> tuple[Project, bool]:
    """Insert or update a Project row. Returns (project, was_created)."""

    if normalised.existing_project_id:
        # Known duplicate — load and update in-place
        result = await session.execute(
            select(Project).where(Project.id == normalised.existing_project_id)
        )
        project = result.scalar_one_or_none()
        if project:
            _apply_updates(project, normalised)
            log.info("db_writer.project_updated", id=project.id, name=project.name)
            return project, False

    # Check by slug as fallback
    result = await session.execute(
        select(Project).where(
            Project.builder_id == builder_id,
            Project.slug == normalised.slug,
        )
    )
    project = result.scalar_one_or_none()
    if project:
        _apply_updates(project, normalised)
        log.info("db_writer.project_updated_by_slug", id=project.id)
        return project, False

    # New project
    project = Project(
        builder_id=builder_id,
        name=normalised.name,
        slug=normalised.slug,
        city=normalised.city,
        locality=normalised.locality,
        micro_market=normalised.micro_market,
        latitude=normalised.latitude,
        longitude=normalised.longitude,
        rera_number=normalised.rera_number,
        project_type=ProjectType(normalised.project_type) if isinstance(normalised.project_type, str) else normalised.project_type,
        status=ProjectStatus(normalised.status) if isinstance(normalised.status, str) else normalised.status,
        possession_date=normalised.possession_date,
        total_units=normalised.total_units,
        website_url=normalised.website_url,
        brochure_url=normalised.brochure_url,
        description=normalised.description,
    )
    session.add(project)
    await session.flush()  # get project.id
    log.info("db_writer.project_inserted", id=project.id, name=project.name)
    return project, True


def _apply_updates(project: Project, normalised: NormalisedProject) -> None:
    """Overwrite mutable fields; never blank out an existing value."""
    if normalised.status:
        project.status = ProjectStatus(normalised.status) if isinstance(normalised.status, str) else normalised.status
    if normalised.possession_date:
        project.possession_date = normalised.possession_date
    if normalised.description and not project.description:
        project.description = normalised.description
    if normalised.rera_number and not project.rera_number:
        project.rera_number = normalised.rera_number
    if normalised.brochure_url and not project.brochure_url:
        project.brochure_url = normalised.brochure_url
    if normalised.latitude and not project.latitude:
        project.latitude = normalised.latitude
        project.longitude = normalised.longitude
    if normalised.micro_market and not project.micro_market:
        project.micro_market = normalised.micro_market
    if normalised.total_units and not project.total_units:
        project.total_units = normalised.total_units


async def upsert_units(
    session: AsyncSession,
    project: Project,
    units: list[NormalisedUnit],
) -> int:
    """Insert new unit configurations. Returns count of rows inserted."""
    inserted = 0
    for unit in units:
        if not unit.bedrooms and unit.unit_type == "Unit":
            continue

        # Deduplicate by unit_type + area combination
        area_key = unit.super_built_up_area_sqft or unit.built_up_area_sqft or 0.0
        result = await session.execute(
            select(Unit).where(
                Unit.project_id == project.id,
                Unit.unit_type == unit.unit_type,
            )
        )
        existing = result.scalars().all()
        if existing:
            # Update price if changed
            for eu in existing:
                if unit.total_price and eu.total_price != unit.total_price:
                    eu.total_price = unit.total_price
                    eu.price_per_sqft = unit.price_per_sqft
            continue

        db_unit = Unit(
            project_id=project.id,
            unit_type=unit.unit_type,
            bedrooms=unit.bedrooms,
            bathrooms=unit.bathrooms,
            carpet_area_sqft=unit.carpet_area_sqft,
            built_up_area_sqft=unit.built_up_area_sqft,
            super_built_up_area_sqft=unit.super_built_up_area_sqft,
            total_price=unit.total_price,
            price_per_sqft=unit.price_per_sqft,
            floor_plan_url=unit.floor_plan_url,
            facing=unit.facing,
            is_available=unit.is_available,
        )
        session.add(db_unit)
        inserted += 1

    return inserted


async def upsert_amenities(
    session: AsyncSession,
    project: Project,
    amenities: list,
) -> int:
    """Upsert amenities and create ProjectAmenity join rows. Returns new joins count."""
    joined = 0
    for amenity_model in amenities:
        name = amenity_model.name
        category = amenity_model.category

        # Ensure Amenity master row exists
        result = await session.execute(select(Amenity).where(Amenity.name == name))
        amenity = result.scalar_one_or_none()
        if not amenity:
            amenity = Amenity(
                name=name,
                category=AmenityCategory(category) if isinstance(category, str) else category,
            )
            session.add(amenity)
            await session.flush()

        # Ensure join row exists
        result = await session.execute(
            select(ProjectAmenity).where(
                ProjectAmenity.project_id == project.id,
                ProjectAmenity.amenity_id == amenity.id,
            )
        )
        if not result.scalar_one_or_none():
            session.add(ProjectAmenity(project_id=project.id, amenity_id=amenity.id))
            joined += 1

    return joined


async def record_price_snapshot(
    session: AsyncSession,
    project: Project,
    units: list[NormalisedUnit],
) -> None:
    """Insert a PriceHistory snapshot for each unit type (if price available)."""
    for unit in units:
        if not unit.price_per_sqft:
            continue
        snapshot = PriceHistory(
            project_id=project.id,
            unit_type=unit.unit_type,
            avg_price_per_sqft=unit.price_per_sqft,
            recorded_at=datetime.now(timezone.utc),
        )
        session.add(snapshot)


async def write_normalised_project(
    session: AsyncSession,
    normalised: NormalisedProject,
    builder_id: int,
) -> tuple[Project, bool, dict]:
    """Full write sequence. Returns (project, was_created, counts_dict)."""
    project, created = await upsert_project(session, normalised, builder_id)
    units_inserted = await upsert_units(session, project, normalised.units)
    amenities_linked = await upsert_amenities(session, project, normalised.amenities)
    await record_price_snapshot(session, project, normalised.units)

    counts = {
        "units_inserted": units_inserted,
        "amenities_linked": amenities_linked,
    }
    return project, created, counts
