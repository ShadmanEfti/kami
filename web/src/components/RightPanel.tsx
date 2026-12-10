import { useState } from 'react'
import ContextPanel from './ContextPanel'
import MemoryPanel from './MemoryPanel'

type Tab = 'context' | 'memory'

interface Props {
  /** null when no saved conversation is open (nothing selected, or an unsent new chat). */
  conversationId: number | null
  pinnedTurn: number | null
  /** Bumped after each saved reply so a following context panel refetches. */
  version: number
  onUnpin: () => void
}

const TABS: { id: Tab; label: string }[] = [
  { id: 'context', label: 'Context' },
  { id: 'memory', label: 'Memory' },
]

/** Right column: Context | Memory tabs. Both stay mounted so switching tabs
 *  never loses an in-flight extraction or a half-typed memory. */
export default function RightPanel({ conversationId, pinnedTurn, version, onUnpin }: Props) {
  const [tab, setTab] = useState<Tab>('context')

  return (
    <aside className="hidden w-96 shrink-0 flex-col border-l border-neutral-200 lg:flex">
      <div role="tablist" className="flex border-b border-neutral-200">
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            id={`tab-${t.id}`}
            aria-selected={tab === t.id}
            aria-controls={`panel-${t.id}`}
            onClick={() => setTab(t.id)}
            className={`px-4 py-2 text-xs font-semibold uppercase tracking-wide ${
              tab === t.id
                ? 'border-b-2 border-neutral-900 text-neutral-900'
                : 'text-neutral-500 hover:text-neutral-800'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div
        role="tabpanel"
        id="panel-context"
        aria-labelledby="tab-context"
        hidden={tab !== 'context'}
        className="flex-1 overflow-y-auto"
      >
        <ContextPanel
          conversationId={conversationId}
          pinnedTurn={pinnedTurn}
          version={version}
          onUnpin={onUnpin}
        />
      </div>
      <div
        role="tabpanel"
        id="panel-memory"
        aria-labelledby="tab-memory"
        hidden={tab !== 'memory'}
        className="flex-1 overflow-y-auto"
      >
        {/* key: switching chats starts the memory tab fresh */}
        <MemoryPanel key={conversationId ?? 'none'} conversationId={conversationId} />
      </div>
    </aside>
  )
}
