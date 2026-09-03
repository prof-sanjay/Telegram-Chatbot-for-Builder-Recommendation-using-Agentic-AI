import { NavLink } from 'react-router-dom'
import {
  MessageSquare,
  Building2,
  TrendingUp,
  Calculator,
  Home,
  Network,
} from 'lucide-react'
import { cn } from '@/lib/utils'

const NAV = [
  { to: '/chat',         icon: MessageSquare, label: 'AI Chat' },
  { to: '/properties',   icon: Building2,     label: 'Properties' },
  { to: '/market',       icon: TrendingUp,    label: 'Market Intel' },
  { to: '/calculator',   icon: Calculator,    label: 'Loan Calc' },
  { to: '/architecture', icon: Network,       label: 'Architecture' },
]

export default function Sidebar() {
  return (
    <aside className="w-60 flex flex-col bg-brand-900 text-white shrink-0 h-screen">
      {/* Logo */}
      <div className="flex items-center gap-2.5 px-5 py-5 border-b border-white/10">
        <div className="w-8 h-8 rounded-lg bg-gold-500 flex items-center justify-center shrink-0">
          <Home className="w-4 h-4 text-white" />
        </div>
        <div>
          <p className="font-semibold text-sm leading-tight">PropIntel</p>
          <p className="text-xs text-white/50 leading-tight">Bengaluru RE Intelligence</p>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-1">
        {NAV.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors',
                isActive
                  ? 'bg-white/15 text-white'
                  : 'text-white/60 hover:text-white hover:bg-white/10'
              )
            }
          >
            <Icon className="w-4 h-4 shrink-0" />
            {label}
          </NavLink>
        ))}
      </nav>

      {/* Footer */}
      <div className="px-5 py-4 border-t border-white/10 space-y-2">
        <div className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />
          <p className="text-xs text-white/40">Brigade · Prestige · Sobha</p>
        </div>
        <p className="text-xs text-white/25">Data updated daily via Playwright</p>
      </div>
    </aside>
  )
}
