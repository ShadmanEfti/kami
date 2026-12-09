import { useCallback, useEffect, useRef, useState } from 'react'
import {
  createConversation,
  getMessages,
  listConversations,
  streamMessage,
  StreamError,
  type ConversationSummary,
  type Message,
} from './api'
import Composer from './components/Composer'
import ContextPanel from './components/ContextPanel'
import ErrorBanner from './components/ErrorBanner'
import MessageList from './components/MessageList'
import Sidebar from './components/Sidebar'

function describeError(err: Error): string {
  if (err instanceof StreamError) return `${err.type}: ${err.message}`
  return `${err.name}: ${err.message}`
}

function App() {
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  // An unsent "New chat": shown as an empty chat, no conversation row yet.
  const [draft, setDraft] = useState(false)
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [pendingUser, setPendingUser] = useState<string | null>(null)
  const [streamed, setStreamed] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // Context panel: a pinned turn, or null to follow the latest reply.
  const [pinnedTurn, setPinnedTurn] = useState<number | null>(null)
  // Bumped after each saved reply so a following panel refetches.
  const [contextVersion, setContextVersion] = useState(0)
  const abortRef = useRef<AbortController | null>(null)
  // Bumped on every selection change so late responses for an old view are ignored.
  const viewRef = useRef(0)

  const refreshConversations = useCallback(async () => {
    try {
      setConversations(await listConversations())
    } catch (e) {
      setError(describeError(e as Error))
    }
  }, [])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- initial data load
    void refreshConversations()
  }, [refreshConversations])

  /** Leave the current view: drop any in-flight stream and live state. */
  function leaveView() {
    viewRef.current += 1
    abortRef.current?.abort()
    setStreaming(false)
    setPendingUser(null)
    setStreamed('')
    setError(null)
    setMessages([])
    setPinnedTurn(null)
  }

  async function select(id: number) {
    leaveView()
    const view = viewRef.current
    setDraft(false)
    setSelectedId(id)
    try {
      const loaded = await getMessages(id)
      if (view === viewRef.current) setMessages(loaded)
    } catch (e) {
      if (view === viewRef.current) setError(describeError(e as Error))
    }
  }

  function newChat() {
    leaveView()
    setSelectedId(null)
    setDraft(true)
  }

  async function send() {
    const content = input.trim()
    if (!content || streaming || (selectedId === null && !draft)) return

    const view = viewRef.current
    const controller = new AbortController()
    abortRef.current = controller

    setError(null)
    setPendingUser(content)
    setInput('')
    setStreamed('')
    setStreaming(true)

    // Failure or stop: nothing was saved, so give the text back to the composer.
    const restore = () => {
      setPendingUser(null)
      setStreamed('')
      setInput(content)
    }

    let conversationId = selectedId
    if (conversationId === null) {
      // First send of a new chat: only now does a conversation row get created.
      try {
        conversationId = (await createConversation()).id
      } catch (e) {
        if (view === viewRef.current) {
          setError(describeError(e as Error))
          restore()
          setStreaming(false)
        }
        return
      }
      if (view !== viewRef.current || controller.signal.aborted) {
        void refreshConversations() // stopped before it began: the empty row exists
        return
      }
      setSelectedId(conversationId)
      setDraft(false)
    }

    const id = conversationId
    await streamMessage(
      id,
      content,
      {
        onToken: (text) => setStreamed((s) => s + text),
        onDone: async () => {
          if (view !== viewRef.current) return
          // The turn is saved; reload so the saved version replaces the live one.
          try {
            const saved = await getMessages(id)
            if (view !== viewRef.current) return
            setMessages(saved)
            setPendingUser(null)
            setStreamed('')
          } catch (e) {
            setError(describeError(e as Error))
          }
          setContextVersion((v) => v + 1)
          void refreshConversations()
        },
        onError: (err) => {
          if (view !== viewRef.current) return
          setError(describeError(err))
          restore()
        },
      },
      controller.signal,
    )
    if (view === viewRef.current && !controller.signal.aborted) setStreaming(false)
  }

  function stop() {
    abortRef.current?.abort()
    setStreaming(false)
    if (pendingUser !== null) setInput(pendingUser)
    setPendingUser(null)
    setStreamed('')
  }

  const chatOpen = selectedId !== null || draft

  return (
    <div className="flex h-screen text-neutral-900">
      <Sidebar
        conversations={conversations}
        activeId={selectedId}
        draft={draft}
        onSelect={(id) => void select(id)}
        onNew={newChat}
      />

      <main className="flex min-w-0 flex-1 flex-col">
        {chatOpen ? (
          <>
            <MessageList
              key={selectedId ?? 'new'}
              messages={messages}
              pendingUser={pendingUser}
              streamed={streamed}
              streaming={streaming}
              pinnedTurn={pinnedTurn}
              onShowContext={setPinnedTurn}
            />
            {error && <ErrorBanner message={error} />}
            <Composer
              value={input}
              onChange={setInput}
              onSend={() => void send()}
              onStop={stop}
              streaming={streaming}
            />
          </>
        ) : (
          <div className="flex flex-1 flex-col items-center justify-center gap-3 text-sm text-neutral-500">
            <p>Select a chat or start a new one.</p>
            {error && <ErrorBanner message={error} />}
          </div>
        )}
      </main>

      <ContextPanel
        conversationId={selectedId}
        pinnedTurn={pinnedTurn}
        version={contextVersion}
        onUnpin={() => setPinnedTurn(null)}
      />
    </div>
  )
}

export default App
