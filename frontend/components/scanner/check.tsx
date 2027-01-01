'use client';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { FilePick } from '@/components/file';
import { api, useApi } from '@/lib/api';
import type { Job } from '@/lib/types';
import { plural } from '@/lib/words';

interface Practice { address: string | null; zap: boolean; public_targets: boolean }
interface Started { id: string; job: Job }
const KINDS = [
  ['ports', 'Open doors and versions', 'Connects to each port, asks the service what it is, and looks its version up in the archive of known flaws. Uses Nmap.'],
  ['web', 'Website settings', 'Visits up to 25 pages and reads headers, cookies and forms. Sends nothing harmful.'],
  ['zap', 'Deeper website check', 'Uses OWASP ZAP to visit more pages and apply its passive rules.'],
] as const;

/** Starts a check. Given a system, it checks that one again. */
export function CheckForm({ system, onStarted }: { system?: { id: string; target: string }; onStarted: (s: Started) => void }) {
  const { data: practice } = useApi<Practice>('systems/practice');
  const [target, setTarget] = useState('');
  const [kinds, setKinds] = useState<string[]>(['ports', 'web']);
  const [full, setFull] = useState(false);
  const [mine, setMine] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');
  async function start(json: object) {
    setBusy(true);
    setProblem('');
    try { onStarted(await api<Started>(system ? `systems/${system.id}/checks` : 'systems', { method: 'POST', json })); } catch (e) { setProblem((e as Error).message); }
    setBusy(false);
  }
  const flip = (id: string) => setKinds(k => (k.includes(id) ? k.filter(x => x !== id) : [...k, id]));
  return (
    <form className="check-form" onSubmit={e => { e.preventDefault(); start({ target: system ? '' : target.trim(), checks: kinds, mode: full ? 'full' : 'quick', confirmed: mine }); }}>
      {!system && <label className="address">Address of the system<input required value={target} onChange={e => setTarget(e.target.value)} placeholder="192.168.1.10 or http://server.local:8080" autoComplete="off" spellCheck={false} /></label>}
      <fieldset><legend>What to check</legend>
        {KINDS.map(([id, name, text]) => { const off = id === 'zap' && !practice?.zap; return <label key={id} className={`check${off ? ' disabled' : ''}`}><input type="checkbox" checked={kinds.includes(id) && !off} disabled={off} onChange={() => flip(id)} /><span>{name}<small>{off ? 'Not running. Start it with: docker compose --profile zap up -d' : text}</small></span></label>; })}
        {kinds.includes('ports') && <label className="check"><input type="checkbox" checked={full} onChange={e => setFull(e.target.checked)} /><span>All 65,535 ports<small>Takes several minutes. Otherwise it tries the first 10,000 and two common databases.</small></span></label>}
      </fieldset>
      <label className="check"><input type="checkbox" checked={mine} onChange={e => setMine(e.target.checked)} /><span>I own this system or have permission to check it</span></label>
      {problem && <p className="problem" role="alert">{problem}</p>}
      <div className="row">
        <button className="button solid" disabled={busy || !mine || !kinds.length || (!system && !target.trim())}>{busy ? 'Starting' : system ? 'Check again' : 'Start check'}</button>
        {!system && practice?.address && <button type="button" className="button quiet" disabled={busy} onClick={() => start({ target: practice.address, checks: ['ports', 'web'], confirmed: true })}>Try it on the practice decoy</button>}
      </div>
      {!system && practice && !practice.public_targets && <p className="small muted">Works on your own machine and private networks. Public addresses are refused.</p>}
    </form>
  );
}

/** Brings in what another scanner found. */
export function ReportForm({ system, onDone }: { system?: { id: string }; onDone?: () => void }) {
  const go = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState('');
  const [same, setSame] = useState(false);
  const [busy, setBusy] = useState(false);
  const [said, say] = useState<{ bad: boolean; text: string } | null>(null);
  async function send(e: React.FormEvent) {
    e.preventDefault();
    const body = new FormData();
    body.append('file', file!);
    if (system) body.append('same', String(same)); else body.append('name', name.trim());
    setBusy(true);
    try {
      const r = await api<{ id: string; weaknesses: number; services: number }>(system ? `systems/${system.id}/reports` : 'systems/report', { method: 'POST', body });
      if (!system) return go.push(`/scanner/${r.id}`);
      say({ bad: false, text: `Added ${plural(r.services, 'open door')} and ${plural(r.weaknesses, 'weak point')}.` });
      setFile(null);
      onDone?.();
    } catch (x) { say({ bad: true, text: (x as Error).message }); }
    setBusy(false);
  }
  return (
    <form className="report-form" onSubmit={send}>
      <h2>Bring in a report</h2>
      <p className="muted">Already ran another scanner? Parallax reads its results, looks up the flaws and puts the fixes in order.</p>
      <FilePick file={file} onPick={f => { setFile(f); say(null); }} accept=".xml,.json,.sarif" label="Choose a report" hint="Nmap XML, ZAP JSON or SARIF, up to 20 MB" />
      {file && !system && <label>Name of the system<input value={name} onChange={e => setName(e.target.value)} maxLength={120} placeholder="Leave empty to use the one in the report" /></label>}
      {file && system && <label className="check"><input type="checkbox" checked={same} onChange={e => setSame(e.target.checked)} /><span>It is the same system<small>Tick this if the report shows a different address for this machine.</small></span></label>}
      {said && <p className={said.bad ? 'problem' : undefined} role="status">{said.text}</p>}
      {file && <button className="button solid" disabled={busy}>{busy ? 'Reading' : 'Add report'}</button>}
    </form>
  );
}
