import { test } from 'node:test';
import assert from 'node:assert/strict';
import { halving, rehearse, trace, traceAt } from '../src/index';

test('halving is 2^-x to 1e-11, and exact at whole numbers', () => {
  for (let i = 0; i <= 4000; i++) {
    const x = i * 0.01;
    const want = 2 ** -x;
    assert.ok(Math.abs(halving(x) - want) <= 1e-11 * want, `x=${x}`);
  }
  assert.equal(halving(0), 1);
  assert.equal(halving(-3), 1);
  assert.equal(halving(1e9), 0);
  // Pinned: changing the polynomial changes every saved mind.
  assert.equal(halving(1.2345), 0.42498976427817725);
  assert.equal(halving(3), 0.125);
});

test('a trace fades towards its floor and rehearsal slows it', () => {
  const tr = trace(0, 1, 100, 0.2);
  assert.equal(traceAt(tr, 0), 1);
  assert.ok(Math.abs(traceAt(tr, 100) - 0.6) < 1e-9);
  const before = traceAt(tr, 300);
  rehearse(tr, 300, 0.5, 1.5, 1000);
  assert.ok(traceAt(tr, 300) > before);
  assert.equal(tr.halfLife, 150);
});
