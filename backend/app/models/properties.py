"""SQLAlchemy 2.0 ORM models — canonical schema.

Matches the DB schema spec exactly. Extend here; never replace existing columns
without a migration.
"""

import enum
from datetime import datetime
from typing import Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


# ── Enums ─────────────────────────────────────────────────────────────────────

class ProjectType(str, enum.Enum):
    apartment = "apartment"
    villa = "villa"
    plot = "plot"
    high_rise = "high_rise"


class ProjectStatus(str, enum.Enum):
    pre_launch = "pre_launch"
    under_construction = "under_construction"
    ready_to_move = "ready_to_move"
    completed = "completed"


class AmenityCategory(str, enum.Enum):
    basic = "basic"
    lifestyle = "lifestyle"
    security = "security"
    sustainability = "sustainability"
    connectivity = "connectivity"


class ScrapeStatus(str, enum.Enum):
    running = "running"
    success = "success"
    failed = "failed"
    partial = "partial"


# ── Base ──────────────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


# ── Core entities ─────────────────────────────────────────────────────────────

class Builder(Base):
    """Real-estate developer / builder company."""

    __tablename__ = "builders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    website_url: Mapped[Optional[str]] = mapped_column(Text)
    logo_url: Mapped[Optional[str]] = mapped_column(Text)
    rera_registered: Mapped[bool] = mapped_column(Boolean, default=True)
    city: Mapped[Optional[str]] = mapped_column(String(100))
    reputation_score: Mapped[Optional[float]] = mapped_column(Numeric(3, 2))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    projects: Mapped[list["Project"]] = relationship(
        "Project", back_populates="builder", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Builder {self.slug}>"


class Project(Base):
    """A residential project / development."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    builder_id: Mapped[int] = mapped_column(ForeignKey("builders.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    slug: Mapped[str] = mapped_column(String(300), nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(100))
    locality: Mapped[Optional[str]] = mapped_column(String(200))
    micro_market: Mapped[Optional[str]] = mapped_column(String(200))
    latitude: Mapped[Optional[float]] = mapped_column(Numeric(10, 7))
    longitude: Mapped[Optional[float]] = mapped_column(Numeric(10, 7))
    rera_number: Mapped[Optional[str]] = mapped_column(String(100))
    project_type: Mapped[Optional[ProjectType]] = mapped_column(
        SAEnum(ProjectType, name="project_type_enum")
    )
    status: Mapped[Optional[ProjectStatus]] = mapped_column(
        SAEnum(ProjectStatus, name="project_status_enum")
    )
    possession_date: Mapped[Optional[str]] = mapped_column(String(50))
    total_units: Mapped[Optional[int]] = mapped_column(Integer)
    launched_date: Mapped[Optional[str]] = mapped_column(String(50))
    brochure_url: Mapped[Optional[str]] = mapped_column(Text)
    website_url: Mapped[Optional[str]] = mapped_column(Text)
    description: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    builder: Mapped["Builder"] = relationship("Builder", back_populates="projects")
    towers: Mapped[list["Tower"]] = relationship(
        "Tower", back_populates="project", cascade="all, delete-orphan"
    )
    units: Mapped[list["Unit"]] = relationship(
        "Unit", back_populates="project", cascade="all, delete-orphan"
    )
    project_amenities: Mapped[list["ProjectAmenity"]] = relationship(
        "ProjectAmenity", back_populates="project", cascade="all, delete-orphan"
    )
    price_history: Mapped[list["PriceHistory"]] = relationship(
        "PriceHistory", back_populates="project", cascade="all, delete-orphan"
    )
    embeddings: Mapped[list["ProjectEmbedding"]] = relationship(
        "ProjectEmbedding", back_populates="project", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("builder_id", "slug", name="uq_project_builder_slug"),
        Index("ix_project_city_locality", "city", "locality"),
        Index("ix_project_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<Project {self.name}>"


class Tower(Base):
    """A tower/block within a project."""

    __tablename__ = "towers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(100))
    total_floors: Mapped[Optional[int]] = mapped_column(Integer)
    units_per_floor: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[Optional[str]] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    project: Mapped["Project"] = relationship("Project", back_populates="towers")
    units: Mapped[list["Unit"]] = relationship(
        "Unit", back_populates="tower", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Tower {self.name} @ project_id={self.project_id}>"


class Unit(Base):
    """An individual apartment / villa / plot unit."""

    __tablename__ = "units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tower_id: Mapped[Optional[int]] = mapped_column(ForeignKey("towers.id"))
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False)
    unit_type: Mapped[Optional[str]] = mapped_column(String(50))   # e.g. "3BHK"
    bedrooms: Mapped[Optional[int]] = mapped_column(Integer)
    bathrooms: Mapped[Optional[int]] = mapped_column(Integer)
    balconies: Mapped[Optional[int]] = mapped_column(Integer)
    carpet_area_sqft: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    built_up_area_sqft: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    super_built_up_area_sqft: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    floor_number: Mapped[Optional[int]] = mapped_column(Integer)
    facing: Mapped[Optional[str]] = mapped_column(String(50))
    base_price: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    total_price: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    price_per_sqft: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    floor_plan_url: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    project: Mapped["Project"] = relationship("Project", back_populates="units")
    tower: Mapped[Optional["Tower"]] = relationship("Tower", back_populates="units")

    __table_args__ = (
        Index("ix_unit_project_bedrooms", "project_id", "bedrooms"),
        Index("ix_unit_price", "total_price"),
    )

    def __repr__(self) -> str:
        return f"<Unit {self.unit_type} project_id={self.project_id}>"


class Amenity(Base):
    """Master amenity catalogue."""

    __tablename__ = "amenities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    category: Mapped[Optional[AmenityCategory]] = mapped_column(
        SAEnum(AmenityCategory, name="amenity_category_enum")
    )

    project_amenities: Mapped[list["ProjectAmenity"]] = relationship(
        "ProjectAmenity", back_populates="amenity"
    )

    def __repr__(self) -> str:
        return f"<Amenity {self.name}>"


class ProjectAmenity(Base):
    """Many-to-many: projects ↔ amenities."""

    __tablename__ = "project_amenities"

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id"), primary_key=True
    )
    amenity_id: Mapped[int] = mapped_column(
        ForeignKey("amenities.id"), primary_key=True
    )

    project: Mapped["Project"] = relationship("Project", back_populates="project_amenities")
    amenity: Mapped["Amenity"] = relationship("Amenity", back_populates="project_amenities")


class PriceHistory(Base):
    """Historical average price per sqft snapshots for a project."""

    __tablename__ = "price_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False)
    unit_type: Mapped[Optional[str]] = mapped_column(String(50))
    avg_price_per_sqft: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    project: Mapped["Project"] = relationship("Project", back_populates="price_history")

    __table_args__ = (Index("ix_price_history_project_time", "project_id", "recorded_at"),)


# ── Embeddings ────────────────────────────────────────────────────────────────

class ProjectEmbedding(Base):
    """pgvector embeddings for RAG retrieval."""

    __tablename__ = "project_embeddings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False)
    embedding: Mapped[Optional[list]] = mapped_column(Vector(1536))
    content_text: Mapped[Optional[str]] = mapped_column(Text)
    chunk_type: Mapped[Optional[str]] = mapped_column(String(50))  # e.g. "overview", "units", "amenities"
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    project: Mapped["Project"] = relationship("Project", back_populates="embeddings")

    __table_args__ = (Index("ix_embedding_project", "project_id"),)


# ── Market intelligence ───────────────────────────────────────────────────────

class MicroMarketScore(Base):
    """Pre-computed micro-market intelligence scores."""

    __tablename__ = "micro_market_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    micro_market: Mapped[str] = mapped_column(String(200), nullable=False)
    demand_score: Mapped[Optional[float]] = mapped_column(Numeric(5, 2))
    supply_score: Mapped[Optional[float]] = mapped_column(Numeric(5, 2))
    price_momentum: Mapped[Optional[float]] = mapped_column(Numeric(5, 2))
    infrastructure_score: Mapped[Optional[float]] = mapped_column(Numeric(5, 2))
    composite_score: Mapped[Optional[float]] = mapped_column(Numeric(5, 2))
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint("city", "micro_market", name="uq_micro_market"),
    )

    def __repr__(self) -> str:
        return f"<MicroMarketScore {self.micro_market} score={self.composite_score}>"


# ── Scraper tracking ──────────────────────────────────────────────────────────

class ScrapeRun(Base):
    """Audit log for every scraper execution."""

    __tablename__ = "scrape_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    builder_slug: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[ScrapeStatus] = mapped_column(
        SAEnum(ScrapeStatus, name="scrape_status_enum"), default=ScrapeStatus.running
    )
    projects_found: Mapped[int] = mapped_column(Integer, default=0)
    projects_updated: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[Optional[dict]] = mapped_column(JSON)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_scrape_run_builder_time", "builder_slug", "started_at"),)

    def __repr__(self) -> str:
        return f"<ScrapeRun {self.builder_slug} {self.status}>"
