'use client';
import Link from 'next/link';
import { useParams, usePathname } from 'next/navigation';
import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useOpenRecord } from '@/components/assistant';
import { Loading, Notice, Panel, RecordHead } from '@/components/parts';
import { useApi } from '@/lib/api';
import { actorsOf } from '@/lib/map';
import type { Incident, Recording } from '@/lib/types';
import { capital, sure } from '@/lib/words';
import { Contributions } from './contributions';

interface Shared { recording: Recording; told: Incident; selected: string | null; select: (id: string | null) => void }
const Context = createContext<Shared | null>(null);
export const useRecording = () => useContext(Context)!;
const TABS = [['', 'What happened'], ['/traffic', 'Traffic'], ['/report', 'Report']] as const;

export function RecordingFrame({ children }: { children: React.ReactNode }) {
  const { id } = useParams<{ id: string }>(), here = usePathname();
  const { data: recording, error, reload } = useApi<Recording>(`recordings/${id}`);
  const [selected, select] = useState<string | null>(null);
  const told = recording?.incident;
  const close = useCallback(() => select(null), []);
  const show = useCallback((key: string) => {
    const known = Boolean(told?.detections.some(d => d.id === key));
    if (known) select(key);
    return known;
  }, [told]);
  const name = useCallback((key: string) => told?.detections.find(d => d.id === key)?.title ?? (key === 'R1' ? 'Overview' : undefined), [told]);
  useOpenRecord('recording', id, recording?.title, name, show);
  useEffect(() => { select(null); }, [here]);
  if (!recording || !told) return error ? <div className="page"><Notice tone="bad" action={<Link className="button quiet" href="/ids">All recordings</Link>}>{error}</Notice></div> : <Loading>Reading the recording</Loading>;
  return (
    <Context.Provider value={{ recording, told, selected, select }}>
      <title>{`${recording.title}, Parallax`}</title>
      <div className="page">
        <RecordHead path={`recordings/${id}`} base={`/ids/${id}`} back={['/ids', 'All recordings']} title={recording.title} warning="The packets kept from it are deleted too." tabs={TABS} onChange={reload} />
        {children}
      </div>
      {selected && <Inspector told={told} selected={selected} onSelect={select} onClose={close} />}
    </Context.Provider>
  );
}

function Inspector({ told, selected, onSelect, onClose }: { told: Incident; selected: string; onSelect: (id: string) => void; onClose: () => void }) {
  const d = told.detections.find(x => x.id === selected), a = actorsOf(told.detections).find(x => x.id === selected);
  if (d) {
    const e = d.explanation;
    return (
      <Panel tool="ids" title={d.title} subject={selected} onClose={onClose}>
        <p className="lead">{d.headline}</p><p>{d.meaning}</p>
        <h3>What came of it</h3><p>{d.outcome}</p>
        <h3>What to do</h3><ol className="steps">{d.response.map(r => <li key={r}>{r}</li>)}</ol>
        <h3>Why it was flagged</h3><ol className="reasons">{e.reasons.map(r => <li key={r}>{r}</li>)}</ol>
        <Contributions factors={e.factors} attack={d.label === 'unclear' ? 'an attack' : d.title} />
        <p className="small muted">{capital(sure(d.confidence))}, judged on ten seconds of traffic.</p>
        <h3>What would have changed its mind</h3><p>{e.flip_sentence}</p>
        {e.unfamiliar.length > 0 && <p className="small">Far outside what the detector was trained on: {e.unfamiliar.join(', ').toLowerCase()}. Treat the confidence with care.</p>}
        {d.technique && <p className="small"><a href={`https://attack.mitre.org/techniques/${d.technique[0].replace('.', '/')}/`} target="_blank" rel="noreferrer">MITRE ATT&amp;CK {d.technique[0]}, {d.technique[1]}</a></p>}
      </Panel>
    );
  }
  return a ? <Panel tool="ids" title={a.name} subject={selected} onClose={onClose}>
    <p className="lead">{a.attacks.length > 1 ? 'Did these, in this order.' : 'Did this.'}</p>
    {a.attacks.map(x => <button key={x} className="ref-line" onClick={() => onSelect(x)}>{told.detections.find(y => y.id === x)!.title}</button>)}
    <p className="small muted">An address is not a person. It may be a hacked machine or a shared connection.</p>
  </Panel> : null;
}
