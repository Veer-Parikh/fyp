'use client';
import { useEffect, useMemo, useState } from 'react';
import { useInvestigation } from '@/components/investigation';
import { Anaglyph } from '@/components/logo';
import { api } from '@/lib/api';
import type { Fix, Level } from '@/lib/types';

interface Plan { chosen: string[]; score: number; level: Level; open_paths: string[]; closed_doors: string[] }

export default function FixesPage() {
  const { item, host } = useInvestigation();
  const { story } = item;
  const steps = useMemo(() => story.fixes.filter(f => !f.alternative), [story]), others = useMemo(() => story.fixes.filter(f => f.alternative), [story]);
  const [chosen, choose] = useState<Set<string>>(new Set());
  const [plan, setPlan] = useState<Plan | null>(null);
  const [copied, setCopied] = useState(false);
  const key = [...chosen].sort().join('|');
  useEffect(() => {
    const control = new AbortController();
    api<Plan>(`investigations/${item.id}/simulate`, { method: 'POST', json: { fixes: key ? key.split('|') : [], host }, signal: control.signal }).then(setPlan).catch(() => {});
    return () => control.abort();
  }, [item.id, host, key]);
  if (!story.fixes.length) return <div className="empty"><h1>Nothing to fix yet</h1><p>{story.gaps.no_scan ? 'Check a system first. Fixes come from the weak points that are found.' : 'No weak points are known. That is good news, within what was checked.'}</p></div>;
  const toggle = (id: string) => choose(old => { const next = new Set(old); if (!next.delete(id)) next.add(id); return next; });
  const score = plan?.score ?? story.risk.score, apart = score / 34;
  const copy = async () => {
    const list = (chosen.size ? story.fixes.filter(f => chosen.has(f.id)) : steps).map((f, n) => `${n + 1}. ${f.title}\n${f.steps.map(s => `   - ${s}`).join('\n')}`).join('\n\n');
    await navigator.clipboard.writeText(`${item.title}\n\n${list}\n`);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };
  return (
    <div className="fixes">
      <div>
        <div className="page-title"><h1>Fixes</h1><p>In the order that removes the most risk for the least effort. Tick one to see what it would change.</p></div>
        <ol className="fix-list">{steps.map((f, n) => <Row key={f.id} fix={f} number={n + 1} on={chosen.has(f.id)} onToggle={() => toggle(f.id)} />)}</ol>
        {others.length > 0 && <><h2>Other ways to get there</h2><p className="muted">These add nothing once the steps above are done. Pick one if a step isn’t possible, for example when a door has to stay open.</p><ul className="fix-list">{others.map(f => <Row key={f.id} fix={f} on={chosen.has(f.id)} onToggle={() => toggle(f.id)} />)}</ul></>}
      </div>
      <aside className="outcome" aria-live="polite">
        <p className="risk-big"><Anaglyph apart={apart}>{String(Math.round(score))}</Anaglyph><span>{chosen.size ? `would be left of ${Math.round(story.risk.score)}` : `${story.risk.level} risk, out of 100`}</span></p>
        <div className="fall" aria-hidden="true"><i style={{ width: `${story.risk.score}%` }} /><b style={{ width: `${score}%` }} /></div>
        <ul className="rings" aria-label="Doors">
          {story.doors.slice(0, 12).map(d => {
            const shut = plan?.closed_doors.includes(d.id), weak = story.weaknesses.some(w => w.door === d.id && plan?.open_paths.includes(w.id));
            return <li key={d.id} className={shut ? 'shut' : undefined}><span className={`sides together ${weak ? 'red' : ''} ${d.activity.length && !shut ? 'cyan' : ''}`} aria-hidden="true"><i /><i /></span><span>{d.label}<small>{shut ? 'Closed' : weak ? 'Still weak' : 'Nothing known left'}</small></span></li>;
          })}
        </ul>
        {score < 1 && <p className="small muted">Zero means nothing is left among what Parallax knows about. It is not a promise that the system is safe.</p>}
        <div className="row"><button className="button solid" onClick={() => choose(chosen.size ? new Set() : new Set(steps.map(f => f.id)))}>{chosen.size ? 'Clear' : 'Try all of them'}</button><button className="button quiet" onClick={copy}>{copied ? 'Copied' : 'Copy the list'}</button></div>
      </aside>
    </div>
  );
}

function Row({ fix, number, on, onToggle }: { fix: Fix; number?: number; on: boolean; onToggle: () => void }) {
  return (
    <li className={on ? 'chosen' : undefined}>
      <label className="check"><input type="checkbox" checked={on} onChange={onToggle} /><span>{number ? `${number}. ` : ''}{fix.title}</span></label>
      <span className="muted">{fix.effort_words}</span>
      <div><p>{fix.why}</p><details><summary>How to do it</summary><ol className="steps">{fix.steps.map(s => <li key={s}>{s}</li>)}</ol></details></div>
    </li>
  );
}
