'use client';
import { useRouter, useSearchParams } from 'next/navigation';
import { Suspense, useEffect, useState } from 'react';
import { Loading, Notice } from '@/components/chrome';
import { Contributions } from '@/components/inspector';
import { Streams } from '@/components/streams';
import { Lanes, lanesHeight } from '@/components/timeline';
import { api, useApi, useWidth } from '@/lib/api';
import type { Job, Live } from '@/lib/types';
import { ATTACK, clock, plural, sure } from '@/lib/words';

interface Feeds { feeds: { id: string; name: string; packets: number; quiet: boolean; seen: boolean }[]; lab: { running: string | null; last: string | null } | null }
const DRILLS = [['full-attack', 'Run the whole attack', 'All three, one after another. About a minute.'], ['port-scan', 'Scan the ports', 'Tries 2,500 doors.'], ['password-guessing', 'Guess passwords', 'Tries 90 passwords on FTP.'], ['web-flood', 'Flood the website', 'Asks for 1,200 pages in 12 seconds.']] as const;

export default function LivePage() { return <Suspense fallback={<Loading />}><LiveView /></Suspense>; }

function LiveView() {
  const go = useRouter(), asked = useSearchParams().get('feed');
  const name = asked && ['lab', 'host', 'replay'].includes(asked) ? asked : 'lab';
  const { data: feeds, error } = useApi<Feeds>('live', 2000);
  const { data: live } = useApi<Live>(`live/${name}`, 1000);
  const [problem, setProblem] = useState('');
  const [saving, setSaving] = useState(false);
  if (!feeds || !live) return error ? <div className="page"><Notice tone="bad">{error}</Notice></div> : <Loading>Listening</Loading>;
  const act = async (work: () => Promise<unknown>) => { setProblem(''); try { await work(); } catch (e) { setProblem((e as Error).message); } };
  const save = () => act(async () => { setSaving(true); try { const r = await api<{ id: string; job: Job }>(`live/${name}/save`, { method: 'POST' }); go.push(`/i/${r.id}`); } finally { setSaving(false); } });
  const active = live.detections.filter(d => d.active), newest = [...live.detections].reverse();
  const running = feeds.lab?.running;
  const empty = live.packets === 0;
  return (
    <div className="page live">
      <title>Live, Parallax</title>
      <div className="live-head">
        <div className="page-title"><h1>{active.length ? `${active.at(-1)!.title} on ${active.at(-1)!.target}` : empty ? 'Watch traffic as it happens' : newest.length ? 'The attack has stopped' : 'Everything looks ordinary'}</h1></div>
        {!empty && <button className="button solid" disabled={saving} onClick={save}>{saving ? 'Saving' : 'Save as investigation'}</button>}
      </div>
      <div className="live-bar">
        <div className="picker" role="group" aria-label="Where to listen">
          {feeds.feeds.map(f => <button key={f.id} aria-pressed={f.id === name} onClick={() => go.replace(`/live?feed=${f.id}`)}>{f.name}</button>)}
        </div>
        {!empty && <p className="muted">{live.replay?.running ? `Replaying ${live.title} at ${live.replay.speed}×. ` : live.quiet && name !== 'replay' ? 'The sensor has stopped sending. ' : ''}{plural(Math.round(live.rate), 'packet')} a second, {live.packets.toLocaleString('en')} in all{live.dropped ? `, ${live.dropped.toLocaleString('en')} missed` : ''}. <button className="text-button" onClick={() => act(() => api(`live/${name}/clear`, { method: 'POST' }))}>Clear</button></p>}
      </div>
      {problem && <Notice tone="bad">{problem}</Notice>}
      {live.full && <Notice>This session is full, so new packets are no longer added. Save it or clear it to go on.</Notice>}
      {name === 'lab' && (
        <section className="drills">
          <div><h2>Practice lab</h2><p className="muted">{feeds.lab ? running ? 'An attack is running against the decoy.' : 'A sealed network with a decoy server. Attack it and watch what Parallax sees.' : 'The practice lab is not running. Start everything with: docker compose up -d'}</p></div>
          <ul>{DRILLS.map(([id, title, text]) => <li key={id}><button className={id === 'full-attack' ? 'button solid' : 'button'} disabled={!feeds.lab || Boolean(running)} onClick={() => act(() => api(`live/lab/drills/${id}`, { method: 'POST' }))}>{title}</button><small>{text}</small></li>)}</ul>
        </section>
      )}
      {name === 'host' && empty && <HostSetup />}
      {name === 'replay' && empty && <div className="empty"><h2>Nothing is replaying</h2><p>Open an investigation with a recording, go to Activity and choose “Replay in Live”.</p></div>}
      {!empty && <div className="live-grid">
        <div>
          <h2>Who is talking to whom</h2>
          {live.conversations.length ? <Streams conversations={live.conversations} /> : <p className="muted">Quiet for the last 30 seconds.</p>}
          <Recent live={live} />
        </div>
        <section className="happening" aria-live="polite">
          <h2>What Parallax noticed</h2>
          {!newest.length && <p className="muted">Nothing unusual. Ordinary traffic is being judged every second.</p>}
          <ol>
            {newest.map((d, n) => (
              <li key={`${d.label}-${d.start}-${d.target}`} className={d.active ? 'now' : undefined}>
                <h3>{d.title}<small>{d.active ? 'Happening now' : `${clock(live.now - d.end)} ago`}, {sure(d.confidence)}</small></h3>
                <p>{d.headline}</p>
                {n === 0 ? <><ol className="reasons">{d.explanation.reasons.map(r => <li key={r}>{r}</li>)}</ol><Contributions factors={d.explanation.factors} limit={4} attack={d.label === 'unclear' ? 'an attack' : d.title} /></> : null}
              </li>
            ))}
          </ol>
          {live.unlisted > 0 && <p className="small muted">The largest are listed. {live.unlisted.toLocaleString('en')} more are not shown.</p>}
        </section>
      </div>}
    </div>
  );
}

