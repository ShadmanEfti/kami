import { useEffect, useState } from 'react'
import { ApiError, getContext, getTurnContext, type ContextView } from '../api'
import CollapsibleSection from './CollapsibleSection'
import ContextChanges from './ContextChanges'
import ContextHeader from './ContextHeader'
import SnapshotMessages from './SnapshotMessages'
import TruncatedText from './TruncatedText'

interface Props {
  /** null when no saved conversation is open (nothing selected, or an unsent new chat). */
  conversationId: number | null
  /** The turn to show; null follows the latest reply. */
  pinnedTurn: number | null
  /** Bumped after each saved reply so a following panel refetches. */
  version: number
  onUnpin: () => void
}

interface Result {
  key: string
  conversationId: number
  view?: ContextView
  error?: Error
}

function Notice({ children, tone = 'muted' }: { children: string; tone?: 'muted' | 'error' }) {
  return (
    <p
      role={tone === 'error' ? 'alert' : undefined}
      className={`m-4 rounded-md px-3 py-2 text-sm ${
        tone === 'error'
          ? 'border border-red-200 bg-red-50 text-red-700'
          : 'text-neutral-500'
      }`}
    >
      {children}
    </p>
  )
}

/** Read-only view of the stored context snapshot for one reply.
 *  All data comes from the context API; nothing is rebuilt here. */
export default function ContextPanel({ conversationId, pinnedTurn, version, onUnpin }: Props) {
  const key = `${conversationId}:${pinnedTurn ?? 'latest'}:${version}`
  const [result, setResult] = useState<Result | null>(null)
  const [showPayload, setShowPayload] = useState(false)

  useEffect(() => {
    if (conversationId === null) return
    let ignore = false // drop responses for a view we've already left
    const request =
      pinnedTurn === null ? getContext(conversationId) : getTurnContext(conversationId, pinnedTurn)
    request.then(
      (view) => {
        if (!ignore) setResult({ key, conversationId, view })
      },
      (error: Error) => {
        if (!ignore) setResult({ key, conversationId, error })
      },
    )
    return () => {
      ignore = true
    }
  }, [key, conversationId, pinnedTurn])

  let body
  if (conversationId === null) {
    body = <Notice>No replies yet. Send a message to see what the model saw.</Notice>
  } else if (!result || result.conversationId !== conversationId) {
    body = <Notice>Loading context…</Notice>
  } else if (result.error) {
    const e = result.error
    // 404 is an expected state (no reply yet, or a turn from before snapshots).
    body =
      e instanceof ApiError && e.status === 404 ? (
        <Notice>{e.detail}</Notice>
      ) : (
        <Notice tone="error">{`Couldn't load context: ${e.message}`}</Notice>
      )
  } else if (result.view) {
    const view = result.view
    // While refetching the same conversation, keep the old view, dimmed.
    const stale = result.key !== key
    body = (
      <div className={stale ? 'opacity-60' : ''} aria-busy={stale}>
        <ContextHeader view={view} pinned={pinnedTurn !== null} onUnpin={onUnpin} />

        <section className="border-t border-neutral-200 px-4 py-3">
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-neutral-600">
            {view.diff ? `Changed since [${view.diff.previous_turn}]` : 'Changes'}
          </h3>
          <ContextChanges turn={view.turn} diff={view.diff} />
        </section>

        <CollapsibleSection title="System prompt">
          {view.system_prompt === null ? (
            <p className="text-xs text-neutral-500">None sent.</p>
          ) : (
            <div className="text-xs">
              <TruncatedText text={view.system_prompt} />
            </div>
          )}
        </CollapsibleSection>

        <CollapsibleSection title="Memories" count={view.memories.length}>
          {view.memories.length === 0 ? (
            <p className="text-xs text-neutral-500">None sent.</p>
          ) : (
            <ul className="space-y-1 text-xs">
              {view.memories.map((m, i) => (
                <li key={i} className="flex gap-2">
                  <span className="shrink-0 font-mono text-neutral-500">
                    {m.ref ?? 'unnumbered'}
                  </span>
                  <span className="min-w-0 break-words">{m.content}</span>
                </li>
              ))}
            </ul>
          )}
        </CollapsibleSection>

        <CollapsibleSection title="Messages" count={view.messages.length}>
          <SnapshotMessages messages={view.messages} excludedTurns={view.excluded_turns} />
        </CollapsibleSection>

        <section className="border-t border-neutral-200 px-4 py-3">
          <button
            onClick={() => setShowPayload((s) => !s)}
            aria-expanded={showPayload}
            className="rounded border border-neutral-300 px-2 py-0.5 text-xs hover:bg-neutral-100"
          >
            {showPayload ? 'Hide raw payload' : 'Show raw payload'}
          </button>
          {showPayload && (
            <div className="mt-2 space-y-1">
              <p className="text-xs text-neutral-500">
                Messages sent to the model · hash{' '}
                <span className="font-mono">{view.payload_hash.slice(0, 12)}</span>
              </p>
              <pre className="max-h-96 overflow-auto rounded bg-neutral-900 p-2 text-[11px] leading-snug text-neutral-100">
                {JSON.stringify(view.payload, null, 2)}
              </pre>
            </div>
          )}
        </section>
      </div>
    )
  }

  return (
    <aside className="hidden w-96 shrink-0 flex-col border-l border-neutral-200 lg:flex">
      <div className="border-b border-neutral-200 px-4 py-2 text-xs font-semibold uppercase tracking-wide text-neutral-500">
        Context
      </div>
      <div className="flex-1 overflow-y-auto">{body}</div>
    </aside>
  )
}
