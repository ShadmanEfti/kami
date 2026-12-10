import { useState, type FormEvent } from 'react'
import type { Scope } from '../api'

interface Props {
  /** False with no conversation open: scope is fixed to Global. */
  canScope: boolean
  /** Resolves true when saved; the input is kept when it fails. */
  onAdd: (content: string, scope: Scope) => Promise<boolean>
}

export default function AddMemoryForm({ canScope, onAdd }: Props) {
  const [text, setText] = useState('')
  const [scope, setScope] = useState<Scope>('global')
  const [busy, setBusy] = useState(false)

  const content = text.trim()

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!content || busy) return
    setBusy(true)
    const ok = await onAdd(content, canScope ? scope : 'global')
    if (ok) setText('')
    setBusy(false)
  }

  return (
    <form onSubmit={(e) => void submit(e)} className="space-y-2 px-4 py-3">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-neutral-600">
        Add memory
      </h3>
      <input
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Something the model should remember"
        aria-label="New memory"
        className="w-full rounded border border-neutral-300 px-2 py-1 text-sm"
      />
      <div className="flex items-center gap-2">
        {canScope ? (
          <select
            value={scope}
            onChange={(e) => setScope(e.target.value as Scope)}
            aria-label="Memory scope"
            className="rounded border border-neutral-300 px-1 py-1 text-xs"
          >
            <option value="global">Global</option>
            <option value="conversation">This chat</option>
          </select>
        ) : (
          <span className="text-xs text-neutral-500">Global</span>
        )}
        <button
          type="submit"
          disabled={!content || busy}
          className="rounded bg-neutral-900 px-3 py-1 text-xs text-white disabled:opacity-40"
        >
          {busy ? 'Adding…' : 'Add'}
        </button>
        {text.length > 0 && !content && (
          <span className="text-xs text-red-600">Memory can't be empty.</span>
        )}
      </div>
    </form>
  )
}
