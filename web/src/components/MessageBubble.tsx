interface Props {
  role: string
  content: string
  /** Per-conversation reply number; shown on assistant replies only. */
  turn?: number
  excluded?: boolean
  /** Show a blinking cursor (reply still streaming). */
  live?: boolean
}

export default function MessageBubble({ role, content, turn, excluded, live }: Props) {
  const isUser = role === 'user'
  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} ${excluded ? 'opacity-50' : ''}`}>
      <div className={`max-w-[80%] ${isUser ? 'items-end' : 'items-start'} flex flex-col`}>
        {!isUser && (turn !== undefined || excluded) && (
          <div className="mb-1 text-xs text-neutral-500">
            {turn !== undefined && <span>[{turn}]</span>}
            {excluded && <span className="ml-1">(excluded)</span>}
          </div>
        )}
        <div
          className={`whitespace-pre-wrap break-words rounded-2xl px-4 py-2 text-sm ${
            isUser ? 'bg-neutral-900 text-white' : 'bg-neutral-100 text-neutral-900'
          }`}
        >
          {content}
          {live && <span className="animate-pulse">▍</span>}
        </div>
      </div>
    </div>
  )
}
