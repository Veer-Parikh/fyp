'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { AssistantProvider, useAssistant } from './assistant';
import { Mark } from './parts';

const TOOLS = [['scanner', 'Vulnerability scanner'], ['ids', 'Intrusion detection']] as const;
const PAGES = [['/ids', 'Recordings'], ['/ids/live', 'Live'], ['/ids/detector', 'Detector']] as const;

export const Chrome = ({ children }: { children: React.ReactNode }) => <AssistantProvider><Frame>{children}</Frame></AssistantProvider>;

function Frame({ children }: { children: React.ReactNode }) {
  const here = usePathname(), { open, setOpen } = useAssistant();
  const tool = TOOLS.find(([id]) => here === `/${id}` || here.startsWith(`/${id}/`))?.[0];
  const page = here.startsWith('/ids/live') ? '/ids/live' : here.startsWith('/ids/detector') ? '/ids/detector' : '/ids';
  return (
    <div className="app" data-tool={tool}>
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <Link href="/" className="brand" aria-label="Parallax, start page"><Mark /><span>Parallax</span></Link>
        <nav className="tools" aria-label="Tools">{TOOLS.map(([id, name]) => <Link key={id} href={`/${id}`} data-tool={id} aria-current={tool === id ? 'true' : undefined}>{name}</Link>)}</nav>
        {tool === 'ids' && <nav className="pages" aria-label="Intrusion detection">{PAGES.map(([to, name]) => <Link key={to} href={to} aria-current={page === to ? 'page' : undefined}>{name}</Link>)}</nav>}
        <button className="button quiet" aria-expanded={open} onClick={() => setOpen(!open)}>Assistant</button>
      </header>
      <main id="main">{children}</main>
    </div>
  );
}
