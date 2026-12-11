import { test } from 'node:test';
import assert from 'node:assert/strict';
import { BUILDING_MAT_COUNT, BuildingMat, STEP_RISE, STEP_TREAD, buildingEntrance, buildingMesh, doorFace, houseShape, planTown } from '../src/index';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const town = planTown({ seed: 3, x: 500, z: 200, height: (x, z) => 20 + 3 * Math.sin(x / 60) + 2 * Math.cos(z / 45) });

test('building mesh: sound buffers for every kind, near and far', SLOW, () => {
  const kinds = new Set<string>();
  for (const b of town.buildings) {
    for (const detail of [true, false]) {
      const m = buildingMesh(b, [500, 0, 200], detail);
      const n = m.position.length / 3;
      assert.equal(m.normal.length, n * 3);
      assert.equal(m.uv.length, n * 2);
      assert.equal(m.mat.length, n);
      assert.equal(m.tint.length, n * 3);
      assert.ok(m.index.length > 0 && m.index.length % 3 === 0);
      for (const i of m.index) assert.ok(i < n);
      for (let k = 0; k < n; k++) {
        assert.ok(Number.isFinite(m.position[k * 3]) && Number.isFinite(m.position[k * 3 + 1]), 'finite');
        assert.ok(Math.abs(Math.hypot(m.normal[k * 3], m.normal[k * 3 + 1], m.normal[k * 3 + 2]) - 1) < 1e-3, 'unit normal');
        assert.ok(m.mat[k] < BUILDING_MAT_COUNT);
        // Everything stands within reach of its footprint.
        const x = m.position[k * 3] + 500, z = m.position[k * 3 + 2] + 200;
        assert.ok(Math.hypot(x - b.cx, z - b.cz) < Math.hypot(b.hu, b.hv) + 8, `${b.kind} vertex far from its footprint`);
      }
      const tris = m.index.length / 3;
      assert.ok(tris < (detail ? 9000 : 2500), `${b.kind}: ${tris} triangles`);
    }
    kinds.add(b.kind);
  }
  assert.ok(kinds.has('temple'));
  assert.deepEqual(buildingMesh(town.buildings[5], [0, 0, 0]), buildingMesh(town.buildings[5], [0, 0, 0]), 'deterministic');
});

test('building mesh: the far version is much lighter', SLOW, () => {
  let near = 0, far = 0;
  for (const b of town.buildings) { near += buildingMesh(b, [0, 0, 0]).index.length; far += buildingMesh(b, [0, 0, 0], false).index.length; }
  assert.ok(far < near * 0.45, `far ${far / 3} vs near ${near / 3} triangles`);
});

test('building entrance: steps climb evenly from the ground to the door, the temple porch has its columns', SLOW, () => {
  const plan = planTown({ seed: 7, x: 0, z: 0, radius: 130, height: (x, z) => 10 + x * 0.06 + z * 0.03 });
  let stepped = 0;
  for (const b of plan.buildings) {
    const { floors, posts } = buildingEntrance(b);
    const top = b.kind === 'temple' ? 0.25 : 0;
    const steps = floors.filter((f) => f.top < top);
    // From the ground before the door, each step no higher than STEP_RISE and a tread deep.
    let below = (b.doorGroundY ?? b.groundY) - b.floorY;
    for (const [i, f] of steps.entries()) {
      assert.ok(f.top - below > 0 && f.top - below <= STEP_RISE + 1e-9, `${b.kind} ${b.id}: a step of ${(f.top - below).toFixed(2)} m`);
      if (i > 0) assert.ok(Math.abs(f.v0 - steps[i - 1].v0 - STEP_TREAD) < 1e-9, `${b.kind} ${b.id}: a tread of ${(f.v0 - steps[i - 1].v0).toFixed(2)} m`);
      below = f.top;
    }
    if (steps.length) { stepped++; assert.ok(top - below <= STEP_RISE + 1e-9, `${b.kind} ${b.id}: the last step to the door`); }
    if (b.kind === 'temple') assert.ok(posts.length >= 2 && floors.some((f) => f.top === 0.25), 'the porch and its columns');
    else assert.equal(posts.length, 0);
  }
  assert.ok(stepped > 0, 'some buildings stand high enough for steps');
  // A door a hand's breadth or two up gets a step: none for a sill one steps over.
  const b = plan.buildings.find((x) => x.kind !== 'temple' && x.trade !== 'ruler')!;
  const at = (rise: number) => buildingEntrance({ ...b, doorGroundY: b.floorY - rise }).floors.length;
  assert.equal(at(0.1), 0);
  assert.equal(at(0.21), 1);
  assert.equal(at(0.4), 2);
});

test('front doors read as doors from the street: paint on the plain layer, bare wood lifted onto the oak', () => {
  let painted = 0, bare = 0;
  for (const b of town.buildings) {
    const L = houseShape(b).look, f = doorFace(L);
    if (L.doorPainted) { painted++; assert.equal(f.mat, BuildingMat.Plaster); }
    else {
      bare++;
      assert.equal(f.mat, BuildingMat.Oak);
      // The oak layer is dark oak already: a bare door's tint sits near its own colour, not far under it.
      assert.ok(Math.max(...f.tint) >= 160, `bare door tint ${f.tint}`);
    }
  }
  assert.ok(painted > 0 && bare > 0);
});
