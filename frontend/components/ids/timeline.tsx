'use client';
import { useEffect, useRef, useState } from 'react';
import { useWidth } from '@/lib/api';
import type { Lanes as Traffic, Recording } from '@/lib/types';
import { ATTACK, clock, plural } from '@/lib/words';

const LANE = 30, GAP = 6;
type Lane = [string, number[]];

export function Lanes({ lanes, width, cut = Infinity }: { lanes: Lane[]; width: number; cut?: number }) {
  return lanes.map(([name, values], row) => {
    const top = Math.max(1, ...values), base = (row + 1) * (LANE + GAP) - GAP, step = width / values.length;
    return (
      <g key={name} className={name === 'ordinary' ? 'plain' : name === 'unclear' ? 'unsure' : 'attack'}>
        <line x1={0} x2={width} y1={base + .5} y2={base + .5} />
        {values.map((v, n) => v > 0 && <rect key={n} className={n * step > cut ? 'later' : undefined} x={n * step} width={Math.max(1, step - 1.5)} y={base - Math.max(2, (v / top) * LANE)} height={Math.max(2, (v / top) * LANE)} rx={1} />)}
      </g>
    );
  });
}
export const lanesHeight = (n: number) => n * (LANE + GAP);

/** A whole recording in the width of a thumb: attacks above, ordinary traffic below. */
export function Spark({ lanes }: { lanes: Traffic }) {
  const merge = (v: number[]) => Array.from({ length: 24 }, (_, n) => { const a = Math.floor(n * v.length / 24); return Math.max(0, ...v.slice(a, Math.max(a + 1, Math.floor((n + 1) * v.length / 24)))); });
  const bad = merge(lanes.ordinary.map((_, n) => Object.values(lanes.attacks).reduce((sum, row) => sum + row[n], 0))), plain = merge(lanes.ordinary);
  const bar = (v: number[], n: number, most: number) => (v[n] ? Math.max(2, Math.sqrt(v[n] / Math.max(1, ...v)) * most) : 0);
  return <svg className="spark" viewBox="0 0 96 36" aria-hidden="true">{bad.map((_, n) => <g key={n}><rect className="bad" x={n * 4} width={3} y={24 - bar(bad, n, 24)} height={bar(bad, n, 24)} /><rect x={n * 4} width={3} y={26} height={bar(plain, n, 10)} /></g>)}</svg>;
}

/** One row for each kind of traffic. Rows are scaled separately, because a flood is thousands of times larger than a guess. */
export function Timeline({ recording, now, onNow, onSelect }: { recording: Recording; now: number | null; onNow: (t: number | null) => void; onSelect: (id: string) => void }) {
  const [box, width] = useWidth<HTMLDivElement>();
  const { timeline, incident: { detections } } = recording, span = recording.end - recording.start;
  const [playing, play] = useState(false);
  const [hover, setHover] = useState<number | null>(null);
  const at = useRef(0);
  useEffect(() => {
    if (!playing) return;
    const began = performance.now(), from = at.current, seconds = 9;
    let frame = 0;
    const step = (t: number) => {
      const next = from + ((t - began) / 1000 / seconds) * span;
      at.current = next;
      if (next >= span) { onNow(null); play(false); at.current = 0; return; }
      onNow(next);
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [playing, span, onNow]);

  const first = (label: string) => detections.find(d => d.label === label)?.offset ?? 1e9;
  const lanes = [...Object.entries(timeline.attacks).sort((a, b) => first(a[0]) - first(b[0])), ['ordinary', timeline.ordinary] as Lane];
  const bins = timeline.ordinary.length, step = width / bins, height = lanesHeight(lanes.length);
  const x = now === null ? width : (now / span) * width;
  const bin = hover === null ? null : Math.min(bins - 1, Math.max(0, Math.floor(hover / step)));
  return (
    <section className="timeline" aria-label="When it happened">
      <div className="names">
        {lanes.map(([name]) => {
          const d = detections.find(x => x.label === name);
          // The lane is the kind of attack, so it opens the first of them.
          return d ? <button key={name} onClick={() => onSelect(d.id)}>{ATTACK[name]}</button> : <span key={name}>{ATTACK[name] ?? 'Ordinary'}</span>;
        })}
      </div>
      <div className="plot" ref={box} onPointerMove={e => setHover(e.clientX - e.currentTarget.getBoundingClientRect().left)} onPointerLeave={() => setHover(null)}>
        {width > 0 && (
          <svg width={width} height={height} aria-hidden="true">
            <Lanes lanes={lanes} width={width} cut={x} />
            {now !== null && <line className="head" x1={x} x2={x} y1={0} y2={height} />}
          </svg>
        )}
        <input type="range" min={0} max={span} step={span / 300} value={now ?? span} aria-label="Move through the recording" aria-valuetext={clock(now ?? span)} onChange={e => { const t = Number(e.target.value); play(false); at.current = t >= span * .995 ? 0 : t; onNow(t >= span * .995 ? null : t); }} />
        {bin !== null && (
          <div className="tip" style={{ left: Math.min(width - 90, Math.max(90, hover!)) }}>
            <b>{clock((bin / bins) * span)}</b>{lanes.filter(([, v]) => v[bin] > 0).map(([name, v]) => <span key={name}>{ATTACK[name] ?? 'Ordinary'}: {plural(v[bin], 'packet')}</span>)}
          </div>
        )}
      </div>
      <div className="foot">
        <button className="button quiet" onClick={() => { if (!playing && now === null) at.current = 0; play(!playing); }}>{playing ? 'Pause' : 'Play it back'}</button>
        <span className="muted small">{now === null ? span < 1 ? 'Under a second recorded' : `${clock(span)} recorded` : `${clock(now)} of ${clock(span)}`}. Each row has its own scale.</span>
      </div>
    </section>
  );
}
