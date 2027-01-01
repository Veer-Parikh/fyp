'use client';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { useRecording } from '@/components/ids/frame';
import { api } from '@/lib/api';
import type { Conversation } from '@/lib/types';
import { ATTACK, clock, plural, size } from '@/lib/words';

const judged = (c: Conversation) => c.attacks?.length ? c.attacks.map(k => ATTACK[k]).join(', ') : ATTACK[c.verdict];

export default function TrafficPage() {
  const { recording: r } = useRecording(), go = useRouter();
  const [find, setFind] = useState('');
  const [all, setAll] = useState(false);
  const [problem, setProblem] = useState('');
  const needle = find.trim().toLowerCase();
  const rows = r.conversations.filter(c => !needle || `${c.source} ${c.target} ${c.ports.join(' ')} ${c.protocols.join(' ')} ${judged(c)}`.toLowerCase().includes(needle));
  const replay = async () => { setProblem(''); try { await api('live/replay/start', { method: 'POST', json: { recording: r.id, speed: 2 } }); go.push('/ids/live?feed=replay'); } catch (e) { setProblem((e as Error).message); } };
  return (
    <>
      <div className="section-head">
        <div className="page-title"><h1>Traffic</h1><p>{new Date(r.start * 1000).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}. {clock(r.end - r.start)} long, {plural(r.packets, 'packet')}, {plural(r.hosts, 'machine')}.</p></div>
        <button className="button quiet" onClick={replay}>Replay in Live</button>
      </div>
      {problem && <p className="problem" role="alert">{problem}</p>}
      {(r.reading.truncated || r.reading.limited) && <p className="small">{r.reading.truncated ? 'The file ends part-way through a packet. Everything before that was read.' : `Only the first ${r.packets.toLocaleString('en')} packets were examined, because the recording is very large.`}</p>}
      {r.reading.crowded && <p className="small">This recording holds more conversations than the limit. The first {r.windows.toLocaleString('en')} were examined.</p>}
      {!!r.reading.unlisted && <p className="small">The largest detections are listed. {plural(r.reading.unlisted, 'smaller one')} {r.reading.unlisted === 1 ? 'is' : 'are'} not shown.</p>}
      <div className="section-head"><h2>Who talked to whom</h2><input className="find" type="search" value={find} onChange={e => setFind(e.target.value)} placeholder="Find an address or port" aria-label="Find an address or port" /></div>
      <div className="scroll">
        <table>
          <thead><tr><th>From</th><th>To</th><th>Ports</th><th className="num">Packets</th><th className="num">Replies</th><th className="num">Data</th><th>Judged</th></tr></thead>
          <tbody>
            {rows.slice(0, all ? undefined : 15).map(c => (
              <tr key={`${c.source}-${c.target}`} className={c.verdict === 'normal' ? undefined : 'hostile'}>
                <td>{c.source}</td><td>{c.target}</td><td>{c.port_count > 4 ? plural(c.port_count, 'port') : c.ports.join(', ') || c.protocols.join(', ').toUpperCase()}</td>
                <td className="num">{c.packets.toLocaleString('en')}</td><td className="num">{c.replies.toLocaleString('en')}</td><td className="num">{size(c.bytes)}</td><td><span className="verdict">{judged(c)}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length === 0 && <p className="muted">Nothing matches “{find}”.</p>}
      {rows.length > 15 && <button className="text-button" onClick={() => setAll(!all)}>{all ? 'Show fewer' : `Show all ${rows.length}`}</button>}
    </>
  );
}
