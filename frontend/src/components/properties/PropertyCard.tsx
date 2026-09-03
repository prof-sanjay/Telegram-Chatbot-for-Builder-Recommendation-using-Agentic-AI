import { Link } from 'react-router-dom'
import { MapPin, Shield, Calendar } from 'lucide-react'
import type { ProjectSummary } from '@/types'
import { cn, formatPriceRange, statusColor, statusLabel } from '@/lib/utils'

interface Props {
  project: ProjectSummary
}

export default function PropertyCard({ project }: Props) {
  return (
    <Link
      to={`/properties/${project.id}`}
      className="group block bg-white rounded-2xl border border-slate-200 overflow-hidden
                 hover:shadow-md hover:border-blue-300 transition-all duration-200"
    >
      {/* Image placeholder */}
      <div className="h-44 bg-gradient-to-br from-brand-800 to-brand-700 relative overflow-hidden">
        <div className="absolute inset-0 flex items-center justify-center opacity-20">
          <span className="text-7xl">🏗</span>
        </div>
        {/* Status badge */}
        <span
          className={cn(
            'absolute top-3 left-3 text-xs font-semibold px-2.5 py-1 rounded-full',
            statusColor(project.status)
          )}
        >
          {statusLabel(project.status)}
        </span>
        {/* Builder badge */}
        {project.builder && (
          <span className="absolute bottom-3 right-3 bg-black/50 text-white text-xs px-2 py-0.5 rounded-full backdrop-blur-sm">
            {project.builder.name}
          </span>
        )}
      </div>

      <div className="p-4">
        {/* Name */}
        <h3 className="font-semibold text-slate-900 text-base leading-snug group-hover:text-blue-700 transition-colors">
          {project.name}
        </h3>

        {/* Location */}
        <p className="flex items-center gap-1 text-xs text-slate-500 mt-1.5">
          <MapPin className="w-3 h-3 shrink-0" />
          {[project.locality, project.micro_market, project.city]
            .filter(Boolean)
            .slice(0, 2)
            .join(', ')}
        </p>

        {/* Price */}
        <p className="text-base font-bold text-brand-800 mt-3">
          {formatPriceRange(project.price_min, project.price_max)}
        </p>

        {/* Configurations */}
        {project.configurations.length > 0 && (
          <div className="flex flex-wrap gap-1 mt-2">
            {project.configurations.slice(0, 4).map(c => (
              <span
                key={c}
                className="text-xs bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full font-medium"
              >
                {c}
              </span>
            ))}
          </div>
        )}

        {/* Footer row */}
        <div className="flex items-center justify-between mt-3 pt-3 border-t border-slate-100">
          {project.possession_date ? (
            <span className="flex items-center gap-1 text-xs text-slate-500">
              <Calendar className="w-3 h-3" />
              {project.possession_date}
            </span>
          ) : (
            <span />
          )}
          {project.rera_number && (
            <span className="flex items-center gap-1 text-xs text-green-600 font-medium">
              <Shield className="w-3 h-3" />
              RERA
            </span>
          )}
        </div>
      </div>
    </Link>
  )
}
