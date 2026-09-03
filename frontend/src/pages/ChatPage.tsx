import { useEffect, useRef } from 'react'
import { useLocation } from 'react-router-dom'
import { useChat } from '@/hooks/useChat'
import ChatWindow from '@/components/chat/ChatWindow'

/**
 * ChatPage also accepts a pre-filled query via navigation state:
 *   navigate('/chat', { state: { initialQuery: 'Tell me about Brigade Cornerstone' } })
 *
 * The PropertyDetailPage "Chat about this project" button uses this.
 * We wait until the WebSocket is connected before sending the pre-fill.
 */
export default function ChatPage() {
  const { messages, isConnected, isStreaming, sendMessage, clearMessages } = useChat()
  const location = useLocation()
  const preFillSent = useRef(false)

  useEffect(() => {
    const initialQuery = (location.state as { initialQuery?: string } | null)?.initialQuery
    if (!initialQuery || preFillSent.current) return

    preFillSent.current = true
    const t = setTimeout(() => sendMessage(initialQuery), 400)
    return () => clearTimeout(t)
  }, [location.state, sendMessage])

  return (
    <div className="h-full">
      <ChatWindow
        messages={messages}
        isConnected={isConnected}
        isStreaming={isStreaming}
        onSend={sendMessage}
        onClear={clearMessages}
      />
    </div>
  )
}
