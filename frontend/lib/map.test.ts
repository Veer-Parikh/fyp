import assert from 'node:assert/strict';
import test from 'node:test';
import { layout, spread } from './map.ts';
import type { Story } from './types.ts';

test('spread keeps the gap and stays inside', () => {
  const y = spread([10, 10, 10, 400], 50, 0, 300);
  const sorted = [...y].sort((a, b) => a - b);
  assert.ok(sorted.every((v, i) => i === 0 || v - sorted[i - 1] >= 49.9));
  assert.ok(sorted[0] >= 0 && sorted.at(-1)! <= 300);
});

const door = (n: number, weak: string[], activity: string[] = []) => ({ id: `P${n}`, host: 'h', port: n, label: 'X', service: '', product: '', version: '', seen_by: ['scan'], activity, weaknesses: weak, risk: 50 - n, pressure: .15, pressure_words: '' });
const empty: Story = { host: 'h', hosts: [], headline: '', summary: '', risk: { score: 0, level: 'low' }, doors: [], weaknesses: [], detections: [], scans: [], paths: [], consequences: [], fixes: [], possible: [], gaps: { no_scan: false, no_capture: true, different_systems: false, hosts_not_shown: 0 } };

test('nothing to draw is still a valid map', () => {
  const m = layout(empty, 1000);
  assert.equal(m.cyan.length + m.red.length, 0);
  assert.ok(Number.isFinite(m.height));
});
test('labels never overlap, and extra doors are counted', () => {
  const weaknesses = Array.from({ length: 40 }, (_, n) => ({ id: `W${n}`, door: `P${n % 8}`, port: 1, kind: 'web', severity: 'low' as const, title: 't', detail: '', evidence: '', source: '', consequence: 'data' }));
  const doors = Array.from({ length: 8 }, (_, n) => door(n, weaknesses.filter(w => w.door === `P${n}`).map(w => w.id)));
  const m = layout({ ...empty, doors, weaknesses }, 1000);
  const ys = [...m.weaknesses.map(w => w.y)].sort((a, b) => a - b);
  assert.ok(ys.every((v, i) => i === 0 || v - ys[i - 1] >= 45));
  assert.equal(m.hidden.doors, 2);
  assert.ok(ys.at(-1)! < m.height);
});
