"use client"

import { useEffect, useRef, useState, type FormEvent } from "react"
import { ArrowUp, BookOpen, ExternalLink, RotateCcw } from "lucide-react"

type Citation = { id: string; title: string; url: string; revision: number }
type Answer = { response: string; context_used: boolean; citations: Citation[]; sections: { text: string; citation_id: string }[] }
type Turn = { id: string; question: string; answer?: Answer; error?: string }

const prompts = [
  "How do I restrict file uploads and what should our audit log record?",
  "Which browser cookie flags help protect sessions?",
  "How should we handle credentials exposed in a repository?",
]

export function KnowledgeWorkspace() {
  const [draft, setDraft] = useState("")
  const [turns, setTurns] = useState<Turn[]>([])
  const [busy, setBusy] = useState(false)
  const active = useRef<AbortController | null>(null)
  const input = useRef<HTMLTextAreaElement>(null)

  useEffect(() => () => active.current?.abort(), [])

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const question = draft.trim()
    if (!question || active.current) return
    const controller = new AbortController()
    active.current = controller
    const id = crypto.randomUUID()
    setBusy(true)
    setDraft("")
    setTurns(items => [...items.slice(-15), { id, question }])
    try {
      const response = await fetch("/api/chat", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: question }), signal: controller.signal,
      })
      const payload = await response.json()
      if (!response.ok) {
        const requestId = response.headers.get("x-request-id")
        const message = typeof payload.detail === "string" ? payload.detail : "The assistant could not answer."
        throw new Error(requestId ? message + " Request ID: " + requestId : message)
      }
      setTurns(items => items.map(turn => turn.id === id ? { ...turn, answer: payload } : turn))
    } catch (cause) {
      if (!controller.signal.aborted) {
        const message = cause instanceof Error ? cause.message : "The assistant could not answer."
        setTurns(items => items.map(turn => turn.id === id ? { ...turn, error: message } : turn))
      }
    } finally {
      if (active.current === controller) {
        active.current = null
        setBusy(false)
      }
    }
  }

  function clear() {
    active.current?.abort()
    active.current = null
    setTurns([])
    setDraft("")
    setBusy(false)
    input.current?.focus()
  }

  return (
    <div className="knowledge-layout">
      <section className="panel conversation" aria-label="Assistant conversation">
        <div className="conversation-header">
          <h2 className="panel-title">Conversation</h2>
          <button className="button secondary-button" type="button" onClick={clear} disabled={!turns.length && !draft}>
            <RotateCcw size={15} aria-hidden="true" /> Clear chat
          </button>
        </div>
        <div className="conversation-log" role="log" aria-label="Messages" aria-live="polite">
          {!turns.length && <div className="space-y-2">
            <span className="tool-icon violet"><BookOpen size={20} aria-hidden="true" /></span>
            <p className="font-semibold">What are you working on?</p>
            <p className="quiet">Describe a control or security concern to look up. Questions are evaluated independently.</p>
          </div>}
          {turns.map(({ id, question, answer, error }) => <div key={id} className="space-y-3">
            <div className="chat-turn user-turn"><span className="turn-label">You</span><p>{question}</p></div>
            {error && <p role="alert" className="alert-note">{error}</p>}
            {answer && <div className="chat-turn"><span className="turn-label">Assistant</span>
              {answer.sections?.length ? answer.sections.map(section => {
                const source = answer.citations.find(item => item.id === section.citation_id)
                return <div className="mb-2" key={section.citation_id}>
                  <p>{section.text}</p>
                  {source && <a className="chat-source" href={source.url} target="_blank" rel="noreferrer">
                    {source.title} <ExternalLink size={12} aria-hidden="true" />
                  </a>}
                </div>
              }) : <p>{answer.response}</p>}
            </div>}
          </div>)}
          {busy && <p role="status" className="quiet mt-3">Looking up supporting sources…</p>}
        </div>
        <form className="chat-compose" onSubmit={ask}>
          <label className="sr-only" htmlFor="knowledge-question">Your question</label>
          <textarea ref={input} id="knowledge-question" rows={2} className="field" value={draft}
            onChange={event => setDraft(event.target.value)} maxLength={2000} placeholder="Ask about a security control"
            onKeyDown={event => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); event.currentTarget.form?.requestSubmit() } }} />
          <button className="button primary-button" disabled={busy || !draft.trim()} type="submit"><ArrowUp size={17} aria-hidden="true" /> Send</button>
        </form>
      </section>
      <aside className="panel panel-pad" aria-labelledby="suggested-heading">
        <h2 id="suggested-heading" className="panel-title">Try a question</h2>
        <div className="prompt-list">
          {prompts.map(prompt => <button key={prompt} type="button" onClick={() => { setDraft(prompt); input.current?.focus() }}>{prompt}</button>)}
        </div>
      </aside>
    </div>
  )
}
