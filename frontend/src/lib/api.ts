/**
 * Typed API client — covers all backend endpoints.
 * WS_BASE drives the WebSocket chat connection (ws:// or wss://).
 */

import type {
  AdCopyResponse,
  LoanEMIResponse,
  MarketScoresResponse,
  ProjectDetail,
  ProjectFilters,
  ProjectListResponse,
} from '@/types'
import type {
  BankComparisonResponse,
  BuilderStat,
  MarketSummary,
  PriceTrendSeries,
} from '@/types/market'

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? ''
export const WS_BASE =
  (import.meta.env.VITE_WS_URL as string | undefined) ??
  `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}`

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...init?.headers },
    ...init,
  })
  if (!res.ok) {
    const text = await res.text().catch(() => 'Unknown error')
    throw new Error(`${res.status} ${res.statusText}: ${text}`)
  }
  return res.json() as Promise<T>
}

// ── Projects ──────────────────────────────────────────────────────────────────

export function buildProjectsUrl(filters: ProjectFilters): string {
  const params = new URLSearchParams()
  if (filters.locality)   params.set('locality',     filters.locality)
  if (filters.bedrooms != null) params.set('bedrooms', String(filters.bedrooms))
  if (filters.price_max  != null) params.set('price_max',  String(filters.price_max))
  if (filters.price_min  != null) params.set('price_min',  String(filters.price_min))
  if (filters.status)     params.set('status',       filters.status)
  if (filters.builder_slug) params.set('builder_slug', filters.builder_slug)
  params.set('page',      String(filters.page      ?? 1))
  params.set('page_size', String(filters.page_size ?? 20))
  const qs = params.toString()
  return `/api/projects${qs ? `?${qs}` : ''}`
}

export const fetchProjects = (filters: ProjectFilters) =>
  apiFetch<ProjectListResponse>(buildProjectsUrl(filters))

export const fetchProject = (id: number) =>
  apiFetch<ProjectDetail>(`/api/projects/${id}`)

// ── Market ────────────────────────────────────────────────────────────────────

export const fetchMarketScores  = ()  => apiFetch<MarketScoresResponse>('/api/market/scores')
export const fetchMarketSummary = ()  => apiFetch<MarketSummary>('/api/market/summary')
export const fetchBuilderStats  = ()  => apiFetch<BuilderStat[]>('/api/market/builder-stats')
export const fetchPriceTrends   = (mm?: string) =>
  apiFetch<PriceTrendSeries[]>(`/api/market/price-trends${mm ? `?micro_market=${encodeURIComponent(mm)}` : ''}`)

// ── Loan calculator ───────────────────────────────────────────────────────────

export const fetchEMI = (principal: number, tenureYears: number, bank: string) =>
  apiFetch<LoanEMIResponse>(
    `/api/loan/emi?principal=${principal}&tenure_years=${tenureYears}&bank=${bank}`
  )

export const fetchBankComparison = (principal: number, tenureYears: number) =>
  apiFetch<BankComparisonResponse>(
    `/api/loan/compare?principal=${principal}&tenure_years=${tenureYears}`
  )

// ── Ad copy ───────────────────────────────────────────────────────────────────

export const generateAdCopy = (projectId: number) =>
  apiFetch<AdCopyResponse>('/api/ads/generate', {
    method: 'POST',
    body: JSON.stringify({ project_id: projectId }),
  })
