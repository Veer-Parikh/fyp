'use client';
import Link from 'next/link';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useWidth } from '@/lib/api';
import { layout, type MapLayout } from '@/lib/map';
import type { Capture, Story } from '@/lib/types';
import { doorName, doorTag, plural, sure } from '@/lib/words';
import { Timeline } from './timeline';

type Pick = (ref: string) => void;
const clamp = (x: number) => Math.min(1, Math.max(0, x));

/** The two angles on one system. `view` runs from -1 (only what's open) through 0 (both) to 1 (only what's attacking). */
export function StoryMap({ story, captures, selected, onSelect, allDoors, allActivity }: { story: Story; captures: Capture[]; selected?: string | null; onSelect: Pick; allDoors?: string; allActivity?: string }) {
  const [box, width] = useWidth<HTMLDivElement>();
  const both = story.detections.length > 0 && story.weaknesses.length > 0;
  const [view, setView] = useState(both ? 0 : story.detections.length ? 1 : -1);
  const [held, hold] = useState(false);
  const [settled, settle] = useState(false);
  const captureId = story.detections[0]?.capture ?? captures[0]?.id;
  const capture = captures.find(c => c.id === captureId);
  const span = capture ? capture.end - capture.start : 0;
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => { const t = setTimeout(() => settle(true), 120); return () => clearTimeout(t); }, []);

  const started = useMemo(() => new Set(story.detections.filter(d => now === null || d.capture !== captureId || d.offset <= now).map(d => d.id)), [story, now, captureId]);
  const map = useMemo(() => (width ? layout(story, width) : null), [story, width]);
  const apart = settled ? 0 : 1;
  const style = {
    '--red': 1 - clamp(view) * .93, '--cyan': 1 - clamp(-view) * .93,
    '--red-shift': `${-apart * 14 - Math.max(0, view) * 22}px`, '--cyan-shift': `${apart * 14 + Math.max(0, -view) * 22}px`, '--both': both && settled ? clamp(1 - Math.abs(view) * 3) : 0,
  } as React.CSSProperties;
  const choose = (v: number) => setView(Math.abs(v) < .07 ? 0 : v);

  return (
    <div className={`story-map${held ? ' held' : ''}`} style={style}>
      {both && (
        <div className="slider">
          <button onClick={() => setView(-1)} aria-pressed={view <= -.5}>What’s open</button>
          <input type="range" min={-100} max={100} value={Math.round(view * 100)} aria-label="Shift between what is open and what is attacking" aria-valuetext={view === 0 ? 'Both angles lined up' : view < 0 ? 'Mostly what is open' : 'Mostly what is attacking'}
            onPointerDown={() => hold(true)} onPointerUp={() => hold(false)} onPointerCancel={() => hold(false)} onChange={e => choose(Number(e.target.value) / 100)} onDoubleClick={() => setView(0)} />
          <button onClick={() => setView(1)} aria-pressed={view >= .5}>What’s attacking</button>
        </div>
      )}
      <div ref={box} className="map-box">
        {map && (width < 820 ? <Stacked story={story} started={started} selected={selected} onSelect={onSelect} /> : <Wide map={map} started={started} selected={selected} onSelect={onSelect} />)}
        {map && (map.hidden.doors > 0 || map.hidden.detections > 0) && (
          <p className="muted small map-more">
            {map.hidden.doors > 0 && <>{plural(map.hidden.doors, 'more door')} {allDoors ? <Link href={allDoors}>in Exposure</Link> : 'not shown'}. </>}
            {map.hidden.detections > 0 && <>{plural(map.hidden.detections, 'more attack')} {allActivity ? <Link href={allActivity}>in Activity</Link> : 'not shown'}.</>}
          </p>
        )}
      </div>
      {capture && span > 0 && story.detections.length > 0 && <Timeline capture={capture} detections={story.detections.filter(d => d.capture === captureId)} now={now} onNow={setNow} onSelect={onSelect} />}
    </div>
  );
}

function Ring({ x, y, r, exposed, attacked, layer, off }: { x: number; y: number; r: number; exposed: boolean; attacked: boolean; layer: 'red' | 'cyan'; off?: boolean }) {
  if (layer === 'red' ? !exposed : !attacked) return null;
  return <circle className={off ? 'off' : undefined} cx={x} cy={y} r={r} strokeWidth={7} fill="none" />;
}

