import { test } from 'node:test';
import assert from 'node:assert/strict';
import { describe, dress, resolve } from '../src/index';
import { SMITHY, TAPROOM, world } from './inn';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const NAMES: Record<string, string> = { brannoc: 'Brannoc', 'household:brannoc': 'Brannoc', innkeeper: 'Mara' };
const names = (o: string) => NAMES[o];

function town(seed = 9) {
  const w = world();
  dress(w, 'taproom', TAPROOM, { seed });
  dress(w, 'smithy', SMITHY, { seed });
  return w;
}

test('a thing alone of its kind is just "the" noun', SLOW, () => {
  const w = town();
  assert.equal(describe(w, w.find({ tags: 'hearth' })[0].id).text, 'the hearth');
  assert.equal(describe(w, w.find({ tags: 'ledger' })[0].id).text, 'the ledger');
});

test('only the words that rule something out: state, then what it stands on, then what it is by', SLOW, () => {
  const w = town();
  const mugs = w.find({ tags: 'mug' });
  const onBar = mugs.find((m) => w.is(m.on!, 'bar'))!;
  w.setState(onBar.id, { full: 1 });
  assert.equal(describe(w, onBar.id).text, 'the full mug', 'the only full one');
  w.setState(onBar.id, { full: 0 });
  const d = describe(w, onBar.id);
  assert.ok(d.text.startsWith('a mug on the bar') || d.text === 'the mug on the bar', d.text);
  const onTable = mugs.find((m) => w.is(m.on!, 'table'))!;
  assert.match(describe(w, onTable.id).text, /mug on (the|a) table/);
});

test('whose it is, when that tells it apart, and a state word for the forge', SLOW, () => {
  const w = town();
  const forge = w.find({ tags: 'forge' })[0];
  assert.equal(describe(w, forge.id).text, 'the forge');
  // Two forges side by side in a forge yard: the lit one and the cold one.
  w.addArea({ id: 'yard', outline: [[50, 0], [60, 0], [60, 6], [50, 6]], floor: 0, height: Infinity, doors: [], tags: ['smithy'], noun: 'yard' });
  const a = w.create('forge', { x: 51, y: 0, z: 0.501, yaw: 0, area: 'yard', state: { lit: 1 } });
  w.create('forge', { x: 55, y: 0, z: 0.501, yaw: 0, area: 'yard' });
  assert.equal(describe(w, a.id).text, 'the lit forge');
  // A hammer of Brannoc's among other hammers.
  const hammer = w.create('hammer', { x: 56, y: 0, z: 3, yaw: 0, area: 'yard', owner: 'brannoc' });
  w.create('hammer', { x: 58, y: 0, z: 3, yaw: 0, area: 'yard', owner: 'odo' });
  assert.equal(describe(w, hammer.id, { names }).text, "Brannoc's hammer");
  assert.deepEqual(resolve(w, "Brannoc's hammer", { names, among: w.find({ area: 'yard' }).map((t) => t.id) })[0].thing, hammer.id);
});

test('what is said is understood: every thing\'s description resolves back to it first', SLOW, () => {
  for (const seed of [3, 9, 21]) {
    const w = town(seed);
    for (const area of w.areas()) {
      const among = w.find({ area: area.id }).map((t) => t.id);
      for (const id of among) {
        const d = describe(w, id, { names });
        const got = resolve(w, d.text, { names, among });
        assert.ok(got.length > 0, `${d.text}`);
        if (d.unique) assert.ok(got[0].thing === id && (got.length === 1 || got[1].score < got[0].score), `seed ${seed}: "${d.text}" -> ${got.slice(0, 3).map((g) => `${g.thing}:${g.score}`).join(' ')} (wanted ${id})`);
        else assert.ok(got.filter((g) => g.score === got[0].score).some((g) => g.thing === id), `"${d.text}" includes ${id}`);
      }
    }
  }
});

test('other words for the same thing, plurals and "next to"', SLOW, () => {
  const w = town();
  const hearth = w.find({ tags: 'hearth' })[0].id;
  assert.equal(resolve(w, 'the fire')[0].thing, hearth);
  assert.equal(resolve(w, 'that cold fireplace')[0].thing, hearth, 'a wrong state word does not lose the thing');
  assert.equal(resolve(w, 'tankards').length, w.find({ tags: 'mug' }).length);
  const bench = w.find({ tags: 'bench' }).find((b) => w.distance(b, hearth) <= 1);
  if (bench) assert.equal(resolve(w, 'the bench next to the fire', { among: w.find({ area: 'taproom' }).map((t) => t.id) })[0].thing, bench.id);
  assert.deepEqual(resolve(w, 'the dragon'), []);
});
