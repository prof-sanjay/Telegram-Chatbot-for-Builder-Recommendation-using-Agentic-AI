import { useState } from 'react'
import { formatPrice } from '@/lib/utils'

export interface EMIFormValues {
  principal: number
  tenureYears: number
  bank: string
}

interface Props {
  onCalculate: (values: EMIFormValues) => void
  loading?: boolean
}

const BANKS = [
  { value: 'sbi',   label: 'SBI — 8.50%' },
  { value: 'bob',   label: 'Bank of Baroda — 8.40%' },
  { value: 'kotak', label: 'Kotak — 8.70%' },
  { value: 'hdfc',  label: 'HDFC — 8.75%' },
  { value: 'icici', label: 'ICICI — 8.75%' },
  { value: 'axis',  label: 'Axis — 8.75%' },
]

// Preset loan amounts in rupees
const PRESETS = [
  { label: '₹50 L', value: 5_000_000 },
  { label: '₹75 L', value: 7_500_000 },
  { label: '₹1 Cr', value: 10_000_000 },
  { label: '₹1.5 Cr', value: 15_000_000 },
  { label: '₹2 Cr', value: 20_000_000 },
]

export default function EMIForm({ onCalculate, loading }: Props) {
  const [principal, setPrincipal] = useState(10_000_000)
  const [tenure, setTenure] = useState(20)
  const [bank, setBank] = useState('sbi')

  const submit = () => onCalculate({ principal, tenureYears: tenure, bank })

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-5">
      <h2 className="font-semibold text-slate-900">Loan Details</h2>

      {/* Principal */}
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-2">
          Loan Amount — <span className="text-brand-800 font-bold">{formatPrice(principal)}</span>
        </label>
        {/* Quick presets */}
        <div className="flex flex-wrap gap-2 mb-3">
          {PRESETS.map(p => (
            <button
              key={p.value}
              onClick={() => setPrincipal(p.value)}
              className={`px-3 py-1 text-xs font-semibold rounded-full border transition-colors
                ${principal === p.value
                  ? 'bg-brand-800 text-white border-brand-800'
                  : 'bg-white text-slate-600 border-slate-200 hover:border-blue-400'
                }`}
            >
              {p.label}
            </button>
          ))}
        </div>
        <input
          type="range"
          min={1_000_000}
          max={50_000_000}
          step={500_000}
          value={principal}
          onChange={e => setPrincipal(Number(e.target.value))}
          className="w-full accent-brand-800"
        />
        <div className="flex justify-between text-xs text-slate-400 mt-1">
          <span>₹10 L</span><span>₹5 Cr</span>
        </div>
      </div>

      {/* Tenure */}
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-2">
          Tenure — <span className="text-brand-800 font-bold">{tenure} years</span>
        </label>
        <input
          type="range"
          min={5}
          max={30}
          step={1}
          value={tenure}
          onChange={e => setTenure(Number(e.target.value))}
          className="w-full accent-brand-800"
        />
        <div className="flex justify-between text-xs text-slate-400 mt-1">
          <span>5 yr</span><span>30 yr</span>
        </div>
      </div>

      {/* Bank */}
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-2">Bank</label>
        <div className="grid grid-cols-2 gap-2">
          {BANKS.map(b => (
            <button
              key={b.value}
              onClick={() => setBank(b.value)}
              className={`px-3 py-2 text-xs font-medium rounded-lg border text-left transition-colors
                ${bank === b.value
                  ? 'bg-brand-800 text-white border-brand-800'
                  : 'bg-white text-slate-600 border-slate-200 hover:border-blue-400'
                }`}
            >
              {b.label}
            </button>
          ))}
        </div>
      </div>

      <button
        onClick={submit}
        disabled={loading}
        className="w-full py-3 bg-brand-800 text-white font-semibold rounded-xl
                   hover:bg-brand-700 disabled:opacity-60 transition-colors"
      >
        {loading ? 'Calculating…' : 'Calculate EMI'}
      </button>
    </div>
  )
}
