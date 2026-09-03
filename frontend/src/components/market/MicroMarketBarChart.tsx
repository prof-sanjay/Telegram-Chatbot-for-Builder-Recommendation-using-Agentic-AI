import {
  BarChart, Bar, XAxis, YAxis, Tooltip, Legend,
  ResponsiveContainer, CartesianGrid,
} from 'recharts'
import type { MicroMarketScore } from '@/types'

interface Props {
  scores: MicroMarketScore[]
}

export default function MicroMarketBarChart({ scores }: Props) {
  const data = scores.map(s => ({
    name: s.micro_market.replace(' Bengaluru', ''),
    Demand:     +s.demand_score.toFixed(1),
    Infra:      +s.infrastructure_score.toFixed(1),
    Momentum:   +s.price_momentum.toFixed(1),
    Supply:     +s.supply_score.toFixed(1),
  }))

  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart data={data} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
        <XAxis dataKey="name" tick={{ fontSize: 11 }} />
        <YAxis domain={[0, 10]} tick={{ fontSize: 11 }} />
        <Tooltip
          contentStyle={{ fontSize: 12, borderRadius: 8, border: '1px solid #e2e8f0' }}
          formatter={(v: number) => [v.toFixed(1), '']}
        />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="Demand"   fill="#1e3a5f" radius={[3,3,0,0]} />
        <Bar dataKey="Infra"    fill="#f59e0b" radius={[3,3,0,0]} />
        <Bar dataKey="Momentum" fill="#10b981" radius={[3,3,0,0]} />
        <Bar dataKey="Supply"   fill="#8b5cf6" radius={[3,3,0,0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}
