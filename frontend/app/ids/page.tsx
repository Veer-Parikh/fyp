'use client';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { FilePick } from '@/components/file';
import { Spark } from '@/components/ids/timeline';
import { Loading, Notice, Working } from '@/components/parts';
import { api, follow, useApi } from '@/lib/api';
import type { Job, RecordingRow } from '@/lib/types';
import { ago, ATTACK, clock, plural } from '@/lib/words';

export default function RecordingsPage() {
  const go = useRouter(), { data: rows, error } = useApi<RecordingRow[]>('recordings', 15000);
  const [file, setFile] = useState<File | null>(null);
  const [stage, setStage] = useState<string | null>(null);
  const [problem, setProblem] = useState('');
  async function send() {
    const body = new FormData();
    body.append('file', file!);
    setProblem('');
    setStage('Uploading');
    try {
      const job = await api<Job>('recordings', { method: 'POST', body });
      await follow(job, setStage);
      go.push(`/ids/${job.subject}`);
    } catch (e) { setProblem((e as Error).message); setStage(null); }
  }
  if (!rows) return error ? <div className="page"><Notice tone="bad">{error}</Notice></div> : <Loading />;
  return (
    <div className="page">
      <title>Intrusion detection, Parallax</title>
      <div className="page-title"><h1>See who is attacking, and how you can tell</h1><p>Give it recorded traffic, or let it listen. It names each attack, shows the reasons, and says what to do about it.</p></div>
      <div className="two start">
        <section className="add">
          <h2>Look through a recording</h2>
          <FilePick file={file} onPick={f => { setFile(f); setProblem(''); }} accept=".pcap,.pcapng,.cap" label="Choose a recording" hint="PCAP or PCAPNG from Wireshark, tcpdump or a firewall, up to 200 MB. Only packet headers are kept, never contents." />
          {problem && <p className="problem" role="alert">{problem}</p>}
          {stage ? <Working>{stage}</Working> : file && <button className="button solid" onClick={send}>Look for attacks</button>}
        </section>
        <section className="add"><h2>Or watch it happen</h2><p>Listen on this computer, or attack a safe decoy in the practice lab and see what gets noticed.</p><Link className="button solid" href="/ids/live">Watch live traffic</Link></section>
      </div>
      <section>
        <h2>Recordings</h2>
        {!rows.length && <p className="calm muted">No recording has been looked through yet.</p>}
        <ul className="list recordings">
          {rows.map(r => (
            <li key={r.id}>
              <Link href={`/ids/${r.id}`}>
                <Spark lanes={r.timeline} />
                <span className="what"><strong>{r.title}</strong><small>{r.headline}</small></span>
                <span>{r.attacks.length ? r.attacks.map(a => ATTACK[a]).slice(0, 3).join(', ') : 'No attacks'}</span>
                <span>{plural(r.packets, 'packet')}<small>{clock(r.end - r.start)} long</small></span>
                <span className="when">{ago(r.created)}</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
