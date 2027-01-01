'use client';
import { useEffect, useRef } from 'react';
import { actorsOf } from '@/lib/map';
import type { Factor, Story } from '@/lib/types';
import { amount, capital, CONSEQUENCE, doorName, plural, sure } from '@/lib/words';

export function Contributions({ factors, limit = 6, attack, flipped }: { factors: Factor[]; limit?: number; attack: string; flipped?: boolean }) {
  const rows = factors.slice(0, limit), top = Math.max(.01, ...rows.map(f => Math.abs(f.push)));
  return (
    <div className="contributions">
      <div className="scale small muted"><span>Points {flipped ? 'away' : 'to ordinary'}</span><span>Points to {attack === attack.toUpperCase() || /^(SYN|UDP)/.test(attack) ? attack : attack.toLowerCase()}</span></div>
      <ul>
        {rows.map(f => (
          <li key={f.feature} title={`Push ${f.push.toFixed(2)}`}>
            <span>{f.name}<small>{amount(f.value, f.unit)}, ordinary is {amount(f.normal, f.unit)}</small></span>
            <span className="bar" aria-label={`${f.push > 0 ? 'Towards' : 'Away from'} ${attack.toLowerCase()}, strength ${Math.abs(f.push).toFixed(1)}`}><i className={f.push > 0 ? 'toward' : 'away'} style={{ width: `${(Math.abs(f.push) / top) * 50}%` }} /></span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Explains whatever was picked. Works the same from the map, a list or a cited answer. */
export function Inspector({ story, selected, onSelect, onClose }: { story: Story; selected: string; onSelect: (id: string) => void; onClose: () => void }) {
  const panel = useRef<HTMLElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    panel.current?.focus({ preventScroll: true });
    return () => before?.focus?.({ preventScroll: true });
  }, []);
  useEffect(() => {
    panel.current?.scrollTo(0, 0);
    const key = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    addEventListener('keydown', key);
    return () => removeEventListener('keydown', key);
  }, [selected, onClose]);
  const body = describe(story, selected, onSelect);
  if (!body) return null;
  return (
    <aside className={`inspector ${body.side}`} ref={panel} tabIndex={-1} aria-label={body.title}>
      <button className="close" onClick={onClose} aria-label="Close">×</button>
      <h2>{body.title}</h2>
      {body.content}
    </aside>
  );
}

function describe(story: Story, id: string, pick: (id: string) => void): { title: string; side: string; content: React.ReactNode } | null {
  const ref = (key: string, text: string) => <button key={key} className="ref-line" onClick={() => pick(key)}>{text}</button>;
  const d = story.detections.find(x => x.id === id);
  if (d) {
    const e = d.explanation, name = d.label === 'unclear' ? 'an attack' : d.title;
    return { title: d.title, side: 'cyan', content: <>
      <p className="lead">{d.headline}</p><p>{d.meaning}</p>
      <h3>Why it was flagged</h3><ol className="reasons">{e.reasons.map(r => <li key={r}>{r}</li>)}</ol>
      <Contributions factors={e.factors} attack={name} />
      <p className="small muted">{capital(sure(d.confidence))}, judged on ten seconds of traffic.</p>
      <h3>What would have changed its mind</h3><p>{e.flip_sentence}</p>
      {e.unfamiliar.length > 0 && <p className="small">Far outside what the detector was trained on: {e.unfamiliar.join(', ').toLowerCase()}. Treat the confidence with care.</p>}
      {d.technique && <p className="small"><a href={`https://attack.mitre.org/techniques/${d.technique[0].replace('.', '/')}/`} target="_blank" rel="noreferrer">MITRE ATT&amp;CK {d.technique[0]}, {d.technique[1]}</a></p>}
    </> };
  }
  const w = story.weaknesses.find(x => x.id === id);
  if (w) {
    const door = story.doors.find(x => x.id === w.door)!, path = story.paths.find(p => p.weakness === id), fix = story.fixes.find(f => f.removes.includes(id)) ?? story.fixes.find(f => f.closes.includes(w.door));
    return { title: w.title, side: w.source === 'Both angles' ? 'white' : 'red', content: <>
      <p className="lead">{w.detail}</p>
      <h3>How we know</h3><p>{w.evidence}</p>
      {w.source === 'Both angles' && <p className="small">Neither a scan nor a recording shows this alone. It appears when the two are lined up.</p>}
      <dl className="facts"><div><dt>Severity</dt><dd>{capital(w.severity)}{w.score ? `, ${w.score} out of 10` : ''}</dd></div><div><dt>Found by</dt><dd>{w.source}</dd></div><div><dt>Could lead to</dt><dd>{CONSEQUENCE[w.consequence]}</dd></div></dl>
      {path && <><h3>How it adds to the risk</h3><p>{door.pressure_words} ({path.pressure.toFixed(2)}) times {w.severity} severity ({path.severity.toFixed(2)}){path.chance < path.pressure * path.severity - .001 ? ', counted at a quarter because something worse is behind the same door' : ''}.</p></>}
      {fix && <><h3>What fixes it</h3><p>{fix.title}. {fix.effort_words}.</p></>}
      {w.cve && <p className="small"><a href={`https://nvd.nist.gov/vuln/detail/${w.cve}`} target="_blank" rel="noreferrer">{w.cve} in the national database</a></p>}
      {ref(door.id, `Behind ${doorName(door)}`)}
    </> };
  }
  const door = story.doors.find(x => x.id === id);
  if (door) {
    return { title: doorName(door), side: door.activity.length && door.weaknesses.length ? 'white' : door.activity.length ? 'cyan' : 'red', content: <>
      <p className="lead">{door.product ? `Runs ${door.product} ${door.version}. ` : ''}{door.pressure_words}.</p>
      {door.activity.length > 0 && <><h3>Who tried it</h3>{door.activity.map(a => ref(a, story.detections.find(x => x.id === a)!.title))}</>}
      <h3>{door.weaknesses.length ? plural(door.weaknesses.length, 'weak point') : 'No weak points known'}</h3>
      {door.weaknesses.length ? door.weaknesses.map(x => ref(x, story.weaknesses.find(y => y.id === x)!.title)) : <p>{door.seen_by.includes('scan') ? 'The scan found nothing wrong here.' : 'This door was seen in the recording. Scan the system to check what is behind it.'}</p>}
    </> };
  }
  const c = story.consequences.find(x => x.id === id);
  if (c) {
    const paths = story.paths.filter(p => p.consequence === id).sort((a, b) => b.chance - a.chance).slice(0, 8);
    return { title: c.title, side: 'red', content: <><p className="lead">These weak points could lead here, the most pressing first.</p>{paths.map(p => { const x = story.weaknesses.find(y => y.id === p.weakness)!; return ref(x.id, x.title); })}</> };
  }
  const a = actorsOf(story.detections).find(x => x.id === id);
  if (a) return { title: a.name, side: 'cyan', content: <><p className="lead">{a.detections.length > 1 ? 'Did these, in this order.' : 'Did this.'}</p>{a.detections.map(x => ref(x, story.detections.find(y => y.id === x)!.title))}<p className="small muted">An address is not a person. It may be a hacked machine or a shared connection.</p></> };
  return null;
}
