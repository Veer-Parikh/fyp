'use client';
import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';
import { useWidth } from '@/lib/api';
import { scanMap } from '@/lib/map';
import type { Assessment } from '@/lib/types';
import { doorName, doorTag, plural } from '@/lib/words';

/** Open doors, what is weak behind them, and what that could lead to. */
export function ExposureMap({ found, selected, onSelect, more }: { found: Assessment; selected: string | null; onSelect: (id: string) => void; more: string }) {
  const [box, width] = useWidth<HTMLDivElement>();
  const [drawn, draw] = useState(false);
  useEffect(() => { const t = setTimeout(() => draw(true), 60); return () => clearTimeout(t); }, []);
  const map = useMemo(() => (width ? scanMap(found, width) : null), [found, width]);
  const on = (id: string) => (selected === id ? ' on' : '') + (map?.main.has(id) ? ' main' : '');
  const lit = (from: string, to: string) => (map?.main.has(from) && map.main.has(to)) || selected === from || selected === to;
  // Each label carries its line on to where the next one begins.
  const lead = (id: string) => ({ '--w': `${map?.links.find(l => l.from === id)?.width ?? 0}px` }) as React.CSSProperties;
  return (
    <div ref={box} className={`map${drawn ? ' drawn' : ''}`}>
      {map && (width < 720 ? <Stacked found={found} selected={selected} onSelect={onSelect} /> : (
        <div className="wide" style={{ height: map.height }}>
          <div className="heads" aria-hidden="true"><span style={{ left: 27 }}>Open door</span><span style={{ left: map.weaknesses[0]?.x }}>{map.weaknesses.length ? 'What’s weak behind it' : ''}</span><span style={{ left: map.consequences[0]?.x }}>{map.consequences.length ? 'What could happen' : ''}</span></div>
          <svg width={width} height={map.height} aria-hidden="true">{[...map.links].sort((a, b) => Number(lit(a.from, a.to)) - Number(lit(b.from, b.to))).map(l => <path key={l.id} className={lit(l.from, l.to) ? 'lit' : undefined} d={l.d} strokeWidth={l.width} />)}</svg>
          {map.doors.map(({ door, x, y }) => <button key={door.id} className={`door${door.weaknesses.length ? '' : ' calm'}${on(door.id)}`} style={{ left: x, top: y }} onClick={() => onSelect(door.id)} aria-label={`${doorName(door)}. ${plural(door.weaknesses.length, 'weak point')}`}><b>{doorTag(door.port)}</b><span>{door.label}</span></button>)}
          {map.weaknesses.map(({ weakness: w, ...b }) => <button key={w.id} className={`node weak ${w.severity}${on(w.id)}`} style={{ left: b.x, top: b.y, width: b.w, ...lead(w.id) }} onClick={() => onSelect(w.id)}><i /><span>{w.title}</span></button>)}
          {map.more.map(m => <button key={m.door} className="node extra" style={{ left: m.x, top: m.y, width: m.w }} onClick={() => onSelect(m.door)}>and {m.count} more</button>)}
          {map.consequences.map(c => <button key={c.id} className={`node end${on(c.id)}`} style={{ left: c.x, top: c.y, width: c.w }} onClick={() => onSelect(c.id)}>{c.title}<small>{plural(c.weaknesses.length, 'weak point')}</small></button>)}
        </div>
      ))}
      {map && map.hiddenDoors > 0 && <p className="muted small">{plural(map.hiddenDoors, 'more door')} <Link href={more}>in Findings</Link>.</p>}
    </div>
  );
}

function Stacked({ found, selected, onSelect }: { found: Assessment; selected: string | null; onSelect: (id: string) => void }) {
  const weak = new Map(found.weaknesses.map(w => [w.id, w]));
  return (
    <ol className="stacked">
      {found.doors.slice(0, 6).map(d => (
        <li key={d.id}>
          <button className={`door${d.weaknesses.length ? '' : ' calm'}${selected === d.id ? ' on' : ''}`} onClick={() => onSelect(d.id)}><b>{doorTag(d.port)}</b><span>{d.label}</span></button>
          <ul>{d.weaknesses.slice(0, 3).map(w => <li key={w}><button className={weak.get(w)!.severity} onClick={() => onSelect(w)}>{weak.get(w)!.title}</button></li>)}
            {d.weaknesses.length > 3 && <li><button className="muted" onClick={() => onSelect(d.id)}>and {d.weaknesses.length - 3} more</button></li>}{!d.weaknesses.length && <li className="muted">Nothing weak was found</li>}</ul>
        </li>
      ))}
    </ol>
  );
}
