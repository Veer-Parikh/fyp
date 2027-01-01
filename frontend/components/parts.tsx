'use client';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { api } from '@/lib/api';

/** Two rings, one for each tool. The one you are in is lit. */
export function Mark({ size = 28 }: { size?: number }) {
  return <svg className="mark" width={size * 1.5} height={size} viewBox="0 0 45 30" aria-hidden="true"><circle cx="15" cy="15" r="10.5" /><circle cx="30" cy="15" r="10.5" /></svg>;
}

export function Notice({ tone = 'plain', children, action }: { tone?: 'plain' | 'bad'; children: React.ReactNode; action?: React.ReactNode }) {
  return <div className={`notice ${tone}`} role={tone === 'bad' ? 'alert' : 'status'}><p>{children}</p>{action}</div>;
}

export function Loading({ children = 'Loading' }: { children?: string }) {
  return <div className="loading" role="status"><Mark size={40} /><p>{children}</p></div>;
}

export const Working = ({ children }: { children: React.ReactNode }) => <div className="working" role="status"><i />{children}</div>;

/** The name of a recording or system, its pages, and the way to rename or delete it. */
export function RecordHead({ path, base, back, title, warning, tabs, onChange }: { path: string; base: string; back: [string, string]; title: string; warning: string; tabs: readonly (readonly [string, string])[]; onChange: () => void }) {
  const here = usePathname(), go = useRouter();
  const [naming, setNaming] = useState(false);
  const [problem, setProblem] = useState('');
  const attempt = async (work: () => Promise<unknown>) => { setProblem(''); try { await work(); } catch (e) { setProblem((e as Error).message); } };
  const rename = (name: string) => { setNaming(false); if (name.trim() && name.trim() !== title) attempt(async () => { await api(path, { method: 'PATCH', json: { title: name.trim() } }); onChange(); }); };
  const remove = () => { if (confirm(`Delete “${title}”? ${warning} This cannot be undone.`)) attempt(async () => { await api(path, { method: 'DELETE' }); go.push(back[0]); }); };
  return (
    <div className="record-head">
      <p className="small"><Link href={back[0]}>{back[1]}</Link></p>
      <div className="record-name">
        {naming ? <input autoFocus aria-label="Name" defaultValue={title} maxLength={120} onBlur={e => rename(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') e.currentTarget.blur(); if (e.key === 'Escape') setNaming(false); }} />
          : <button onClick={() => setNaming(true)} title="Rename">{title}</button>}
        <button className="text-button" onClick={remove}>Delete</button>
      </div>
      <nav className="tabs" aria-label={title}>{tabs.map(([to, name]) => <Link key={name} href={base + to} aria-current={here === base + to ? 'page' : undefined}>{name}</Link>)}</nav>
      {problem && <Notice tone="bad">{problem}</Notice>}
    </div>
  );
}

/** A panel that explains whatever was picked. It is drawn outside the page so that it stays beside the assistant. */
export function Panel({ tool, title, subject, onClose, children }: { tool: 'scanner' | 'ids'; title: string; subject: string; onClose: () => void; children: React.ReactNode }) {
  const panel = useRef<HTMLElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    panel.current?.focus({ preventScroll: true });
    return () => before?.focus?.({ preventScroll: true });
  }, []);
  useEffect(() => {
    panel.current?.scrollTo(0, 0);
    const key = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    addEventListener('keydown', key);
    return () => removeEventListener('keydown', key);
  }, [subject, onClose]);
  return createPortal(
    <aside className="inspector" data-tool={tool} ref={panel} tabIndex={-1} aria-label={title}>
      <button className="close" onClick={onClose} aria-label="Close">×</button>
      <h2>{title}</h2>
      {children}
    </aside>, document.body);
}

export function ReportView({ file, version, text }: { file: string; version: number; text: string }) {
  return (
    <div className="report">
      <div className="page-title"><h1>Report</h1><p>{text}</p></div>
      <div className="row"><a className="button solid" href={file} download>Download PDF</a><a className="button quiet" href={file} target="_blank">Open in a new tab</a></div>
      <iframe src={`${file}#view=FitH&toolbar=0`} title="Report preview" key={version} />
    </div>
  );
}

export function useCopied() {
  const [done, set] = useState(false);
  const copy = useCallback(async (text: string) => { await navigator.clipboard.writeText(text); set(true); setTimeout(() => set(false), 1800); }, []);
  return [done, copy] as const;
}
