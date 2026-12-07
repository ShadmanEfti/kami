import type { ConversationSummary } from '../api'

interface Props {
  conversations: ConversationSummary[]
  activeId: number | null
  /** True while an unsent "New chat" is open (no row exists yet). */
  draft: boolean
  onSelect: (id: number) => void
  onNew: () => void
}

export default function Sidebar({ conversations, activeId, draft, onSelect, onNew }: Props) {
  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-neutral-200 bg-neutral-50">
      <div className="p-3">
        <button
          onClick={onNew}
          className={`w-full rounded-lg border px-3 py-2 text-sm font-medium ${
            draft
              ? 'border-neutral-900 bg-white'
              : 'border-neutral-300 bg-white hover:bg-neutral-100'
          }`}
        >
          + New chat
        </button>
      </div>
      <ul className="flex-1 space-y-1 overflow-y-auto px-2 pb-3">
        {conversations.map((c) => (
          <li key={c.id}>
            <button
              onClick={() => onSelect(c.id)}
              className={`w-full rounded-lg px-3 py-2 text-left text-sm ${
                c.id === activeId ? 'bg-neutral-200' : 'hover:bg-neutral-100'
              }`}
            >
              <div className="truncate">{c.preview ?? 'Empty chat'}</div>
              <div className="text-xs text-neutral-500">{c.message_count} messages</div>
            </button>
          </li>
        ))}
        {conversations.length === 0 && (
          <li className="px-3 py-2 text-sm text-neutral-500">No conversations yet.</li>
        )}
      </ul>
    </aside>
  )
}
