/** Additional TypeScript types for Phase 5 market and calculator features. */

export interface MarketSummary {
  total_projects: number
  active_projects: number
  micro_markets: number
  total_units: number
  avg_price_per_sqft?: number
  min_price?: number
  max_price?: number
  top_micro_market: string
  avg_price_per_sqft_by_market: Record<string, number>
}

export interface BuilderStat {
  name: string
  slug: string
  reputation_score?: number
  project_count: number
  total_units_planned: number
  active_projects: number
  ready_projects: number
  avg_price_per_sqft?: number
}

export interface PriceTrendPoint {
  month: string
  avg_price_per_sqft: number
}

export interface PriceTrendSeries {
  micro_market: string
  points: PriceTrendPoint[]
}

export interface BankComparisonItem {
  bank: string
  bank_full_name: string
  annual_rate: number
  emi: number
  total_payment: number
  total_interest: number
  processing_fee: number
}

export interface BankComparisonResponse {
  principal: number
  tenure_years: number
  banks: BankComparisonItem[]
  cheapest_bank: string
  savings_vs_costliest: number
}
