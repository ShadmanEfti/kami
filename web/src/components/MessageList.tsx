import { useEffect, useRef } from 'react'
import type { Message } from '../api'
import MessageBubble from './MessageBubble'

interface Props {
  messages: Message[]
  /** The user's message while it is being sent (not saved yet). */
  pendingUser: string | null
  /** The assistant reply as it streams in. */
  streamed: string
  streaming: boolean
  /** Turn pinned in the context panel, if any. */
  pinnedTurn: number | null
  onShowContext: (turn: number) => void
  onToggleExclude: (turn: number, exclude: boolean) => void
}

// Within this many px of the bottom counts as "following" the stream.
const NEAR_BOTTOM_PX = 80

// Mount with `key` set to the conversation so scroll-following resets on switch.
export default function MessageList({
  messages,
  pendingUser,
  streamed,
  streaming,
  pinnedTurn,
  onShowContext,
  onToggleExclude,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const followRef = useRef(true)

  function onScroll() {
    const el = containerRef.current
    if (!el) return
    followRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < NEAR_BOTTOM_PX
  }

  useEffect(() => {
    if (followRef.current) bottomRef.current?.scrollIntoView({ block: 'end' })
  }, [messages, pendingUser, streamed])

  return (
    <div ref={containerRef} onScroll={onScroll} className="flex-1 overflow-y-auto px-4 py-4">
      <div className="mx-auto flex max-w-3xl flex-col gap-4">
        {messages.map((m) => (
          <MessageBubble
            key={`${m.turn}-${m.role}`}
            role={m.role}
            content={m.content}
            turn={m.role === 'assistant' ? m.turn : undefined}
            excluded={m.excluded}
            pinned={m.role === 'assistant' && m.turn === pinnedTurn}
            onShowContext={m.role === 'assistant' ? () => onShowContext(m.turn) : undefined}
            onToggleExclude={
              m.role === 'assistant' ? () => onToggleExclude(m.turn, !m.excluded) : undefined
            }
          />
        ))}
        {pendingUser !== null && <MessageBubble role="user" content={pendingUser} />}
        {streaming && <MessageBubble role="assistant" content={streamed} live />}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
