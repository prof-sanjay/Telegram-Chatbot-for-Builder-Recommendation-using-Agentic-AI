import { useState } from 'react'
import type { Unit } from '@/types'
import { formatPrice, formatArea, cn } from '@/lib/utils'

interface Props {
  units: Unit[]
}

type SortKey = 'unit_type' | 'super_built_up_area_sqft' | 'total_price' | 'price_per_sqft'

export default function UnitTable({ units }: Props) {
  const [filterBed, setFilterBed] = useState<number | null>(null)
  const [sortKey, setSortKey] = useState<SortKey>('total_price')
  const [sortAsc, setSortAsc] = useState(true)

  const bedOptions = [...new Set(units.map(u => u.bedrooms).filter(Boolean))].sort() as number[]

  const filtered = units
    .filter(u => filterBed == null || u.bedrooms === filterBed)
    .sort((a, b) => {
      const va = (a[sortKey] ?? 0) as number | string
      const vb = (b[sortKey] ?? 0) as number | string
      if (typeof va === 'string') return sortAsc ? va.localeCompare(vb as string) : (vb as string).localeCompare(va)
      return sortAsc ? (va as number) - (vb as number) : (vb as number) - (va as number)
    })

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) setFilterBed(filterBed); setSortAsc(prev => sortKey === key ? !prev : true)
    setSortKey(key)
  }

  const th = (key: SortKey, label: string) => (
    <th
      className="text-left px-4 py-2.5 font-semibold text-slate-600 text-xs cursor-pointer hover:text-slate-900 select-none"
      onClick={() => toggleSort(key)}
    >
      {label} {sortKey === key ? (sortAsc ? '↑' : '↓') : ''}
    </th>
  )

  if (units.length === 0) return (
    <p className="text-slate-500 text-sm text-center py-12">No unit data available yet.</p>
  )

  return (
    <div className="space-y-4 max-w-4xl">
      {/* Bedroom filter */}
      {bedOptions.length > 1 && (
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-500 font-medium">Filter:</span>
          <button
            onClick={() => setFilterBed(null)}
            className={cn('px-3 py-1 text-xs font-semibold rounded-full border transition-colors',
              filterBed == null ? 'bg-brand-800 text-white border-brand-800' : 'border-slate-200 text-slate-600 hover:border-blue-400')}
          >All</button>
          {bedOptions.map(b => (
            <button key={b} onClick={() => setFilterBed(b === filterBed ? null : b)}
              className={cn('px-3 py-1 text-xs font-semibold rounded-full border transition-colors',
                filterBed === b ? 'bg-brand-800 text-white border-brand-800' : 'border-slate-200 text-slate-600 hover:border-blue-400')}>
              {b}BHK
            </button>
          ))}
        </div>
      )}

      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between">
          <p className="text-sm font-semibold text-slate-800">
            {filtered.length} unit{filtered.length !== 1 ? 's' : ''}
          </p>
          <p className="text-xs text-slate-400">Click column headers to sort</p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr>
                {th('unit_type',              'Type')}
                {th('super_built_up_area_sqft','SBA (sq.ft)')}
                <th className="text-left px-4 py-2.5 text-xs font-semibold text-slate-600">Carpet</th>
                {th('total_price',            'Total Price')}
                {th('price_per_sqft',         '₹/sq.ft')}
                <th className="text-left px-4 py-2.5 text-xs font-semibold text-slate-600">Facing</th>
                <th className="text-left px-4 py-2.5 text-xs font-semibold text-slate-600">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map(u => (
                <tr key={u.id} className="hover:bg-slate-50 transition-colors">
                  <td className="px-4 py-3 font-semibold text-slate-900">{u.unit_type ?? '—'}</td>
                  <td className="px-4 py-3 text-slate-600">{u.super_built_up_area_sqft ? formatArea(u.super_built_up_area_sqft) : '—'}</td>
                  <td className="px-4 py-3 text-slate-500">{u.carpet_area_sqft ? formatArea(u.carpet_area_sqft) : '—'}</td>
                  <td className="px-4 py-3 font-bold text-brand-800">{formatPrice(u.total_price)}</td>
                  <td className="px-4 py-3 text-slate-600">
                    {u.price_per_sqft ? `₹${u.price_per_sqft.toLocaleString('en-IN')}` : '—'}
                  </td>
                  <td className="px-4 py-3 text-slate-500 capitalize">{u.facing ?? '—'}</td>
                  <td className="px-4 py-3">
                    <span className={cn('text-xs font-medium px-2 py-0.5 rounded-full',
                      u.is_available ? 'bg-green-100 text-green-700' : 'bg-slate-100 text-slate-500')}>
                      {u.is_available ? 'Available' : 'Sold'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
