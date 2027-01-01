'use client';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Loading, Notice } from '@/components/parts';
import { CheckForm, ReportForm } from '@/components/scanner/check';
import { useApi } from '@/lib/api';
import type { SystemRow } from '@/lib/types';
import { ago, plural, severities } from '@/lib/words';

export default function ScannerPage() {
  const go = useRouter(), { data: rows, error } = useApi<SystemRow[]>('systems', 4000);
  if (!rows) return error ? <div className="page"><Notice tone="bad">{error}</Notice></div> : <Loading />;
  return (
    <div className="page">
      <title>Vulnerability scanner, Parallax</title>
      <div className="page-title"><h1>Find out what’s weak before someone else does</h1><p>Give it an address. It finds the open doors, matches them with known flaws, and tells you what to fix first.</p></div>
      <div className="two start"><CheckForm onStarted={s => go.push(`/scanner/${s.id}`)} /><ReportForm /></div>
      <section>
        <h2>Systems</h2>
        {!rows.length && <p className="calm muted">No system has been checked yet.</p>}
        <ul className="list systems">
          {rows.map(r => (
            <li key={r.id}>
              <Link href={`/scanner/${r.id}`}>
                <span className="score"><b>{r.checks ? Math.round(r.risk.score) : '–'}</b><small>{r.checks ? r.risk.level : ''}</small></span>
                <span className="what"><strong>{r.title}</strong><small>{r.job ? r.job.stage : r.problem ? 'The last check did not finish' : r.headline}</small></span>
                <span className="next">{r.next ? <>{r.next}<small>to do first</small></> : ''}</span>
                <span>{plural(r.doors, 'open door')}<small>{severities(r.severities) || 'nothing weak'}</small></span>
                <span className="when">{ago(r.updated)}</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
