"""Main normalisation pipeline.

Takes raw ProjectDetails from a scraper and produces a validated
NormalisedProject ready for DB upsert and embedding indexing.

Pipeline stages (in order):
  1. Rule-based field extraction  — pure functions, no I/O
  2. Deduplication check          — DB read
  3. LLM enrichment               — async API call (skipped if fields present)
  4. Final assembly               — produce NormalisedProject

Usage:
    pipeline = NormalisationPipeline(session)
    normalised = await pipeline.process(details)
"""

from __future__ import annotations

from typing import Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.properties import ProjectStatus, ProjectType
from app.normalizer.deduplicator import find_duplicate
from app.normalizer.field_rules import (
    categorise_amenity,
    infer_micro_market,
    make_slug,
    normalise_amenities,
    normalise_possession_date,
    normalise_price,
    normalise_project_status,
    normalise_project_type,
    normalise_rera,
    normalise_unit_type,
    normalise_area_sqft,
    normalise_bedrooms,
    parse_price_range,
)
from app.normalizer.llm_enricher import enrich_missing_fields, select_missing_fields
from app.normalizer.models import NormalisedAmenity, NormalisedProject, NormalisedUnit
from app.scrapers.base import ProjectDetails, RawUnit

log = structlog.get_logger(__name__)


class NormalisationPipeline:
    """Stateless pipeline bound to a DB session for the dedup check."""

    def __init__(self, session: AsyncSession, builder_id: int) -> None:
        self._session = session
        self._builder_id = builder_id

    async def process(self, details: ProjectDetails) -> NormalisedProject:
        """Run all pipeline stages and return a NormalisedProject."""

        # ── Stage 1: rule-based extraction ───────────────────────────────────
        slug = make_slug(details.name)
        price_min, price_max = _extract_price_range(details)
        status = normalise_project_status(details.status_raw)
        project_type = normalise_project_type(
            details.name, details.description, details.status_raw
        )
        possession_date = normalise_possession_date(details.possession_date_raw)
        rera = normalise_rera(details.rera_number)
        locality = (details.locality or "").strip() or None
        micro_market = infer_micro_market(locality)
        units = _normalise_units(details.units)
        amenities = _normalise_amenities_list(details.amenities_raw)

        total_units: Optional[int] = None
        if details.total_units_raw:
            import re
            m = re.search(r"\d+", details.total_units_raw.replace(",", ""))
            if m:
                total_units = int(m.group())

        # ── Stage 2: deduplication ────────────────────────────────────────────
        existing_id = await find_duplicate(
            self._session, details.name, self._builder_id, locality
        )
        if existing_id:
            log.info(
                "pipeline.dedup_hit",
                name=details.name,
                existing_id=existing_id,
            )

        # ── Stage 3: LLM enrichment ───────────────────────────────────────────
        llm_enriched = False
        enriched_fields: list[str] = []
        missing = select_missing_fields(details)

        if missing:
            log.info("pipeline.llm_enrichment", project=details.name, fields=missing)
            enriched = await enrich_missing_fields(details, missing)

            if enriched.get("locality") and not locality:
                locality = str(enriched["locality"])
                enriched_fields.append("locality")
            if enriched.get("micro_market") and not micro_market:
                micro_market = str(enriched["micro_market"])
                enriched_fields.append("micro_market")
            if enriched.get("possession_date") and not possession_date:
                possession_date = str(enriched["possession_date"])
                enriched_fields.append("possession_date")
            if enriched.get("description") and not details.description:
                details.description = str(enriched["description"])
                enriched_fields.append("description")
            if enriched.get("total_units") and not total_units:
                try:
                    total_units = int(enriched["total_units"])
                    enriched_fields.append("total_units")
                except (TypeError, ValueError):
                    pass
            if enriched.get("project_type"):
                project_type = _parse_llm_project_type(enriched["project_type"])
                enriched_fields.append("project_type")

            llm_enriched = bool(enriched_fields)

        # ── Stage 4: final assembly ───────────────────────────────────────────
        normalised = NormalisedProject(
            builder_slug=details.builder_slug,
            name=details.name,
            slug=slug,
            city=details.city or "Bengaluru",
            locality=locality,
            micro_market=micro_market or infer_micro_market(locality),
            latitude=details.latitude,
            longitude=details.longitude,
            project_type=project_type,
            status=status,
            price_min=price_min,
            price_max=price_max,
            rera_number=rera,
            possession_date=possession_date,
            total_units=total_units,
            description=details.description,
            units=units,
            amenities=amenities,
            website_url=details.url,
            brochure_url=details.brochure_url,
            image_urls=details.image_urls,
            existing_project_id=existing_id,
            llm_enriched=llm_enriched,
            enriched_fields=enriched_fields,
        )

        log.info(
            "pipeline.done",
            name=normalised.name,
            locality=normalised.locality,
            units=len(normalised.units),
            amenities=len(normalised.amenities),
            llm=llm_enriched,
        )
        return normalised


