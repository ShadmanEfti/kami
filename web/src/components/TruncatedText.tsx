import { useState } from 'react'

interface Props {
  text: string
  /** Characters shown before "show more". */
  limit?: number
}

export default function TruncatedText({ text, limit = 300 }: Props) {
  const [expanded, setExpanded] = useState(false)
  const long = text.length > limit
  return (
    <div className="whitespace-pre-wrap break-words">
      {long && !expanded ? `${text.slice(0, limit)}…` : text}
      {long && (
        <button
          onClick={() => setExpanded((e) => !e)}
          className="ml-1 text-xs font-medium text-neutral-500 underline hover:text-neutral-800"
        >
          {expanded ? 'show less' : 'show more'}
        </button>
      )}
    </div>
  )
}
