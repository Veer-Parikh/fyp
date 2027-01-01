'use client';
import { useState } from 'react';
import { CheckForm, ReportForm } from '@/components/scanner/check';
import { useSystem } from '@/components/scanner/frame';
import { api } from '@/lib/api';
import { ago, capital, doorTag, plural } from '@/lib/words';

export default function FindingsPage() {
  const { system, found, select, reload, track, busy } = useSystem();
  const [open, setOpen] = useState<string | null>(found.doors[0]?.id ?? null);
  const [problem, setProblem] = useState('');
  const forget = async (n: number) => { setProblem(''); try { await api(`systems/${system.id}/checks/${n}`, { method: 'DELETE' }); await reload(); } catch (e) { setProblem((e as Error).message); } };
  return (
    <>
      <div className="page-title"><h1>Findings</h1><p>Every door that is open, and what is weak behind it.</p></div>
      {found.doors.length > 0 ? (
        <ul className="doors">
          {found.doors.map(d => {
            const weak = found.weaknesses.filter(w => w.door === d.id), on = open === d.id;
            return (
              <li key={d.id}>
                <button className="door-row" aria-expanded={on} onClick={() => setOpen(on ? null : d.id)}>
                  <span className={`dot${weak.length ? ' full' : ''}`} aria-hidden="true" /><span className="port">{doorTag(d.port)}</span>
                  <span className="what"><strong>{d.label}</strong><small>{d.port ? `${d.product} ${d.version}`.trim() || 'The service did not show its version' : 'From an imported report'}</small></span>
                  <span>{weak.length ? `${capital(weak[0].severity)} at worst` : 'Nothing weak found'}</span><span className="num">{plural(weak.length, 'weak point')}</span>
                </button>
                {on && weak.length > 0 && <ul className="weaknesses">{weak.map(w => <li key={w.id}><button onClick={() => select(w.id)}><span className={`severity ${w.severity}`}>{capital(w.severity)}</span><span><strong>{w.title}</strong><small>{w.evidence}</small></span></button></li>)}</ul>}
              </li>
            );
          })}
        </ul>
      ) : <p className="calm">{found.scans.length ? 'No open doors or weak points were found.' : busy ? 'The first results are on their way.' : 'Nothing has been checked yet.'}</p>}
      {found.hidden_doors > 0 && <p className="muted small possible">The {found.doors.length} riskiest doors are listed. {plural(found.hidden_doors, 'more door')} {found.hidden_doors === 1 ? 'is' : 'are'} not shown.</p>}
      {found.possible.length > 0 && <p className="muted small possible">The archive also holds flaws for these products that don’t name this exact version: {found.possible.map(p => `${p.product} (${p.count})`).join(', ')}. They are not counted in the risk.</p>}
      {found.scans.length > 0 && (
        <section className="checked">
          <h2>What was checked</h2>
          {problem && <p className="problem" role="alert">{problem}</p>}
          <ul>{found.scans.map((s, n) => <li key={s.id} className={s.replaced ? 'muted' : undefined}><strong>{s.name}</strong><span>{s.kind === 'import' ? s.file : capital(s.covered)}{s.replaced ? '. A newer check covers this' : ''}{s.incomplete ? '. It ran out of time, so some results may be missing' : ''}{s.shortened ? `. It had too many findings, so only the ${s.weakness_count.toLocaleString('en')} most serious were kept` : ''}</span><span className="muted">{s.services.length ? plural(s.services.length, 'open door') : plural(s.weakness_count, 'weak point')}</span><span className="muted">{ago(s.added)}</span><button className="text-button" disabled={busy} onClick={() => forget(n + 1)}>Remove</button></li>)}</ul>
        </section>
      )}
      <div className="two" id="check">
        <section><h2>Check {system.target || 'it'} again</h2><p className="muted">A newer check replaces what an older one said, and the overview shows what changed.</p><CheckForm system={system} onStarted={s => { track(s.job); scrollTo({ top: 0, behavior: 'smooth' }); }} /></section>
        <ReportForm system={system} onDone={reload} />
      </div>
    </>
  );
}
