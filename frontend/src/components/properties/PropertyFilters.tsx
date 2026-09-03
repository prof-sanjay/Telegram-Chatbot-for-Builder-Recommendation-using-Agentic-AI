import type { ProjectFilters } from '@/types'

interface Props {
  filters: ProjectFilters
  onChange: (f: Partial<ProjectFilters>) => void
}

const BEDROOMS = [1, 2, 3, 4, 5]
const STATUSES = [
  { value: '', label: 'All Status' },
  { value: 'pre_launch', label: 'Pre-Launch' },
  { value: 'under_construction', label: 'Under Construction' },
  { value: 'ready_to_move', label: 'Ready to Move' },
  { value: 'completed', label: 'Completed' },
]
const BUILDERS = [
  { value: '', label: 'All Builders' },
  { value: 'brigade', label: 'Brigade Group' },
  { value: 'prestige', label: 'Prestige Group' },
  { value: 'sobha', label: 'Sobha Limited' },
  { value: 'confident', label: 'Confident Group' },
  { value: 'provident', label: 'Provident Housing' },
]
const PRICE_MAX_OPTIONS = [
  { value: '', label: 'Any Budget' },
  { value: '5000000', label: 'Under ₹50 L' },
  { value: '10000000', label: 'Under ₹1 Cr' },
  { value: '15000000', label: 'Under ₹1.5 Cr' },
  { value: '20000000', label: 'Under ₹2 Cr' },
  { value: '30000000', label: 'Under ₹3 Cr' },
]

export default function PropertyFilters({ filters, onChange }: Props) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      {/* Location */}
      <input
        type="text"
        placeholder="Locality / Area"
        value={filters.locality ?? ''}
        onChange={e => onChange({ locality: e.target.value || undefined, page: 1 })}
        className="h-9 px-3 text-sm border border-slate-200 rounded-lg bg-white
                   focus:outline-none focus:border-blue-400 focus:ring-1 focus:ring-blue-100 w-40"
      />

      {/* BHK */}
      <div className="flex items-center gap-1">
        <span className="text-xs text-slate-500 font-medium mr-1">BHK:</span>
        {BEDROOMS.map(b => (
          <button
            key={b}
            onClick={() => onChange({ bedrooms: filters.bedrooms === b ? undefined : b, page: 1 })}
            className={`w-8 h-9 text-xs font-semibold rounded-lg border transition-colors
              ${filters.bedrooms === b
                ? 'bg-brand-800 text-white border-brand-800'
                : 'bg-white text-slate-600 border-slate-200 hover:border-blue-400'
              }`}
          >
            {b}
          </button>
        ))}
      </div>

      {/* Price */}
      <select
        value={filters.price_max != null ? String(filters.price_max) : ''}
        onChange={e => onChange({ price_max: e.target.value ? Number(e.target.value) : undefined, page: 1 })}
        className="h-9 px-3 text-sm border border-slate-200 rounded-lg bg-white
                   focus:outline-none focus:border-blue-400 cursor-pointer"
      >
        {PRICE_MAX_OPTIONS.map(o => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>

      {/* Status */}
      <select
        value={filters.status ?? ''}
        onChange={e => onChange({ status: e.target.value || undefined, page: 1 })}
        className="h-9 px-3 text-sm border border-slate-200 rounded-lg bg-white
                   focus:outline-none focus:border-blue-400 cursor-pointer"
      >
        {STATUSES.map(o => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>

      {/* Builder */}
      <select
        value={filters.builder_slug ?? ''}
        onChange={e => onChange({ builder_slug: e.target.value || undefined, page: 1 })}
        className="h-9 px-3 text-sm border border-slate-200 rounded-lg bg-white
                   focus:outline-none focus:border-blue-400 cursor-pointer"
      >
        {BUILDERS.map(o => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>

      {/* Clear */}
      {(filters.locality || filters.bedrooms || filters.price_max || filters.status || filters.builder_slug) && (
        <button
          onClick={() => onChange({ locality: undefined, bedrooms: undefined, price_max: undefined, status: undefined, builder_slug: undefined, page: 1 })}
          className="h-9 px-3 text-sm text-slate-500 hover:text-red-600 border border-slate-200 rounded-lg bg-white hover:border-red-300 transition-colors"
        >
          Clear
        </button>
      )}
    </div>
  )
}
