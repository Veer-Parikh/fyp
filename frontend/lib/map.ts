/** Where everything on the two maps goes. Pure, so it can be tested without a browser. */
import type { Assessment, Attack, Consequence, Door, Weakness } from './types.ts';

export interface Box { x: number; y: number; w: number }
export interface Link { id: string; d: string; width: number; from: string; to: string }
const TOP = 44;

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

/* ---- scanner: door, what is weak behind it, what could happen ---- */

export interface ScanMap {
  height: number; doors: { door: Door; x: number; y: number }[]; weaknesses: (Box & { weakness: Weakness })[]; more: (Box & { door: string; count: number })[];
  consequences: (Box & Consequence)[]; links: Link[]; main: Set<string>; hiddenDoors: number;
}
const LINE = 46, MAX_DOORS = 6, MAX_WEAK = 3, WEIGHT = { critical: 9, high: 5.5, medium: 3, low: 1.5, info: 1 };

export function scanMap(a: Assessment, width: number): ScanMap {
  const ranked = [...a.doors].sort((x, y) => y.risk - x.risk || x.port - y.port), weak = new Map(a.weaknesses.map(w => [w.id, w]));
  const at = (x: number, w: number) => ({ x: x * width, w: w * width }), col = { door: 52, weak: at(.24, .38), then: at(.76, .24) };
  const doors: ScanMap['doors'] = [], weaknesses: ScanMap['weaknesses'] = [], more: ScanMap['more'] = [];
  let y = TOP;
  for (const door of ranked.slice(0, MAX_DOORS)) {
    const top = door.weaknesses.slice(0, MAX_WEAK), rest = door.weaknesses.length - top.length;
    const lines = Math.max(1, top.length) * LINE + (rest ? 30 : 0), h = Math.max(112, lines + 30), middle = y + h / 2;
    doors.push({ door, x: col.door, y: middle });
    let line = middle - lines / 2 + LINE / 2;
    for (const id of top) {
      weaknesses.push({ weakness: weak.get(id)!, ...col.weak, y: line });
      line += LINE;
    }
    if (rest) more.push({ door: door.id, count: rest, ...col.weak, y: line - 8 });
    y += h;
  }
  const reached = a.consequences.filter(c => weaknesses.some(w => w.weakness.consequence === c.id)), height = Math.max(y + 8, TOP + reached.length * 84, 200);
  const thenY = spread(reached.map(c => mean(weaknesses.filter(w => w.weakness.consequence === c.id).map(w => w.y))), 78, TOP + 30, height - 34);
  const consequences = reached.map((c, n) => ({ ...c, ...col.then, y: thenY[n] }));
  const links: Link[] = [];
  for (const w of weaknesses) {
    const d = doors.find(x => x.door.id === w.weakness.door)!, c = consequences.find(x => x.id === w.weakness.consequence)!, size = WEIGHT[w.weakness.severity];
    links.push({ id: `${d.door.id}-${w.weakness.id}`, from: d.door.id, to: w.weakness.id, width: size, d: curve(d.x + 32, d.y, w.x - 12, w.y) });
    links.push({ id: `${w.weakness.id}-${c.id}`, from: w.weakness.id, to: c.id, width: size, d: curve(w.x + w.w + 6, w.y, c.x - 12, c.y) });
  }
  const worst = weaknesses[0]?.weakness;
  return { height, doors, weaknesses, more, consequences, links, main: new Set(worst ? [worst.door, worst.id, worst.consequence] : []), hiddenDoors: a.doors.length - doors.length + a.hidden_doors };
}

/* ---- intrusion detection: who, what they did, where it landed ---- */

export interface Actor { id: string; name: string; attacks: string[] }
export interface Place { id: string; target: string; port: number | null; name: string; note: string; attacks: string[] }
export interface AttackMap { height: number; actors: (Actor & Box)[]; attacks: (Box & { attack: Attack })[]; places: (Place & Box)[]; links: Link[]; hidden: number }
const MAX_ATTACKS = 6, ROW = 92;

export function actorsOf(attacks: Attack[]): Actor[] {
  const by = new Map<string, Actor>();
  for (const d of attacks) {
    const name = d.source_count > 1 ? `${d.source_count.toLocaleString('en')} machines` : d.source;
    const a = by.get(name) ?? { id: `A${by.size + 1}`, name, attacks: [] };
    a.attacks.push(d.id);
    by.set(name, a);
  }
  return [...by.values()];
}

export function attackMap(all: Attack[], width: number): AttackMap {
  const biggest = [...all].sort((a, b) => Number(b.label !== 'unclear') - Number(a.label !== 'unclear') || b.packets - a.packets).slice(0, MAX_ATTACKS);
  const shown = all.filter(d => biggest.includes(d)), height = TOP + Math.max(1, shown.length) * ROW;
  const at = (x: number, w: number) => ({ x: x * width, w: w * width }), col = { who: at(0, .19), how: at(.28, .3), where: at(.7, .3) };
  // Attacks run down the page in the order they happened.
  const attacks = shown.map((attack, n) => ({ attack, ...col.how, y: TOP + (n + .5) * ROW })), yOf = new Map(attacks.map(a => [a.attack.id, a.y]));
  const middle = (ids: string[]) => mean(ids.map(i => yOf.get(i)!));
  const who = actorsOf(shown), whoY = spread(who.map(a => middle(a.attacks)), 64, TOP + 28, height - 28);
  const actors = who.map((a, n) => ({ ...a, ...col.who, y: whoY[n] }));
  const by = new Map<string, Place>();
  for (const d of shown) {
    const key = `${d.target} ${d.place.port ?? 'all'}`, p = by.get(key) ?? { id: key, target: d.target, ...d.place, attacks: [] };
    p.attacks.push(d.id);
    by.set(key, p);
  }
  const where = [...by.values()], whereY = spread(where.map(p => middle(p.attacks)), 84, TOP + 40, height - 40);
  const places = where.map((p, n) => ({ ...p, ...col.where, y: whereY[n] })), links: Link[] = [];
  for (const a of actors) for (const id of a.attacks) links.push({ id: `${a.id}-${id}`, from: a.id, to: id, width: 2, d: curve(a.x + a.w + 6, a.y, col.how.x - 12, yOf.get(id)!) });
  for (const { attack: d, y } of attacks) for (const p of places) {
    const landed = p.attacks.includes(d.id);
    // A scan also points, thinly, at the open doors it found that were then attacked.
    const found = !landed && d.label === 'port_scan' && p.target === d.target && p.port !== null && d.answered.includes(p.port);
    if (landed || found) links.push({ id: `${d.id}-${p.id}`, from: d.id, to: p.id, width: landed ? 7 : 1.5, d: curve(col.how.x + col.how.w + 6, y, col.where.x - 8, p.y) });
  }
  return { height, actors, attacks, places, links, hidden: all.length - shown.length };
}
