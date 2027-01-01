'use client';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { api, useApi } from '@/lib/api';
import { parse, type Inline } from '@/lib/markdown';
import type { Block, ChatStart, Reply, Source } from '@/lib/types';
import { useCopied } from './parts';

/** The recording or system on screen. `name` says what one of its facts is called, and `show` opens it in the page if it can. */
interface Opened { kind: 'recording' | 'system'; id: string; title: string; name: (fact: string) => string | undefined; show: (fact: string) => boolean }
interface Turn { role: 'you' | 'assistant'; text: string; about: string | null; reply?: Reply; failed?: boolean }
interface Shared { open: boolean; setOpen: (on: boolean) => void; ask: (question: string) => void; setRecord: (r: Opened | null) => void }

const Context = createContext<Shared | null>(null);
export const useAssistant = () => useContext(Context)!;
const TALK = 'parallax-talk', GEMINI = 'parallax-gemini', MOST = 40;

/** Tell the assistant what is on screen, for as long as it is. */
export function useOpenRecord(kind: Opened['kind'], id: string, title: string | undefined, name: Opened['name'], show: Opened['show']) {
  const { setRecord } = useAssistant();
  useEffect(() => {
    if (title === undefined) return;
    setRecord({ kind, id, title, name, show });
    return () => setRecord(null);
  }, [kind, id, title, name, show, setRecord]);
}

/** Only the last stretch about the same thing is sent along, so facts about one system never leak into answers about another. */
export function recent(turns: Turn[], about: string | null) {
  const out: Turn[] = [];
  for (const t of [...turns].reverse()) {
    if (t.about !== about || out.length === 16) break;
    out.unshift(t);
  }
  return out.filter((t, n) => !t.failed && !out[n + 1]?.failed).map(({ role, text }) => ({ role, text: text.slice(0, 20_000) }));
}

export function AssistantProvider({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const [record, setRecord] = useState<Opened | null>(null);
  const [detached, detach] = useState<string | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [waiting, setWaiting] = useState(false);
  const [gemini, setGemini] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const round = useRef<AbortController | null>(null);
  const key = record ? `${record.kind}:${record.id}` : null, about = key && detached !== key ? key : null;

  useEffect(() => {    // the conversation lives in this tab only
    try { setTurns(JSON.parse(sessionStorage.getItem(TALK) ?? '[]')); setGemini(localStorage.getItem(GEMINI) === 'on'); } catch { /* storage is off, so start empty */ }
    setLoaded(true);
  }, []);
  useEffect(() => { if (loaded) try { sessionStorage.setItem(TALK, JSON.stringify(turns.slice(-MOST))); } catch { /* full or off */ } }, [turns, loaded]);

  const ask = useCallback(async (text: string) => {
    const question = text.trim();
    if (!question || round.current) return;
    const control = new AbortController();
    round.current = control;
    setOpen(true);
    setWaiting(true);
    setTurns(t => [...t, { role: 'you', text: question, about }]);
    const finish = (turn: Omit<Turn, 'role' | 'about'>) => { if (!control.signal.aborted) setTurns(t => [...t, { role: 'assistant', about, ...turn }]); };
    try {
      const reply = await api<Reply>('chat', { method: 'POST', signal: control.signal, json: { question, history: recent(turns, about), open: about && record ? { kind: record.kind, id: record.id } : null, gemini } });
      finish({ text: reply.blocks.map(b => b.text).join('\n\n'), reply });
    } catch (error) { finish({ text: (error as Error).message, failed: true }); }
    if (round.current === control) { round.current = null; setWaiting(false); }
  }, [turns, about, record, gemini]);

  const clear = () => { round.current?.abort(); round.current = null; setWaiting(false); setTurns([]); };
  const choose = (on: boolean) => { setGemini(on); try { localStorage.setItem(GEMINI, on ? 'on' : 'off'); } catch { /* not remembered */ } };
  const shared = useMemo(() => ({ open, setOpen, ask, setRecord }), [open, ask]);
  return (
    <Context.Provider value={shared}>
      {children}
      {open && <Sidebar turns={turns} waiting={waiting} record={record} about={about} gemini={gemini} onGemini={choose} onAsk={ask} onClear={clear} onClose={() => setOpen(false)} onAttach={on => detach(on ? null : key)} />}
    </Context.Provider>
  );
}

interface SidebarProps { turns: Turn[]; waiting: boolean; record: Opened | null; about: string | null; gemini: boolean; onGemini: (on: boolean) => void; onAsk: (q: string) => void; onClear: () => void; onClose: () => void; onAttach: (on: boolean) => void }

function Sidebar({ turns, waiting, record, about, gemini, onGemini, onAsk, onClear, onClose, onAttach }: SidebarProps) {
  const { data: start } = useApi<ChatStart>(about && record ? `chat?kind=${record.kind}&id=${record.id}` : 'chat');
  const [text, setText] = useState('');
  const field = useRef<HTMLTextAreaElement>(null), log = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    field.current?.focus({ preventScroll: true });
    return () => before?.focus?.({ preventScroll: true });
  }, []);
  useEffect(() => { log.current?.scrollTo({ top: log.current.scrollHeight }); }, [turns.length, waiting]);
  const noun = record?.kind === 'system' ? 'system' : 'recording';
  const send = () => { if (!text.trim() || waiting) return; onAsk(text); setText(''); };
  const used = new Set(turns.map(t => t.text)), ideas = (start?.suggestions ?? []).filter(s => !used.has(s)).slice(0, turns.length ? 2 : 4);
  return (
    <aside className="assistant" aria-label="Security assistant" onKeyDown={e => { if (e.key === 'Escape') { e.stopPropagation(); onClose(); } }}>
      <header><h2>Assistant</h2>{turns.length > 0 && <button className="text-button" onClick={onClear}>Clear chat</button>}<button className="close" onClick={onClose} aria-label="Close the assistant">×</button></header>
      <div className="talk" ref={log} role="log" aria-live="polite">
        {!turns.length && <div className="hello"><p>Ask about web and network security, or a vulnerability by its number.</p><p className="muted small">It searches a library on this computer: the OWASP Top 10, a guide to network attacks, and {start?.covers ?? 'published vulnerabilities'}. Each answer shows what it rests on.</p></div>}
        {turns.map((t, n) => t.role === 'you' ? <p key={n} className="you">{t.text}</p> : <Answer key={n} turn={t} record={about && t.about === about ? record : null} onRetry={n === turns.length - 1 && t.failed ? () => onAsk(turns[n - 1].text) : undefined} />)}
        {waiting && <div className="working" role="status"><i />Looking through the library</div>}
        {ideas.length > 0 && !waiting && <div className="ideas">{ideas.map(i => <button key={i} onClick={() => onAsk(i)}>{i}</button>)}</div>}
      </div>
      <footer>
        {record && <p className="reading small">{about ? <><span>Reading this {noun}: <b>{record.title}</b></span><button className="text-button" onClick={() => onAttach(false)}>Leave it out</button></> : <><span className="muted">Not reading this {noun}</span><button className="text-button" onClick={() => onAttach(true)}>Include it</button></>}</p>}
        <form onSubmit={e => { e.preventDefault(); send(); }}>
          <textarea ref={field} rows={1} value={text} maxLength={1000} placeholder={about ? `Ask about this ${noun}, or anything else` : 'Ask a question'} aria-label="Your question" onChange={e => setText(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }} />
          <button className="button solid" disabled={!text.trim() || waiting}>Ask</button>
        </form>
        {start?.gemini && <label className="check small"><input type="checkbox" checked={gemini} onChange={e => onGemini(e.target.checked)} /><span>Write answers with Gemini<small>{gemini ? 'Your questions, this conversation and short evidence summaries, including addresses, go to Google. Recordings and files never do.' : 'Off. Answers come straight from the library, and nothing leaves this computer.'}</small></span></label>}
      </footer>
    </aside>
  );
}

