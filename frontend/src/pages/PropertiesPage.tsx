import { useState } from 'react'
import { Building2, ChevronLeft, ChevronRight } from 'lucide-react'
import type { ProjectFilters } from '@/types'
import { useProjects } from '@/hooks/useProjects'
import PropertyCard from '@/components/properties/PropertyCard'
import PropertyFilters from '@/components/properties/PropertyFilters'

export default function PropertiesPage() {
  const [filters, setFilters] = useState<ProjectFilters>({ page: 1, page_size: 20 })
  const { data, isLoading, isError } = useProjects(filters)

  const updateFilters = (partial: Partial<ProjectFilters>) =>
    setFilters(prev => ({ ...prev, ...partial }))

  const totalPages = data ? Math.ceil(data.total / (filters.page_size ?? 20)) : 0

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* Header */}
      <div className="px-6 py-4 border-b border-slate-200 bg-white shrink-0">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Building2 className="w-5 h-5 text-brand-800" />
            <h1 className="font-semibold text-slate-900">Properties</h1>
            {data && (
              <span className="text-xs bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full font-medium">
                {data.total.toLocaleString()} listings
              </span>
            )}
          </div>
        </div>
        <PropertyFilters filters={filters} onChange={updateFilters} />
      </div>

      {/* Grid */}
      <div className="flex-1 overflow-y-auto px-6 py-5">
        {isLoading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {Array.from({ length: 8 }).map((_, i) => (
              <div key={i} className="bg-white rounded-2xl border border-slate-200 h-72 animate-pulse">
                <div className="h-44 bg-slate-100 rounded-t-2xl" />
                <div className="p-4 space-y-2">
                  <div className="h-4 bg-slate-100 rounded w-3/4" />
                  <div className="h-3 bg-slate-100 rounded w-1/2" />
                  <div className="h-5 bg-slate-100 rounded w-2/3 mt-3" />
                </div>
              </div>
            ))}
          </div>
        ) : isError ? (
          <div className="flex flex-col items-center justify-center h-64 text-center">
            <p className="text-slate-500 text-sm">Failed to load properties.</p>
            <p className="text-xs text-slate-400 mt-1">Make sure the backend is running.</p>
          </div>
        ) : data?.items.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-64 text-center">
            <Building2 className="w-12 h-12 text-slate-200 mb-3" />
            <p className="text-slate-500 font-medium">No properties match your filters</p>
            <p className="text-xs text-slate-400 mt-1">Try adjusting your search criteria</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {data?.items.map(project => (
              <PropertyCard key={project.id} project={project} />
            ))}
          </div>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-center gap-3 mt-8 pb-4">
            <button
              onClick={() => updateFilters({ page: (filters.page ?? 1) - 1 })}
              disabled={(filters.page ?? 1) <= 1}
              className="p-2 rounded-lg border border-slate-200 hover:border-blue-400 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="text-sm text-slate-600">
              Page {filters.page} of {totalPages}
            </span>
            <button
              onClick={() => updateFilters({ page: (filters.page ?? 1) + 1 })}
              disabled={(filters.page ?? 1) >= totalPages}
              className="p-2 rounded-lg border border-slate-200 hover:border-blue-400 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
