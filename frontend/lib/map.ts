/** Where everything on the story map goes. Pure, so it can be tested without a browser. */
import type { Detection, Door, Path, Story, Weakness } from './types.ts';

export interface Box { x: number; y: number; w: number }
export interface Link { id: string; d: string; width: number; from: string; to: string }
export interface Actor { id: string; name: string; detections: string[] }
export interface MapLayout {
  height: number; width: number; actors: (Actor & Box)[]; hows: (Box & { detection: Detection })[]; doors: { door: Door; x: number; y: number; r: number; exposed: boolean; attacked: boolean }[];
  weaknesses: (Box & { weakness: Weakness })[]; more: (Box & { door: string; count: number })[]; consequences: (Box & { id: string; title: string; chance: number })[];
  cyan: Link[]; red: Link[]; worst: string[]; worstIds: Set<string>; hidden: { doors: number; detections: number };
}

const TOP = 52, LINE = 46, MAX_DOORS = 6, MAX_HOWS = 6, MAX_WEAK = 3;

const curve = (x1: number, y1: number, x2: number, y2: number) => {
  const bend = (x2 - x1) * .5;
  return `M${x1.toFixed(1)} ${y1.toFixed(1)}C${(x1 + bend).toFixed(1)} ${y1.toFixed(1)} ${(x2 - bend).toFixed(1)} ${y2.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`;
};
const mean = (v: number[]) => v.reduce((a, b) => a + b, 0) / Math.max(1, v.length);

/** Spread items down the map near where they want to be, never closer than `gap`. */
export function spread(wanted: number[], gap: number, low: number, high: number): number[] {
  const order = wanted.map((y, i) => ({ y, i })).sort((a, b) => a.y - b.y || a.i - b.i);
  const need = gap * (order.length - 1);
  let floor = low;
  order.forEach((o, n) => {
    o.y = Math.min(Math.max(o.y, floor), Math.max(low + n * gap, high - (need - n * gap)));
    floor = o.y + gap;
  });
  const out: number[] = [];
  order.forEach(o => { out[o.i] = o.y; });
  return out;
}

export function actorsOf(detections: Detection[]): Actor[] {
  const by = new Map<string, Actor>();
  for (const d of detections) {
    const name = d.source_count > 1 ? `${d.source_count.toLocaleString('en')} machines` : d.source;
    const a = by.get(name) ?? { id: `A${by.size + 1}`, name, detections: [] };
    a.detections.push(d.id);
    by.set(name, a);
  }
  return [...by.values()];
}

