"""Text chunking strategy for RAG indexing.

Each project is broken into multiple overlapping semantic chunks so the vector
store can retrieve the right level of detail for different query types:

  overview   — who, where, what, price range, status (for "find me 3BHK in Whitefield")
  units      — per-unit config: area + price (for "show me units under 1.5Cr")
  amenities  — full amenity list (for "which projects have a rooftop pool?")
  comparison — dense summary optimised for side-by-side comparisons

Chunk content is plain text, not JSON — LLMs retrieve better from natural prose
than from structured key=value strings.
"""

from __future__ import annotations

from typing import Optional

from app.normalizer.models import NormalisedProject, format_price_inr


# ── Public API ────────────────────────────────────────────────────────────────

def build_chunks(project: NormalisedProject) -> list[tuple[str, str]]:
    """Return list of (chunk_type, content_text) tuples for a project.

    Each tuple will get its own embedding vector in project_embeddings.
    """
    chunks: list[tuple[str, str]] = []

    chunks.append(("overview", _overview_chunk(project)))

    if project.units:
        chunks.append(("units", _units_chunk(project)))

    if project.amenities:
        chunks.append(("amenities", _amenities_chunk(project)))

    chunks.append(("comparison", _comparison_chunk(project)))

    return chunks


# ── Chunk builders ─────────────────────────────────────────────────────────────

def _overview_chunk(p: NormalisedProject) -> str:
    """Dense overview chunk — optimised for semantic search retrieval."""
    lines = [
        f"Project: {p.name}",
        f"Builder: {_builder_display(p.builder_slug)}",
        f"Location: {p.locality or p.city}, {p.city}",
    ]
    if p.micro_market:
        lines.append(f"Micro-market / Zone: {p.micro_market}")
    lines.append(f"Type: {p.project_type} development")
    lines.append(f"Status: {_status_display(str(p.status))}")
    if p.possession_date:
        lines.append(f"Possession / Handover: {p.possession_date}")
    if p.price_min or p.price_max:
        lines.append(f"Price range: {p.price_range_display}")
    if p.units:
        configs = sorted({u.unit_type for u in p.units})
        lines.append(f"Configurations available: {', '.join(configs)}")
    if p.rera_number:
        lines.append(f"RERA: {p.rera_number}")
    if p.total_units:
        lines.append(f"Total units: {p.total_units:,}")
    if p.description:
        lines.append(f"\n{p.description[:400]}")

    return "\n".join(lines)


def _units_chunk(p: NormalisedProject) -> str:
    """Unit-focused chunk for budget / BHK / area queries."""
    lines = [
        f"Project: {p.name} by {_builder_display(p.builder_slug)} in {p.locality or p.city}",
        "Unit configurations:",
    ]
    for unit in sorted(p.units, key=lambda u: u.bedrooms or 0):
        parts = [f"  {unit.unit_type}"]
        if unit.super_built_up_area_sqft:
            parts.append(f"{unit.super_built_up_area_sqft:,.0f} sq.ft SBA")
        elif unit.built_up_area_sqft:
            parts.append(f"{unit.built_up_area_sqft:,.0f} sq.ft BUA")
        if unit.total_price:
            parts.append(f"price {format_price_inr(unit.total_price)}")
        if unit.price_per_sqft:
            parts.append(f"(₹{unit.price_per_sqft:,.0f}/sq.ft)")
        if unit.facing:
            parts.append(f"{unit.facing} facing")
        lines.append(" | ".join(parts))

    if p.price_min:
        lines.append(f"\nStarting from {format_price_inr(p.price_min)}")
    return "\n".join(lines)


def _amenities_chunk(p: NormalisedProject) -> str:
    """Amenity-focused chunk for lifestyle / feature queries."""
    lines = [
        f"Project: {p.name} by {_builder_display(p.builder_slug)}",
        f"Location: {p.locality or p.city}",
        "Amenities and features:",
    ]

    # Group by category for better semantic clustering
    by_cat: dict[str, list[str]] = {}
    for amenity in p.amenities:
        cat = str(amenity.category)
        by_cat.setdefault(cat, []).append(amenity.name)

    for cat, names in sorted(by_cat.items()):
        lines.append(f"  {cat.title()}: {', '.join(names)}")

    return "\n".join(lines)


def _comparison_chunk(p: NormalisedProject) -> str:
    """Comparison-optimised chunk — dense key facts in a scannable format.

    Used when the agent needs to compare two projects side by side.
    """
    facts: list[str] = [
        f"Name: {p.name}",
        f"Builder: {_builder_display(p.builder_slug)}",
        f"Location: {p.locality or ''}, {p.city}",
        f"Zone: {p.micro_market or p.city}",
        f"Type: {p.project_type}",
        f"Status: {_status_display(str(p.status))}",
        f"Possession: {p.possession_date or 'TBC'}",
        f"Price: {p.price_range_display}",
        f"Configurations: {p.configurations_display or 'N/A'}",
    ]

    if p.units:
        price_per_sqft_vals = [u.price_per_sqft for u in p.units if u.price_per_sqft]
        if price_per_sqft_vals:
            avg_psqft = sum(price_per_sqft_vals) / len(price_per_sqft_vals)
            facts.append(f"Avg price/sq.ft: ₹{avg_psqft:,.0f}")

    if p.amenities:
        lifestyle = [a.name for a in p.amenities if str(a.category) == "lifestyle"][:5]
        if lifestyle:
            facts.append(f"Key amenities: {', '.join(lifestyle)}")

    if p.rera_number:
        facts.append(f"RERA: {p.rera_number}")

    return "\n".join(facts)


# ── Display helpers ────────────────────────────────────────────────────────────

_BUILDER_NAMES = {
    "brigade": "Brigade Group",
    "prestige": "Prestige Group",
    "sobha": "Sobha Limited",
    "confident": "Confident Group",
    "provident": "Provident Housing",
}


def _builder_display(slug: str) -> str:
    return _BUILDER_NAMES.get(slug, slug.title())


def _status_display(status: str) -> str:
    return status.replace("_", " ").title()
