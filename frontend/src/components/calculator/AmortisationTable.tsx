import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts'
import type { LoanEMIResponse } from '@/types'
import { formatPrice } from '@/lib/utils'

interface Props {
  data: LoanEMIResponse
}

export default function AmortisationTable({ data }: Props) {
  const chartData = data.year_wise.map(y => ({
    year: `Y${y.year}`,
    principal: Math.round(y.principal_paid),
    interest: Math.round(y.interest_paid),
    balance: Math.round(y.closing_balance),
  }))

  return (
    <div className="space-y-6">
      {/* Summary cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: 'Monthly EMI',     value: formatPrice(data.emi),            accent: true },
          { label: 'Total Payment',   value: formatPrice(data.total_payment),  accent: false },
          { label: 'Total Interest',  value: formatPrice(data.total_interest), accent: false },
          { label: 'Processing Fee',  value: formatPrice(data.processing_fee), accent: false },
        ].map(card => (
          <div
            key={card.label}
            className={`rounded-xl p-4 border ${card.accent ? 'bg-brand-800 border-brand-800 text-white' : 'bg-white border-slate-200'}`}
          >
            <p className={`text-xs font-medium mb-1 ${card.accent ? 'text-white/70' : 'text-slate-500'}`}>
              {card.label}
            </p>
            <p className={`text-lg font-bold ${card.accent ? 'text-white' : 'text-slate-900'}`}>
              {card.value}
            </p>
          </div>
        ))}
      </div>

      {/* Chart */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5">
        <h3 className="text-sm font-semibold text-slate-800 mb-4">Principal vs Interest over time</h3>
        <ResponsiveContainer width="100%" height={220}>
          <AreaChart data={chartData} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
            <defs>
              <linearGradient id="principal" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#1e3a5f" stopOpacity={0.8} />
                <stop offset="95%" stopColor="#1e3a5f" stopOpacity={0.1} />
              </linearGradient>
              <linearGradient id="interest" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.8} />
                <stop offset="95%" stopColor="#f59e0b" stopOpacity={0.1} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
            <XAxis dataKey="year" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} tickFormatter={v => `${Math.round(v / 100000)}L`} />
            <Tooltip
              formatter={(v: number, name: string) => [formatPrice(v), name]}
              contentStyle={{ fontSize: 12, borderRadius: 8 }}
            />
            <Area type="monotone" dataKey="principal" stroke="#1e3a5f" fill="url(#principal)" strokeWidth={2} name="Principal" />
            <Area type="monotone" dataKey="interest" stroke="#f59e0b" fill="url(#interest)" strokeWidth={2} name="Interest" />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* Year-wise table */}
      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-100">
          <h3 className="text-sm font-semibold text-slate-800">Year-wise breakdown</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50">
              <tr>
                {['Year', 'Opening Balance', 'Principal Paid', 'Interest Paid', 'Closing Balance'].map(h => (
                  <th key={h} className="text-left px-4 py-2.5 font-semibold text-slate-600">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.year_wise.map(row => (
                <tr key={row.year} className="hover:bg-slate-50 transition-colors">
                  <td className="px-4 py-2.5 font-medium text-slate-900">{row.year}</td>
                  <td className="px-4 py-2.5 text-slate-600">{formatPrice(row.opening_balance)}</td>
                  <td className="px-4 py-2.5 text-brand-800 font-medium">{formatPrice(row.principal_paid)}</td>
                  <td className="px-4 py-2.5 text-amber-600">{formatPrice(row.interest_paid)}</td>
                  <td className="px-4 py-2.5 text-slate-600">{formatPrice(row.closing_balance)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
