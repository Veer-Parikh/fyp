'use client';
import { useEffect, useRef, useState } from 'react';
import { useInvestigation } from '@/components/investigation';
import { api, useApi } from '@/lib/api';
import { doorName } from '@/lib/words';

interface Answer { lines: { text: string; cites: string[] }[]; sources: { id: string; title: string; text: string }[]; by: string; answered: boolean; note?: string }

export default function AskPage() {
  const { item, host, select } = useInvestigation();
  const { data: ideas } = useApi<string[]>(`investigations/${item.id}/suggestions${host ? `?host=${encodeURIComponent(host)}` : ''}`);
  const [talk, setTalk] = useState<{ question: string; answer?: Answer; problem?: string }[]>([]);
  const [text, setText] = useState('');
  const [gemini, setGemini] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { if (talk.length) end.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }, [talk]);
  const waiting = talk.length > 0 && !talk.at(-1)!.answer && !talk.at(-1)!.problem;
  async function ask(question: string) {
    if (!question.trim() || waiting) return;
    setText('');
    setTalk(t => [...t, { question }]);
    const finish = (x: object) => setTalk(t => [...t.slice(0, -1), { question, ...x }]);
    try { finish({ answer: await api<Answer>(`investigations/${item.id}/ask`, { method: 'POST', json: { question, host, gemini } }) }); } catch (e) { finish({ problem: (e as Error).message }); }
  }
  const { story } = item;
  const name = (id: string) => story.detections.find(d => d.id === id)?.title ?? story.weaknesses.find(w => w.id === id)?.title ?? (d => d && doorName(d))(story.doors.find(d => d.id === id));
  return (
    <div className="ask">
      <div className="page-title"><h1>Ask</h1><p>Answers come from this investigation, the vulnerability archive and OWASP guidance. Each one shows what it rests on.</p></div>
      <div className="talk" aria-live="polite">
        {talk.map((t, n) => (
          <article key={n}>
            <h2>{t.question}</h2>
            {t.problem && <p className="problem">{t.problem}</p>}
            {!t.answer && !t.problem && <div className="working"><i />Looking through the evidence</div>}
            {t.answer && <>
              {t.answer.lines.map((l, k) => <p key={k}>{l.text} {l.cites.map(c => name(c) ? <button key={c} className="cite" title={name(c)} onClick={() => select(c)}>{c}</button> : <a key={c} className="cite" href={`#source-${n}-${c}`}>{c}</a>)}</p>)}
              {t.answer.sources.length > 0 && <ul className="sources">{t.answer.sources.map(s => <li key={s.id} id={`source-${n}-${s.id}`}><span className="cite">{s.id}</span>{s.title}</li>)}</ul>}
              {t.answer.note && <p className="small muted">{t.answer.note}</p>}
              {t.answer.by !== 'Parallax' && <p className="small muted">Worded by {t.answer.by}.</p>}
            </>}
          </article>
        ))}
        <div ref={end} />
      </div>
      <div className="ideas">{(ideas ?? []).filter(i => !talk.some(t => t.question === i)).map(i => <button key={i} className="button quiet" onClick={() => ask(i)}>{i}</button>)}</div>
      <form className="ask-form" onSubmit={e => { e.preventDefault(); ask(text); }}>
        <input value={text} onChange={e => setText(e.target.value)} maxLength={500} placeholder="Ask about this investigation" aria-label="Your question" />
        <button className="button solid" disabled={!text.trim() || waiting}>Ask</button>
      </form>
      {item.gemini && <label className="check small"><input type="checkbox" checked={gemini} onChange={e => setGemini(e.target.checked)} /><span>Let Gemini word the answers<small>Sends your question and short evidence summaries, including addresses, to Google. Never recordings or files.</small></span></label>}
    </div>
  );
}
