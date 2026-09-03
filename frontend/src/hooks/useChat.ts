/**
 * useChat — fetch-based SSE streaming chat hook.
 *
 * Replaces WebSocket with POST /api/chat/stream which streams SSE tokens.
 * More reliable through nginx proxies; no connection management needed.
 *
 * Message flow:
 *   sendMessage → POST /api/chat/stream
 *   event: token → appends content to streaming bubble
 *   event: done  → seals bubble with intent + sources
 */

import { useCallback, useRef, useState } from 'react'
import type { ChatMessage, Source } from '@/types'
import { uuid } from '@/lib/utils'

export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [isStreaming, setIsStreaming] = useState(false)

  const currentAssistantIdRef = useRef<string | null>(null)
  const conversationIdRef = useRef<string>(uuid())
  const messagesRef = useRef<ChatMessage[]>([])
  const abortRef = useRef<AbortController | null>(null)

  // Keep ref in sync for building history
  const updateMessages = useCallback((updater: (prev: ChatMessage[]) => ChatMessage[]) => {
    setMessages(prev => {
      const next = updater(prev)
      messagesRef.current = next
      return next
    })
  }, [])

  const sendMessage = useCallback(async (query: string) => {
    if (!query.trim() || isStreaming) return

    // Cancel any in-flight request
    abortRef.current?.abort()
    const abort = new AbortController()
    abortRef.current = abort

    const userMsg: ChatMessage = {
      id: uuid(),
      role: 'user',
      content: query.trim(),
      timestamp: new Date(),
    }

    const assistantId = uuid()
    currentAssistantIdRef.current = assistantId
    const assistantMsg: ChatMessage = {
      id: assistantId,
      role: 'assistant',
      content: '',
      isStreaming: true,
      timestamp: new Date(),
    }

    updateMessages(prev => [...prev, userMsg, assistantMsg])
    setIsStreaming(true)

    const history = messagesRef.current
      .filter(m => !m.isStreaming && m.content)
      .slice(-10)
      .map(m => ({ role: m.role, content: m.content }))

    try {
      const response = await fetch('/api/chat/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: query.trim(),
          conversation_id: conversationIdRef.current,
          history,
        }),
        signal: abort.signal,
      })

      if (!response.ok || !response.body) {
        throw new Error(`HTTP ${response.status}`)
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let eventName = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() ?? ''

        for (const line of lines) {
          if (line.startsWith('event: ')) {
            eventName = line.slice(7).trim()
          } else if (line.startsWith('data: ')) {
            const raw = line.slice(6)
            const aid = currentAssistantIdRef.current

            if (eventName === 'token' && aid) {
              const content = JSON.parse(raw) as string
              updateMessages(prev =>
                prev.map(m =>
                  m.id === aid ? { ...m, content: m.content + content } : m
                )
              )
            } else if (eventName === 'done' && aid) {
              const meta = JSON.parse(raw) as {
                intent?: string
                sources?: Source[]
              }
              updateMessages(prev =>
                prev.map(m =>
                  m.id === aid
                    ? {
                        ...m,
                        isStreaming: false,
                        intent: meta.intent,
                        sources: meta.sources ?? [],
                      }
                    : m
                )
              )
              setIsStreaming(false)
              currentAssistantIdRef.current = null
            }
            eventName = ''
          }
        }
      }
    } catch (err: unknown) {
      if (err instanceof Error && err.name === 'AbortError') return

      const aid = currentAssistantIdRef.current
      if (aid) {
        updateMessages(prev =>
          prev.map(m =>
            m.id === aid
              ? {
                  ...m,
                  isStreaming: false,
                  content: m.content || `Error: ${err instanceof Error ? err.message : 'Request failed'}`,
                }
              : m
          )
        )
      }
    } finally {
      setIsStreaming(false)
      currentAssistantIdRef.current = null
    }
  }, [isStreaming, updateMessages])

  const clearMessages = useCallback(() => {
    abortRef.current?.abort()
    updateMessages(() => [])
    conversationIdRef.current = uuid()
  }, [updateMessages])

  return {
    messages,
    isConnected: true,   // always "connected" — no WS needed
    isStreaming,
    sendMessage,
    clearMessages,
  }
}
