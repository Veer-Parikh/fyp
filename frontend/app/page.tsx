'use client';
import Link from 'next/link';
import { useState } from 'react';
import { Loading, Notice } from '@/components/chrome';
import { Inspector } from '@/components/inspector';
import { Anaglyph } from '@/components/logo';
import { NewInvestigation } from '@/components/new';
import { StoryMap } from '@/components/storymap';
import { useApi } from '@/lib/api';
import type { Investigation, Summary } from '@/lib/types';
import { ago, plural } from '@/lib/words';

export default function Home() {
  const { data: rows, error } = useApi<Summary[]>('investigations', 15000);
  const lead = rows?.find(r => r.attacks.length && r.weaknesses) ?? rows?.find(r => r.host);
  const { data: item } = useApi<Investigation>(lead ? `investigations/${lead.id}` : null);
  const [selected, select] = useState<string | null>(null);
  const [adding, add] = useState(false);
  if (!rows) return error ? <div className="page"><Notice tone="bad">{error}</Notice></div> : <Loading />;
  return (
    <div className="page home">
      <section className="intro">
        <h1>See what’s open and what’s attacking it, lined up</h1>
        <div>
          <p>One eye on a system’s open doors. The other on who is trying them. Where the two views meet is what to fix first.</p>
          <div className="row"><button className="button solid" onClick={() => add(true)}>New investigation</button><Link className="button quiet" href="/live">Watch live traffic</Link></div>
        </div>
      </section>
      {item && (
        <section className="lead" aria-label={item.title}>
          <div className="lead-head">
            <div><h2><Link href={`/i/${item.id}`}>{item.story.headline}</Link></h2><p className="muted">{item.title}{item.origin === 'demo' ? ', a real attack on a safe decoy that comes with Parallax' : ''}</p></div>
            <p className="risk-small"><Anaglyph>{String(Math.round(item.story.risk.score))}</Anaglyph><span>risk out of 100</span></p>
          </div>
          <StoryMap story={item.story} captures={item.captures} selected={selected} onSelect={select} allDoors={`/i/${item.id}/exposure`} allActivity={`/i/${item.id}/activity`} />
        </section>
      )}
      {rows.length > 0 && (
        <section>
          <h2>Investigations</h2>
          <ul className="list">
            {rows.map(r => (
              <li key={r.id}>
                <Link href={`/i/${r.id}`}>
                  <span className={`sides ${r.weaknesses ? 'red' : ''} ${r.attacks.length ? 'cyan' : ''}`} aria-hidden="true"><i /><i /></span>
                  <span className="what"><strong>{r.title}</strong><small>{r.headline}</small></span>
                  <span className="count">{plural(r.attacks.length, 'attack')}<small>{plural(r.weaknesses, 'weak point')}</small></span>
                  <span className="count">Risk {Math.round(r.risk.score)}<small>{r.risk.level}</small></span>
                  <span className="count when">{ago(r.updated)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
      {rows.length === 0 && <div className="empty"><h2>No investigations yet</h2><p>Start with a recording of network traffic, or an address on your own network. The practice lab gives you a safe attack to watch.</p></div>}
      {selected && item && <Inspector story={item.story} selected={selected} onSelect={select} onClose={() => select(null)} />}
      {adding && <NewInvestigation onClose={() => add(false)} />}
    </div>
  );
}
