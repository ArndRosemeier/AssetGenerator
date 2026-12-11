import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { Things } from '../src/index';
import { boxInPolygon, boxesOverlap, dress, offerSpots, pointBoxDistance, toWorld, walkGrid } from '../src/index';
import { SMITHY, TAPROOM, world } from './inn';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

function dressed(seed: number): { w: Things; r: ReturnType<typeof dress> } {
  const w = world();
  const r = dress(w, 'taproom', TAPROOM, { seed });
  dress(w, 'smithy', SMITHY, { seed });
  return { w, r };
}

test('a taproom dresses itself from the list, and a forge has no place in it', SLOW, () => {
  const { w, r } = dressed(11);
  assert.deepEqual(r.missed.filter((m) => m.reason !== 'room'), [{ kind: 'forge', reason: 'area' }]);
  assert.deepEqual(r.missed, [{ kind: 'forge', reason: 'area' }], 'everything else fits');
  const count = (tags: string) => w.find({ area: 'taproom', tags }).length;
  assert.equal(count('hearth'), 1);
  assert.equal(count('bar'), 1);
  assert.equal(count('table'), 4);
  assert.ok(count('chair') >= 8 && count('chair') <= 16);
  assert.equal(count('ledger'), 1);
  assert.equal(w.find({ area: 'smithy', tags: 'forge' }).length, 1);
});

test('nothing overlaps, everything is in the room and under the ceiling', SLOW, () => {
  for (const seed of [1, 2, 3, 4, 5]) {
    const { w } = dressed(seed);
    for (const area of w.areas()) {
      const all = w.find({ area: area.id });
      for (const t of all) {
        const [y0, y1] = w.span(t);
        assert.ok(y1 <= area.floor + area.height + 1e-9, `${t.id} under the ceiling`);
        if (t.on === undefined) assert.ok(boxInPolygon(area.outline, w.box(t)), `${t.id} inside ${area.id}`);
        for (const o of all) {
          if (o.id <= t.id || w.carries(o.id, t.id) || w.carries(t.id, o.id)) continue;
          const [o0, o1] = w.span(o);
          if (o1 <= y0 + 1e-9 || o0 >= y1 - 1e-9) continue;
          assert.ok(!boxesOverlap(w.box(t), w.box(o)), `seed ${seed}: ${t.id} overlaps ${o.id}`);
        }
      }
    }
  }
});

test('things keep their rules: chairs face their table, mugs stand on tops, the board hangs by a door', SLOW, () => {
  const { w } = dressed(7);
  for (const chair of w.find({ tags: 'chair' })) {
    const table = w.find({ area: 'taproom', tags: 'table' }).sort((a, b) => w.distance(chair, a) - w.distance(chair, b))[0];
    assert.ok(w.distance(chair, table) <= 0.06, `${chair.id} at a table`);
    const [fx, fz] = toWorld(chair.x, chair.z, chair.yaw, 0, 1);
    assert.ok(pointBoxDistance(w.box(table), fx, fz) < pointBoxDistance(w.box(table), chair.x, chair.z), `${chair.id} faces its table`);
  }
  for (const mug of w.find({ tags: 'mug' })) {
    assert.ok(mug.on !== undefined && w.is(mug.on, { any: ['table', 'bar'] }), `${mug.id} on a table or the bar`);
    assert.ok(Math.abs(mug.y - w.span(mug.on!)[1]) < 1e-9, `${mug.id} on top`);
  }
  const board = w.find({ tags: 'notice_board' })[0];
  assert.ok(Math.abs(board.y - 1.3) < 1e-9);
  assert.ok(w.area('taproom').doors.some((d) => pointBoxDistance(w.box(board), d.x, d.z) <= 2.5));
  const anvil = w.find({ tags: 'anvil' })[0];
  assert.ok(w.distance(anvil, w.find({ tags: 'forge' })[0]) <= 1.6, 'the anvil by the forge');
  for (const h of w.find({ tags: 'hammer' })) assert.ok(w.is(h.on!, 'workbench'));
  const hearth = w.find({ tags: 'hearth' })[0];
  for (const d of w.area('taproom').doors) assert.ok(pointBoxDistance(w.box(hearth), d.x, d.z) >= 1.5, 'the hearth away from doors');
});

test('the room stays walkable: doors reach each other and every used thing can be walked up to', SLOW, () => {
  for (const seed of [1, 2, 3, 4, 5, 6]) {
    const { w } = dressed(seed);
    for (const area of w.areas()) {
      const g = walkGrid(w, area);
      const onFloor = w.find({ area: area.id }).filter((t) => t.on === undefined);
      assert.ok(g.connected(area, w, onFloor), `seed ${seed} ${area.id}`);
      // Every spot of a thing on the floor: some reached floor within 0.6 m.
      const [d] = area.doors;
      const seen = g.reach(g.cell(...toWorld(d.x, d.z, d.yaw, 0, 0.5)));
      for (const t of onFloor) {
        const k = w.kindOf(t);
        if (k.place?.stand === 'hang') continue;
        for (const o of k.offers) assert.ok(offerSpots(k, o).some((s) => g.reaches(seen, ...toWorld(t.x, t.z, t.yaw, s.x, s.z), 0.6)), `seed ${seed}: ${t.id} ${o.activity}`);
      }
    }
  }
});

test('the same seed dresses the same room; another seed another', SLOW, () => {
  const a = JSON.stringify(dressed(42).w.snapshot());
  assert.equal(JSON.stringify(dressed(42).w.snapshot()), a);
  assert.notEqual(JSON.stringify(dressed(43).w.snapshot()), a);
});

test('adding a kind at the end of the list moves nothing placed before it', SLOW, () => {
  const a = world();
  dress(a, 'taproom', TAPROOM, { seed: 5 });
  const b = world();
  dress(b, 'taproom', [...TAPROOM, { kind: 'mug', per: 'table' }], { seed: 5 });
  for (const t of a.find()) assert.deepEqual(b.get(t.id), t);
});

test('things laid by hand stay, and the rest fits round them', SLOW, () => {
  const w = world();
  const hearth = w.create('hearth', { id: 'the_hearth', x: 0.301, y: 0, z: 4, yaw: Math.PI / 2, area: 'taproom' });
  const r = dress(w, 'taproom', TAPROOM.filter((i) => i.kind !== 'hearth'), { seed: 3 });
  assert.equal(w.get('the_hearth'), hearth);
  assert.deepEqual(r.missed, [{ kind: 'forge', reason: 'area' }]);
  const benches = w.find({ tags: 'bench' });
  assert.ok(benches.some((b) => w.distance(b, hearth) <= 3), 'a bench drawn to the hearth');
});

test('a room too small says what did not fit', () => {
  const w = world();
  w.addArea({ id: 'closet', outline: [[40, 0], [41.5, 0], [41.5, 1.5], [40, 1.5]], floor: 0, height: 2.2, doors: [{ id: 'cd', x: 40.75, z: 0, width: 0.8, yaw: 0 }], tags: ['indoors'] });
  const r = dress(w, 'closet', [{ kind: 'table', count: 3 }], { seed: 1 });
  assert.ok(r.missed.length >= 2 && r.missed.every((m) => m.reason === 'room'));
});
