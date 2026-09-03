import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useQuery, useMutation } from '@tanstack/react-query'
import {
  ArrowLeft, MapPin, Shield, Calendar, Building2,
  MessageSquare, Copy, Check, ExternalLink, Star,
} from 'lucide-react'
import { fetchProject, generateAdCopy } from '@/lib/api'
import { cn, formatPrice, formatPriceRange, formatArea, statusColor, statusLabel } from '@/lib/utils'
import UnitTable from '@/components/properties/UnitTable'
import AmenitiesGrid from '@/components/properties/AmenitiesGrid'

type Tab = 'overview' | 'units' | 'amenities' | 'marketing'

export default function PropertyDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [tab, setTab] = useState<Tab>('overview')
  const [copied, setCopied] = useState<string | null>(null)

  const { data: project, isLoading, isError } = useQuery({
    queryKey: ['project', id],
    queryFn: () => fetchProject(Number(id)),
    enabled: !!id,
  })

  const adMutation = useMutation({
    mutationFn: () => generateAdCopy(Number(id)),
  })

  const copyToClipboard = (text: string, key: string) => {
    navigator.clipboard.writeText(text)
    setCopied(key)
    setTimeout(() => setCopied(null), 2000)
  }

  if (isLoading) return (
    <div className="h-full flex items-center justify-center">
      <div className="text-center space-y-3">
        <div className="w-12 h-12 border-4 border-brand-800 border-t-transparent rounded-full animate-spin mx-auto" />
        <p className="text-sm text-slate-500">Loading project…</p>
      </div>
    </div>
  )

  if (isError || !project) return (
    <div className="h-full flex items-center justify-center text-center">
      <div>
        <p className="text-slate-500 font-medium">Project not found</p>
        <button onClick={() => navigate('/properties')}
          className="mt-3 text-sm text-blue-600 hover:underline">
          ← Back to listings
        </button>
      </div>
    </div>
  )

  const unitPrices = project.units.map(u => u.total_price).filter(Boolean) as number[]
  const configs = [...new Set(project.units.map(u => u.unit_type).filter(Boolean))] as string[]

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* Hero */}
      <div className="bg-brand-900 text-white shrink-0">
        <div className="px-6 py-3 border-b border-white/10">
          <button onClick={() => navigate('/properties')}
            className="flex items-center gap-1.5 text-xs text-white/60 hover:text-white transition-colors">
            <ArrowLeft className="w-3.5 h-3.5" />
            All Properties
          </button>
        </div>
        <div className="px-6 py-5">
          <div className="flex items-start justify-between gap-4 flex-wrap">
            <div>
              {/* Builder */}
              <p className="text-xs text-gold-400 font-semibold uppercase tracking-wide mb-1">
                {project.builder?.name}
              </p>
              <h1 className="text-2xl font-bold">{project.name}</h1>
              <p className="flex items-center gap-1.5 text-sm text-white/70 mt-1.5">
                <MapPin className="w-3.5 h-3.5 shrink-0" />
                {[project.locality, project.micro_market, project.city].filter(Boolean).join(' · ')}
              </p>
            </div>
            <div className="text-right shrink-0">
              <p className="text-2xl font-bold text-gold-400">
                {formatPriceRange(unitPrices.length ? Math.min(...unitPrices) : undefined,
                                  unitPrices.length ? Math.max(...unitPrices) : undefined)}
              </p>
              <span className={cn('text-xs font-semibold px-2.5 py-1 rounded-full mt-1 inline-block',
                statusColor(project.status))}>
                {statusLabel(project.status)}
              </span>
            </div>
          </div>

          {/* Quick facts row */}
          <div className="flex flex-wrap gap-4 mt-4 text-sm">
            {configs.length > 0 && (
              <span className="flex items-center gap-1.5 text-white/80">
                <Building2 className="w-3.5 h-3.5 text-gold-400" />
                {configs.join(', ')}
              </span>
            )}
            {project.possession_date && (
              <span className="flex items-center gap-1.5 text-white/80">
                <Calendar className="w-3.5 h-3.5 text-gold-400" />
                {project.possession_date}
              </span>
            )}
            {project.rera_number && (
              <span className="flex items-center gap-1.5 text-green-400">
                <Shield className="w-3.5 h-3.5" />
                RERA: {project.rera_number}
              </span>
            )}
            {project.builder?.reputation_score && (
              <span className="flex items-center gap-1.5 text-white/80">
                <Star className="w-3.5 h-3.5 text-gold-400 fill-gold-400" />
                Builder score: {project.builder.reputation_score}/10
              </span>
            )}
          </div>
        </div>

        {/* Tabs */}
        <div className="flex px-6 gap-0 border-t border-white/10">
          {(['overview', 'units', 'amenities', 'marketing'] as Tab[]).map(t => (
            <button key={t} onClick={() => setTab(t)}
              className={cn(
                'px-4 py-3 text-sm font-medium border-b-2 transition-colors capitalize',
                tab === t
                  ? 'border-gold-400 text-white'
                  : 'border-transparent text-white/50 hover:text-white/80'
              )}>
              {t === 'marketing' ? '📣 Ad Copy' : t.charAt(0).toUpperCase() + t.slice(1)}
            </button>
          ))}
        </div>
      </div>

      {/* Tab content */}
      <div className="flex-1 overflow-y-auto px-6 py-6">
        {/* ── Overview ── */}
        {tab === 'overview' && (
          <div className="max-w-4xl space-y-6">
            {project.description && (
              <div>
                <h2 className="text-sm font-semibold text-slate-700 mb-2">About this project</h2>
                <p className="text-slate-600 leading-relaxed">{project.description}</p>
              </div>
            )}

            {/* Key stats grid */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                { label: 'Total Units',    value: project.total_units?.toLocaleString('en-IN') ?? '—' },
                { label: 'Configurations', value: configs.length > 0 ? configs.join(', ') : '—' },
                { label: 'Project Type',   value: project.project_type?.replace(/_/g, ' ') ?? '—' },
                { label: 'Possession',     value: project.possession_date ?? '—' },
              ].map(stat => (
                <div key={stat.label} className="bg-white rounded-xl border border-slate-200 p-4">
                  <p className="text-xs text-slate-500 mb-1">{stat.label}</p>
                  <p className="font-semibold text-slate-900 capitalize">{stat.value}</p>
                </div>
              ))}
            </div>

            {/* Price breakdown (unit types) */}
            {project.units.length > 0 && (
              <div>
                <h2 className="text-sm font-semibold text-slate-700 mb-3">Price overview</h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                  {configs.map(config => {
                    const u = project.units.find(u => u.unit_type === config)
                    if (!u) return null
                    return (
                      <div key={config} className="bg-white rounded-xl border border-slate-200 p-4">
                        <p className="font-semibold text-slate-900">{config}</p>
                        <p className="text-xs text-slate-500 mt-0.5">
                          {formatArea(u.super_built_up_area_sqft)} SBA
                        </p>
                        <p className="text-base font-bold text-brand-800 mt-2">
                          {formatPrice(u.total_price)}
                        </p>
                        {u.price_per_sqft && (
                          <p className="text-xs text-slate-500">
                            ₹{u.price_per_sqft.toLocaleString('en-IN')}/sq.ft
                          </p>
                        )}
                      </div>
                    )
                  })}
                </div>
              </div>
            )}

            {/* CTAs */}
            <div className="flex flex-wrap gap-3 pt-2">
              <Link to={`/chat`}
                state={{ initialQuery: `Tell me about ${project.name} in ${project.locality}` }}
                className="flex items-center gap-2 px-4 py-2.5 bg-brand-800 text-white text-sm
                           font-medium rounded-xl hover:bg-brand-700 transition-colors">
                <MessageSquare className="w-4 h-4" />
                Chat about this project
              </Link>
              {project.website_url && (
                <a href={project.website_url} target="_blank" rel="noopener noreferrer"
                  className="flex items-center gap-2 px-4 py-2.5 border border-slate-200 text-slate-700
                             text-sm font-medium rounded-xl hover:border-blue-400 transition-colors">
                  <ExternalLink className="w-4 h-4" />
                  Official site
                </a>
              )}
            </div>
          </div>
        )}

        {/* ── Units ── */}
        {tab === 'units' && <UnitTable units={project.units} />}

        {/* ── Amenities ── */}
        {tab === 'amenities' && <AmenitiesGrid amenities={project.amenities} />}

        {/* ── Ad Copy Generator ── */}
        {tab === 'marketing' && (
          <div className="max-w-3xl space-y-5">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="font-semibold text-slate-900">Marketing Copy Generator</h2>
                <p className="text-sm text-slate-500 mt-0.5">
                  AI-generated copy for Instagram, Google Ads, WhatsApp, and listings.
                </p>
              </div>
              <button
                onClick={() => adMutation.mutate()}
                disabled={adMutation.isPending}
                className="px-4 py-2 bg-brand-800 text-white text-sm font-medium rounded-xl
                           hover:bg-brand-700 disabled:opacity-60 transition-colors">
                {adMutation.isPending ? 'Generating…' : '✨ Generate Copy'}
              </button>
            </div>

            {adMutation.isError && (
              <p className="text-sm text-red-600 bg-red-50 px-4 py-3 rounded-xl">
                Failed to generate copy. Check that ANTHROPIC_API_KEY is set.
              </p>
            )}

            {adMutation.data && (
              <div className="space-y-4">
                {[
                  { key: 'instagram_caption',    label: '📸 Instagram Caption',       value: adMutation.data.instagram_caption },
                  { key: 'google_ads_headline',  label: '🔍 Google Ads Headline',     value: adMutation.data.google_ads_headline },
                  { key: 'whatsapp_broadcast',   label: '💬 WhatsApp Broadcast',      value: adMutation.data.whatsapp_broadcast },
                  { key: 'property_listing_title', label: '🏠 Listing Title',         value: adMutation.data.property_listing_title },
                ].filter(i => i.value).map(item => (
                  <div key={item.key}
                    className="bg-white rounded-xl border border-slate-200 p-4">
                    <div className="flex items-center justify-between mb-2">
                      <p className="text-sm font-semibold text-slate-700">{item.label}</p>
                      <button
                        onClick={() => copyToClipboard(item.value!, item.key)}
                        className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-700 transition-colors">
                        {copied === item.key
                          ? <><Check className="w-3.5 h-3.5 text-green-500" /> Copied</>
                          : <><Copy className="w-3.5 h-3.5" /> Copy</>
                        }
                      </button>
                    </div>
                    <p className="text-sm text-slate-600 whitespace-pre-wrap leading-relaxed">
                      {item.value}
                    </p>
                  </div>
                ))}
              </div>
            )}

            {!adMutation.data && !adMutation.isPending && (
              <div className="flex items-center justify-center h-48 border-2 border-dashed border-slate-200 rounded-2xl text-center">
                <div>
                  <p className="text-3xl mb-2">✍️</p>
                  <p className="text-slate-500 text-sm font-medium">Click Generate to create copy</p>
                  <p className="text-xs text-slate-400 mt-1">Powered by Claude</p>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
