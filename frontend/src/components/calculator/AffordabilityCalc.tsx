import { useState } from 'react'
import { formatPrice } from '@/lib/utils'

// SBI base rate for affordability computation
const RATE = 8.50
const TENURE_YEARS = 20
const DOWN_PAYMENT_PCT = 0.20

function maxLoanFromEMI(emi: number): number {
  const r = RATE / 100 / 12
  const n = TENURE_YEARS * 12
  return (emi * ((1 + r) ** n - 1)) / (r * (1 + r) ** n)
}

export default function AffordabilityCalc() {
  const [income, setIncome] = useState(150_000)        // ₹ per month
  const [emiPct, setEmiPct] = useState(40)             // % of income allowed for EMI

  const maxEMI     = income * (emiPct / 100)
  const maxLoan    = maxLoanFromEMI(maxEMI)
  const maxProperty = maxLoan / (1 - DOWN_PAYMENT_PCT)
  const downPayment = maxProperty * DOWN_PAYMENT_PCT

  // What BHK in which zone can they afford?
  const ZONE_PRICES: Array<{zone: string; psqft: number; configs: string}> = [
    { zone: 'West Bengaluru',    psqft: 5500,  configs: '3BHK (1100 sqft)' },
    { zone: 'South Bengaluru',   psqft: 6800,  configs: '2–3BHK' },
    { zone: 'East Bengaluru',    psqft: 8200,  configs: '2BHK (1200 sqft)' },
    { zone: 'North Bengaluru',   psqft: 10000, configs: '2BHK (900 sqft)' },
    { zone: 'Central Bengaluru', psqft: 14000, configs: '1BHK studio' },
  ]
  const affordable = ZONE_PRICES.filter(z => z.psqft * 1200 <= maxProperty)

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-5">
      <h2 className="font-semibold text-slate-900">Affordability Check</h2>
      <p className="text-xs text-slate-500">
        Based on SBI rate ({RATE}%), {TENURE_YEARS}-year tenure, {DOWN_PAYMENT_PCT * 100}% down payment.
      </p>

      {/* Income slider */}
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-2">
          Monthly Income — <span className="text-brand-800 font-bold">{formatPrice(income)}/mo</span>
        </label>
        <input type="range" min={30_000} max={500_000} step={5_000} value={income}
          onChange={e => setIncome(Number(e.target.value))}
          className="w-full accent-brand-800" />
        <div className="flex justify-between text-xs text-slate-400 mt-1">
          <span>₹30k</span><span>₹5 L</span>
        </div>
      </div>

      {/* EMI % slider */}
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-2">
          EMI as % of income — <span className="text-brand-800 font-bold">{emiPct}%</span>
          <span className="text-slate-400 font-normal ml-1">(banks typically allow up to 50%)</span>
        </label>
        <input type="range" min={20} max={55} step={5} value={emiPct}
          onChange={e => setEmiPct(Number(e.target.value))}
          className="w-full accent-brand-800" />
        <div className="flex justify-between text-xs text-slate-400 mt-1">
          <span>20%</span><span>55%</span>
        </div>
      </div>

      {/* Result cards */}
      <div className="grid grid-cols-2 gap-3">
        {[
          { label: 'Max Monthly EMI',  value: formatPrice(maxEMI),      accent: false },
          { label: 'Max Loan Amount',  value: formatPrice(maxLoan),     accent: true  },
          { label: 'Down Payment',     value: formatPrice(downPayment), accent: false },
          { label: 'Max Property',     value: formatPrice(maxProperty), accent: true  },
        ].map(c => (
          <div key={c.label}
            className={`rounded-xl p-3 border ${c.accent ? 'bg-brand-800 border-brand-800 text-white' : 'bg-slate-50 border-slate-200'}`}>
            <p className={`text-xs mb-1 ${c.accent ? 'text-white/70' : 'text-slate-500'}`}>{c.label}</p>
            <p className={`font-bold text-base ${c.accent ? 'text-white' : 'text-slate-900'}`}>{c.value}</p>
          </div>
        ))}
      </div>

      {/* Affordable zones */}
      {affordable.length > 0 && (
        <div>
          <p className="text-xs font-semibold text-slate-700 mb-2">
            🏠 You can afford ~1200 sq.ft in:
          </p>
          <div className="space-y-1.5">
            {affordable.map(z => (
              <div key={z.zone} className="flex justify-between text-sm bg-green-50 rounded-lg px-3 py-2">
                <span className="text-green-800 font-medium">{z.zone}</span>
                <span className="text-green-600 text-xs">{z.configs} · ₹{z.psqft.toLocaleString()}/sqft</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
