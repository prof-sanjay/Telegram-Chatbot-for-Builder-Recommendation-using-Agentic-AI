"""Pydantic v2 models for the normalisation pipeline output.

These are the canonical, clean data models that sit between the raw scrapers
and the database. DB writers and embedding indexers consume NormalisedProject.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.models.properties import AmenityCategory, ProjectStatus, ProjectType


class NormalisedUnit(BaseModel):
    """A single unit configuration after normalisation."""

    model_config = ConfigDict(use_enum_values=True)

    unit_type: str                                    # canonical: "3BHK"
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    carpet_area_sqft: Optional[float] = None
    built_up_area_sqft: Optional[float] = None
    super_built_up_area_sqft: Optional[float] = None
    total_price: Optional[float] = None              # absolute rupees
    price_per_sqft: Optional[float] = None
    floor_plan_url: Optional[str] = None
    facing: Optional[str] = None
    is_available: bool = True

    @computed_field  # type: ignore[prop-decorator]
    @property
    def price_display(self) -> str:
        """Human-readable price string (e.g. '₹1.45 Cr')."""
        if not self.total_price:
            return "Price on request"
        return format_price_inr(self.total_price)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def area_display(self) -> str:
        area = self.super_built_up_area_sqft or self.built_up_area_sqft or self.carpet_area_sqft
        if not area:
            return ""
        return f"{area:,.0f} sq.ft"


class NormalisedAmenity(BaseModel):
    name: str
    category: AmenityCategory


class NormalisedProject(BaseModel):
    """Fully normalised project record ready for DB upsert + embedding."""

    model_config = ConfigDict(use_enum_values=True)

    # ── Identity ──────────────────────────────────────────────────────────────
    builder_slug: str
    name: str
    slug: str

    # ── Location ──────────────────────────────────────────────────────────────
    city: str = "Bengaluru"
    locality: Optional[str] = None
    micro_market: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    # ── Classification ────────────────────────────────────────────────────────
    project_type: ProjectType = ProjectType.apartment
    status: ProjectStatus = ProjectStatus.under_construction

    # ── Pricing ───────────────────────────────────────────────────────────────
    price_min: Optional[float] = None               # absolute rupees
    price_max: Optional[float] = None

    # ── Details ───────────────────────────────────────────────────────────────
    rera_number: Optional[str] = None
    possession_date: Optional[str] = None           # normalised: "Q4 2025"
    total_units: Optional[int] = None
    description: Optional[str] = None

    # ── Relations ─────────────────────────────────────────────────────────────
    units: list[NormalisedUnit] = Field(default_factory=list)
    amenities: list[NormalisedAmenity] = Field(default_factory=list)

    # ── Source ────────────────────────────────────────────────────────────────
    website_url: str
    brochure_url: Optional[str] = None
    image_urls: list[str] = Field(default_factory=list)

    # ── Pipeline metadata ─────────────────────────────────────────────────────
    existing_project_id: Optional[int] = None       # set by deduplicator on updates
    llm_enriched: bool = False
    enriched_fields: list[str] = Field(default_factory=list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def price_range_display(self) -> str:
        if self.price_min and self.price_max:
            return f"{format_price_inr(self.price_min)} – {format_price_inr(self.price_max)}"
        if self.price_min:
            return f"From {format_price_inr(self.price_min)}"
        return "Price on request"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def configurations_display(self) -> str:
        if not self.units:
            return ""
        bhk_types = sorted({u.unit_type for u in self.units})
        return ", ".join(bhk_types)


# ── Helpers ───────────────────────────────────────────────────────────────────

def format_price_inr(amount: float) -> str:
    """Convert absolute rupees to human-readable Indian notation.

    Examples:
        15_000_000 → ₹1.5 Cr
        950_000    → ₹95 L
        50_000     → ₹50,000
    """
    if amount >= 1_00_00_000:
        cr = amount / 1_00_00_000
        return f"₹{cr:.2f} Cr".rstrip("0").rstrip(".")  # "₹1.50 Cr" → "₹1.5 Cr"
    if amount >= 1_00_000:
        lakh = amount / 1_00_000
        return f"₹{lakh:.1f} L"
    return f"₹{amount:,.0f}"
