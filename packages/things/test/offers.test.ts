import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { User } from '../src/index';
import { begin, chances, dress, finish } from '../src/index';
import { SMITHY, TAPROOM, world } from './inn';

function town() {
  const w = world();
  dress(w, 'taproom', TAPROOM, { seed: 9 });
  dress(w, 'smithy', SMITHY, { seed: 9 });
  return w;
}
const brannoc: User = { id: 'brannoc', tags: ['smith', 'adult'], groups: ['household:brannoc'], x: 23, z: 2.5, needs: { work: 0.8, rest: 0.2 } };
const stranger: User = { id: 'tam', tags: ['adult'], x: 23, z: 2.5, needs: { work: 0.8, rest: 0.9 } };

test('read from tags alone: the forge offers work to a smith, and only once it is lit', () => {
  const w = town();
  const forge = w.find({ tags: 'forge' })[0];
  const first = chances(w, brannoc, { t: 0, among: [forge.id] });
  assert.deepEqual(first.map((c) => c.activity), ['light the forge']);
  assert.deepEqual(chances(w, stranger, { t: 0, among: [forge.id] }), [], 'not a smith');
  assert.ok(begin(w, brannoc, first[0], 0));
  const done = finish(w, brannoc, first[0], 15, 1);
  assert.deepEqual(done.set, { lit: 1 });
  assert.equal(w.get(forge.id).state.lit, 1);
  assert.deepEqual(chances(w, brannoc, { t: 15, among: [forge.id] }).map((c) => c.activity), ['smith']);
});

test('a bench offers a rest to anyone, weighed by need and by the walk', () => {
  const w = town();
  const tired: User = { id: 'ann', x: 2, z: 4, needs: { rest: 0.9, thirst: 0.1 } };
  const thirsty: User = { ...tired, id: 'bo', needs: { rest: 0.1, thirst: 0.9 } };
  assert.equal(chances(w, tired, { t: 0, within: 30 })[0].activity, 'sit');
  assert.equal(chances(w, thirsty, { t: 0, within: 30 })[0].activity, 'order a drink');
  const seats = chances(w, tired, { t: 0, activity: 'sit' });
  for (let i = 1; i < seats.length; i++) assert.ok(seats[i - 1].value >= seats[i].value);
  assert.ok(seats[0].distance <= seats[seats.length - 1].distance, 'the nearest seat first when all rest alike');
  assert.equal(seats[0].posture, 'sit');
});

test('one user per spot while it is in use', () => {
  const w = town();
  const ann: User = { id: 'ann', x: 2, z: 4, needs: { rest: 1 } };
  const bo: User = { id: 'bo', x: 2, z: 4, needs: { rest: 1 } };
  const best = chances(w, ann, { t: 0, activity: 'sit' })[0];
  assert.ok(begin(w, ann, best, 0));
  assert.ok(!begin(w, bo, best, 5), 'taken');
  const forBo = chances(w, bo, { t: 5, activity: 'sit' });
  assert.ok(!forBo.some((c) => c.thing === best.thing && c.spot === best.spot && c.offer === best.offer));
  assert.ok(chances(w, bo, { t: 25, activity: 'sit' }).some((c) => c.thing === best.thing && c.spot === best.spot), 'free again once the use is over');
  finish(w, ann, best, 20, 1);
  assert.ok(begin(w, bo, best, 21));
});

test('a thing that is someone\'s is theirs and their household\'s to use; others only trespass', () => {
  const w = town();
  const bench = w.find({ tags: 'workbench' })[0];
  assert.equal(bench.owner, 'household:brannoc', 'from the area');
  const travelling: User = { id: 'odo', tags: ['smith'], x: 23, z: 2.5, needs: { work: 1 } };
  assert.ok(chances(w, brannoc, { t: 0, among: [bench.id] }).every((c) => c.lawful));
  assert.deepEqual(chances(w, travelling, { t: 0, among: [bench.id] }), []);
  const sneaky = chances(w, travelling, { t: 0, among: [bench.id], trespass: true });
  assert.ok(sneaky.length > 0 && sneaky.every((c) => !c.lawful));
  // The inn's seats are the innkeeper's but open to all.
  const chair = w.find({ tags: 'chair' })[0];
  assert.equal(chair.owner, 'innkeeper');
  assert.ok(chances(w, travelling, { t: 0, among: [chair.id] })[0].lawful);
  // Only the keeper tends the bar.
  const bar = w.find({ tags: 'bar' })[0];
  assert.ok(!chances(w, travelling, { t: 0, among: [bar.id] }).some((c) => c.activity === 'tend the bar'));
  assert.ok(chances(w, { id: 'innkeeper', tags: ['innkeeper'], x: 5, z: 5, needs: { work: 1 } }, { t: 0, among: [bar.id] })[0].activity === 'tend the bar');
});

test('a drink at the bar leaves a mug behind, on a table or the bar near the drinker, the same each time', () => {
  const run = () => {
    const w = town();
    const bar = w.find({ tags: 'bar' })[0];
    const before = w.find({ tags: 'mug' }).length;
    const drinker: User = { id: 'ann', x: 5, z: 4, needs: { thirst: 1 } };
    const c = chances(w, drinker, { t: 0, among: [bar.id], activity: 'order a drink' })[0];
    begin(w, drinker, c, 0);
    const done = finish(w, drinker, c, 5, 77);
    assert.ok(done.left, 'a mug was left');
    const mug = w.get(done.left!);
    assert.ok(w.is(mug.on!, { any: ['table', 'bar'] }));
    assert.equal(w.find({ tags: 'mug' }).length, before + 1);
    return JSON.stringify(w.snapshot());
  };
  assert.equal(run(), run());
});
