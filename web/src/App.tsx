// TEMPORARY test page: proves the API client and SSE streaming work end to end.
// Replace with the real UI.
import { useCallback, useEffect, useRef, useState } from 'react'
import {
  createConversation,
  getMessages,
  listConversations,
  streamMessage,
  StreamError,
  type ConversationSummary,
  type DoneEvent,
  type Message,
} from './api'

function describeError(err: Error): string {
  if (err instanceof StreamError) return `${err.type}: ${err.message}`
  return `${err.name}: ${err.message}`
}

function App() {
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [selected, setSelected] = useState<number | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [pendingUser, setPendingUser] = useState<string | null>(null)
  const [streamed, setStreamed] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [done, setDone] = useState<DoneEvent | null>(null)
  const [error, setError] = useState<string | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  const refreshConversations = useCallback(async () => {
    try {
      setConversations(await listConversations())
    } catch (e) {
      setError(describeError(e as Error))
    }
  }, [])

  const resetStreamView = () => {
    setPendingUser(null)
    setStreamed('')
    setDone(null)
    setError(null)
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- initial data load
    void refreshConversations()
  }, [refreshConversations])

  async function select(id: number) {
    abortRef.current?.abort() // drop any in-flight stream from the old conversation
    setStreaming(false)
    resetStreamView()
    setSelected(id)
    setMessages([])
    try {
      setMessages(await getMessages(id))
    } catch (e) {
      setError(describeError(e as Error))
    }
  }

  async function newConversation() {
    try {
      const { id } = await createConversation()
      await refreshConversations()
      await select(id)
    } catch (e) {
      setError(describeError(e as Error))
    }
  }

  async function send() {
    const content = input.trim()
    if (selected === null || !content || streaming) return
    const conversationId = selected
    const controller = new AbortController()
    abortRef.current = controller

    resetStreamView()
    setPendingUser(content)
    setInput('')
    setStreaming(true)

    await streamMessage(
      conversationId,
      content,
      {
        onToken: (text) => setStreamed((s) => s + text),
        onDone: async (result) => {
          setDone(result)
          // The turn is saved now; reload so the saved version replaces the live one.
          try {
            setMessages(await getMessages(conversationId))
            setPendingUser(null)
            setStreamed('')
          } catch (e) {
            setError(describeError(e as Error))
          }
          void refreshConversations()
        },
        onError: (err) => setError(describeError(err)),
      },
      controller.signal,
    )
    if (!controller.signal.aborted) setStreaming(false)
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-4xl gap-6 p-6 text-sm text-neutral-900">
      <aside className="w-56 shrink-0">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-semibold">Conversations</h2>
          <button
            className="rounded bg-neutral-900 px-2 py-1 text-white hover:bg-neutral-700"
            onClick={newConversation}
          >
            New
          </button>
        </div>
        <ul className="space-y-1">
          {conversations.map((c) => (
            <li key={c.id}>
              <button
                onClick={() => select(c.id)}
                className={`w-full rounded border px-2 py-1 text-left ${
                  c.id === selected
                    ? 'border-neutral-900 bg-neutral-100'
                    : 'border-neutral-200 hover:bg-neutral-50'
                }`}
              >
                <div className="truncate">{c.preview ?? '(empty)'}</div>
                <div className="text-xs text-neutral-500">{c.message_count} messages</div>
              </button>
            </li>
          ))}
          {conversations.length === 0 && <li className="text-neutral-500">None yet.</li>}
        </ul>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">
        <p className="mb-3 rounded bg-amber-50 px-2 py-1 text-xs text-amber-800">
          Temporary test page — streaming API check only.
        </p>

        {selected === null ? (
          <p className="text-neutral-500">Pick or create a conversation.</p>
        ) : (
          <>
            <div className="flex-1 space-y-3 overflow-y-auto">
              {messages.map((m) => (
                <div key={`${m.turn}-${m.role}`} className={m.excluded ? 'opacity-50' : ''}>
                  <div className="text-xs text-neutral-500">
                    [{m.turn}] {m.role}
                    {m.excluded && ' (excluded)'}
                  </div>
                  <div className="whitespace-pre-wrap">{m.content}</div>
                </div>
              ))}
              {pendingUser !== null && (
                <div>
                  <div className="text-xs text-neutral-500">user (sending)</div>
                  <div className="whitespace-pre-wrap">{pendingUser}</div>
                </div>
              )}
              {(streaming || streamed) && (
                <div>
                  <div className="text-xs text-neutral-500">assistant (live)</div>
                  <div className="whitespace-pre-wrap">
                    {streamed}
                    {streaming && <span className="animate-pulse">▍</span>}
                  </div>
                </div>
              )}
            </div>

            {done && (
              <div className="mt-3 rounded bg-green-50 px-2 py-1 text-xs text-green-800">
                done — turn [{done.turn}], prompt tokens {done.prompt_tokens ?? '?'}, reply tokens{' '}
                {done.reply_tokens ?? '?'}
              </div>
            )}
            {error && (
              <div className="mt-3 rounded bg-red-50 px-2 py-1 text-xs text-red-800">{error}</div>
            )}

            <div className="mt-3 flex gap-2">
              <textarea
                className="flex-1 rounded border border-neutral-300 p-2"
                rows={3}
                value={input}
                placeholder="Say something…"
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) void send()
                }}
              />
              <button
                className="self-end rounded bg-neutral-900 px-4 py-2 text-white hover:bg-neutral-700 disabled:opacity-40"
                disabled={streaming || !input.trim()}
                onClick={() => void send()}
              >
                {streaming ? 'Streaming…' : 'Send'}
              </button>
            </div>
          </>
        )}
        {selected === null && error && (
          <div className="mt-3 rounded bg-red-50 px-2 py-1 text-xs text-red-800">{error}</div>
        )}
      </main>
    </div>
  )
}

export default App
