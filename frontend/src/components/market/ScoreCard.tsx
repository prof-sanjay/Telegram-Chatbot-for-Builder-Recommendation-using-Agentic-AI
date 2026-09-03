import type { MicroMarketScore } from '@/types'
import { scoreBarColor, scoreColor } from '@/lib/utils'

interface Props {
  score: MicroMarketScore
  rank: number
}

const DIMENSIONS: Array<{ key: keyof MicroMarketScore; label: string }> = [
  { key: 'demand_score',         label: 'Demand' },
  { key: 'infrastructure_score', label: 'Infrastructure' },
  { key: 'price_momentum',       label: 'Price Momentum' },
  { key: 'supply_score',         label: 'Supply' },
]

export default function ScoreCard({ score, rank }: Props) {
  const composite = score.composite_score

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5 hover:shadow-md transition-shadow">
      {/* Header */}
      <div className="flex items-start justify-between mb-4">
        <div>
          <div className="flex items-center gap-2 mb-0.5">
            <span className="text-xs font-bold text-white bg-brand-800 w-5 h-5 rounded-full flex items-center justify-center">
              {rank}
            </span>
            <h3 className="font-semibold text-slate-900">{score.micro_market}</h3>
          </div>
          <p className="text-xs text-slate-500">{score.city}</p>
        </div>
        <div className="text-right">
          <p className={`text-2xl font-bold ${scoreColor(composite)}`}>
            {composite.toFixed(1)}
          </p>
          <p className="text-xs text-slate-400">/ 10</p>
        </div>
      </div>

      {/* Score bars */}
      <div className="space-y-2.5">
        {DIMENSIONS.map(({ key, label }) => {
          const val = score[key] as number
          return (
            <div key={key}>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-slate-500">{label}</span>
                <span className="font-medium text-slate-700">{val.toFixed(1)}</span>
              </div>
              <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-700 ${scoreBarColor(val)}`}
                  style={{ width: `${(val / 10) * 100}%` }}
                />
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
