import { useState } from 'react'
import type { Scope, Suggestion } from '../api'

interface Props {
  suggestions: Suggestion[]
  /** The model is running; extraction can take a while. */
  extracting: boolean
  onExtract: () => void
  onAccept: (ref: string, scope: Scope) => Promise<unknown>
  onReject: (ref: string) => Promise<unknown>
}

function SuggestionRow({
  suggestion,
  onAccept,
  onReject,
}: {
  suggestion: Suggestion
  onAccept: Props['onAccept']
  onReject: Props['onReject']
}) {
  const [scope, setScope] = useState<Scope>('global')
  const [busy, setBusy] = useState(false)

  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    await action()
    setBusy(false)
  }

  return (
    <li className="space-y-1 text-xs">
      <div className="flex gap-2">
        <span className="shrink-0 font-mono text-neutral-500">{suggestion.ref}</span>
        <span className="min-w-0 break-words">{suggestion.content}</span>
      </div>
      <div className="flex items-center gap-1 pl-6">
        <select
          value={scope}
          onChange={(e) => setScope(e.target.value as Scope)}
          disabled={busy}
          aria-label={`Scope for suggestion ${suggestion.ref}`}
          className="rounded border border-neutral-300 px-1 py-0.5"
        >
          <option value="global">Global</option>
          <option value="conversation">This chat</option>
        </select>
        <button
          onClick={() => void run(() => onAccept(suggestion.ref, scope))}
          disabled={busy}
          className="rounded bg-neutral-900 px-2 py-0.5 text-white disabled:opacity-40"
        >
          Accept
        </button>
        <button
          onClick={() => void run(() => onReject(suggestion.ref))}
          disabled={busy}
          className="rounded border border-neutral-300 px-2 py-0.5 hover:bg-neutral-100 disabled:opacity-40"
        >
          Reject
        </button>
      </div>
    </li>
  )
}

export default function SuggestionList({
  suggestions,
  extracting,
  onExtract,
  onAccept,
  onReject,
}: Props) {
  return (
    <section className="border-t border-neutral-200 px-4 py-3" aria-busy={extracting}>
      <div className="mb-2 flex items-center justify-between">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-neutral-600">
          Suggestions <span className="font-normal text-neutral-400">({suggestions.length})</span>
        </h3>
        <button
          onClick={onExtract}
          disabled={extracting}
          className="rounded border border-neutral-300 px-2 py-0.5 text-xs hover:bg-neutral-100 disabled:opacity-60"
        >
          {extracting ? 'Extracting…' : 'Extract'}
        </button>
      </div>
      {extracting && (
        <p className="mb-2 text-xs text-neutral-500">Asking the model; this can take a moment.</p>
      )}
      {suggestions.length === 0 ? (
        <p className="text-xs text-neutral-500">No pending suggestions.</p>
      ) : (
        <ul className="space-y-3">
          {suggestions.map((s) => (
            <SuggestionRow key={s.ref} suggestion={s} onAccept={onAccept} onReject={onReject} />
          ))}
        </ul>
      )}
    </section>
  )
}
