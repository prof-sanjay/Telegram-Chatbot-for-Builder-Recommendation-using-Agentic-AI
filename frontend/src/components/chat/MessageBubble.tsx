import ReactMarkdown from 'react-markdown'
import { Link } from 'react-router-dom'
import { ExternalLink } from 'lucide-react'
import type { ChatMessage } from '@/types'
import { cn } from '@/lib/utils'
import TypingIndicator from './TypingIndicator'

interface Props {
  message: ChatMessage
}

export default function MessageBubble({ message }: Props) {
  const isUser = message.role === 'user'
  const isEmpty = !message.content && message.isStreaming

  return (
    <div className={cn('flex gap-3 message-enter', isUser ? 'justify-end' : 'justify-start')}>
      {/* Avatar */}
      {!isUser && (
        <div className="w-8 h-8 rounded-full bg-brand-800 text-white flex items-center justify-center text-xs font-bold shrink-0 mt-1">
          AI
        </div>
      )}

      <div className={cn('max-w-[75%] space-y-2', isUser && 'items-end flex flex-col')}>
        {/* Bubble */}
        <div
          className={cn(
            'rounded-2xl px-4 py-3 text-sm leading-relaxed',
            isUser
              ? 'bg-brand-800 text-white rounded-tr-sm'
              : 'bg-white border border-slate-200 text-slate-800 rounded-tl-sm shadow-sm'
          )}
        >
          {isEmpty ? (
            <TypingIndicator />
          ) : isUser ? (
            <p>{message.content}</p>
          ) : (
            <div className={cn('prose-chat', message.isStreaming && 'cursor-blink')}>
              <ReactMarkdown>{message.content}</ReactMarkdown>
            </div>
          )}
        </div>

        {/* Source citations */}
        {!message.isStreaming && message.sources && message.sources.length > 0 && (
          <div className="flex flex-wrap gap-1.5 px-1">
            {message.sources.map(source => (
              <Link
                key={source.id ?? source.name}
                to={source.id ? `/properties/${source.id}` : '#'}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full
                           bg-blue-50 text-blue-700 text-xs font-medium border border-blue-200
                           hover:bg-blue-100 transition-colors"
              >
                <ExternalLink className="w-3 h-3" />
                {source.name}
              </Link>
            ))}
          </div>
        )}

        {/* Intent badge (debug info, subtle) */}
        {!message.isStreaming && message.intent && message.intent !== 'direct' && (
          <p className="text-xs text-slate-400 px-1">
            Intent: <span className="font-medium capitalize">{message.intent}</span>
          </p>
        )}
      </div>

      {/* User avatar */}
      {isUser && (
        <div className="w-8 h-8 rounded-full bg-gold-500 text-white flex items-center justify-center text-xs font-bold shrink-0 mt-1">
          U
        </div>
      )}
    </div>
  )
}