# ── Private helpers ───────────────────────────────────────────────────────────

def _extract_price_range(details: ProjectDetails) -> tuple[Optional[float], Optional[float]]:
    """Extract price_min / price_max from whichever raw fields have data."""
    price_min = normalise_price(details.price_min_raw)
    price_max = normalise_price(details.price_max_raw)

    if not price_min and not price_max:
        # Try parsing a combined range string (e.g. "₹1.2 Cr - ₹1.8 Cr")
        combined = " ".join(filter(None, [details.price_min_raw, details.price_max_raw]))
        price_min, price_max = parse_price_range(combined)

    # Infer from unit prices if still missing
    if not price_min and details.units:
        unit_prices = [
            normalise_price(u.price_raw)
            for u in details.units
            if u.price_raw
        ]
        unit_prices = [p for p in unit_prices if p]
        if unit_prices:
            price_min = min(unit_prices)
            price_max = max(unit_prices)

    return price_min, price_max


def _normalise_units(raw_units: list[RawUnit]) -> list[NormalisedUnit]:
    units: list[NormalisedUnit] = []
    seen_types: set[str] = set()

    for raw in raw_units:
        unit_type = normalise_unit_type(raw.unit_type_raw)
        bedrooms = normalise_bedrooms(raw.unit_type_raw)
        area_sba = normalise_area_sqft(raw.super_built_up_area_raw)
        area_bua = normalise_area_sqft(raw.built_up_area_raw)
        area_carpet = normalise_area_sqft(raw.carpet_area_raw)
        total_price = normalise_price(raw.price_raw)

        price_per_sqft: Optional[float] = None
        ref_area = area_sba or area_bua or area_carpet
        if total_price and ref_area and ref_area > 0:
            price_per_sqft = round(total_price / ref_area, 2)

        # Deduplicate unit types in the same project
        key = f"{unit_type}|{area_sba}"
        if key in seen_types:
            continue
        seen_types.add(key)

        units.append(
            NormalisedUnit(
                unit_type=unit_type,
                bedrooms=bedrooms,
                carpet_area_sqft=area_carpet,
                built_up_area_sqft=area_bua,
                super_built_up_area_sqft=area_sba,
                total_price=total_price,
                price_per_sqft=total_price / ref_area if (total_price and ref_area) else None,
                floor_plan_url=raw.floor_plan_url,
                facing=raw.facing,
                is_available=raw.is_available,
            )
        )
    return units


def _normalise_amenities_list(raw_list: list[str]) -> list[NormalisedAmenity]:
    pairs = normalise_amenities(raw_list)
    return [NormalisedAmenity(name=name, category=cat) for name, cat in pairs]


def _parse_llm_project_type(raw: str) -> ProjectType:
    mapping = {
        "apartment": ProjectType.apartment,
        "villa": ProjectType.villa,
        "plot": ProjectType.plot,
        "high_rise": ProjectType.high_rise,
        "highrise": ProjectType.high_rise,
        "high rise": ProjectType.high_rise,
    }
    return mapping.get(raw.lower().strip(), ProjectType.apartment)
