interface Props {
  onSelect: (query: string) => void
}

const SUGGESTIONS = [
  'Show me 3BHKs under ₹1.5 Cr in Whitefield',
  'Compare Brigade Cornerstone vs Prestige Park Grove',
  'What are the trending micro-markets in Bengaluru?',
  'Find ready-to-move villas in South Bengaluru',
  'Best projects near Electronic City under 1 Cr',
]

export default function SuggestedQueries({ onSelect }: Props) {
  return (
    <div className="max-w-2xl mx-auto w-full px-4">
      <p className="text-xs font-medium text-slate-400 mb-3 text-center uppercase tracking-wide">
        Try asking
      </p>
      <div className="flex flex-wrap justify-center gap-2">
        {SUGGESTIONS.map(s => (
          <button
            key={s}
            onClick={() => onSelect(s)}
            className="px-3 py-1.5 rounded-full border border-slate-200 text-sm text-slate-600
                       hover:border-blue-400 hover:text-blue-700 hover:bg-blue-50
                       transition-colors cursor-pointer"
          >
            {s}
          </button>
        ))}
      </div>
    </div>
  )
}
