import assert from 'node:assert/strict';
import test from 'node:test';
import { inline, parse } from './markdown.ts';

test('a list split over several blocks keeps its numbers', () => {
  assert.deepEqual(['1. a', '2. b\n3. c'].map(s => parse(s)[0]).map(p => p.kind === 'ol' && [p.start, p.items.length]), [[1, 1], [2, 2]]);
});

test('paragraphs, lists and code come apart', () => {
  const parts = parse('Use **bound** values.\nAlways.\n\n1. First\n2. Then `run`\n\n- a\n* b\n\n```python\nx = 1\n\nif x:\n    y = "- not a list"\n```\nDone');
  assert.deepEqual(parts.map(p => p.kind), ['p', 'ol', 'ul', 'pre', 'p']);
  assert.equal(parts[3].kind === 'pre' && parts[3].text, 'x = 1\n\nif x:\n    y = "- not a list"');
  assert.deepEqual(parts[1].kind === 'ol' && parts[1].items[1], [{ kind: 'text', text: 'Then ' }, { kind: 'code', text: 'run' }]);
});
test('HTML stays text and links lose their address', () => {
  assert.deepEqual(inline('<img src=x onerror=alert(1)>'), [{ kind: 'text', text: '<img src=x onerror=alert(1)>' }]);
  assert.deepEqual(inline('see [this](javascript:alert(1)'), [{ kind: 'text', text: 'see ' }, { kind: 'text', text: 'this' }]);
});
test('ordinary stars, unfinished code and empty text are harmless', () => {
  assert.deepEqual(inline('2 * 3 * 4'), [{ kind: 'text', text: '2 * 3 * 4' }]);
  assert.deepEqual(parse('```\nopen'), [{ kind: 'pre', text: 'open' }]);
  assert.deepEqual(parse(''), []);
  assert.deepEqual(parse('# Title'), [{ kind: 'p', line: [{ kind: 'strong', text: 'Title' }] }]);
});
