import type { Memory } from '../api'
import MemoryRow from './MemoryRow'

interface Props {
  memories: Memory[]
  /** Show the "This chat" group (a conversation is open). */
  showChat: boolean
  onForget: (ref: string) => Promise<unknown>
}

function Group({
  title,
  items,
  onForget,
}: {
  title: string
  items: Memory[]
  onForget: (ref: string) => Promise<unknown>
}) {
  return (
    <section className="border-t border-neutral-200 px-4 py-3">
      <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-neutral-600">
        {title} <span className="font-normal text-neutral-400">({items.length})</span>
      </h3>
      {items.length === 0 ? (
        <p className="text-xs text-neutral-500">None.</p>
      ) : (
        <ul className="space-y-1">
          {items.map((m) => (
            <MemoryRow key={m.ref} memory={m} onForget={onForget} />
          ))}
        </ul>
      )}
    </section>
  )
}

export default function MemoryList({ memories, showChat, onForget }: Props) {
  return (
    <>
      <Group
        title="Global"
        items={memories.filter((m) => m.scope === 'global')}
        onForget={onForget}
      />
      {showChat && (
        <Group
          title="This chat"
          items={memories.filter((m) => m.scope === 'conversation')}
          onForget={onForget}
        />
      )}
    </>
  )
}
