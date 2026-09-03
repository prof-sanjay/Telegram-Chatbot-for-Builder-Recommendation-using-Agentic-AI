import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Calculator, GitCompare } from 'lucide-react'
import { fetchEMI, fetchBankComparison } from '@/lib/api'
import { cn } from '@/lib/utils'
import EMIForm, { type EMIFormValues } from '@/components/calculator/EMIForm'
import AmortisationTable from '@/components/calculator/AmortisationTable'
import BankComparison from '@/components/calculator/BankComparison'
import AffordabilityCalc from '@/components/calculator/AffordabilityCalc'

type Tab = 'emi' | 'compare' | 'affordability'

export default function CalculatorPage() {
  const [tab, setTab]     = useState<Tab>('emi')
  const [params, setParams] = useState<EMIFormValues | null>(null)

  const emiQuery = useQuery({
    queryKey: ['emi', params],
    queryFn:  () => fetchEMI(params!.principal, params!.tenureYears, params!.bank),
    enabled:  params != null && tab === 'emi',
  })

  const compareQuery = useQuery({
    queryKey: ['bank-compare', params?.principal, params?.tenureYears],
    queryFn:  () => fetchBankComparison(params!.principal, params!.tenureYears),
    enabled:  params != null && tab === 'compare',
  })

  const TABS = [
    { key: 'emi'         as Tab, label: 'EMI Calculator',     icon: Calculator  },
    { key: 'compare'     as Tab, label: 'Compare All Banks',  icon: GitCompare  },
    { key: 'affordability' as Tab, label: 'Affordability',    icon: Calculator  },
  ]

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* Header */}
      <div className="px-6 pt-4 pb-0 border-b border-slate-200 bg-white shrink-0">
        <div className="flex items-center gap-2 mb-3">
          <Calculator className="w-5 h-5 text-brand-800" />
          <h1 className="font-semibold text-slate-900">Home Loan Calculator</h1>
          <span className="text-xs bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full">
            Rates Q1 2025
          </span>
        </div>
        <div className="flex gap-0">
          {TABS.map(({ key, label }) => (
            <button key={key} onClick={() => setTab(key)}
              className={cn(
                'px-4 py-2.5 text-sm font-medium border-b-2 transition-colors',
                tab === key
                  ? 'border-brand-800 text-brand-800'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              )}>
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-6 py-5">
        <div className="max-w-6xl mx-auto">

          {/* ── EMI tab ── */}
          {tab === 'emi' && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-1">
                <EMIForm onCalculate={setParams} loading={emiQuery.isLoading} />
              </div>
              <div className="lg:col-span-2">
                {!params ? (
                  <Placeholder label="Set loan details to calculate EMI" />
                ) : emiQuery.isLoading ? (
                  <SkeletonResults />
                ) : emiQuery.isError ? (
                  <ErrorMsg />
                ) : emiQuery.data ? (
                  <AmortisationTable data={emiQuery.data} />
                ) : null}
              </div>
            </div>
          )}

          {/* ── Compare tab ── */}
          {tab === 'compare' && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-1">
                <EMIForm onCalculate={setParams} loading={compareQuery.isLoading} />
              </div>
              <div className="lg:col-span-2">
                {!params ? (
                  <Placeholder label="Set amount and tenure, then compare banks" />
                ) : compareQuery.isLoading ? (
                  <SkeletonResults />
                ) : compareQuery.isError ? (
                  <ErrorMsg />
                ) : compareQuery.data ? (
                  <BankComparison data={compareQuery.data} />
                ) : null}
              </div>
            </div>
          )}

          {/* ── Affordability tab ── */}
          {tab === 'affordability' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <AffordabilityCalc />
              <div className="bg-white rounded-2xl border border-slate-200 p-6">
                <h2 className="font-semibold text-slate-900 mb-3">💡 Home buying tips</h2>
                <ul className="space-y-3 text-sm text-slate-600">
                  {[
                    'Keep your EMI below 40% of net monthly income — banks use gross but you need breathing room.',
                    'Aim for 20–30% down payment to reduce loan burden and avoid PMI-equivalents.',
                    'Check RERA registration before booking — non-RERA projects have no legal protection.',
                    'Compare total cost (EMI × tenure) not just monthly EMI — a lower rate saves lakhs over 20 years.',
                    'North Bengaluru (Hebbal/Bagalur) offers best appreciation potential with airport expansion.',
                    'East Bengaluru (Whitefield/Sarjapur) has highest rental yields due to IT park proximity.',
                  ].map((tip, i) => (
                    <li key={i} className="flex gap-2">
                      <span className="text-gold-500 font-bold shrink-0">{i + 1}.</span>
                      {tip}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

        </div>
      </div>
    </div>
  )
}

function Placeholder({ label }: { label: string }) {
  return (
    <div className="flex flex-col items-center justify-center h-64 border-2 border-dashed border-slate-200 rounded-2xl text-center">
      <Calculator className="w-10 h-10 text-slate-200 mb-3" />
      <p className="text-slate-400 text-sm">{label}</p>
    </div>
  )
}

function SkeletonResults() {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {[...Array(4)].map((_, i) => (
          <div key={i} className="h-20 bg-white rounded-xl border border-slate-200 animate-pulse" />
        ))}
      </div>
      <div className="h-60 bg-white rounded-2xl border border-slate-200 animate-pulse" />
    </div>
  )
}

function ErrorMsg() {
  return (
    <div className="flex items-center justify-center h-48 text-center">
      <p className="text-sm text-slate-500">Calculation failed. Check backend connectivity.</p>
    </div>
  )
}
