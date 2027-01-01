'use client';
import Link from 'next/link';
import { useState } from 'react';
import { useAssistant } from '@/components/assistant';
import { Lanes, lanesHeight } from '@/components/ids/timeline';
import { useApi, useWidth } from '@/lib/api';
import type { ChatStart, RecordingRow, System, SystemRow } from '@/lib/types';
import { ATTACK, doorTag } from '@/lib/words';

/** Two separate tools, one lens each. What a lens shows is that tool's latest work and nothing from the other. */
export default function FrontDoor() {
  return (
    <div className="front">
      <h1 className="hidden">Parallax</h1>
      <div className="lenses"><ScannerLens /><DetectionLens /></div>
      <AskBar />
    </div>
  );
}

function ScannerLens() {
  const { data: rows, error } = useApi<SystemRow[]>('systems', 15000);
  const latest = rows?.find(r => r.checks > 0), { data: system } = useApi<System>(latest ? `systems/${latest.id}` : null);
  return (
    <section className="lens red">
      <div className="lens-text"><h2>Vulnerability scanner</h2><p>Checks a system for open doors and known flaws, and tells you what to fix first.</p></div>
      <div className="view">
        {latest && system && <>
          <ul className="door-rings" aria-label="Open doors. Filled ones have weak points.">{system.assessment.doors.slice(0, 5).map(d => <li key={d.id} className={d.weaknesses.length ? 'weak' : undefined}><b>{doorTag(d.port)}</b><span>{d.label}</span></li>)}</ul>
          <p><Link href={`/scanner/${latest.id}`}>{latest.headline}</Link></p>
        </>}
        {rows && !latest && <p>Nothing has been checked yet.</p>}{error && <p role="alert">{error}</p>}
      </div>
      <Link className="button" href="/scanner">Check a system</Link>
    </section>
  );
}

function DetectionLens() {
  const { data: rows, error } = useApi<RecordingRow[]>('recordings', 15000);
  const latest = rows?.find(r => r.attacks.length) ?? rows?.[0];
  const lanes = latest ? [...latest.attacks.filter(a => latest.timeline.attacks[a]).slice(0, 3).map(a => [a, latest.timeline.attacks[a]] as [string, number[]]), ['ordinary', latest.timeline.ordinary] as [string, number[]]] : [];
  return (
    <section className="lens cyan">
      <div className="lens-text"><h2>Intrusion detection</h2><p>Reads network traffic, names the attacks in it, and explains how it can tell.</p></div>
      <div className="view">
        {latest && <>
          <Traffic lanes={lanes} />
          <p><Link href={`/ids/${latest.id}`}>{latest.headline}</Link></p>
        </>}
        {rows && !latest && <p>No recording has been looked through yet.</p>}{error && <p role="alert">{error}</p>}
      </div>
      <div className="row"><Link className="button" href="/ids">Look through traffic</Link><Link className="button line" href="/ids/live">Watch live</Link></div>
    </section>
  );
}

function Traffic({ lanes }: { lanes: [string, number[]][] }) {
  const [box, width] = useWidth<HTMLDivElement>();
  return <div className="lanes"><div>{lanes.map(([k]) => <span key={k}>{ATTACK[k] ?? 'Ordinary'}</span>)}</div><div ref={box} className="plot">{width > 0 && <svg width={width} height={lanesHeight(lanes.length)} aria-hidden="true"><Lanes lanes={lanes} width={width} /></svg>}</div></div>;
}

function AskBar() {
  const { ask, open } = useAssistant(), { data: start } = useApi<ChatStart>('chat'), [text, setText] = useState('');
  return (
    <section className="ask-bar">
      <h2>Ask about security</h2>
      <div>
        <form onSubmit={e => { e.preventDefault(); ask(text); setText(''); }}><input value={text} maxLength={1000} onChange={e => setText(e.target.value)} placeholder="How does an attack work? What is CVE-2021-41773?" aria-label="Your question" /><button className="button solid" disabled={!text.trim()}>Ask</button></form>
        {!open && <div className="ideas">{start?.suggestions.slice(0, 3).map(s => <button key={s} onClick={() => ask(s)}>{s}</button>)}</div>}
      </div>
    </section>
  );
}
