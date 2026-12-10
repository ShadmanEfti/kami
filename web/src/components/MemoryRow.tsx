import { useState } from 'react'
import type { Memory } from '../api'

interface Props {
  memory: Memory
  onForget: (ref: string) => Promise<unknown>
}

export default function MemoryRow({ memory, onForget }: Props) {
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)

  async function yes() {
    setBusy(true)
    await onForget(memory.ref)
    // The row normally disappears on reload; reset in case the forget failed.
    setBusy(false)
    setConfirming(false)
  }

  return (
    <li className="flex items-start gap-2 text-xs">
      <span className="shrink-0 font-mono text-neutral-500">{memory.ref}</span>
      <span className="min-w-0 flex-1 break-words">{memory.content}</span>
      {confirming ? (
        <span className="flex shrink-0 items-center gap-1">
          <span className="text-neutral-600">Forget {memory.ref}?</span>
          <button
            onClick={() => void yes()}
            disabled={busy}
            className="rounded bg-red-600 px-1.5 py-0.5 text-white disabled:opacity-40"
          >
            Yes
          </button>
          <button
            onClick={() => setConfirming(false)}
            disabled={busy}
            className="rounded border border-neutral-300 px-1.5 py-0.5 hover:bg-neutral-100"
          >
            No
          </button>
        </span>
      ) : (
        <button
          onClick={() => setConfirming(true)}
          className="shrink-0 rounded border border-neutral-300 px-1.5 py-0.5 hover:bg-neutral-100"
        >
          Forget
        </button>
      )}
    </li>
  )
}
