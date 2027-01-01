import assert from 'node:assert/strict';
import test from 'node:test';
import { attackMap, scanMap, spread } from './map.ts';
import type { Assessment, Attack, Severity } from './types.ts';

test('spread keeps the gap and stays inside', () => {
  const y = spread([10, 10, 10, 400], 50, 0, 300), sorted = [...y].sort((a, b) => a - b);
  assert.ok(sorted.every((v, i) => i === 0 || v - sorted[i - 1] >= 49.9));
  assert.ok(sorted[0] >= 0 && sorted.at(-1)! <= 300);
});

const empty: Assessment = { headline: '', summary: '', risk: { score: 0, level: 'low' }, doors: [], hidden_doors: 0, weaknesses: [], consequences: [], fixes: [], scans: [], possible: [], changes: null, plan: { chosen: [], score: 0, level: 'low', closed_doors: [], left: [] } };

test('nothing to draw is still a valid map', () => {
  assert.equal(scanMap(empty, 1000).links.length, 0);
  assert.ok(Number.isFinite(scanMap(empty, 1000).height) && Number.isFinite(attackMap([], 1000).height));
});
test('weak points never overlap, and doors left out are counted', () => {
  const weaknesses = Array.from({ length: 40 }, (_, n) => ({ id: `W${n}`, door: `P${n % 8}`, port: 1, kind: 'web', severity: 'low' as Severity, title: 't', detail: '', evidence: '', source: '', consequence: 'data' }));
  const doors = Array.from({ length: 8 }, (_, n) => ({ id: `P${n}`, port: n, label: 'X', service: '', product: '', version: '', risk: 50 - n, weaknesses: weaknesses.filter(w => w.door === `P${n}`).map(w => w.id) }));
  const m = scanMap({ ...empty, doors, weaknesses, hidden_doors: 3, consequences: [{ id: 'data', title: 'd', severity: 'low', weaknesses: weaknesses.map(w => w.id) }] }, 1000);
  const ys = m.weaknesses.map(w => w.y).sort((a, b) => a - b);
  assert.ok(ys.every((v, i) => i === 0 || v - ys[i - 1] >= 45) && ys.at(-1)! < m.height);
  assert.equal(m.hiddenDoors, 5);
  assert.equal(m.links.length, m.weaknesses.length * 2);
});

const attack = (n: number, label: string, port: number | null, more: Partial<Attack> = {}) => ({ id: `D${n}`, label, title: label, source: '10.0.0.9', source_count: 1, target: '10.0.0.1', packets: 100, answered: [], place: { port, name: '', note: '' }, ...more }) as unknown as Attack;

test('a scan points at the doors it found that were attacked afterwards', () => {
  const m = attackMap([attack(1, 'port_scan', null, { answered: [21, 22] }), attack(2, 'password_guessing', 21), attack(3, 'web_flood', 80)], 1000);
  assert.deepEqual(m.links.filter(l => l.from === 'D1').map(l => [l.to, l.width > 2]), [['10.0.0.1 all', true], ['10.0.0.1 21', false]]);
  assert.equal(m.actors.length, 1);
  assert.equal(m.places.length, 3);
});
test('two attacks on one door share it, and the smallest attacks are left out', () => {
  const m = attackMap(Array.from({ length: 9 }, (_, n) => attack(n, 'web_flood', 80, { packets: n })), 1000);
  assert.equal(m.places.length, 1);
  assert.equal(m.hidden, 3);
  assert.deepEqual(m.attacks.map(a => a.attack.id), ['D3', 'D4', 'D5', 'D6', 'D7', 'D8']);
});