function Wide({ map, started, selected, onSelect }: { map: MapLayout; started: Set<string>; selected?: string | null; onSelect: Pick }) {
  const lit = (id: string) => !/^D/.test(id) || started.has(id);
  const attacked = (d: MapLayout['doors'][number]) => d.door.activity.some(a => started.has(a));
  const worstShown = [...map.worstIds].every(lit);
  const on = (id: string) => (selected === id ? ' on' : '') + (map.worstIds.has(id) && worstShown ? ' best' : '');
  // A leader runs from each label to where its line begins, as thick as the line it joins.
  const lead = (id: string) => ({ '--w': `${Math.max(1, ...[...map.cyan, ...map.red].filter(l => l.from === id).map(l => l.width))}px` }) as React.CSSProperties;
  const place = (b: { x: number; y: number; w: number }) => ({ left: b.x, top: b.y, width: b.w });
  return (
    <div className="wide" style={{ height: map.height }}>
      <div className="heads" aria-hidden="true">
        {map.actors.length > 0 && <><span style={{ left: map.actors[0].x }}>Who</span><span style={{ left: map.hows[0]?.x }}>What they did</span></>}
        <span className="mid" style={{ left: map.doors[0]?.x ?? 0 }}>Door</span>
        {map.weaknesses.length > 0 && <span style={{ left: map.weaknesses[0].x }}>What’s weak</span>}
        {map.consequences.length > 0 && <span style={{ left: map.consequences[0].x }}>What could happen</span>}
      </div>
      <div className="layer red">
        <svg width={map.width} height={map.height} aria-hidden="true">
          {map.red.map(l => <path key={l.id} d={l.d} strokeWidth={l.width} />)}
          {map.doors.map(d => <Ring key={d.door.id} {...d} layer="red" />)}
        </svg>
        {map.weaknesses.map(w => <button key={w.weakness.id} className={`node weak ${w.weakness.severity}${on(w.weakness.id)}`} style={{ ...place(w), ...lead(w.weakness.id) }} onClick={() => onSelect(w.weakness.id)}><i /><span>{w.weakness.title}</span></button>)}
        {map.more.map(m => <button key={m.door} className="node extra" style={place(m)} onClick={() => onSelect(m.door)}>and {m.count} more</button>)}
        {map.consequences.map(c => <button key={c.id} className={`node then${on(c.id)}`} style={place(c)} onClick={() => onSelect(c.id)}>{c.title}</button>)}
      </div>
      <div className="layer cyan">
        <svg width={map.width} height={map.height} aria-hidden="true">
          {map.cyan.map(l => <path key={l.id} className={lit(l.from) && lit(l.to) ? undefined : 'off'} d={l.d} strokeWidth={l.width} />)}
          {map.doors.map(d => <Ring key={d.door.id} {...d} layer="cyan" off={!attacked(d)} />)}
        </svg>
        {map.actors.map(a => <button key={a.id} className={`node who${on(a.id)}${a.detections.some(lit) ? '' : ' off'}`} style={{ ...place(a), ...lead(a.id) }} onClick={() => onSelect(a.id)}><span>{a.name}</span></button>)}
        {map.hows.map(h => <button key={h.detection.id} className={`node how${on(h.detection.id)}${lit(h.detection.id) ? '' : ' off'}`} style={{ ...place(h), ...lead(h.detection.id) }} onClick={() => onSelect(h.detection.id)}><i /><span>{h.detection.title}<small>{sure(h.detection.confidence)}</small></span></button>)}
      </div>
      <svg className={`layer white${worstShown ? '' : ' off'}`} width={map.width} height={map.height} aria-hidden="true">{map.worst.map((d, n) => <path key={n} d={d} />)}</svg>
      {map.doors.map(d => <button key={d.door.id} className={`door${on(d.door.id)}`} style={{ left: d.x, top: d.y }} onClick={() => onSelect(d.door.id)} aria-label={`${doorName(d.door)}. ${d.door.pressure_words}`}><b>{doorTag(d.door.port)}</b><span>{d.door.label}</span></button>)}
    </div>
  );
}

function Stacked({ story, started, selected, onSelect }: { story: Story; started: Set<string>; selected?: string | null; onSelect: Pick }) {
  const weak = new Map(story.weaknesses.map(w => [w.id, w])), did = new Map(story.detections.map(d => [d.id, d]));
  const doors = [...story.doors].sort((a, b) => b.risk - a.risk).slice(0, 6);
  return (
    <ol className="stacked">
      {doors.map(door => {
        const activity = door.activity.filter(a => started.has(a)).map(a => did.get(a)!), exposed = door.seen_by.includes('scan') || door.weaknesses.length > 0;
        return (
          <li key={door.id}>
            <button className={`door-head${selected === door.id ? ' on' : ''}`} onClick={() => onSelect(door.id)}>
              <svg viewBox="0 0 64 64" aria-hidden="true">
                <g className="layer red">{exposed && <circle cx="32" cy="32" r="24" />}</g><g className="layer cyan">{activity.length > 0 && <circle cx="32" cy="32" r="24" />}</g>
              </svg>
              <b>{doorTag(door.port)}</b><span><strong>{door.label}</strong><small>{door.pressure_words}</small></span>
            </button>
            <ul className="side cyan">{activity.map(d => <li key={d.id}><button onClick={() => onSelect(d.id)}>{d.title}</button></li>)}</ul>
            <ul className="side red">{door.weaknesses.slice(0, 3).map(w => <li key={w}><button onClick={() => onSelect(w)}>{weak.get(w)!.title}</button></li>)}
              {door.weaknesses.length > 3 && <li><button onClick={() => onSelect(door.id)}>and {door.weaknesses.length - 3} more</button></li>}</ul>
          </li>
        );
      })}
    </ol>
  );
}
