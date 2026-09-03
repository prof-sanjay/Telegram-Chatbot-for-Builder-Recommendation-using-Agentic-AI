"""Schemas for market intelligence, loan calculator, and related endpoints."""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


# ── Market scores ──────────────────────────────────────────────────────────────

class MicroMarketScoreSchema(BaseModel):
    city: str
    micro_market: str
    demand_score: float
    supply_score: float
    price_momentum: float
    infrastructure_score: float
    composite_score: float
    computed_at: Optional[str] = None


class MarketScoresResponse(BaseModel):
    city: str
    scores: list[MicroMarketScoreSchema]


# ── Market summary ─────────────────────────────────────────────────────────────

class MarketSummaryResponse(BaseModel):
    total_projects: int
    active_projects: int
    micro_markets: int
    total_units: int
    avg_price_per_sqft: Optional[float] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    top_micro_market: str
    avg_price_per_sqft_by_market: dict[str, float] = Field(default_factory=dict)


# ── Builder stats ──────────────────────────────────────────────────────────────

class BuilderStatSchema(BaseModel):
    name: str
    slug: str
    reputation_score: Optional[float] = None
    project_count: int
    total_units_planned: int
    active_projects: int
    ready_projects: int
    avg_price_per_sqft: Optional[float] = None


# ── Price trends ───────────────────────────────────────────────────────────────

class PriceTrendPoint(BaseModel):
    month: str                  # "Oct 24"
    avg_price_per_sqft: float


class PriceTrendResponse(BaseModel):
    micro_market: str
    points: list[PriceTrendPoint]


# ── Loan calculator ────────────────────────────────────────────────────────────

class EMIBreakdown(BaseModel):
    year: int
    opening_balance: float
    total_paid: float
    principal_paid: float
    interest_paid: float
    closing_balance: float


class LoanEMIResponse(BaseModel):
    bank: str
    bank_full_name: str
    annual_rate: float
    principal: float
    tenure_years: int
    emi: float
    total_payment: float
    total_interest: float
    processing_fee: float
    year_wise: list[EMIBreakdown] = Field(default_factory=list)


class BankComparisonItem(BaseModel):
    bank: str
    bank_full_name: str
    annual_rate: float
    emi: float
    total_payment: float
    total_interest: float
    processing_fee: float


class BankComparisonResponse(BaseModel):
    principal: float
    tenure_years: int
    banks: list[BankComparisonItem]
    cheapest_bank: str
    savings_vs_costliest: float   # total interest difference in rupees
