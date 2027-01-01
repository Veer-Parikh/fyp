'use client';
import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { api } from '@/lib/api';
import type { Job } from '@/lib/types';
import { FilePick } from './file';

export function NewInvestigation({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const go = useRouter();
  const [title, setTitle] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [target, setTarget] = useState('');
  const [mine, setMine] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');
  useEffect(() => { dialog.current?.showModal(); }, []);

  async function start(event: React.FormEvent) {
    event.preventDefault();
    if (!file && !target.trim()) return setProblem('Add a recording, a system to check, or both.');
    if (target.trim() && !mine) return setProblem('Confirm that you may check this system.');
    setBusy(true);
    setProblem('');
    let id = '';
    try {
      id = (await api<{ id: string }>('investigations', { method: 'POST', json: { title: title.trim() || target.trim() || file!.name.replace(/\.(pcap|pcapng|cap)$/i, '') } })).id;
      if (target.trim()) await api<Job>(`investigations/${id}/scans`, { method: 'POST', json: { target, kind: 'ports', confirmed: mine } });
      if (file) {
        const body = new FormData();
        body.append('file', file);
        await api<Job>(`investigations/${id}/captures`, { method: 'POST', body });
      }
      go.push(`/i/${id}`);
      onClose();
    } catch (error) {
      // Nothing half-made is left behind when the first step is refused.
      if (id) await api(`investigations/${id}`, { method: 'DELETE' }).catch(() => {});
      setProblem((error as Error).message);
      setBusy(false);
    }
  }
  return (
    <dialog ref={dialog} className="dialog" onClose={onClose} aria-labelledby="new-title">
      <form onSubmit={start}>
        <h2 id="new-title">New investigation</h2>
        <p className="muted">Add either angle now and the other one later.</p>
        <div className="angles">
          <fieldset className="angle red">
            <legend>What’s open</legend>
            <label>System to check<input value={target} onChange={e => setTarget(e.target.value)} placeholder="192.168.1.10 or server.local" autoComplete="off" spellCheck={false} /></label>
            <label className="check"><input type="checkbox" checked={mine} onChange={e => setMine(e.target.checked)} />I own this system or have permission to check it</label>
          </fieldset>
          <fieldset className="angle cyan">
            <legend>What’s attacking</legend>
            <FilePick file={file} onPick={setFile} accept=".pcap,.pcapng,.cap" label="Choose recorded traffic" hint="PCAP or PCAPNG, up to 200 MB. It stays on this machine." />
          </fieldset>
        </div>
        <label>Name<input value={title} onChange={e => setTitle(e.target.value)} maxLength={120} placeholder="Optional" /></label>
        {problem && <p className="problem" role="alert">{problem}</p>}
        <div className="row end">
          <button type="button" className="button quiet" onClick={() => dialog.current?.close()}>Cancel</button>
          <button className="button solid" disabled={busy}>{busy ? 'Starting' : 'Start investigation'}</button>
        </div>
      </form>
    </dialog>
  );
}
