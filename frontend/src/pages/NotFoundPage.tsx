import { Link } from 'react-router-dom'

export default function NotFoundPage() {
  return (
    <div className="h-full flex items-center justify-center text-center px-6">
      <div>
        <p className="text-6xl font-bold text-slate-200 mb-4">404</p>
        <p className="text-slate-600 font-medium mb-1">Page not found</p>
        <p className="text-sm text-slate-400 mb-6">
          The page you're looking for doesn't exist.
        </p>
        <Link to="/chat"
          className="inline-flex items-center gap-2 px-4 py-2 bg-brand-800 text-white
                     text-sm font-medium rounded-xl hover:bg-brand-700 transition-colors">
          ← Back to Chat
        </Link>
      </div>
    </div>
  )
}