function Recent({ live }: { live: Live }) {
  const [box, width] = useWidth<HTMLDivElement>();
  const kinds = [...new Set(live.series.flatMap(s => Object.keys(s)))].filter(k => k !== 't' && k !== 'ordinary');
  const lanes = [...kinds, 'ordinary'].map(k => [k, live.series.map(s => s[k] ?? 0)] as [string, number[]]);
  return (
    <section className="timeline recent" aria-label="The last two minutes">
      <div className="names">{lanes.map(([k]) => <span key={k} className={k === 'ordinary' ? undefined : 'attack'}>{ATTACK[k] ?? 'Ordinary'}</span>)}</div>
      <div className="plot" ref={box}>{width > 0 && <svg width={width} height={lanesHeight(lanes.length)} aria-hidden="true"><Lanes lanes={lanes} width={width} /></svg>}</div>
      <div className="foot muted small">The last two minutes, newest on the right. Each row has its own scale.</div>
    </section>
  );
}

function HostSetup() {
  const { data } = useApi<{ key: string }>('live/host/setup');
  const [here, setHere] = useState('http://127.0.0.1:3300');
  useEffect(() => setHere(location.origin), []);
  return (
    <section className="setup">
      <h2>Listen on this computer</h2>
      <p>A small sensor reads packet headers from a network adapter: addresses, ports, sizes and times. It never sends contents, and nothing leaves this machine.</p>
      <ol>
        <li><p>Install <a href="https://www.wireshark.org/download.html" target="_blank" rel="noreferrer">Wireshark</a> if you use Windows or macOS. The sensor uses its capture tool. Linux needs nothing extra.</p></li>
        <li><p>In the project folder, list the adapters and pick the one with your connection.</p><Command text="python sensor/sensor.py --list" /></li>
        <li><p>Start listening, with the adapter’s number or name in place of 1. Traffic appears here within a second.</p><Command text={`python sensor/sensor.py --interface 1 --url ${here}/api/sensor/host --key ${data?.key ?? '...'}`} /></li>
      </ol>
    </section>
  );
}

function Command({ text }: { text: string }) {
  const [done, set] = useState(false);
  return <div className="command"><code>{text}</code><button className="text-button" onClick={async () => { await navigator.clipboard.writeText(text); set(true); setTimeout(() => set(false), 1600); }}>{done ? 'Copied' : 'Copy'}</button></div>;
}
