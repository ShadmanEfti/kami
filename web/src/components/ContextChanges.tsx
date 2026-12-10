import type { ReactNode } from 'react'
import type { ContextDiff, SnapshotMemory, SnapshotMessage } from '../api'

interface Props {
  turn: number
  diff: ContextDiff | null
}

// Renders the backend's diff as given. Which changes are expected growth,
// re-inclusions or exclusions is decided by the API, not here.

/** Turn numbers of a message list, in order, each once (a turn is user + reply). */
function turnsOf(messages: SnapshotMessage[]): number[] {
  return [...new Set(messages.map((m) => m.turn))]
}

function memoryLabel(m: SnapshotMemory): string {
  return m.ref ?? 'unnumbered'
}

function Line({ sign, children }: { sign: '+' | '−' | '•'; children: ReactNode }) {
  const color =
    sign === '+' ? 'text-emerald-700' : sign === '−' ? 'text-red-700' : 'text-neutral-700'
  return (
    <li className="flex gap-2">
      <span className={`w-3 shrink-0 font-mono ${color}`}>{sign}</span>
      <span className="min-w-0 break-words">{children}</span>
    </li>
  )
}

export default function ContextChanges({ turn, diff }: Props) {
  if (diff === null) {
    return (
      <p className="text-xs text-neutral-500">
        {turn === 1 ? 'First turn' : `No snapshot for [${turn - 1}] to compare.`}
      </p>
    )
  }

  const excluded = turnsOf(diff.messages_removed)
  const restored = turnsOf(diff.messages_restored)
  const { before, after } = diff.tokens

  const lines = [
    ...diff.memories_added.map((m, i) => (
      <Line key={`ma${i}`} sign="+">
        Memory <span className="font-mono">{memoryLabel(m)}</span>: {m.content}
      </Line>
    )),
    ...diff.memories_removed.map((m, i) => (
      <Line key={`mr${i}`} sign="−">
        Memory <span className="font-mono">{memoryLabel(m)}</span>: {m.content}
      </Line>
    )),
    ...excluded.map((t) => (
      <Line key={`ex${t}`} sign="−">
        Turn [{t}] excluded
      </Line>
    )),
    ...restored.map((t) => (
      <Line key={`in${t}`} sign="+">
        Turn [{t}] included again
      </Line>
    )),
    diff.system_change === 'instruction' && (
      <Line key="sys" sign="•">
        System instruction changed
      </Line>
    ),
    diff.model_changed && (
      <Line key="model" sign="•">
        Model changed
      </Line>
    ),
    diff.options_changed && (
      <Line key="opts" sign="•">
        Model options changed
      </Line>
    ),
  ].filter(Boolean)

  return (
    <div className="space-y-1 text-xs">
      {lines.length > 0 ? (
        <ul className="space-y-1">{lines}</ul>
      ) : (
        <p className="text-neutral-500">No changes beyond expected growth.</p>
      )}
      {before !== null && after !== null && (
        <p className="text-neutral-500">
          Prompt tokens {before.toLocaleString()} → {after.toLocaleString()} (
          {after - before >= 0 ? '+' : ''}
          {(after - before).toLocaleString()})
        </p>
      )}
    </div>
  )
}
