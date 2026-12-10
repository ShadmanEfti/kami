import { useEffect, useState } from 'react'
import {
  acceptSuggestion,
  addMemory,
  extractSuggestions,
  forgetMemory,
  listMemories,
  listSuggestions,
  rejectSuggestion,
  type Memory,
  type Scope,
  type Suggestion,
} from '../api'
import AddMemoryForm from './AddMemoryForm'
import MemoryList from './MemoryList'
import Notice from './Notice'
import SuggestionList from './SuggestionList'

interface Props {
  /** null: only global memories are shown and added. */
  conversationId: number | null
}

/** Memory controls. Every action reloads the lists from the API; none of it
 *  touches stored context snapshots, which change only with the next reply. */
export default function MemoryPanel({ conversationId }: Props) {
  const [memories, setMemories] = useState<Memory[] | null>(null)
  const [suggestions, setSuggestions] = useState<Suggestion[]>([])
  const [error, setError] = useState<string | null>(null)
  const [extracting, setExtracting] = useState(false)
  // Bumped to reload both lists.
  const [reload, setReload] = useState(0)

  useEffect(() => {
    let ignore = false // drop responses after unmount or a newer reload
    const wanted = Promise.all([
      listMemories(conversationId),
      conversationId === null ? Promise.resolve([]) : listSuggestions(conversationId),
    ])
    wanted.then(
      ([m, s]) => {
        if (ignore) return
        setMemories(m)
        setSuggestions(s)
      },
      (e: Error) => {
        if (!ignore) setError(`Couldn't load memories: ${e.message}`)
      },
    )
    return () => {
      ignore = true
    }
  }, [conversationId, reload])

  /** Run one action; show any failure inline; reload the lists either way
   *  (a failure such as 404 usually means our view was stale). */
  async function act(action: () => Promise<unknown>): Promise<boolean> {
    setError(null)
    let ok = true
    try {
      await action()
    } catch (e) {
      setError((e as Error).message)
      ok = false
    }
    setReload((r) => r + 1)
    return ok
  }

  async function extract() {
    if (conversationId === null) return
    setExtracting(true)
    await act(() => extractSuggestions(conversationId))
    setExtracting(false)
  }

  const globalOnly = conversationId === null

  return (
    <div>
      <p className="px-4 pt-3 text-xs text-neutral-500">Changes apply from the next reply.</p>
      {error && <Notice tone="error">{error}</Notice>}

      <AddMemoryForm
        canScope={!globalOnly}
        onAdd={(content: string, scope: Scope) =>
          act(() => addMemory(conversationId, content, scope))
        }
      />

      {memories === null ? (
        !error && <Notice>Loading memories…</Notice>
      ) : (
        <MemoryList
          memories={memories}
          showChat={!globalOnly}
          onForget={(ref) => act(() => forgetMemory(conversationId, ref))}
        />
      )}

      {conversationId !== null && (
        <SuggestionList
          suggestions={suggestions}
          extracting={extracting}
          onExtract={() => void extract()}
          onAccept={(ref, scope) => act(() => acceptSuggestion(conversationId, ref, scope))}
          onReject={(ref) => act(() => rejectSuggestion(conversationId, ref))}
        />
      )}
    </div>
  )
}
