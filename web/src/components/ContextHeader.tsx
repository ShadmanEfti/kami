import type { ContextView } from '../api'

interface Props {
  view: ContextView
  pinned: boolean
  onUnpin: () => void
}

function formatTokens(n: number | null): string {
  return n === null ? 'not recorded' : n.toLocaleString()
}

export default function ContextHeader({ view, pinned, onUnpin }: Props) {
  const prompt =
    view.prompt_tokens !== null && view.context_limit !== null
      ? `${view.prompt_tokens.toLocaleString()} / ${view.context_limit.toLocaleString()}` +
        (view.context_usage !== null ? ` (${Math.round(view.context_usage * 100)}%)` : '')
      : formatTokens(view.prompt_tokens)

  return (
    <header className="space-y-2 px-4 py-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">Turn [{view.turn}]</h2>
        {pinned ? (
          <div className="flex items-center gap-2">
            <span className="rounded bg-amber-100 px-1.5 py-0.5 text-xs font-medium text-amber-800">
              Pinned
            </span>
            <button
              onClick={onUnpin}
              className="rounded border border-neutral-300 px-2 py-0.5 text-xs hover:bg-neutral-100"
            >
              Follow latest
            </button>
          </div>
        ) : (
          <span className="text-xs text-neutral-500">Following latest</span>
        )}
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-xs">
        <dt className="text-neutral-500">Model</dt>
        <dd className="truncate font-mono">{view.model}</dd>
        <dt className="text-neutral-500">Prompt tokens</dt>
        <dd>{prompt}</dd>
        <dt className="text-neutral-500">Reply tokens</dt>
        <dd>{formatTokens(view.reply_tokens)}</dd>
      </dl>
      <p className="text-xs text-neutral-500">
        Stored snapshot: exactly what the model saw when it wrote this reply.
      </p>
    </header>
  )
}
