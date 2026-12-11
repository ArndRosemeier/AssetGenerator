import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Community, audit } from '@futuremagic/mind';
import { THING_PREDICATES, Things, absence, dress, sightOf } from '../src/index';
import { SMITHY, TAPROOM, catalogue, world } from './inn';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

function town() {
  const w = world();
  dress(w, 'taproom', TAPROOM, { seed: 4 });
  dress(w, 'smithy', SMITHY, { seed: 4 });
  return w;
}

test('saved and restored, a world is the same world, byte for byte', SLOW, () => {
  const w = town();
  const user = { id: 'ann', thing: w.find({ tags: 'chair' })[0].id };
  w.reserve(user.thing, 0, user.id, 100, 0);
  const snap = JSON.stringify(w.snapshot());
  const back = new Things(catalogue(), JSON.parse(snap));
  assert.equal(JSON.stringify(back.snapshot()), snap);
  assert.equal(back.reservation(user.thing, 0, 50)?.by, 'ann');
  assert.equal(back.newId('mug'), w.newId('mug'), 'fresh ids go on where they left off');
});

test('what stands on a thing goes with it, and falls to the floor when it goes', SLOW, () => {
  const w = town();
  const table = w.find({ tags: 'table' }).find((t) => w.find({ on: t.id }).length > 0)!;
  const mugs = w.find({ on: table.id });
  const offsets = mugs.map((m) => [m.x - table.x, m.z - table.z]);
  w.move(table.id, { x: table.x + 1, z: table.z + 0.5 });
  mugs.forEach((m, i) => {
    assert.ok(Math.abs(w.get(m.id).x - table.x - offsets[i][0]) < 1e-9);
    assert.ok(Math.abs(w.get(m.id).z - table.z - offsets[i][1]) < 1e-9);
  });
  const fell = w.remove(table.id);
  assert.deepEqual(fell, mugs.map((m) => m.id));
  for (const id of fell) assert.equal(w.get(id).on, undefined), assert.equal(w.get(id).y, 0);
  assert.throws(() => w.move(fell[0], { x: 1, z: 1, on: fell[0] }), /cannot stand on/);
});

test('finding things by tag, area, owner and nearness', SLOW, () => {
  const w = town();
  const hearth = w.find({ tags: 'hearth' })[0];
  const near = w.find({ near: { x: hearth.x, z: hearth.z, r: 1.5 } });
  assert.ok(near.some((t) => t.id === hearth.id));
  for (const t of near) assert.ok(Math.hypot(t.x - hearth.x, t.z - hearth.z) < 6);
  assert.ok(w.find({ owner: 'household:brannoc' }).every((t) => t.area === 'smithy'));
  assert.deepEqual(w.find({ area: 'taproom', tags: 'forge' }), []);
});

test('beliefs point at real things: seen where it was, believed there after it moved, until seen again', SLOW, () => {
  const w = town();
  const c = new Community({ seed: 1, schema: { ...THING_PREDICATES } });
  c.addPerson({ id: 'ann' });
  const mug = w.find({ tags: 'mug' }).find((m) => w.is(m.on!, 'bar'))!;
  const bar = mug.on!;
  c.record({ id: 'look1', time: 600, atoms: sightOf(w, mug.id) });
  c.witness('ann', 'look1');
  const table = w.find({ tags: 'table' })[0];
  w.move(mug.id, { x: table.x, y: w.span(table)[1], z: table.z, on: table.id });
  assert.equal(c.belief('ann', { predicate: 'thing_on', args: { thing: mug.id } }, 620)!.atom.args.support, bar, 'still thinks it is on the bar');
  c.record({ id: 'look2', time: 640, atoms: [...absence(mug.id, { on: bar }), ...sightOf(w, mug.id)] });
  c.witness('ann', 'look2');
  assert.equal(c.belief('ann', { predicate: 'thing_on', args: { thing: mug.id } }, 650)!.atom.args.support, table.id);
  const forge = w.find({ tags: 'forge' })[0];
  assert.deepEqual(sightOf(w, forge.id, { state: false }).map((a) => a.predicate), ['thing_kind', 'fixture_in', 'thing_owner']);
  assert.deepEqual(audit(c).problems, []);
});
