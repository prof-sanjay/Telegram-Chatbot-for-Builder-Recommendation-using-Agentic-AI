export default function TypingIndicator() {
  return (
    <div className="flex items-center gap-1 px-1 py-1">
      {[0, 1, 2].map(i => (
        <span
          key={i}
          className="w-2 h-2 rounded-full bg-slate-400 inline-block"
          style={{
            animation: `pulse 1.4s cubic-bezier(0.4,0,0.6,1) ${i * 0.2}s infinite`,
          }}
        />
      ))}
    </div>
  )
}
