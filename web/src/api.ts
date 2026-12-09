// Typed client for the KAMI API. Types mirror schemas.py.
// In dev, Vite proxies /api -> http://localhost:8000 and strips the prefix.

const BASE = '/api'

// ---- Types (mirror schemas.py) ----

export interface ConversationSummary {
  id: number
  created_at: string
  message_count: number
  preview: string | null
}

export interface ConversationCreated {
  id: number
}

export interface Message {
  turn: number
  role: string
  content: string
  excluded: boolean
}

export interface TurnResult {
  turn: number
  reply: string
  prompt_tokens: number | null
  reply_tokens: number | null
}

// Context view: the stored snapshot for one reply, plus its diff against the
// previous reply. Every classification here is made by the backend.

export interface SnapshotMemory {
  /** g1.. (global) or 1.. (conversation); null on snapshots older than refs. */
  ref: string | null
  content: string
}

export interface SnapshotMessage {
  turn: number
  role: string
  content: string
}

export interface TokenChange {
  before: number | null
  after: number | null
}

export interface ContextDiff {
  previous_turn: number
  tokens: TokenChange
  memories_added: SnapshotMemory[]
  memories_removed: SnapshotMemory[]
  messages_added: SnapshotMessage[]
  /** Expected growth: previous reply + new question. */
  messages_grown: SnapshotMessage[]
  /** Turns included again. */
  messages_restored: SnapshotMessage[]
  /** Turns excluded. */
  messages_removed: SnapshotMessage[]
  expected_growth: boolean
  system_changed: boolean
  system_change: 'memories' | 'instruction' | null
  model_changed: boolean
  options_changed: boolean
}

export interface ContextView {
  turn: number
  model: string
  prompt_tokens: number | null
  reply_tokens: number | null
  context_limit: number | null
  context_usage: number | null
  options: Record<string, unknown>
  payload_hash: string
  payload: unknown[]
  system_prompt: string | null
  memories: SnapshotMemory[]
  messages: SnapshotMessage[]
  /** Earlier turns not sent with this reply (excluded at the time). */
  excluded_turns: number[]
  diff: ContextDiff | null
}

// Stream payloads (documented on the /messages/stream route).
export interface DoneEvent {
  turn: number
  prompt_tokens: number | null
  reply_tokens: number | null
}

// ---- Errors ----

/** A non-2xx HTTP response. `detail` is FastAPI's `{"detail": ...}` message. */
export class ApiError extends Error {
  status: number
  detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

/** An `error` SSE event, or a stream that ended without `done`.
 *  `type` is the backend exception name, e.g. ModelUnavailable, EmptyReply. */
export class StreamError extends Error {
  type: string

  constructor(type: string, message: string) {
    super(message)
    this.name = 'StreamError'
    this.type = type
  }
}

async function toApiError(res: Response): Promise<ApiError> {
  let detail = res.statusText || `HTTP ${res.status}`
  try {
    const body = await res.json()
    if (typeof body?.detail === 'string') {
      detail = body.detail
    } else if (body?.detail !== undefined) {
      // Pydantic validation errors come back as a list of objects.
      detail = JSON.stringify(body.detail)
    }
  } catch {
    // Body wasn't JSON; keep the status text.
  }
  return new ApiError(res.status, detail)
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, init)
  if (!res.ok) throw await toApiError(res)
  return (await res.json()) as T
}

// ---- Conversations ----

export function listConversations(limit?: number): Promise<ConversationSummary[]> {
  const query = limit === undefined ? '' : `?limit=${limit}`
  return request(`/conversations${query}`)
}

export function createConversation(): Promise<ConversationCreated> {
  return request('/conversations', { method: 'POST' })
}

export function getMessages(conversationId: number): Promise<Message[]> {
  return request(`/conversations/${conversationId}/messages`)
}

// ---- Context (stored snapshots; never rebuilt on the client) ----

/** The latest reply's context. 404 when the conversation has no reply yet. */
export function getContext(conversationId: number): Promise<ContextView> {
  return request(`/conversations/${conversationId}/context`)
}

/** A specific reply's context, by its per-conversation turn number. */
export function getTurnContext(conversationId: number, turn: number): Promise<ContextView> {
  return request(`/conversations/${conversationId}/turns/${turn}/context`)
}

// ---- Streaming ----

export interface StreamHandlers {
  onToken: (text: string) => void
  onDone: (result: DoneEvent) => void
  /** Called once for any failure: HTTP error before streaming (ApiError),
   *  an `error` event or early end (StreamError), or a network failure. */
  onError: (error: Error) => void
}

/**
 * POST a message and read the SSE reply. EventSource is GET-only, so this
 * reads the response body with fetch() + ReadableStream (see decisions.md).
 * Resolves when the stream finishes; failures go to handlers.onError, not a
 * rejection. Aborting via `signal` stops quietly with no callback.
 */
export async function streamMessage(
  conversationId: number,
  content: string,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  let finished = false // a done or error event was delivered

  try {
    const res = await fetch(`${BASE}/conversations/${conversationId}/messages/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify({ content }),
      signal,
    })
    if (!res.ok) throw await toApiError(res)
    if (!res.body) throw new StreamError('NoBody', 'The response had no body to stream.')

    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    const dispatch = (block: string) => {
      let event = 'message'
      const dataLines: string[] = []
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) event = line.slice(6).trim()
        else if (line.startsWith('data:')) dataLines.push(line.slice(5).replace(/^ /, ''))
      }
      if (dataLines.length === 0) return
      const data = JSON.parse(dataLines.join('\n'))

      if (event === 'token') {
        handlers.onToken(data.text)
      } else if (event === 'done') {
        finished = true
        handlers.onDone(data as DoneEvent)
      } else if (event === 'error') {
        finished = true
        handlers.onError(new StreamError(data.type, data.message))
      }
    }

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      // Normalise CRLF so blocks always split on a blank line.
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
      let sep: number
      while ((sep = buffer.indexOf('\n\n')) !== -1) {
        const block = buffer.slice(0, sep)
        buffer = buffer.slice(sep + 2)
        dispatch(block)
      }
    }

    if (!finished) {
      handlers.onError(
        new StreamError('StreamEnded', 'The stream ended early. Nothing was saved; try again.'),
      )
    }
  } catch (err) {
    if (signal?.aborted) return
    handlers.onError(err instanceof Error ? err : new Error(String(err)))
  }
}
