import type { BankComparisonResponse } from '@/types/market'
import { formatPrice } from '@/lib/utils'
import { Trophy } from 'lucide-react'

interface Props {
  data: BankComparisonResponse
}

export default function BankComparison({ data }: Props) {
  const sorted = data.banks  // already sorted cheapest→costliest from backend

  return (
    <div className="space-y-4">
      {/* Savings headline */}
      <div className="bg-green-50 border border-green-200 rounded-xl px-4 py-3 flex items-center gap-3">
        <Trophy className="w-5 h-5 text-green-600 shrink-0" />
        <p className="text-sm text-green-800">
          <span className="font-bold">{data.cheapest_bank}</span> saves you{' '}
          <span className="font-bold">{formatPrice(data.savings_vs_costliest)}</span> in total
          interest vs the costliest option over {data.tenure_years} years.
        </p>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200">
              <tr>
                {['Rank', 'Bank', 'Rate', 'Monthly EMI', 'Total Interest', 'Processing Fee', 'Total Cost'].map(h => (
                  <th key={h} className="text-left px-4 py-3 text-xs font-semibold text-slate-600">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {sorted.map((b, i) => (
                <tr key={b.bank}
                  className={i === 0 ? 'bg-green-50' : 'hover:bg-slate-50 transition-colors'}>
                  <td className="px-4 py-3">
                    {i === 0 ? (
                      <span className="text-xs font-bold text-green-700 bg-green-100 px-2 py-0.5 rounded-full">
                        Best
                      </span>
                    ) : (
                      <span className="text-xs text-slate-400">#{i + 1}</span>
                    )}
                  </td>
                  <td className="px-4 py-3 font-semibold text-slate-900">{b.bank_full_name}</td>
                  <td className="px-4 py-3 text-slate-700">{b.annual_rate}%</td>
                  <td className="px-4 py-3 font-bold text-brand-800">{formatPrice(b.emi)}</td>
                  <td className="px-4 py-3 text-amber-700">{formatPrice(b.total_interest)}</td>
                  <td className="px-4 py-3 text-slate-500">{formatPrice(b.processing_fee)}</td>
                  <td className="px-4 py-3 font-semibold text-slate-800">
                    {formatPrice(b.total_payment + b.processing_fee)}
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
