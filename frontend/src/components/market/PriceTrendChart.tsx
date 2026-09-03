import {
  LineChart, Line, XAxis, YAxis, Tooltip, Legend,
  ResponsiveContainer, CartesianGrid,
} from 'recharts'
import type { PriceTrendSeries } from '@/types/market'

interface Props {
  series: PriceTrendSeries[]
}

// Distinct colors for up to 5 micro-markets
const COLORS = ['#1e3a5f', '#f59e0b', '#10b981', '#8b5cf6', '#ef4444']

export default function PriceTrendChart({ series }: Props) {
  if (!series.length) return (
    <div className="flex items-center justify-center h-48 text-slate-400 text-sm">
      No price history data yet — run the scraper or seed demo data.
    </div>
  )

  // Pivot: [{month, East: 8200, North: 9100, ...}]
  const months = series[0]?.points.map(p => p.month) ?? []
  const pivoted = months.map((month, i) => {
    const row: Record<string, string | number> = { month }
    for (const s of series) {
      row[s.micro_market.replace(' Bengaluru', '')] = s.points[i]?.avg_price_per_sqft ?? 0
    }
    return row
  })

  return (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={pivoted} margin={{ top: 4, right: 4, left: -10, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
        <XAxis dataKey="month" tick={{ fontSize: 11 }} />
        <YAxis
          tick={{ fontSize: 11 }}
          tickFormatter={v => `₹${Math.round(v / 1000)}k`}
          domain={['auto', 'auto']}
        />
        <Tooltip
          contentStyle={{ fontSize: 12, borderRadius: 8, border: '1px solid #e2e8f0' }}
          formatter={(v: number, name: string) => [`₹${v.toLocaleString('en-IN')}/sq.ft`, name]}
        />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        {series.map((s, i) => (
          <Line
            key={s.micro_market}
            type="monotone"
            dataKey={s.micro_market.replace(' Bengaluru', '')}
            stroke={COLORS[i % COLORS.length]}
            strokeWidth={2}
            dot={{ r: 3 }}
            activeDot={{ r: 5 }}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  )
}
