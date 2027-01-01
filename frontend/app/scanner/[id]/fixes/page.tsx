'use client';
import { useEffect, useMemo, useState } from 'react';
import { useCopied } from '@/components/parts';
import { useSystem } from '@/components/scanner/frame';
import { api } from '@/lib/api';
import type { Fix, Plan } from '@/lib/types';
import { doorTag } from '@/lib/words';

export default function FixesPage() {
  const { system, found } = useSystem();
  const steps = useMemo(() => found.fixes.filter(f => !f.alternative), [found]), others = useMemo(() => found.fixes.filter(f => f.alternative), [found]);
  const [chosen, choose] = useState<Set<string>>(new Set());
  const [plan, setPlan] = useState<Plan | null>(null);
  const [copied, copy] = useCopied();
  const key = [...chosen].sort().join('|');
  useEffect(() => {
    const control = new AbortController();
    api<Plan>(`systems/${system.id}/simulate`, { method: 'POST', json: { fixes: key ? key.split('|') : [] }, signal: control.signal }).then(setPlan).catch(() => {});
    return () => control.abort();
  }, [system, key]);
  if (!found.fixes.length) return <div className="empty"><h1>Nothing to fix</h1><p>{found.scans.length ? 'No weak points are known. That is good news, within what was checked.' : 'Check the system first. Fixes come from the weak points that are found.'}</p></div>;
  const toggle = (id: string) => choose(old => { const next = new Set(old); if (!next.delete(id)) next.add(id); return next; });
  const score = plan?.score ?? found.risk.score;
  const list = () => (chosen.size ? found.fixes.filter(f => chosen.has(f.id)) : steps).map((f, n) => `${n + 1}. ${f.title}\n${f.steps.map(x => `   - ${x}`).join('\n')}`).join('\n\n');
  return (
    <div className="fixes">
      <div>
        <div className="page-title"><h1>Fixes</h1><p>The most serious weak points first, then whatever lowers the risk most for the least effort. Tick one to see what it would change.</p></div>
        <ol className="fix-list">{steps.map((f, n) => <Row key={f.id} fix={f} number={n + 1} on={chosen.has(f.id)} onToggle={() => toggle(f.id)} />)}</ol>
        {others.length > 0 && <><h2>Other ways to get there</h2><p className="muted">These add nothing once the steps above are done. Pick one if a step isn’t possible, for example when a door has to stay open.</p><ul className="fix-list">{others.map(f => <Row key={f.id} fix={f} on={chosen.has(f.id)} onToggle={() => toggle(f.id)} />)}</ul></>}
      </div>
      <aside className="outcome" aria-live="polite">
        <p className="big-number"><b>{Math.round(score)}</b><span>{chosen.size ? `would be left of ${Math.round(found.risk.score)}` : `${found.risk.level} risk, out of 100`}</span></p>
        <div className="fall" aria-hidden="true"><i style={{ width: `${found.risk.score}%` }} /><b style={{ width: `${score}%` }} /></div>
        <ul className="rings" aria-label="Doors">
          {found.doors.slice(0, 12).map(d => {
            const shut = plan?.closed_doors.includes(d.id), weak = plan ? plan.left.some(w => d.weaknesses.includes(w)) : d.weaknesses.length > 0;
            return <li key={d.id} className={shut ? 'shut' : undefined}><span className={`dot${weak ? ' full' : ''}`} aria-hidden="true" /><span>{d.label}{d.port > 0 ? ` ${doorTag(d.port)}` : ''}<small>{shut ? 'Closed' : weak ? 'Still weak' : 'Nothing known left'}</small></span></li>;
          })}
        </ul>
        {score < 1 && <p className="small muted">Zero means nothing is left among what Parallax knows about. It is not a promise that the system is safe.</p>}
        <div className="row"><button className="button solid" onClick={() => choose(chosen.size ? new Set() : new Set(steps.map(f => f.id)))}>{chosen.size ? 'Clear' : 'Try all of them'}</button><button className="button quiet" onClick={() => copy(`${system.title}\n\n${list()}\n`)}>{copied ? 'Copied' : 'Copy the list'}</button></div>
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
