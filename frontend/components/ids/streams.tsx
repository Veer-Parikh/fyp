'use client';
import { useMemo } from 'react';
import { useWidth } from '@/lib/api';
import { spread } from '@/lib/map';
import type { Conversation } from '@/lib/types';
import { ATTACK, plural } from '@/lib/words';

const ROW = 46, SHOWN = 9;

/** Who is talking to whom right now. Thickness is how much; movement is direction. */
export function Streams({ conversations }: { conversations: Conversation[] }) {
  const [box, width] = useWidth<HTMLDivElement>();
  const rows = conversations.slice(0, SHOWN);
  const view = useMemo(() => {
    const from = [...new Set(rows.map(c => c.source))], to = [...new Set(rows.map(c => c.target))];
    const height = Math.max(3, from.length, to.length) * ROW + 16;
    const left = new Map(from.map((h, n) => [h, 24 + (height - 40) * (n + .5) / from.length]));
    const wanted = to.map(t => { const ys = rows.filter(c => c.target === t).map(c => left.get(c.source)!); return ys.reduce((a, b) => a + b, 0) / ys.length; });
    const placed = spread(wanted, ROW, 24, height - 20);
    return { from, to, height, left, right: new Map(to.map((h, n) => [h, placed[n]])) };
  }, [rows]);
  const side = Math.min(150, width * .3), x1 = side, x2 = width - side, mid = (x1 + x2) / 2;
  const top = Math.max(1, ...rows.map(c => Math.log10(c.packets + 1)));
  return (
    <div className="streams" ref={box} style={{ height: view.height }}>
      {width > 0 && <>
        <svg width={width} height={view.height} aria-hidden="true">
          {[...rows].reverse().map(c => {
            const a = view.left.get(c.source)!, b = view.right.get(c.target)!, d = `M${x1} ${a}C${mid} ${a} ${mid} ${b} ${x2} ${b}`, w = 2 + (Math.log10(c.packets + 1) / top) * 13;
            return <g key={`${c.source} ${c.target}`} className={c.verdict === 'normal' ? 'plain' : 'attack'}><path d={d} strokeWidth={w} /><path className="flow" d={d} strokeWidth={Math.max(2, w * .35)} /></g>;
          })}
        </svg>
        {view.from.map(h => <span key={h} className="end" style={{ top: view.left.get(h), width: side - 12, left: 0 }}>{h}</span>)}
        {view.to.map(h => <span key={h} className="end right" style={{ top: view.right.get(h), width: side - 12, right: 0 }}>{h}</span>)}
        {rows.filter(c => c.verdict !== 'normal').slice(0, 4).map(c => <b key={`${c.source} ${c.target}`} className="tag" style={{ left: mid, top: (view.left.get(c.source)! + view.right.get(c.target)!) / 2 }}>{ATTACK[c.verdict]}</b>)}
      </>}
      <ul className="hidden">{rows.map(c => <li key={`${c.source} ${c.target}`}>{c.source} to {c.target}: {plural(c.packets, 'packet')}, {ATTACK[c.verdict]}</li>)}</ul>
    </div>
  );
}
