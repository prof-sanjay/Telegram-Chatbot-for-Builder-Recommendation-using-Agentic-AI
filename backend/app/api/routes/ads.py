"""Ad copy generator — on-demand LLM call, no external ad platform API.

Fetches the project from DB, builds a rich context string, calls Claude to
generate 4 ad formats: Instagram caption, Google Ads headline, WhatsApp
broadcast, and property listing title.
"""

from __future__ import annotations

import json
import re

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agent.prompts import AD_COPY_PROMPT
from app.api.deps import db_session
from app.api.schemas.chat import AdCopyRequest, AdCopyResponse
from app.config import get_settings
from app.models.properties import Project, ProjectAmenity
from app.normalizer.models import format_price_inr

router = APIRouter(prefix="/ads", tags=["ads"])
log = structlog.get_logger(__name__)


@router.post("/generate", response_model=AdCopyResponse)
async def generate_ad_copy(
    request: AdCopyRequest,
    session: AsyncSession = Depends(db_session),
) -> AdCopyResponse:
    """Generate marketing copy for a project using Claude.

    Generates: Instagram caption, Google Ads headline, WhatsApp broadcast,
    and a property listing title. All in one LLM call.

    Returns stub copy if no API key is configured — useful for UI demos.
    """
    result = await session.execute(
        select(Project)
        .where(Project.id == request.project_id)
        .options(
            selectinload(Project.builder),
            selectinload(Project.units),
            selectinload(Project.project_amenities).selectinload(ProjectAmenity.amenity),
        )
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project {request.project_id} not found")

    context = _build_project_context(project)
    settings = get_settings()

    if not settings.openrouter_api_key:
        return _stub_response(project)

    copy = await _generate_copy(context, settings)

    return AdCopyResponse(
        project_id=project.id,
        project_name=project.name,
        instagram_caption=copy.get("instagram_caption"),
        google_ads_headline=copy.get("google_ads_headline"),
        whatsapp_broadcast=copy.get("whatsapp_broadcast"),
        property_listing_title=copy.get("property_listing_title"),
    )


def _build_project_context(project: Project) -> str:
    """Build a dense fact block for the LLM prompt."""
    units = project.units or []
    prices = [float(u.total_price) for u in units if u.total_price]
    configs = sorted({u.unit_type for u in units if u.unit_type})
    amenities = [pa.amenity.name for pa in (project.project_amenities or []) if pa.amenity]

    lines = [
        f"Project Name: {project.name}",
        f"Builder: {project.builder.name if project.builder else 'N/A'}",
        f"Location: {project.locality or ''}, {project.city or 'Bengaluru'}",
        f"Micro-market: {project.micro_market or ''}",
        f"Status: {str(project.status).replace('_', ' ').title() if project.status else 'Ongoing'}",
        f"Configurations: {', '.join(configs) or 'N/A'}",
    ]
    if prices:
        lines.append(f"Price Range: {format_price_inr(min(prices))} – {format_price_inr(max(prices))}")
    if project.possession_date:
        lines.append(f"Possession: {project.possession_date}")
    if project.rera_number:
        lines.append(f"RERA: {project.rera_number}")
    if amenities:
        lines.append(f"Key Amenities: {', '.join(amenities[:8])}")
    if project.description:
        lines.append(f"Description: {project.description[:300]}")

    return "\n".join(lines)


async def _generate_copy(context: str, settings) -> dict:
    """Call LLM via OpenRouter and parse JSON response."""
    prompt = AD_COPY_PROMPT.format(project_details=context)

    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(
            api_key=settings.openrouter_api_key,
            base_url=settings.openrouter_base_url,
        )
        response = await client.chat.completions.create(
            model=settings.llm_fast_model,
            max_tokens=600,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.choices[0].message.content or ""

        raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
        raw = re.sub(r"\s*```$", "", raw)
        return json.loads(raw)

    except Exception as exc:
        log.warning("ads.generate_failed", error=str(exc))
        return {}


def _stub_response(project: Project) -> AdCopyResponse:
    """Return demo-quality stub copy when no LLM key is available."""
    units = project.units or []
    configs = sorted({u.unit_type for u in units if u.unit_type})
    config_str = " & ".join(configs[:2]) if configs else "Premium"
    loc = project.locality or project.city or "Bengaluru"
    builder = project.builder.name if project.builder else "Premium Developer"

    return AdCopyResponse(
        project_id=project.id,
        project_name=project.name,
        instagram_caption=(
            f"✨ Your dream home awaits at {project.name}! "
            f"{config_str} residences in the heart of {loc}. "
            f"Experience luxury redefined by {builder}. "
            f"Limited units available 🏠 "
            f"#Bengaluru #RealEstate #{loc.replace(' ', '')} "
            f"#LuxuryHomes #{builder.replace(' ', '')}"
        ),
        google_ads_headline=(
            f"{config_str} Flats in {loc} | {project.name} | Book Now"
        )[:90],
        whatsapp_broadcast=(
            f"🏡 *{project.name}* by {builder}\n"
            f"📍 {loc}, Bengaluru\n"
            f"🛏 {config_str} configurations available\n"
            f"{'RERA Approved ✅ | ' if project.rera_number else ''}"
            f"Limited units | Early bird pricing\n\n"
            f"Call/WhatsApp us for a site visit."
        ),
        property_listing_title=(
            f"{config_str} in {loc} by {builder} | {project.name}"
        )[:70],
    )
