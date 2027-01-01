'use client';
import { useState } from 'react';
import { Contributions } from '@/components/ids/contributions';
import { useRecording } from '@/components/ids/frame';
import { AttackMap } from '@/components/ids/map';
import { Timeline } from '@/components/ids/timeline';
import { clock, sure } from '@/lib/words';

export default function WhatHappenedPage() {
  const { recording, told, selected, select } = useRecording();
  const [now, setNow] = useState<number | null>(null);
  const first = told.detections.find(d => d.id === told.first), order = first ? [first, ...told.detections.filter(d => d !== first)] : [];
  const reached = (ids: string[]) => told.detections.filter(d => ids.includes(d.id) && (now === null || d.offset <= now));
  return (
    <>
      <section className="headline"><div><h1>{told.headline}</h1><p>{told.summary}</p></div></section>
      {told.detections.length > 0 && (
        <>
          <ol className="stages" aria-label="How far it went">
            {told.stages.map(s => { const here = reached(s.detections), names = [...new Set(here.map(d => d.title))]; return <li key={s.id} className={here.length ? 'reached' : undefined}><strong>{s.title}</strong><small>{names.join(', ') || (s.detections.length ? 'Not yet' : 'Not seen')}</small></li>; })}
          </ol>
          <AttackMap attacks={told.detections} now={now} selected={selected} onSelect={select} more="#attacks" />
        </>
      )}
      <Timeline recording={recording} now={now} onNow={setNow} onSelect={select} />
      {order.length > 0 && (
        <section id="attacks">
          <h2>{order.length > 1 ? 'Deal with them in this order' : 'What to do about it'}</h2>
          <ol className="detections">
            {order.map(d => (
              <li key={d.id}>
                <div>
                  <h3>{d.title}<small>{clock(d.offset)} in, {sure(d.confidence)}</small></h3>
                  <p>{d.headline} {d.outcome}</p>
                  <ol className="steps">{d.response.map(r => <li key={r}>{r}</li>)}</ol>
                </div>
                <div>
                  <h4>Why it was flagged</h4>
                  <ol className="reasons">{d.explanation.reasons.map(r => <li key={r}>{r}</li>)}</ol>
                  <Contributions factors={d.explanation.factors} limit={4} attack={d.label === 'unclear' ? 'an attack' : d.title} />
                  <button className="text-button" onClick={() => select(d.id)}>Full explanation</button>
                </div>
              </li>
            ))}
          </ol>
        </section>
      )}
    </>
  );
}
