import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { TrendingUp, RefreshCw, BarChart2, LineChart, Table2 } from 'lucide-react'
import { fetchMarketScores, fetchMarketSummary, fetchBuilderStats, fetchPriceTrends } from '@/lib/api'
import { formatPrice, cn } from '@/lib/utils'
import ScoreCard from '@/components/market/ScoreCard'
import MicroMarketBarChart from '@/components/market/MicroMarketBarChart'
import PriceTrendChart from '@/components/market/PriceTrendChart'
import BuilderActivityTable from '@/components/market/BuilderActivityTable'

type Tab = 'scores' | 'charts' | 'trends' | 'builders'

export default function MarketPage() {
  const [tab, setTab] = useState<Tab>('scores')

  const { data: scores,  isLoading: scoresLoading,  refetch } = useQuery({
    queryKey: ['market-scores'],  queryFn: fetchMarketScores,  staleTime: 5 * 60_000,
  })
  const { data: summary, isLoading: summaryLoading } = useQuery({
    queryKey: ['market-summary'], queryFn: fetchMarketSummary, staleTime: 5 * 60_000,
  })
  const { data: builders, isLoading: buildersLoading } = useQuery({
    queryKey: ['builder-stats'],  queryFn: fetchBuilderStats, staleTime: 5 * 60_000,
    enabled: tab === 'builders',
  })
  const { data: trends, isLoading: trendsLoading } = useQuery({
    queryKey: ['price-trends'],   queryFn: () => fetchPriceTrends(), staleTime: 5 * 60_000,
    enabled: tab === 'trends',
  })

  const TABS: Array<{key: Tab; label: string; icon: typeof BarChart2}> = [
    { key: 'scores',   label: 'Zone Scores',    icon: TrendingUp },
    { key: 'charts',   label: 'Comparison',     icon: BarChart2  },
    { key: 'trends',   label: 'Price Trends',   icon: LineChart  },
    { key: 'builders', label: 'Builders',       icon: Table2     },
  ]

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* Header + summary stats */}
      <div className="px-6 pt-4 pb-0 border-b border-slate-200 bg-white shrink-0">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-5 h-5 text-brand-800" />
            <h1 className="font-semibold text-slate-900">Market Intelligence</h1>
            <span className="text-xs bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full font-medium">Bengaluru</span>
          </div>
          <button onClick={() => refetch()}
            className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-700
                       px-3 py-1.5 border border-slate-200 rounded-lg hover:border-slate-300 transition-colors">
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        </div>

        {/* KPI strip */}
        {!summaryLoading && summary && (
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 mb-4">
            {[
              { label: 'Total Projects',  value: summary.total_projects.toLocaleString() },
              { label: 'Active Projects', value: summary.active_projects.toLocaleString() },
              { label: 'Total Units',     value: summary.total_units.toLocaleString('en-IN') },
              { label: 'Avg ₹/sq.ft',    value: summary.avg_price_per_sqft ? `₹${summary.avg_price_per_sqft.toLocaleString('en-IN')}` : '—' },
              { label: 'Top Zone',        value: summary.top_micro_market.replace(' Bengaluru', '') },
            ].map(kpi => (
              <div key={kpi.label} className="bg-slate-50 rounded-xl px-3 py-2.5">
                <p className="text-xs text-slate-500">{kpi.label}</p>
                <p className="font-bold text-slate-900 text-sm mt-0.5">{kpi.value}</p>
              </div>
            ))}
          </div>
        )}

        {/* Tabs */}
        <div className="flex gap-0">
          {TABS.map(({ key, label, icon: Icon }) => (
            <button key={key} onClick={() => setTab(key)}
              className={cn(
                'flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors',
                tab === key
                  ? 'border-brand-800 text-brand-800'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              )}>
              <Icon className="w-3.5 h-3.5" />
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* Tab content */}
      <div className="flex-1 overflow-y-auto px-6 py-5">

        {/* ── Scores tab ── */}
        {tab === 'scores' && (
          <>
            {scoresLoading ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {[...Array(5)].map((_, i) => (
                  <div key={i} className="h-52 bg-white rounded-2xl border border-slate-200 animate-pulse" />
                ))}
              </div>
            ) : scores?.scores.length ? (
              <>
                <div className="mb-5 p-4 rounded-2xl bg-gradient-to-r from-brand-900 to-brand-700 text-white">
                  <p className="text-xs text-white/60 font-medium mb-1">🏆 Top Micro-Market</p>
                  <p className="text-xl font-bold">{scores.scores[0].micro_market}</p>
                  <p className="text-sm text-white/80 mt-0.5">
                    Composite score: {scores.scores[0].composite_score.toFixed(1)}/10 ·
                    Infrastructure: {scores.scores[0].infrastructure_score.toFixed(1)} ·
                    Demand: {scores.scores[0].demand_score.toFixed(1)}
                  </p>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                  {scores.scores.map((s, i) => (
                    <ScoreCard key={s.micro_market} score={s} rank={i + 1} />
                  ))}
                </div>
              </>
            ) : (
              <EmptyState message="No scores yet" hint="Run make seed to populate demo data" />
            )}
          </>
        )}

        {/* ── Bar chart comparison tab ── */}
        {tab === 'charts' && (
          <div className="space-y-5 max-w-4xl">
            <div className="bg-white rounded-2xl border border-slate-200 p-5">
              <h2 className="text-sm font-semibold text-slate-800 mb-4">
                Micro-market dimension comparison
              </h2>
              {scoresLoading ? (
                <div className="h-64 animate-pulse bg-slate-100 rounded-xl" />
              ) : scores?.scores.length ? (
                <MicroMarketBarChart scores={scores.scores} />
              ) : (
                <EmptyState message="No data" />
              )}
            </div>

            {/* Avg price/sqft table */}
            {summary?.avg_price_per_sqft_by_market && (
              <div className="bg-white rounded-2xl border border-slate-200 p-5">
                <h2 className="text-sm font-semibold text-slate-800 mb-3">Avg price/sq.ft by zone</h2>
                <div className="space-y-2.5">
                  {Object.entries(summary.avg_price_per_sqft_by_market)
                    .sort(([,a],[,b]) => b - a)
                    .map(([mm, price]) => {
                      const max = Math.max(...Object.values(summary.avg_price_per_sqft_by_market))
                      return (
                        <div key={mm}>
                          <div className="flex justify-between text-sm mb-1">
                            <span className="text-slate-600">{mm}</span>
                            <span className="font-semibold text-slate-900">₹{price.toLocaleString('en-IN')}/sq.ft</span>
                          </div>
                          <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                            <div className="h-full bg-brand-800 rounded-full"
                              style={{ width: `${(price / max) * 100}%` }} />
                          </div>
                        </div>
                      )
                    })}
                </div>
              </div>
            )}
          </div>
        )}

        {/* ── Price trends tab ── */}
        {tab === 'trends' && (
          <div className="max-w-4xl">
            <div className="bg-white rounded-2xl border border-slate-200 p-5">
              <h2 className="text-sm font-semibold text-slate-800 mb-4">
                Avg price/sq.ft — 6 month trend
              </h2>
              {trendsLoading ? (
                <div className="h-60 animate-pulse bg-slate-100 rounded-xl" />
              ) : (
                <PriceTrendChart series={trends ?? []} />
              )}
            </div>
          </div>
        )}

        {/* ── Builders tab ── */}
        {tab === 'builders' && (
          <div className="max-w-5xl">
            {buildersLoading ? (
              <div className="h-48 animate-pulse bg-white rounded-2xl border border-slate-200" />
            ) : (
              <BuilderActivityTable stats={builders ?? []} />
            )}
          </div>
        )}
      </div>
    </div>
  )
}

function EmptyState({ message, hint }: { message: string; hint?: string }) {
  return (
    <div className="flex flex-col items-center justify-center h-48 text-center">
      <p className="text-slate-500 font-medium">{message}</p>
      {hint && <p className="text-xs text-slate-400 mt-1 font-mono">{hint}</p>}
    </div>
  )
}
