'use client';
import { useState } from 'react';
import { FilePick } from '@/components/file';
import { useInvestigation } from '@/components/investigation';
import { api } from '@/lib/api';
import type { Job } from '@/lib/types';
import { ago, capital, doorTag, plural } from '@/lib/words';

export default function ExposurePage() {
  const { item, select, reload } = useInvestigation();
  const { story } = item;
  const [open, setOpen] = useState<string | null>(story.doors[0]?.id ?? null);
  const forget = async (n: number) => { await api(`investigations/${item.id}/scans/${n}`, { method: 'DELETE' }); reload(); };
  return (
    <>
      <div className="page-title"><h1>Exposure</h1><p>Every door that is open{story.host ? ` on ${story.host}` : ''}, and what is weak behind it.</p></div>
      {story.doors.length > 0 && (
        <ul className="doors">
          {story.doors.map(d => {
            const weak = story.weaknesses.filter(w => w.door === d.id), on = open === d.id;
            return (
              <li key={d.id}>
                <button className="door-row" aria-expanded={on} onClick={() => setOpen(on ? null : d.id)}>
                  <span className={`sides ${weak.length || d.seen_by.includes('scan') ? 'red' : ''} ${d.activity.length ? 'cyan' : ''} together`} aria-hidden="true"><i /><i /></span>
                  <span className="port">{doorTag(d.port)}</span>
                  <span className="what"><strong>{d.label}</strong><small>{`${d.product} ${d.version}`.trim() || (d.seen_by.includes('scan') ? 'Version not shown by the service' : 'Seen in traffic, not scanned yet')}</small></span>
                  <span>{d.pressure_words}</span><span className="num">{plural(weak.length, 'weak point')}</span>
                </button>
                {on && (
                  <ul className="weaknesses">
                    {weak.map(w => <li key={w.id}><button onClick={() => select(w.id)}><span className={`severity ${w.severity}`}>{capital(w.severity)}</span><span><strong>{w.title}</strong><small>{w.evidence}</small></span></button></li>)}
                    {!weak.length && <li className="muted">{d.seen_by.includes('scan') ? 'Nothing weak was found here.' : 'Check the system to see what is behind this door.'}</li>}
                  </ul>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {story.possible.length > 0 && <p className="muted small possible">The archive also holds flaws for these products that don’t name this exact version: {story.possible.map(p => `${p.product} (${p.count})`).join(', ')}. They are not counted in the risk.</p>}
      <div className="two">
        <ScanForm />
        <ImportForm />
      </div>
      {story.scans.length > 0 && (
        <section>
          <h2>What was checked</h2>
          <ul className="checked">
            {story.scans.map((s, n) => <li key={s.id}><strong>{s.name}</strong><span>{s.kind === 'import' ? s.file : `${s.target}, ${s.covered}`}{s.incomplete ? '. It ran out of time, so some results may be missing' : ''}{s.shortened ? `. It had too many findings, so only the ${s.weakness_count.toLocaleString('en')} most serious were kept` : ''}</span><span className="muted">{s.services.length ? plural(s.services.length, 'open door') : plural(s.weakness_count, 'weak point')}</span><span className="muted">{ago(s.added)}</span><button className="text-button" onClick={() => forget(n + 1)}>Remove</button></li>)}
          </ul>
        </section>
      )}
    </>
  );
}

const KINDS = [
  ['ports', 'Open doors and versions', 'Connects to each port and asks the service what it is. Uses Nmap.'],
  ['web', 'Website settings', 'Visits up to 25 pages and reads headers, cookies and forms. Sends nothing harmful.'],
  ['zap', 'Deeper website check', 'Uses OWASP ZAP to visit more pages and apply its passive rules.'],
] as const;

function ScanForm() {
  const { item, track } = useInvestigation();
  const [target, setTarget] = useState(item.story.host ?? '');
  const [kind, setKind] = useState<string>('ports');
  const [full, setFull] = useState(false);
  const [mine, setMine] = useState(false);
  const [problem, setProblem] = useState('');
  async function start(e: React.FormEvent) {
    e.preventDefault();
    setProblem('');
    try { track(await api<Job>(`investigations/${item.id}/scans`, { method: 'POST', json: { target, kind, mode: full ? 'full' : 'quick', confirmed: mine } })); scrollTo({ top: 0, behavior: 'smooth' }); } catch (x) { setProblem((x as Error).message); }
  }
  return (
    <form className="add" onSubmit={start}>
      <h2>Check a system</h2>
      <label>Address<input required value={target} onChange={e => setTarget(e.target.value)} placeholder="192.168.1.10 or http://server.local:8080" autoComplete="off" spellCheck={false} /></label>
      <fieldset className="choices"><legend>What to check</legend>
        {KINDS.map(([id, name, text]) => { const off = id === 'zap' && !item.zap; return <label key={id} className={`check${off ? ' disabled' : ''}`}><input type="radio" name="kind" checked={kind === id} disabled={off} onChange={() => setKind(id)} /><span>{name}<small>{off ? 'Not running. Start it with: docker compose --profile zap up -d' : text}</small></span></label>; })}
      </fieldset>
      {kind === 'ports' && <label className="check"><input type="checkbox" checked={full} onChange={e => setFull(e.target.checked)} /><span>Check all 65,535 ports<small>Takes several minutes. Otherwise the first 10,000 and two common databases.</small></span></label>}
      <label className="check"><input type="checkbox" checked={mine} onChange={e => setMine(e.target.checked)} />I own this system or have permission to check it</label>
      {problem && <p className="problem" role="alert">{problem}</p>}
      <button className="button solid" disabled={!mine || !target.trim()}>Start check</button>
    </form>
  );
}

function ImportForm() {
  const { item, reload } = useInvestigation();
  const [file, setFile] = useState<File | null>(null);
  const [address, setAddress] = useState('');
  const [said, say] = useState<{ bad: boolean; text: string } | null>(null);
  async function send(e: React.FormEvent) {
    e.preventDefault();
    const body = new FormData();
    body.append('file', file!);
    body.append('address', address.trim());
    try {
      const r = await api<{ weaknesses: number; services: number }>(`investigations/${item.id}/reports`, { method: 'POST', body });
      say({ bad: false, text: `Added ${plural(r.services, 'open door')} and ${plural(r.weaknesses, 'weak point')}.` });
      setFile(null);
      reload();
    } catch (x) { say({ bad: true, text: (x as Error).message }); }
  }
  return (
    <form className="add" onSubmit={send}>
      <h2>Bring in a report</h2>
      <p className="muted">Already ran another tool? Its findings join the same story.</p>
      <FilePick file={file} onPick={f => { setFile(f); say(null); }} accept=".xml,.json,.sarif" label="Choose a report" hint="Nmap XML, ZAP JSON or SARIF, up to 20 MB" />
      {file && <label>Address it belongs to<input value={address} onChange={e => setAddress(e.target.value)} placeholder="Leave empty to use the one in the report" /></label>}
      {said && <p className={said.bad ? 'problem' : undefined} role="status">{said.text}</p>}
      {file && <button className="button solid">Add report</button>}
    </form>
  );
}
