'use client';
import Link from 'next/link';
import { useSystem } from '@/components/scanner/frame';
import { ExposureMap } from '@/components/scanner/map';
import { plural } from '@/lib/words';

export default function OverviewPage() {
  const { system, found, selected, select, busy } = useSystem(), base = `/scanner/${system.id}`, { changes } = found;
  const steps = found.fixes.filter(f => !f.alternative).slice(0, 3);
  if (!found.scans.length) return (
    <div className="empty"><h1>{busy ? `Checking ${system.target}` : found.headline}</h1><p>{busy ? 'Results appear here as each part finishes. You can leave this page.' : found.summary}</p>
      {!busy && <Link className="button solid" href={`${base}/findings#check`}>Start a check</Link>}</div>
  );
  return (
    <>
      <section className="headline">
        <div><h1>{found.headline}</h1><p>{found.summary}</p>
          {changes && <p className="muted">{changes.gone || changes.new ? `Since the check before: ${[changes.gone && `${plural(changes.gone, 'weak point')} gone`, changes.new && `${changes.new} new`].filter(Boolean).join(', ')}.` : 'Nothing changed since the check before.'}</p>}</div>
        <p className="big-number"><b>{Math.round(found.risk.score)}</b><span>{found.risk.level} risk,<br />out of 100</span></p>
      </section>
      {found.doors.length > 0 && <ExposureMap found={found} selected={selected} onSelect={select} more={`${base}/findings`} />}
      {steps.length > 0 && (
        <section className="first-steps">
          <h2>Do these first</h2>
          <ol>{steps.map(f => <li key={f.id}><strong>{f.title}</strong><span>{f.effort_words}</span><span className="drop">{Math.round(f.before)} to {Math.round(f.after)}</span></li>)}</ol>
          <Link className="button solid" href={`${base}/fixes`}>Plan the fixes</Link>
        </section>
      )}
    </>
  );
}