export function layout(story: Story, width: number): MapLayout {
  const ranked = [...story.doors].sort((a, b) => b.risk - a.risk || a.port - b.port);
  const doorsShown = ranked.slice(0, MAX_DOORS);
  const shown = new Set(doorsShown.map(d => d.id));
  const weak = new Map(story.weaknesses.map(w => [w.id, w]));
  const at = (x: number, w: number) => ({ x: x * width, w: w * width });
  const col = { who: at(0, .125), how: at(.165, .17), door: .43 * width, weak: at(.5, .25), then: at(.835, .165) };

  const doors: MapLayout['doors'] = [], weaknesses: MapLayout['weaknesses'] = [], more: MapLayout['more'] = [];
  let y = TOP;
  for (const door of doorsShown) {
    const top = door.weaknesses.slice(0, MAX_WEAK), rest = door.weaknesses.length - top.length;
    const lines = Math.max(1, top.length) * LINE + (rest ? 30 : 0), h = Math.max(112, lines + 30), middle = y + h / 2;
    doors.push({ door, x: col.door, y: middle, r: 25, exposed: door.seen_by.includes('scan') || door.weaknesses.length > 0, attacked: door.activity.length > 0 });
    let line = middle - lines / 2 + LINE / 2;
    for (const id of top) {
      weaknesses.push({ weakness: weak.get(id)!, x: col.weak.x, w: col.weak.w, y: line });
      line += LINE;
    }
    if (rest) more.push({ door: door.id, count: rest, x: col.weak.x, w: col.weak.w, y: line - 8 });
    y += h;
  }
  const important = [...story.detections].sort((a, b) => Number(b.label !== 'unclear') - Number(a.label !== 'unclear') || b.packets - a.packets).slice(0, MAX_HOWS);
  const detections = story.detections.filter(d => important.includes(d));
  const height = Math.max(y + 8, TOP + Math.max(detections.length, story.consequences.length) * 84, 240);
  const middleOf = new Map(doors.map(d => [d.door.id, d.y]));

  const touching = (d: Detection) => doorsShown.filter(x => x.activity.includes(d.id));
  // Attacks run down the page in the order they happened.
  const howY = detections.map((_, n) => TOP + (height - TOP - 20) * (n + .5) / Math.max(1, detections.length));
  const hows = detections.map((detection, n) => ({ detection, x: col.how.x, w: col.how.w, y: howY[n] }));
  const actors = actorsOf(detections);
  const actorY = spread(actors.map(a => mean(hows.filter(h => a.detections.includes(h.detection.id)).map(h => h.y))), 64, TOP + 30, height - 30);
  const placedActors = actors.map((a, n) => ({ ...a, x: col.who.x, w: col.who.w, y: actorY[n] }));

  const visible = new Map(weaknesses.map(w => [w.weakness.id, w]));
  const paths = story.paths.filter(p => visible.has(p.weakness) && shown.has(p.door));
  const reached = story.consequences.filter(c => paths.some(p => p.consequence === c.id));
  const thenY = spread(reached.map(c => mean(paths.filter(p => p.consequence === c.id).map(p => visible.get(p.weakness)!.y))), 78, TOP + 30, height - 34);
  const consequences = reached.map((c, n) => ({ ...c, x: col.then.x, w: col.then.w, y: thenY[n] }));
  const thenAt = new Map(consequences.map(c => [c.id, c]));

  const cyan: Link[] = [], red: Link[] = [], R = 32;
  for (const a of placedActors) for (const h of hows) if (a.detections.includes(h.detection.id))
    cyan.push({ id: `${a.id}-${h.detection.id}`, from: a.id, to: h.detection.id, width: 2, d: curve(a.x + a.w + 6, a.y, h.x - 12, h.y) });
  for (const h of hows) for (const door of touching(h.detection))
    cyan.push({ id: `${h.detection.id}-${door.id}`, from: h.detection.id, to: door.id, width: h.detection.label === 'port_scan' ? 2 : 6, d: curve(h.x + h.w + 6, h.y, col.door - R, middleOf.get(door.id)!) });
  for (const w of weaknesses)
    red.push({ id: `${w.weakness.door}-${w.weakness.id}`, from: w.weakness.door, to: w.weakness.id, width: 2, d: curve(col.door + R, middleOf.get(w.weakness.door)!, w.x - 12, w.y) });
  for (const p of paths) {
    const w = visible.get(p.weakness)!, c = thenAt.get(p.consequence)!;
    red.push({ id: `${p.weakness}-${p.consequence}`, from: p.weakness, to: p.consequence, width: 1.5 + p.chance * 9, d: curve(w.x + w.w + 6, w.y, c.x - 12, c.y) });
  }
  // The single path that matters most, drawn in white where both views agree.
  const best: Path | undefined = [...paths].filter(p => p.detection && hows.some(h => h.detection.id === p.detection)).sort((a, b) => b.chance - a.chance)[0];
  const actor = best && placedActors.find(a => a.detections.includes(best.detection!));
  const chain = best && actor ? [[actor.id, best.detection!], [best.detection!, best.door], [best.door, best.weakness], [best.weakness, best.consequence]] : [];
  const worst = chain.map(([a, b]) => [...cyan, ...red].find(l => l.from === a && l.to === b)?.d ?? '').filter(Boolean);
  return { width, height, actors: placedActors, hows, doors, weaknesses, more, consequences, cyan, red, worst, worstIds: new Set(chain.flat()),
    hidden: { doors: story.doors.length - doorsShown.length + (story.hidden_doors ?? 0), detections: story.detections.length - detections.length } };
}
