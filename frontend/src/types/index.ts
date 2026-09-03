// ── Property types ─────────────────────────────────────────────────────────────

export interface Builder {
  id: number
  name: string
  slug: string
  logo_url?: string
  reputation_score?: number
}

export interface Unit {
  id: number
  unit_type?: string
  bedrooms?: number
  bathrooms?: number
  carpet_area_sqft?: number
  built_up_area_sqft?: number
  super_built_up_area_sqft?: number
  total_price?: number
  price_per_sqft?: number
  facing?: string
  is_available: boolean
  floor_plan_url?: string
}

export interface Amenity {
  id: number
  name: string
  category?: string
}

export interface ProjectSummary {
  id: number
  name: string
  slug: string
  city?: string
  locality?: string
  micro_market?: string
  status?: string
  project_type?: string
  possession_date?: string
  rera_number?: string
  website_url?: string
  builder?: Builder
  price_min?: number
  price_max?: number
  configurations: string[]
}

export interface ProjectDetail extends ProjectSummary {
  description?: string
  total_units?: number
  brochure_url?: string
  latitude?: number
  longitude?: number
  units: Unit[]
  amenities: Amenity[]
}

export interface ProjectListResponse {
  total: number
  page: number
  page_size: number
  items: ProjectSummary[]
}

// ── Chat types ─────────────────────────────────────────────────────────────────

export interface Source {
  id?: number
  name: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  intent?: string
  sources?: Source[]
  isStreaming?: boolean
  timestamp: Date
}

export interface ChatRequest {
  query: string
  conversation_id?: string
  history?: Array<{ role: string; content: string }>
}

export interface ChatResponse {
  response: string
  intent: string
  sources: Source[]
  conversation_id: string
}

// ── Market types ───────────────────────────────────────────────────────────────

export interface MicroMarketScore {
  city: string
  micro_market: string
  demand_score: number
  supply_score: number
  price_momentum: number
  infrastructure_score: number
  composite_score: number
  computed_at?: string
}

export interface MarketScoresResponse {
  city: string
  scores: MicroMarketScore[]
}

// ── Loan types ─────────────────────────────────────────────────────────────────

export interface EMIBreakdown {
  year: number
  opening_balance: number
  total_paid: number
  principal_paid: number
  interest_paid: number
  closing_balance: number
}

export interface LoanEMIResponse {
  bank: string
  bank_full_name: string
  annual_rate: number
  principal: number
  tenure_years: number
  emi: number
  total_payment: number
  total_interest: number
  processing_fee: number
  year_wise: EMIBreakdown[]
}

// ── Ad copy types ──────────────────────────────────────────────────────────────

export interface AdCopyResponse {
  project_id: number
  project_name: string
  instagram_caption?: string
  google_ads_headline?: string
  whatsapp_broadcast?: string
  property_listing_title?: string
}

// ── Filters ────────────────────────────────────────────────────────────────────

export interface ProjectFilters {
  locality?: string
  bedrooms?: number
  price_max?: number
  price_min?: number
  status?: string
  builder_slug?: string
  page?: number
  page_size?: number
}
