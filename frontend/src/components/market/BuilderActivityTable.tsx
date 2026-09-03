import type { BuilderStat } from '@/types/market'
import { Star } from 'lucide-react'
import { formatPrice } from '@/lib/utils'

interface Props {
  stats: BuilderStat[]
}

export default function BuilderActivityTable({ stats }: Props) {
  if (!stats.length) return (
    <p className="text-slate-400 text-sm text-center py-8">No builder data yet.</p>
  )

  return (
    <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b border-slate-200">
            <tr>
              {['Builder', 'Projects', 'Active', 'Ready', 'Total Units', 'Avg ₹/sq.ft', 'Rating'].map(h => (
                <th key={h} className="text-left px-4 py-3 text-xs font-semibold text-slate-600">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {stats.map(b => (
              <tr key={b.slug} className="hover:bg-slate-50 transition-colors">
                <td className="px-4 py-3">
                  <p className="font-semibold text-slate-900">{b.name}</p>
                </td>
                <td className="px-4 py-3 text-slate-700 font-medium">{b.project_count}</td>
                <td className="px-4 py-3">
                  <span className="text-xs font-semibold bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full">
                    {b.active_projects}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <span className="text-xs font-semibold bg-green-100 text-green-700 px-2 py-0.5 rounded-full">
                    {b.ready_projects}
                  </span>
                </td>
                <td className="px-4 py-3 text-slate-600">
                  {b.total_units_planned.toLocaleString('en-IN')}
                </td>
                <td className="px-4 py-3 text-slate-700 font-medium">
                  {b.avg_price_per_sqft
                    ? `₹${Math.round(b.avg_price_per_sqft).toLocaleString('en-IN')}`
                    : '—'}
                </td>
                <td className="px-4 py-3">
                  {b.reputation_score != null ? (
                    <span className="flex items-center gap-1 text-amber-600 font-semibold">
                      <Star className="w-3.5 h-3.5 fill-amber-400 text-amber-400" />
                      {b.reputation_score.toFixed(1)}
                    </span>
                  ) : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
