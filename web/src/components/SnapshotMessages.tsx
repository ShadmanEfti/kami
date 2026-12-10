import type { ReactNode } from 'react'
import type { SnapshotMessage } from '../api'
import TruncatedText from './TruncatedText'

interface Props {
  messages: SnapshotMessage[]
  /** From the API: earlier turns this reply was made without. */
  excludedTurns: number[]
}

function ExcludedRow({ turn }: { turn: number }) {
  return (
    <li className="rounded border border-dashed border-neutral-300 px-2 py-1 text-neutral-400">
      [{turn}] not sent (excluded at the time)
    </li>
  )
}

export default function SnapshotMessages({ messages, excludedTurns }: Props) {
  // Interleave the API's excluded turns with the sent messages, in turn order.
  const rows: ReactNode[] = []
  let next = 0
  messages.forEach((m, i) => {
    while (next < excludedTurns.length && excludedTurns[next] < m.turn) {
      rows.push(<ExcludedRow key={`x${excludedTurns[next]}`} turn={excludedTurns[next]} />)
      next += 1
    }
    rows.push(
      <li key={i} className="space-y-0.5">
        <div className="text-neutral-500">
          [{m.turn}] {m.role === 'user' ? 'You' : 'Assistant'}
        </div>
        <TruncatedText text={m.content} />
      </li>,
    )
  })
  for (; next < excludedTurns.length; next += 1) {
    rows.push(<ExcludedRow key={`x${excludedTurns[next]}`} turn={excludedTurns[next]} />)
  }

  return <ul className="space-y-2 text-xs">{rows}</ul>
}
