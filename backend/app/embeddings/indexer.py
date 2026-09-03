"""Embedding indexer — builds chunks, generates vectors, upserts to pgvector.

This is the final stage of the Phase 2 pipeline. It runs after the project has
been written to the DB and we have a stable project.id.

Flow:
  1. Build text chunks from NormalisedProject (via chunker.py)
  2. Generate embeddings for each chunk (via generator.py)
  3. Delete stale embeddings for the project (so re-index is clean)
  4. Bulk-insert new ProjectEmbedding rows

The HNSW index on project_embeddings is created by init_db.py and maintained
automatically by PostgreSQL — no manual index rebuilds needed.
"""

from __future__ import annotations

import structlog
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.embeddings.chunker import build_chunks
from app.embeddings.generator import generate_embeddings
from app.models.properties import Project, ProjectEmbedding
from app.normalizer.models import NormalisedProject

log = structlog.get_logger(__name__)


async def index_project(
    session: AsyncSession,
    project: Project,
    normalised: NormalisedProject,
    *,
    force_reindex: bool = False,
) -> int:
    """Generate and store embeddings for a project. Returns number of vectors stored.

    If embeddings already exist and force_reindex=False, skips the project.
    Set force_reindex=True to regenerate (e.g. after description was updated by LLM).
    """
    # Check for existing embeddings
    if not force_reindex:
        result = await session.execute(
            select(ProjectEmbedding.id).where(ProjectEmbedding.project_id == project.id).limit(1)
        )
        if result.scalar_one_or_none():
            log.debug("indexer.skipping_existing", project_id=project.id, name=normalised.name)
            return 0

    # Build text chunks
    chunks = build_chunks(normalised)
    if not chunks:
        log.warning("indexer.no_chunks", project_id=project.id)
        return 0

    chunk_types = [ct for ct, _ in chunks]
    chunk_texts = [text for _, text in chunks]

    log.info(
        "indexer.generating",
        project_id=project.id,
        name=normalised.name,
        chunks=len(chunks),
    )

    # Generate vectors (may return [] if no API key)
    vectors = await generate_embeddings(chunk_texts)
    if not vectors:
        log.warning(
            "indexer.no_embeddings_generated",
            project_id=project.id,
            hint="Set OPENAI_API_KEY to enable embeddings.",
        )
        return 0

    if len(vectors) != len(chunks):
        log.error(
            "indexer.vector_count_mismatch",
            expected=len(chunks),
            got=len(vectors),
        )
        return 0

    # Delete stale embeddings for this project
    await session.execute(
        delete(ProjectEmbedding).where(ProjectEmbedding.project_id == project.id)
    )

    # Insert new embeddings
    for chunk_type, content_text, vector in zip(chunk_types, chunk_texts, vectors):
        session.add(
            ProjectEmbedding(
                project_id=project.id,
                embedding=vector,
                content_text=content_text,
                chunk_type=chunk_type,
            )
        )

    log.info(
        "indexer.done",
        project_id=project.id,
        name=normalised.name,
        vectors=len(vectors),
    )
    return len(vectors)


async def index_projects_bulk(
    session: AsyncSession,
    items: list[tuple[Project, NormalisedProject]],
    *,
    force_reindex: bool = False,
) -> dict[int, int]:
    """Index a batch of projects. Returns {project_id: vector_count} map."""
    results: dict[int, int] = {}
    for project, normalised in items:
        count = await index_project(
            session, project, normalised, force_reindex=force_reindex
        )
        results[project.id] = count
    return results


async def reindex_all(session: AsyncSession) -> dict[int, int]:
    """Re-index every project in the DB. Useful after schema or prompt changes.

    Warning: triggers one embedding API call per chunk per project. Run during
    off-hours or with rate-limiting for large datasets.
    """
    from app.models.properties import Builder

    result = await session.execute(
        select(Project).join(Builder).order_by(Project.id)
    )
    projects = result.scalars().all()

    log.info("indexer.reindex_all_start", total=len(projects))
    counts: dict[int, int] = {}

    for project in projects:
        # Build a minimal NormalisedProject from the DB record for chunking
        normalised = _project_to_normalised(project)
        count = await index_project(
            session, project, normalised, force_reindex=True
        )
        counts[project.id] = count

    log.info("indexer.reindex_all_done", projects=len(projects), total_vectors=sum(counts.values()))
    return counts


def _project_to_normalised(project: Project) -> NormalisedProject:
    """Build a minimal NormalisedProject from an ORM Project (for re-indexing)."""
    from app.models.properties import ProjectType, ProjectStatus
    from app.normalizer.models import NormalisedUnit, NormalisedAmenity

    units = []
    for u in project.units:
        units.append(
            NormalisedUnit(
                unit_type=u.unit_type or "Unit",
                bedrooms=u.bedrooms,
                super_built_up_area_sqft=float(u.super_built_up_area_sqft) if u.super_built_up_area_sqft else None,
                total_price=float(u.total_price) if u.total_price else None,
                price_per_sqft=float(u.price_per_sqft) if u.price_per_sqft else None,
            )
        )

    amenities = []
    for pa in project.project_amenities:
        amenities.append(
            NormalisedAmenity(name=pa.amenity.name, category=pa.amenity.category)
        )

    return NormalisedProject(
        builder_slug=project.builder.slug if project.builder else "unknown",
        name=project.name,
        slug=project.slug,
        city=project.city or "Bengaluru",
        locality=project.locality,
        micro_market=project.micro_market,
        latitude=float(project.latitude) if project.latitude else None,
        longitude=float(project.longitude) if project.longitude else None,
        project_type=project.project_type or ProjectType.apartment,
        status=project.status or ProjectStatus.under_construction,
        rera_number=project.rera_number,
        possession_date=project.possession_date,
        total_units=project.total_units,
        description=project.description,
        units=units,
        amenities=amenities,
        website_url=project.website_url or "",
        brochure_url=project.brochure_url,
    )
