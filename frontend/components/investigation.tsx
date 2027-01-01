'use client';
import Link from 'next/link';
import { useParams, usePathname, useRouter } from 'next/navigation';
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api, follow, useApi } from '@/lib/api';
import type { Investigation, Job } from '@/lib/types';
import { Loading, Notice } from './chrome';
import { Inspector } from './inspector';

interface Shared { item: Investigation; host: string | null; selected: string | null; select: (id: string | null) => void; reload: () => Promise<void>; track: (job: Job) => void; busy: boolean }
const Context = createContext<Shared | null>(null);
export const useInvestigation = () => useContext(Context)!;

const TABS = [['', 'Story'], ['/activity', 'Activity'], ['/exposure', 'Exposure'], ['/fixes', 'Fixes'], ['/ask', 'Ask'], ['/report', 'Report']] as const;

export function InvestigationFrame({ children }: { children: React.ReactNode }) {
  const { id } = useParams<{ id: string }>();
  const here = usePathname();
  const go = useRouter();
  const [host, setHost] = useState<string | null>(null);
  const { data: item, error, reload } = useApi<Investigation>(`investigations/${id}${host ? `?host=${encodeURIComponent(host)}` : ''}`);
  const [selected, select] = useState<string | null>(null);
  const [stages, setStages] = useState<Record<string, string>>({});
  const [problem, setProblem] = useState('');
  const [naming, setNaming] = useState(false);
  const followed = useRef(new Set<string>());
  const close = useCallback(() => select(null), []);
  const track = useCallback((job: Job) => {
    if (followed.current.has(job.id)) return;
    followed.current.add(job.id);
    setProblem('');
    setStages(s => ({ ...s, [job.id]: job.stage }));
    follow(job, stage => setStages(s => ({ ...s, [job.id]: stage })))
      .catch(e => setProblem((e as Error).message))
      .finally(async () => { await reload(); setStages(({ [job.id]: _, ...rest }) => rest); });
  }, [reload]);
  useEffect(() => { item?.jobs.forEach(track); }, [item, track]);
  useEffect(() => { select(null); }, [here]);

  if (!item) return error ? <div className="page"><Notice tone="bad" action={<Link className="button quiet" href="/">All investigations</Link>}>{error}</Notice></div> : <Loading>Lining things up</Loading>;
  const rename = async (title: string) => { setNaming(false); if (title.trim() && title !== item.title) { await api(`investigations/${id}`, { method: 'PATCH', json: { title: title.trim() } }); reload(); } };
  const remove = async () => { if (confirm(`Delete “${item.title}”? Its recordings and scans are deleted too. This cannot be undone.`)) { await api(`investigations/${id}`, { method: 'DELETE' }); go.push('/'); } };
  const running = Object.entries(stages);
  return (
    <Context.Provider value={{ item, host, selected, select, reload, track, busy: running.length > 0 }}>
      <title>{`${item.title}, Parallax`}</title>
      <div className="page">
        <div className="item-head">
          <div className="item-name">
            {naming ? <input autoFocus aria-label="Name" defaultValue={item.title} maxLength={120} onBlur={e => rename(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') rename(e.currentTarget.value); if (e.key === 'Escape') setNaming(false); }} /> : <button onClick={() => setNaming(true)} title="Rename">{item.title}</button>}
            {item.story.hosts.length > 1 && <label className="inline">System <select value={item.story.host ?? ''} onChange={e => { select(null); setHost(e.target.value); }}>{item.story.hosts.map(h => <option key={h.host} value={h.host}>{h.host} (risk {h.risk})</option>)}</select></label>}
            <button className="text-button" onClick={remove}>Delete</button>
          </div>
          <nav className="tabs" aria-label="Investigation">{TABS.map(([to, name]) => <Link key={name} href={`/i/${id}${to}`} aria-current={here === `/i/${id}${to}` ? 'page' : undefined}>{name}</Link>)}</nav>
        </div>
        {running.map(([key, stage]) => <div key={key} className="working" role="status"><i />{stage}</div>)}
        {problem && <Notice tone="bad" action={<button className="text-button" onClick={() => setProblem('')}>Dismiss</button>}>{problem}</Notice>}
        {children}
      </div>
      {selected && <Inspector story={item.story} selected={selected} onSelect={select} onClose={close} />}
    </Context.Provider>
  );
}
