"""Home loan EMI calculator — formula-based, hardcoded bank rates.

  GET /api/loan/emi      — single bank EMI with full amortisation
  GET /api/loan/compare  — side-by-side comparison across all 6 banks
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.api.schemas.market import (
    BankComparisonItem,
    BankComparisonResponse,
    EMIBreakdown,
    LoanEMIResponse,
)

router = APIRouter(prefix="/loan", tags=["calculator"])

# Rates as of Q1 2025 — update for demo freshness
BANK_RATES: dict[str, dict] = {
    "bob":   {"name": "Bank of Baroda",        "rate": 8.40, "processing_fee_pct": 0.10},
    "sbi":   {"name": "State Bank of India",   "rate": 8.50, "processing_fee_pct": 0.35},
    "kotak": {"name": "Kotak Mahindra Bank",   "rate": 8.70, "processing_fee_pct": 0.50},
    "hdfc":  {"name": "HDFC Bank",             "rate": 8.75, "processing_fee_pct": 0.50},
    "icici": {"name": "ICICI Bank",            "rate": 8.75, "processing_fee_pct": 0.50},
    "axis":  {"name": "Axis Bank",             "rate": 8.75, "processing_fee_pct": 1.00},
}


def _emi_calc(principal: float, annual_rate: float, tenure_years: int) -> dict:
    r = annual_rate / 100 / 12
    n = tenure_years * 12
    emi = principal * r * (1 + r) ** n / ((1 + r) ** n - 1)
    return {
        "emi": emi,
        "total_payment": emi * n,
        "total_interest": emi * n - principal,
    }


def _amortise(principal: float, annual_rate: float, tenure_years: int, emi: float) -> list[EMIBreakdown]:
    r = annual_rate / 100 / 12
    balance = principal
    breakdown: list[EMIBreakdown] = []
    for year in range(1, tenure_years + 1):
        opening = balance
        y_interest = y_principal = 0.0
        for _ in range(12):
            m_interest   = balance * r
            m_principal  = emi - m_interest
            y_interest  += m_interest
            y_principal += m_principal
            balance     -= m_principal
            if balance < 0:
                balance = 0.0
        breakdown.append(EMIBreakdown(
            year=year,
            opening_balance=round(opening),
            total_paid=round(emi * 12),
            principal_paid=round(y_principal),
            interest_paid=round(y_interest),
            closing_balance=round(max(balance, 0)),
        ))
    return breakdown


@router.get("/emi", response_model=LoanEMIResponse)
async def calculate_emi(
    principal: float = Query(..., gt=0),
    tenure_years: int = Query(..., ge=1, le=30),
    bank: str = Query("sbi"),
) -> LoanEMIResponse:
    bank_key = bank.lower()
    if bank_key not in BANK_RATES:
        raise HTTPException(400, f"Unknown bank '{bank}'. Use: {', '.join(BANK_RATES)}")

    cfg = BANK_RATES[bank_key]
    calc = _emi_calc(principal, cfg["rate"], tenure_years)
    emi = calc["emi"]
    year_wise = _amortise(principal, cfg["rate"], tenure_years, emi)
    processing_fee = principal * cfg["processing_fee_pct"] / 100

    return LoanEMIResponse(
        bank=bank_key,
        bank_full_name=cfg["name"],
        annual_rate=cfg["rate"],
        principal=round(principal),
        tenure_years=tenure_years,
        emi=round(emi),
        total_payment=round(calc["total_payment"]),
        total_interest=round(calc["total_interest"]),
        processing_fee=round(processing_fee),
        year_wise=year_wise,
    )


@router.get("/compare", response_model=BankComparisonResponse)
async def compare_banks(
    principal: float = Query(..., gt=0),
    tenure_years: int = Query(..., ge=1, le=30),
) -> BankComparisonResponse:
    """Compare EMI and total cost across all 6 supported banks."""
    items: list[BankComparisonItem] = []
    for bank_key, cfg in BANK_RATES.items():
        calc = _emi_calc(principal, cfg["rate"], tenure_years)
        items.append(BankComparisonItem(
            bank=bank_key,
            bank_full_name=cfg["name"],
            annual_rate=cfg["rate"],
            emi=round(calc["emi"]),
            total_payment=round(calc["total_payment"]),
            total_interest=round(calc["total_interest"]),
            processing_fee=round(principal * cfg["processing_fee_pct"] / 100),
        ))

    items.sort(key=lambda x: x.total_interest)
    cheapest = items[0]
    costliest = items[-1]
    savings = round(costliest.total_interest - cheapest.total_interest)

    return BankComparisonResponse(
        principal=round(principal),
        tenure_years=tenure_years,
        banks=items,
        cheapest_bank=cheapest.bank_full_name,
        savings_vs_costliest=savings,
    )
