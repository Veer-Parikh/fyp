'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useState } from 'react';
import { Mark } from './logo';
import { NewInvestigation } from './new';

const PLACES = [['/', 'Investigations'], ['/live', 'Live'], ['/detector', 'Detector']] as const;

export function Chrome({ children }: { children: React.ReactNode }) {
  const here = usePathname();
  const [adding, add] = useState(false);
  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <Link href="/" className="brand"><Mark /><span>Parallax</span></Link>
        <nav aria-label="Main">
          {PLACES.map(([to, name]) => {
            const on = to === '/' ? here === '/' || here.startsWith('/i/') : here.startsWith(to);
            return <Link key={to} href={to} aria-current={on ? 'page' : undefined}>{name}</Link>;
          })}
        </nav>
        <button className="button" onClick={() => add(true)}>New investigation</button>
      </header>
      <main id="main">{children}</main>
      {adding && <NewInvestigation onClose={() => add(false)} />}
    </>
  );
}

export function Notice({ tone = 'plain', children, action }: { tone?: 'plain' | 'bad'; children: React.ReactNode; action?: React.ReactNode }) {
  return <div className={`notice ${tone}`} role={tone === 'bad' ? 'alert' : 'status'}><p>{children}</p>{action}</div>;
}

export function Loading({ children = 'Loading' }: { children?: string }) {
  return <div className="loading" role="status"><Mark size={44} /><p>{children}</p></div>;
}
