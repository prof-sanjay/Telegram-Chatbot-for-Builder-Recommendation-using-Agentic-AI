import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

/** shadcn/ui-style cn helper */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

/** Format rupees in Indian notation: 15000000 → ₹1.5 Cr */
export function formatPrice(amount: number | undefined | null): string {
  if (amount == null) return '—'
  if (amount >= 1_00_00_000) {
    const cr = amount / 1_00_00_000
    return `₹${cr % 1 === 0 ? cr.toFixed(0) : cr.toFixed(2)} Cr`
  }
  if (amount >= 1_00_000) {
    const l = amount / 1_00_000
    return `₹${l % 1 === 0 ? l.toFixed(0) : l.toFixed(1)} L`
  }
  return `₹${amount.toLocaleString('en-IN')}`
}

/** Format price range */
export function formatPriceRange(min?: number | null, max?: number | null): string {
  if (!min && !max) return 'Price on request'
  if (!min) return `Up to ${formatPrice(max)}`
  if (!max) return `From ${formatPrice(min)}`
  if (min === max) return formatPrice(min)
  return `${formatPrice(min)} – ${formatPrice(max)}`
}

/** Format area in sqft */
export function formatArea(sqft: number | undefined | null): string {
  if (sqft == null) return '—'
  return `${sqft.toLocaleString('en-IN')} sq.ft`
}

/** Normalise status string → display label */
export function statusLabel(status: string | undefined | null): string {
  const map: Record<string, string> = {
    pre_launch: 'Pre-Launch',
    under_construction: 'Under Construction',
    ready_to_move: 'Ready to Move',
    completed: 'Completed',
  }
  return status ? (map[status] ?? status.replace(/_/g, ' ')) : 'Ongoing'
}

/** Status → Tailwind badge colour classes */
export function statusColor(status: string | undefined | null): string {
  const map: Record<string, string> = {
    pre_launch: 'bg-purple-100 text-purple-700',
    under_construction: 'bg-amber-100 text-amber-700',
    ready_to_move: 'bg-green-100 text-green-700',
    completed: 'bg-blue-100 text-blue-700',
  }
  return map[status ?? ''] ?? 'bg-slate-100 text-slate-600'
}

/** Random UUID for message IDs */
export function uuid(): string {
  return crypto.randomUUID()
}

/** Score 0–10 → colour (red → amber → green) */
export function scoreColor(score: number): string {
  if (score >= 8) return 'text-green-600'
  if (score >= 6) return 'text-amber-600'
  return 'text-red-500'
}

export function scoreBarColor(score: number): string {
  if (score >= 8) return 'bg-green-500'
  if (score >= 6) return 'bg-amber-500'
  return 'bg-red-400'
}
