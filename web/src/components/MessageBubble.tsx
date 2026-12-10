interface Props {
  role: string
  content: string
  /** Per-conversation reply number; shown on assistant replies only. */
  turn?: number
  excluded?: boolean
  /** Show a blinking cursor (reply still streaming). */
  live?: boolean
  /** This reply's context is pinned in the context panel. */
  pinned?: boolean
  /** Pin this reply in the context panel (saved assistant replies only). */
  onShowContext?: () => void
  /** Exclude this reply (and its question) from future requests, or include it again. */
  onToggleExclude?: () => void
}

export default function MessageBubble({
  role,
  content,
  turn,
  excluded,
  live,
  pinned,
  onShowContext,
  onToggleExclude,
}: Props) {
  const isUser = role === 'user'
  return (
    <div className={`group flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div
        className={`max-w-[80%] ${isUser ? 'items-end' : 'items-start'} flex flex-col ${
          excluded ? 'opacity-50' : ''
        }`}
      >
        {!isUser && (turn !== undefined || excluded) && (
          <div className="mb-1 flex items-center gap-1 text-xs text-neutral-500">
            {turn !== undefined && <span>[{turn}]</span>}
            {excluded && <span>(excluded)</span>}
            {onShowContext && (
              <button
                onClick={onShowContext}
                aria-pressed={pinned}
                title="Show what the model saw for this reply"
                className={`ml-1 hidden rounded px-1.5 py-0.5 lg:inline ${
                  pinned
                    ? 'bg-amber-100 text-amber-800'
                    : 'opacity-0 hover:bg-neutral-100 focus:opacity-100 group-hover:opacity-100'
                }`}
              >
                context
              </button>
            )}
            {onToggleExclude && (
              <button
                onClick={onToggleExclude}
                title={
                  excluded
                    ? 'Send this turn to the model again from the next reply'
                    : 'Keep this turn out of the next replies'
                }
                className="rounded px-1.5 py-0.5 opacity-0 hover:bg-neutral-100 focus:opacity-100 group-hover:opacity-100"
              >
                {excluded ? 'include' : 'exclude'}
              </button>
            )}
          </div>
        )}
        <div
          className={`whitespace-pre-wrap break-words rounded-2xl px-4 py-2 text-sm ${
            isUser ? 'bg-neutral-900 text-white' : 'bg-neutral-100 text-neutral-900'
          } ${pinned ? 'ring-2 ring-amber-300' : ''}`}
        >
          {content}
          {live && <span className="animate-pulse">▍</span>}
        </div>
      </div>
    </div>
  )
}
