"""Response schemas for project-related endpoints."""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, ConfigDict


class UnitSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unit_type: Optional[str] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    carpet_area_sqft: Optional[float] = None
    built_up_area_sqft: Optional[float] = None
    super_built_up_area_sqft: Optional[float] = None
    total_price: Optional[float] = None
    price_per_sqft: Optional[float] = None
    facing: Optional[str] = None
    is_available: bool = True
    floor_plan_url: Optional[str] = None


class AmenitySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: Optional[str] = None


class BuilderSummarySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    logo_url: Optional[str] = None
    reputation_score: Optional[float] = None


class ProjectSummarySchema(BaseModel):
    """Lightweight project card — used in list responses."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    city: Optional[str] = None
    locality: Optional[str] = None
    micro_market: Optional[str] = None
    status: Optional[str] = None
    project_type: Optional[str] = None
    possession_date: Optional[str] = None
    rera_number: Optional[str] = None
    website_url: Optional[str] = None
    builder: Optional[BuilderSummarySchema] = None

    # Derived from units at query time
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    configurations: list[str] = []


class ProjectDetailSchema(ProjectSummarySchema):
    """Full project detail — used in single-project response."""
    description: Optional[str] = None
    total_units: Optional[int] = None
    brochure_url: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    units: list[UnitSchema] = []
    amenities: list[AmenitySchema] = []


class ProjectListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[ProjectSummarySchema]
