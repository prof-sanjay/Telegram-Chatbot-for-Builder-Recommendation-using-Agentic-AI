import { useRef, useState, type KeyboardEvent } from 'react'
import { SendHorizontal, Mic } from 'lucide-react'
import { cn } from '@/lib/utils'

interface Props {
  onSend: (query: string) => void
  disabled?: boolean
  placeholder?: string
}

export default function ChatInput({ onSend, disabled, placeholder }: Props) {
  const [value, setValue] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const submit = () => {
    const trimmed = value.trim()
    if (!trimmed || disabled) return
    onSend(trimmed)
    setValue('')
    // Reset textarea height
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }
  }

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }

  const handleInput = () => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`
  }

  return (
    <div className="relative flex items-end gap-2 bg-white border border-slate-200 rounded-2xl px-4 py-3 shadow-sm
                    focus-within:border-blue-400 focus-within:ring-2 focus-within:ring-blue-100 transition-all">
      <textarea
        ref={textareaRef}
        rows={1}
        value={value}
        onChange={e => { setValue(e.target.value); handleInput() }}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        placeholder={placeholder ?? 'Ask anything about Bengaluru properties…'}
        className="flex-1 resize-none bg-transparent text-sm text-slate-800 placeholder-slate-400
                   outline-none leading-relaxed max-h-36 py-0.5"
      />
      <button
        onClick={submit}
        disabled={disabled || !value.trim()}
        aria-label="Send message"
        className={cn(
          'w-8 h-8 rounded-xl flex items-center justify-center shrink-0 transition-colors mb-0.5',
          value.trim() && !disabled
            ? 'bg-brand-800 text-white hover:bg-brand-700'
            : 'bg-slate-100 text-slate-400 cursor-not-allowed'
        )}
      >
        <SendHorizontal className="w-4 h-4" />
      </button>
    </div>
  )
}
