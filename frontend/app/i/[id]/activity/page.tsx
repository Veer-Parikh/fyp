'use client';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { Contributions } from '@/components/inspector';
import { FilePick } from '@/components/file';
import { useInvestigation } from '@/components/investigation';
import { Timeline } from '@/components/timeline';
import { api } from '@/lib/api';
import type { Capture, Detection, Job } from '@/lib/types';
import { ATTACK, clock, plural, size, sure } from '@/lib/words';

export default function ActivityPage() {
  const { item } = useInvestigation();
  return (
    <>
      <div className="page-title"><h1>Activity</h1><p>What happened on the network, and how Parallax knows.</p></div>
      {item.captures.map(c => <Recording key={c.id} capture={c} detections={item.story.detections.filter(d => d.capture === c.id)} other={item.story.hosts.reduce((n, h) => n + (h.host === item.story.host ? 0 : h.attacks), 0)} />)}
      <AddTraffic first={!item.captures.length} />
    </>
  );
}

function AddTraffic({ first }: { first: boolean }) {
  const { item, track } = useInvestigation();
  const [file, setFile] = useState<File | null>(null);
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  async function send() {
    const body = new FormData();
    body.append('file', file!);
    setBusy(true);
    setProblem('');
    try { track(await api<Job>(`investigations/${item.id}/captures`, { method: 'POST', body })); setFile(null); } catch (e) { setProblem((e as Error).message); }
    setBusy(false);
  }
  return (
    <section className="add">
      <h2>{first ? 'Add recorded traffic' : 'Add another recording'}</h2>
      <FilePick file={file} onPick={setFile} accept=".pcap,.pcapng,.cap" label="Choose a recording" hint="PCAP or PCAPNG from Wireshark, tcpdump or a firewall, up to 200 MB. Only packet headers are kept, never contents." />
      {problem && <p className="problem" role="alert">{problem}</p>}
      {file && <button className="button solid" disabled={busy} onClick={send}>{busy ? 'Uploading' : 'Look for attacks'}</button>}
    </section>
  );
}

function Recording({ capture, detections, other }: { capture: Capture; detections: Detection[]; other: number }) {
  const { item, select } = useInvestigation();
  const go = useRouter();
  const [now, setNow] = useState<number | null>(null);
  const [find, setFind] = useState('');
  const [all, setAll] = useState(false);
  const needle = find.trim().toLowerCase();
  const rows = capture.conversations.filter(c => !needle || `${c.source} ${c.target} ${c.ports.join(' ')} ${c.protocols.join(' ')} ${ATTACK[c.verdict]}`.toLowerCase().includes(needle));
  const replay = async () => { await api('live/replay/start', { method: 'POST', json: { investigation: item.id, capture: capture.id, speed: 2 } }); go.push('/live?feed=replay'); };
  return (
    <section className="recording">
      <div className="section-head">
        <div><h2>{capture.name}</h2><p className="muted">{new Date(capture.start * 1000).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}. {clock(capture.end - capture.start)} long, {plural(capture.packets, 'packet')}, {plural(capture.hosts, 'machine')}.</p></div>
        <button className="button quiet" onClick={replay}>Replay in Live</button>
      </div>
      {(capture.reading.truncated || capture.reading.limited) && <p className="small">{capture.reading.truncated ? 'The file ends part-way through a packet. Everything before that was read.' : `Only the first ${capture.packets.toLocaleString('en')} packets were examined, because the recording is very large.`}</p>}
      {capture.reading.crowded && <p className="small">This recording holds more conversations than the limit. The first {capture.windows.toLocaleString('en')} were examined.</p>}
      {!!capture.reading.unlisted && <p className="small">The largest detections are listed. {plural(capture.reading.unlisted, 'smaller one')} {capture.reading.unlisted === 1 ? 'is' : 'are'} not shown.</p>}
      <Timeline capture={capture} detections={detections} now={now} onNow={setNow} onSelect={select} />
      {detections.length === 0 && <p className="calm">No attack was found{item.story.host && other ? ` on ${item.story.host}. ${plural(other, 'attack')} hit other systems, which you can pick above` : ' in this recording'}. Very slow attacks can look like a person, so this is not a guarantee.</p>}
      <ol className="detections">
        {detections.map(d => (
          <li key={d.id}>
            <div>
              <h3>{d.title}<small>{clock(d.offset)} in, {sure(d.confidence)}</small></h3>
              <p>{d.headline}</p>
              <ol className="reasons">{d.explanation.reasons.map(r => <li key={r}>{r}</li>)}</ol>
              <p className="muted">{d.explanation.flip_sentence}</p>
              <button className="text-button" onClick={() => select(d.id)}>Full explanation</button>
            </div>
            <Contributions factors={d.explanation.factors} limit={5} attack={d.label === 'unclear' ? 'an attack' : d.title} />
          </li>
        ))}
      </ol>
      <div className="section-head"><h3>Who talked to whom</h3><input className="find" type="search" value={find} onChange={e => setFind(e.target.value)} placeholder="Find an address or port" aria-label="Find an address or port" /></div>
      <div className="scroll">
        <table>
          <thead><tr><th>From</th><th>To</th><th>Ports</th><th className="num">Packets</th><th className="num">Replies</th><th className="num">Data</th><th>Judged</th></tr></thead>
          <tbody>
            {rows.slice(0, all ? undefined : 12).map(c => (
              <tr key={`${c.source}-${c.target}`} className={c.verdict === 'normal' ? undefined : 'hostile'}>
                <td>{c.source}</td><td>{c.target}</td><td>{c.port_count > 4 ? plural(c.port_count, 'port') : c.ports.join(', ') || c.protocols.join(', ').toUpperCase()}</td>
                <td className="num">{c.packets.toLocaleString('en')}</td><td className="num">{c.replies.toLocaleString('en')}</td><td className="num">{size(c.bytes)}</td><td><span className="verdict">{ATTACK[c.verdict]}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length === 0 && <p className="muted">Nothing matches “{find}”.</p>}
      {rows.length > 12 && <button className="text-button" onClick={() => setAll(!all)}>{all ? 'Show fewer' : `Show all ${rows.length}`}</button>}
    </section>
  );
}
