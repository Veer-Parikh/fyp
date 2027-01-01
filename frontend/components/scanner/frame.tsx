'use client';
import Link from 'next/link';
import { useParams, usePathname } from 'next/navigation';
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useOpenRecord } from '@/components/assistant';
import { Loading, Notice, Panel, RecordHead, Working } from '@/components/parts';
import { follow, useApi } from '@/lib/api';
import type { Assessment, Job, System } from '@/lib/types';
import { capital, CONSEQUENCE, doorName, plural } from '@/lib/words';

interface Shared { system: System; found: Assessment; selected: string | null; select: (id: string | null) => void; reload: () => Promise<void>; track: (job: Job) => void; busy: boolean }
const Context = createContext<Shared | null>(null);
export const useSystem = () => useContext(Context)!;
const TABS = [['', 'Overview'], ['/findings', 'Findings'], ['/fixes', 'Fixes'], ['/report', 'Report']] as const;

export function SystemFrame({ children }: { children: React.ReactNode }) {
  const { id } = useParams<{ id: string }>(), here = usePathname();
  const { data: system, error, reload } = useApi<System>(`systems/${id}`);
  const [selected, select] = useState<string | null>(null);
  const [stage, setStage] = useState<string | null>(null);
  const followed = useRef(new Set<string>()), found = system?.assessment;
  const close = useCallback(() => select(null), []);
  const show = useCallback((key: string) => {
    const known = Boolean(found && [...found.weaknesses, ...found.doors].some(x => x.id === key));
    if (known) select(key);
    return known;
  }, [found]);
  const name = useCallback((key: string) => {
    const door = found?.doors.find(d => d.id === key);
    return found?.weaknesses.find(w => w.id === key)?.title ?? (door && doorName(door)) ?? (key[0] === 'F' ? found?.fixes[Number(key.slice(1)) - 1]?.title : key === 'R1' ? 'Overview' : undefined);
  }, [found]);
  useOpenRecord('system', id, system?.title, name, show);
  const track = useCallback((job: Job) => {
    if (followed.current.has(job.id)) return;
    followed.current.add(job.id);
    setStage(job.stage);
    // Why a check failed is kept with the system, so reloading shows it.
    follow(job, setStage).catch(() => {}).finally(async () => { await reload(); setStage(null); });
  }, [reload]);
  useEffect(() => { if (system?.job) track(system.job); }, [system, track]);
  useEffect(() => { select(null); }, [here]);

  if (!system || !found) return error ? <div className="page"><Notice tone="bad" action={<Link className="button quiet" href="/scanner">All systems</Link>}>{error}</Notice></div> : <Loading>Reading the checks</Loading>;
  const busy = stage !== null;
  return (
    <Context.Provider value={{ system, found, selected, select, reload, track, busy }}>
      <title>{`${system.title}, Parallax`}</title>
      <div className="page">
        <RecordHead path={`systems/${id}`} base={`/scanner/${id}`} back={['/scanner', 'All systems']} title={system.title} warning="All its checks are deleted too." tabs={TABS} onChange={reload} />
        {busy && <Working>{stage}</Working>}
        {!busy && system.problem && <Notice tone="bad" action={<Link className="button quiet" href={`/scanner/${id}/findings#check`}>Check again</Link>}>The last check did not finish. {system.problem.text}</Notice>}
        {children}
      </div>
      {selected && <Inspector found={found} selected={selected} onSelect={select} onClose={close} />}
    </Context.Provider>
  );
}

function Inspector({ found, selected, onSelect, onClose }: { found: Assessment; selected: string; onSelect: (id: string) => void; onClose: () => void }) {
  const body = describe(found, selected, onSelect);
  return body && <Panel tool="scanner" title={body.title} subject={selected} onClose={onClose}>{body.content}</Panel>;
}

function describe(found: Assessment, id: string, pick: (id: string) => void): { title: string; content: React.ReactNode } | null {
  const ref = (key: string, text: string) => <button key={key} className="ref-line" onClick={() => pick(key)}>{text}</button>;
  const weak = (key: string) => found.weaknesses.find(w => w.id === key)!;
  const w = weak(id);
  if (w) {
    const door = found.doors.find(d => d.id === w.door)!, fix = found.fixes.find(f => f.removes.includes(id)) ?? found.fixes.find(f => f.closes.includes(w.door));
    return { title: w.title, content: <>
      <p className="lead">{w.detail}</p>
      <h3>How we know</h3><p>{w.evidence}</p>
      <dl className="facts"><div><dt>Severity</dt><dd>{capital(w.severity)}{w.score ? `, ${w.score} out of 10` : ''}</dd></div><div><dt>Found by</dt><dd>{w.source}</dd></div><div><dt>Could lead to</dt><dd>{CONSEQUENCE[w.consequence]}</dd></div></dl>
      {fix && <><h3>What fixes it</h3><p>{fix.title}. {fix.effort_words}.</p></>}
      {w.cve && <p className="small"><a href={`https://nvd.nist.gov/vuln/detail/${w.cve}`} target="_blank" rel="noreferrer">{w.cve} in the national database</a></p>}
      {ref(door.id, `Behind ${doorName(door)}`)}
    </> };
  }
  const door = found.doors.find(d => d.id === id);
  if (door) return { title: doorName(door), content: <>
    {door.port > 0 && <p className="lead">{door.product ? `Runs ${door.product} ${door.version}`.trim() : 'The service did not say what it runs'}.</p>}
    <h3>{door.weaknesses.length ? plural(door.weaknesses.length, 'weak point') : 'Nothing weak was found'}</h3>
    {door.weaknesses.length ? door.weaknesses.map(x => ref(x, weak(x).title)) : <p>That covers only what was checked. Close this door anyway if nobody needs it.</p>}
  </> };
  const c = found.consequences.find(x => x.id === id);
  if (c) return { title: c.title, content: <><p className="lead">These weak points could lead here, the most serious first.</p>{c.weaknesses.slice(0, 10).map(x => ref(x, weak(x).title))}{c.weaknesses.length > 10 && <p className="small muted">And {c.weaknesses.length - 10} more, under Findings.</p>}</> };
  return null;
}
