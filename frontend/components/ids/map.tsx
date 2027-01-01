'use client';
import Link from 'next/link';
import { useMemo } from 'react';
import { useWidth } from '@/lib/api';
import { attackMap, type Place } from '@/lib/map';
import type { Attack } from '@/lib/types';
import { plural, sure } from '@/lib/words';

/** Who attacked, what they did and where it landed. `now` hides what had not happened yet. */
export function AttackMap({ attacks, now, selected, onSelect, more }: { attacks: Attack[]; now: number | null; selected: string | null; onSelect: (id: string) => void; more: string }) {
  const [box, width] = useWidth<HTMLDivElement>();
  const map = useMemo(() => (width ? attackMap(attacks, width) : null), [attacks, width]);
  const started = useMemo(() => new Set(attacks.filter(d => now === null || d.offset <= now).map(d => d.id)), [attacks, now]);
  const off = (ids: string[]) => (ids.some(i => started.has(i)) ? '' : ' off');
  const where = (p: Place) => `${p.target}${p.note ? `, ${p.note}` : ''}`;
  return (
    <div ref={box} className="map drawn">
      {map && (width < 720 ? (
        <ol className="stacked">
          {attacks.slice(0, 8).map(d => <li key={d.id} className={off([d.id]).trim() || undefined}><button className={`door${selected === d.id ? ' on' : ''}`} onClick={() => onSelect(d.id)}><b>{d.place.port ?? 'All'}</b><span>{d.place.name}</span></button><div><button onClick={() => onSelect(d.id)}><strong>{d.title}</strong></button><p className="small muted">{d.source_count > 1 ? plural(d.source_count, 'machine') : d.source} to {d.target}</p></div></li>)}
        </ol>
      ) : (
        <div className="wide" style={{ height: map.height }}>
          <div className="heads" aria-hidden="true"><span style={{ left: map.actors[0]?.x }}>Who</span><span style={{ left: map.attacks[0]?.x }}>What they did</span><span style={{ left: map.places[0]?.x }}>Where it landed</span></div>
          <svg width={width} height={map.height} aria-hidden="true">{map.links.map(l => <path key={l.id} className={`${l.width < 2 ? 'found' : 'lit'}${[l.from, l.to].some(x => x.startsWith('D') && !started.has(x)) ? ' off' : ''}`} d={l.d} strokeWidth={l.width} />)}</svg>
          {map.actors.map(a => <button key={a.id} className={`node who${selected === a.id ? ' on' : ''}${off(a.attacks)}`} style={{ left: a.x, top: a.y, width: a.w, '--w': '2px' } as React.CSSProperties} onClick={() => onSelect(a.id)}><span>{a.name}</span></button>)}
          {map.attacks.map(({ attack: d, ...b }) => <button key={d.id} className={`node how${selected === d.id ? ' on' : ''}${off([d.id])}`} style={{ left: b.x, top: b.y, width: b.w, '--w': '7px' } as React.CSSProperties} onClick={() => onSelect(d.id)}><i /><span>{d.title}<small>{sure(d.confidence)}</small></span></button>)}
          {map.places.map(p => <button key={p.id} className={`place${off(p.attacks)}`} style={{ left: p.x, top: p.y, width: p.w }} onClick={() => onSelect(p.attacks[0])}><b>{p.port ?? 'All'}</b><span>{p.name}<small>{where(p)}</small></span></button>)}
        </div>
      ))}
      {map && map.hidden > 0 && <p className="muted small">The {map.attacks.length} largest are drawn. {plural(map.hidden, 'more attack')} <Link href={more}>listed below</Link>.</p>}
    </div>
  );
}
