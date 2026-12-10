interface Props {
  value: string
  onChange: (value: string) => void
  onSend: () => void
  onStop: () => void
  streaming: boolean
}

export default function Composer({ value, onChange, onSend, onStop, streaming }: Props) {
  return (
    <div className="border-t border-neutral-200 px-4 py-3">
      <div className="mx-auto flex max-w-3xl items-end gap-2">
        <textarea
          className="flex-1 resize-none rounded-lg border border-neutral-300 px-3 py-2 text-sm focus:border-neutral-500 focus:outline-none disabled:bg-neutral-50 disabled:text-neutral-400"
          rows={2}
          value={value}
          disabled={streaming}
          placeholder="Message KAMI…  (Enter to send, Shift+Enter for a new line)"
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              onSend()
            }
          }}
        />
        {streaming ? (
          <button
            className="rounded-lg border border-neutral-300 px-4 py-2 text-sm hover:bg-neutral-50"
            onClick={onStop}
          >
            Stop
          </button>
        ) : (
          <button
            className="rounded-lg bg-neutral-900 px-4 py-2 text-sm text-white hover:bg-neutral-700 disabled:opacity-40"
            disabled={!value.trim()}
            onClick={onSend}
          >
            Send
          </button>
        )}
      </div>
    </div>
  )
}
