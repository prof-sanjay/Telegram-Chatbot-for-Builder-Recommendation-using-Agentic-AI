import { useEffect, useRef } from 'react'
import { Trash2 } from 'lucide-react'
import type { ChatMessage } from '@/types'
import MessageBubble from './MessageBubble'
import ChatInput from './ChatInput'
import SuggestedQueries from './SuggestedQueries'

interface Props {
  messages: ChatMessage[]
  isConnected: boolean
  isStreaming: boolean
  onSend: (query: string) => void
  onClear: () => void
}

export default function ChatWindow({
  messages,
  isConnected,
  isStreaming,
  onSend,
  onClear,
}: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)
  const empty = messages.length === 0

  // Auto-scroll to bottom on new messages / tokens
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 bg-white shrink-0">
        <div>
          <h1 className="font-semibold text-slate-900">Property Assistant</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Powered by Claude · Brigade &amp; Prestige data
          </p>
        </div>
        <div className="flex items-center gap-3">
          {messages.length > 0 && (
            <button
              onClick={onClear}
              title="Clear chat"
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-6 py-6 space-y-5">
        {empty ? (
          <div className="flex flex-col items-center justify-center h-full gap-8 text-center">
            <div>
              <div className="w-16 h-16 rounded-2xl bg-brand-800 text-white flex items-center justify-center text-2xl mx-auto mb-4">
                🏠
              </div>
              <h2 className="text-xl font-semibold text-slate-800 mb-2">
                What are you looking for?
              </h2>
              <p className="text-sm text-slate-500 max-w-sm">
                Search properties, compare projects, or get market insights — just ask in plain English.
              </p>
            </div>
            <SuggestedQueries onSelect={onSend} />
          </div>
        ) : (
          <>
            {messages.map(msg => (
              <MessageBubble key={msg.id} message={msg} />
            ))}
            <div ref={bottomRef} />
          </>
        )}
      </div>

      {/* Input */}
      <div className="px-6 py-4 border-t border-slate-200 bg-white shrink-0">
        <ChatInput onSend={onSend} disabled={isStreaming || !isConnected} />
        <p className="text-center text-xs text-slate-400 mt-2">
          Press <kbd className="font-mono bg-slate-100 px-1 rounded">Enter</kbd> to send ·{' '}
          <kbd className="font-mono bg-slate-100 px-1 rounded">Shift+Enter</kbd> for new line
        </p>
      </div>
    </div>
  )
}
