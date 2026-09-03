import type { Amenity } from '@/types'

interface Props {
  amenities: Amenity[]
}

const CATEGORY_META: Record<string, { label: string; emoji: string; order: number }> = {
  lifestyle:      { label: 'Lifestyle',         emoji: '🏊',  order: 1 },
  security:       { label: 'Security',           emoji: '🔒',  order: 2 },
  basic:          { label: 'Basic Facilities',   emoji: '🏠',  order: 3 },
  sustainability: { label: 'Sustainability',     emoji: '🌿',  order: 4 },
  connectivity:   { label: 'Connectivity',       emoji: '🚇',  order: 5 },
}

export default function AmenitiesGrid({ amenities }: Props) {
  if (!amenities.length) return (
    <p className="text-slate-500 text-sm text-center py-12">No amenity data available.</p>
  )

  // Group by category
  const grouped: Record<string, Amenity[]> = {}
  for (const a of amenities) {
    const cat = a.category ?? 'basic'
    if (!grouped[cat]) grouped[cat] = []
    grouped[cat].push(a)
  }

  const sortedCategories = Object.keys(grouped).sort(
    (a, b) => (CATEGORY_META[a]?.order ?? 99) - (CATEGORY_META[b]?.order ?? 99)
  )

  return (
    <div className="max-w-3xl space-y-6">
      {sortedCategories.map(cat => {
        const meta = CATEGORY_META[cat] ?? { label: cat, emoji: '✦', order: 99 }
        return (
          <div key={cat}>
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-700 mb-3">
              <span>{meta.emoji}</span>
              {meta.label}
              <span className="text-xs font-normal text-slate-400">({grouped[cat].length})</span>
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {grouped[cat].map(a => (
                <div key={a.id}
                  className="flex items-center gap-2.5 bg-white border border-slate-200 rounded-xl px-3 py-2.5">
                  <div className="w-1.5 h-1.5 rounded-full bg-green-400 shrink-0" />
                  <span className="text-sm text-slate-700">{a.name}</span>
                </div>
              ))}
            </div>
          </div>
        )
      })}
    </div>
  )
}
