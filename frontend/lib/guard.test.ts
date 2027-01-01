import assert from 'node:assert/strict';
import test from 'node:test';
import { refuse } from './guard.ts';

const h = (o: Record<string, string>) => new Headers(o);

test('own pages may read and change', () => {
  assert.equal(refuse('GET', 'investigations', h({ host: '127.0.0.1:3300' })), null);
  assert.equal(refuse('POST', 'investigations', h({ host: 'localhost:3300', origin: 'http://localhost:3300' })), null);
});
test('other websites may not', () => {
  assert.ok(refuse('POST', 'investigations', h({ host: 'localhost:3300', origin: 'http://evil.test' })));
  assert.ok(refuse('POST', 'investigations', h({ host: 'localhost:3300', origin: 'http://localhost:4000' })));
  assert.ok(refuse('POST', 'investigations', h({ host: 'localhost:3300', origin: 'null' })));
  assert.ok(refuse('DELETE', 'investigations/1', h({ host: 'localhost:3300' })));
  assert.ok(refuse('GET', 'investigations', h({ host: 'localhost:3300', 'sec-fetch-site': 'cross-site' })));
});
test('a renamed host is refused, unless the operator adds it', () => {
  assert.ok(refuse('GET', 'investigations', h({ host: 'evil.test:3300' })));
  assert.equal(refuse('GET', 'investigations', h({ host: 'lab.local:3300' }), 'lab.local'), null);
});
test('sensors post without an origin, and only to their own path', () => {
  assert.equal(refuse('POST', 'sensor/host', h({ host: '127.0.0.1:3300' })), null);
  assert.ok(refuse('POST', 'sensor/host', h({ host: '127.0.0.1:3300', origin: 'http://127.0.0.1:3300' })));
  assert.ok(refuse('POST', 'sensor/host/../investigations', h({ host: '127.0.0.1:3300' })));
});
