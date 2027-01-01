'use client';
import Link from 'next/link';
import { Notice } from '@/components/chrome';
import { useInvestigation } from '@/components/investigation';
import { Anaglyph } from '@/components/logo';
import { StoryMap } from '@/components/storymap';
import { api } from '@/lib/api';

export default function StoryPage() {
  const { item, selected, select, reload, busy } = useInvestigation();
  const { story } = item, base = `/i/${item.id}`;
  const steps = story.fixes.filter(f => !f.alternative).slice(0, 3);
  const join = async () => { await api(`investigations/${item.id}`, { method: 'PATCH', json: { same_system: true } }); reload(); };
  if (!story.host) return (
    <div className="empty">
      <h1>{busy ? 'Working on it' : story.headline}</h1>
      <p>{busy ? 'The story appears here as soon as the first check finishes.' : story.summary}</p>
      {!busy && <div className="row"><Link className="button solid" href={`${base}/exposure`}>Check a system</Link><Link className="button quiet" href={`${base}/activity`}>Add recorded traffic</Link></div>}
    </div>
  );
  return (
    <>
      <section className="headline">
        <div><h1>{story.headline}</h1><p>{story.summary}</p></div>
        <p className="risk-big"><Anaglyph apart={story.risk.score / 30}>{String(Math.round(story.risk.score))}</Anaglyph><span>{story.risk.level} risk,<br />out of 100</span></p>
      </section>
      {story.gaps.no_scan && !busy && <Notice action={<Link className="button quiet" href={`${base}/exposure`}>Check the system</Link>}>This is one angle. Check {story.host} to see what the attacker could find.</Notice>}
      {story.gaps.no_capture && !busy && <Notice action={<Link className="button quiet" href={`${base}/activity`}>Add traffic</Link>}>This is one angle. Add recorded traffic to see whether anyone is trying these doors.</Notice>}
      {story.gaps.different_systems && <Notice action={<button className="button quiet" onClick={join}>They’re the same system</button>}>The scan and the recording show different addresses, so they can’t be lined up. One system can have two addresses, for example inside and outside a router.</Notice>}
      <StoryMap story={story} captures={item.captures} selected={selected} onSelect={select} allDoors={`${base}/exposure`} allActivity={`${base}/activity`} />
      {steps.length > 0 && (
        <section className="first-steps">
          <h2>Do these first</h2>
          <ol>{steps.map(f => <li key={f.id}><strong>{f.title}</strong><span>{f.effort_words}</span><span className="drop">{Math.round(f.before)} to {Math.round(f.after)}</span></li>)}</ol>
          <Link className="button" href={`${base}/fixes`}>Plan the fixes</Link>
        </section>
      )}
    </>
  );
}