const Line = ({ line }: { line: Inline[] }) => line.map((p, n) => p.kind === 'strong' ? <strong key={n}>{p.text}</strong> : p.kind === 'em' ? <em key={n}>{p.text}</em> : p.kind === 'code' ? <code key={n}>{p.text}</code> : p.text);

function Code({ text }: { text: string }) {
  const [done, copy] = useCopied();
  return <div className="code"><pre><code>{text}</code></pre><button className="text-button small" onClick={() => copy(text)}>{done ? 'Copied' : 'Copy'}</button></div>;
}

export function Markdown({ text }: { text: string }) {
  return parse(text).map((p, n) => p.kind === 'pre' ? <Code key={n} text={p.text} /> : p.kind === 'p' ? <p key={n}><Line line={p.line} /></p>
    : p.kind === 'ol' ? <ol key={n} start={p.start}>{p.items.map((i, k) => <li key={k}><Line line={i} /></li>)}</ol> : <ul key={n}>{p.items.map((i, k) => <li key={k}><Line line={i} /></li>)}</ul>);
}

const KIND = { guidance: 'Guidance', vulnerability: 'Vulnerability archive', record: 'What is on screen' };

function Answer({ turn, record, onRetry }: { turn: Turn; record: Opened | null; onRetry?: () => void }) {
  const [open, setOpen] = useState<string | null>(null);
  const { reply } = turn;
  if (!reply) return <div className="answer"><p className="problem">{turn.text}</p>{onRetry && <button className="text-button" onClick={onRetry}>Try again</button>}</div>;
  const number = new Map(reply.sources.map((s, n) => [s.id, n + 1])), source = reply.sources.find(s => s.id === open);
  const label = (s: Source) => s.kind === 'guidance' ? `Source ${number.get(s.id)}` : s.kind === 'vulnerability' ? s.id : record?.name(s.id) ?? `From ${s.title}`;
  const general = (b: Block) => reply.by === 'gemini' && !b.cites.length;
  const pick = (s: Source) => { if (s.kind === 'record' && record?.show(s.id)) setOpen(null); else setOpen(open === s.id ? null : s.id); };
  return (
    <div className="answer">
      {reply.blocks.map((b, n) => (
        <div key={n} className="block">
          <Markdown text={b.text} />
          {(b.cites.length > 0 || general(b)) && <p className="cites">{b.cites.map(c => { const s = reply.sources.find(x => x.id === c)!; return <button key={c} aria-expanded={open === c} title={s.title} onClick={() => pick(s)}>{label(s)}</button>; })}{general(b) && <span className="muted">General knowledge, not from the library</span>}</p>}
        </div>
      ))}
      {source && <div className="source"><p className="small muted">{KIND[source.kind]}</p><p><strong>{source.title}</strong></p><p>{source.text}</p>{source.kind === 'vulnerability' && <p><a href={`https://nvd.nist.gov/vuln/detail/${source.id}`} target="_blank" rel="noreferrer">{source.id} in the national database</a></p>}</div>}
      <p className="small muted">{reply.by === 'gemini' ? 'Written by Gemini. Check anything important.' : reply.note ?? (reply.sources.length && reply.sources.every(s => s.kind === 'record') ? 'Straight from the evidence on this computer.' : 'From the library on this computer.')}</p>
    </div>
  );
}
