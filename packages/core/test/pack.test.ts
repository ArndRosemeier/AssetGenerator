import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Rng, pack, unpack } from '../src/index';

test('pack and unpack give back exactly what went in', () => {
  const value = {
    ints: [0, 1, -1, 127, 128, -129, 2 ** 31, -(2 ** 40), 2 ** 48, 2 ** 53, Number.MAX_SAFE_INTEGER],
    floats: [0.1, -2.5, Math.PI, 1e-300, 5e300, 1 / 3],
    flags: [true, false, null],
    text: ['', 'smith', 'smith', 'Größe ünd 🍺', 'a\u0000b'],
    nested: { a: { b: { c: [[], {}, [{}]] } } },
    table: [{ id: 'a', at: { t: 1.5, v: 0 } }, { id: 'b', at: { t: 2.25, v: 1 } }, { id: 'a', at: { t: 1.5, v: 0 } }],
    mixed: [{ id: 'a' }, { id: 'b', more: 1 }, 'x', 3],
    sameKeysOtherOrder: [{ a: 1, b: 2 }, { b: 3, a: 4 }],
  };
  assert.deepEqual(unpack(pack(value)), value);
  assert.ok(Object.is(unpack(pack(-0)), -0));
});

test('as JSON: undefined keys go, undefined in arrays and non-finite numbers read as null', () => {
  const v = { a: 1, gone: undefined, list: [undefined, NaN, Infinity, 2] };
  assert.deepEqual(unpack(pack(v)), JSON.parse(JSON.stringify(v)));
});

test('many records of one shape pack far smaller than their JSON', () => {
  const rng = new Rng(3);
  const names = ['smith', 'baker', 'miller', 'carter'];
  const rows = Array.from({ length: 2000 }, (_, i) => ({ id: `${names[i % 4]}:e${i}`, holder: names[i % 4], strength: { at: i * 1.5, value: rng.float(), halfLife: 4320 }, via: [names[(i + 1) % 4]], toldTo: [] }));
  const bytes = pack(rows);
  assert.deepEqual(unpack(bytes), rows);
  assert.ok(bytes.length * 2.5 < JSON.stringify(rows).length, `${bytes.length} bytes against ${JSON.stringify(rows).length}`);
});

test('random values round-trip', () => {
  const rng = new Rng(11);
  const make = (depth: number): unknown => {
    const k = rng.int(0, depth > 3 ? 4 : 7);
    switch (k) {
      case 0: return rng.float() * 1e6 - 5e5;
      case 1: return rng.int(-1e9, 1e9);
      case 2: return `s${rng.int(0, 20)}`;
      case 3: return rng.float() < 0.5;
      case 4: return null;
      case 5: return Array.from({ length: rng.int(0, 5) }, () => make(depth + 1));
      default: return Object.fromEntries(Array.from({ length: rng.int(0, 4) }, (_, i) => [`k${rng.int(0, 5)}${i}`, make(depth + 1)]));
    }
  };
  for (let i = 0; i < 200; i++) {
    const v = make(0);
    assert.deepEqual(unpack(pack(v)), v);
  }
});

test('broken bytes are refused, not misread', () => {
  const bytes = pack({ a: [1, 2, 3] });
  assert.throws(() => unpack(bytes.subarray(0, bytes.length - 1)));
  assert.throws(() => unpack(new Uint8Array([...bytes, 0])));
  assert.throws(() => unpack(new Uint8Array([99])));
});

test('bytes go in as they are and come back as bytes, also something packed on its own', () => {
  const inner = pack({ town: 'a', people: [1, 2, 3] });
  const back = unpack(pack({ v: 1, towns: { a: inner, empty: new Uint8Array(0) } })) as { towns: { a: Uint8Array; empty: Uint8Array } };
  assert.ok(back.towns.a instanceof Uint8Array);
  assert.deepEqual(unpack(back.towns.a), { town: 'a', people: [1, 2, 3] });
  assert.equal(back.towns.empty.length, 0);
});
