import { test } from 'node:test';
import assert from 'node:assert/strict';
import { townWall, intersection, planTown, pointInPoly, shapeArea, strokePolylines, shapesToPolys, type SettlementSize, type TownSite, wallBlocks, wallMesh, gateLeaves, sizeRules, SETTLEMENT_SIZES, SIZE_SCALE, tooSteep, riseUnder, houseShape } from '../src/index';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

/** Gently rolling ground, a river along z = 140 to the south-east of the market. */
const site = (seed: number, river = false): TownSite => ({
  seed, x: 1000, z: -500,
  height: (x, z) => 40 + 3 * Math.sin(x / 60) + 2 * Math.cos(z / 45),
  water: river ? (_x, z) => (Math.abs(z - (-500 + 140)) < 12 ? 1 : 0) : undefined,
});

test('settlement: the same site gives the same town', SLOW, () => {
  assert.deepEqual(planTown(site(7)), planTown(site(7)));
  assert.notDeepEqual(planTown(site(7)).buildings.map((b) => b.cx), planTown(site(8)).buildings.map((b) => b.cx));
});

test('settlement: a small town has its houses, temple, hall, inn, smithy and well', SLOW, () => {
  for (const seed of [1, 2, 3, 4, 5]) {
    const t0 = performance.now();
    const town = planTown(site(seed));
    const ms = performance.now() - t0;
    const kinds = new Set(town.buildings.map((b) => b.kind));
    assert.ok(town.buildings.length >= 50 && town.buildings.length <= 260, `seed ${seed}: ${town.buildings.length} buildings`);
    for (const k of ['house', 'inn', 'hall', 'smithy', 'temple']) assert.ok(kinds.has(k as never), `seed ${seed}: no ${k}`);
    assert.ok(town.fixtures.some((f) => f.kind === 'well'), `seed ${seed}: no well`);
    assert.ok(town.fixtures.some((f) => f.kind === 'anvil'), `seed ${seed}: no anvil`);
    assert.ok(ms < 1500, `seed ${seed}: planned in ${ms.toFixed(0)} ms`);
  }
});

test('settlement: buildings stand clear of each other, of the streets and of the market', SLOW, () => {
  for (const [seed, size] of [[1, 'town'], [2, 'town'], [3, 'town'], [1, 'hamlet'], [2, 'village']] as const) {
    const town = planTown({ ...site(seed), size });
    const bs = town.buildings;
    for (let i = 0; i < bs.length; i++) for (let j = i + 1; j < bs.length; j++) {
      const a = intersection([bs[i].poly], [bs[j].poly]).reduce((s, x) => s + shapeArea(x), 0);
      assert.ok(a < 0.5, `seed ${seed}: buildings ${i} and ${j} overlap by ${a.toFixed(1)} m²`);
    }
    const ways = shapesToPolys(strokePolylines(town.streets.filter((s) => !s.closed).map((s) => s.pts), 1.5));
    for (const b of bs) {
      const a = intersection([b.poly], ways).reduce((s, x) => s + shapeArea(x), 0);
      assert.ok(a < 0.5, `seed ${seed}: building ${b.id} (${b.kind}) stands on a street (${a.toFixed(1)} m²)`);
      assert.ok(!pointInPoly(town.market, b.cx, b.cz), `seed ${seed}: building ${b.id} on the market`);
      assert.ok(b.floorY >= b.groundY, 'floor below the ground');
    }
    for (const f of town.fixtures) for (const b of bs) assert.ok(!pointInPoly(b.poly, f.x, f.z), `seed ${seed}: ${f.kind} inside building ${b.id}`);
  }
});

test('settlement: nothing is built in the water, and a mill stands by it', SLOW, () => {
  let mills = 0;
  for (const seed of [1, 2, 3, 4]) {
    const town = planTown(site(seed, true));
    for (const b of town.buildings) for (let i = 0; i < b.poly.length; i += 2) assert.ok(Math.abs(b.poly[i + 1] - (-360)) >= 12, `seed ${seed}: building ${b.id} in the river`);
    if (town.buildings.some((b) => b.kind === 'mill')) mills++;
  }
  assert.ok(mills >= 2, `mills in ${mills} of 4 towns`);
});

test('settlement: a narrow brook between the rays: edge, wall, towers, gates, plots and fixtures all keep dry', SLOW, () => {
  // A 2.4 m brook winding across the site a little off the middle: the outline's rays step over such water, and the
  // wall stands outside the edge, so both used to cross it (a capital's gate tower and wall stood in a brook).
  const brookZ = (x: number) => -500 + 70 + 25 * Math.sin((x - 1000) / 40);
  const water = (x: number, z: number) => (Math.abs(z - brookZ(x)) < 1.2 ? 0.5 : 0);
  const wet = (x: number, z: number) => water(x, z) > 0;
  const near = (x: number, z: number, r: number) => [0, 1, 2, 3, 4, 5, 6, 7].some((a) => wet(x + Math.cos(a * Math.PI / 4) * r, z + Math.sin(a * Math.PI / 4) * r)) || wet(x, z);
  const along = (p: number[], visit: (x: number, z: number) => void) => {
    const n = p.length >> 1;
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n, k = Math.ceil(Math.hypot(p[j * 2] - p[i * 2], p[j * 2 + 1] - p[i * 2 + 1]) / 0.5);
      for (let s = 0; s < k; s++) visit(p[i * 2] + ((p[j * 2] - p[i * 2]) * s) / k, p[i * 2 + 1] + ((p[j * 2 + 1] - p[i * 2 + 1]) * s) / k);
    }
  };
  for (const [seed, size] of [[3, 'capital'], [4, 'capital'], [1, 'town'], [2, 'village']] as const) {
    const t = planTown({ ...site(seed), size, water });
    const tag = `seed ${seed} ${size}`;
    for (const b of t.buildings) along(b.poly, (x, z) => assert.ok(!wet(x, z), `${tag}: ${b.kind} ${b.id} in the brook`));
    for (const f of t.fixtures) assert.ok(!near(f.x, f.z, 1.5), `${tag}: ${f.kind} ${f.id} in the brook`);
    // The town lies on one bank: its market's side.
    const side = Math.sign(t.centre[1] - brookZ(t.centre[0]));
    for (const b of t.buildings) if (!t.farms.some((f) => f.house === b.id || f.barn === b.id || f.stable === b.id)) assert.equal(Math.sign(b.cz - brookZ(b.cx)), side, `${tag}: ${b.kind} ${b.id} across the brook`);
    const w = t.wall;
    if (size !== 'capital') continue;
    assert.ok(w && w.gates.length >= 3, `${tag}: a wall with gates`);
    along(w.ring, (x, z) => assert.ok(!near(x, z, w.thick / 2), `${tag}: the wall in the brook at ${x.toFixed(0)},${z.toFixed(0)}`));
    for (const tw of w.towers) assert.ok(!near(tw.x, tw.z, w.towerHalf), `${tag}: a tower in the brook`);
    for (const g of w.gates) assert.ok(!near(g.x, g.z, g.half), `${tag}: a gate in the brook`);
    assert.ok(t.buildings.length > 250, `${tag}: still a capital (${t.buildings.length} buildings)`);
  }
});

test('settlement: a river along one side: the wall, its towers and gates stand on the bank, no gate opens on the water', SLOW, () => {
  // A 16 m river bending along the town's north, about 200 m out: it ran under a long stretch of a capital's wall and a
  // gate opened onto it, as drawing back one wet spot a round never came dry (Arnd).
  const riverZ = (x: number) => -500 + 200 + 40 * Math.sin((x - 1000) / 90);
  const water = (x: number, z: number) => (Math.abs(z - riverZ(x)) < 8 ? 1 : 0);
  const wet = (x: number, z: number) => water(x, z) > 0;
  const near = (x: number, z: number, r: number) => [0, 1, 2, 3, 4, 5, 6, 7].some((a) => wet(x + Math.cos(a * Math.PI / 4) * r, z + Math.sin(a * Math.PI / 4) * r)) || wet(x, z);
  for (const seed of [3, 4]) {
    const t = planTown({ ...site(seed), size: 'capital', water }), w = t.wall!, tag = `seed ${seed}`;
    const R = w.ring, n = R.length >> 1;
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n;
      for (let s = 0; s < 6; s++) {
        const x = R[i * 2] + ((R[j * 2] - R[i * 2]) * s) / 6, z = R[i * 2 + 1] + ((R[j * 2 + 1] - R[i * 2 + 1]) * s) / 6;
        assert.ok(!near(x, z, w.thick / 2), `${tag}: the wall in the river at ${x.toFixed(0)},${z.toFixed(0)}`);
      }
    }
    for (const tw of w.towers) assert.ok(!near(tw.x, tw.z, w.towerHalf), `${tag}: a tower in the river`);
    for (const g of w.gates) for (const k of [-6, 0, 6]) {
      assert.ok(!near(g.x + Math.cos(g.angle) * k, g.z + Math.sin(g.angle) * k, g.half), `${tag}: the gate at ${g.x.toFixed(0)},${g.z.toFixed(0)} opens on the river`);
    }
    assert.ok(t.buildings.length > 250, `${tag}: still a capital (${t.buildings.length} buildings)`);
  }
});

test('settlement: one planner makes every size, from a hamlet round its green to a capital', SLOW, () => {
  const kinds = (size: SettlementSize, seed: number) => {
    const t = planTown({ ...site(seed), size });
    return { t, has: new Set(t.buildings.map((b) => b.kind)), people: t.buildings.reduce((n, b) => n + b.household, 0) };
  };
  for (const seed of [1, 2]) {
    const hamlet = kinds('hamlet', seed), village = kinds('village', seed), town = kinds('town', seed);
    // A hamlet: a few cottages and farmsteads, no temple, inn or stalls; a well on its green.
    assert.ok(hamlet.t.buildings.length >= 5 && hamlet.t.buildings.length <= 20, `hamlet ${hamlet.t.buildings.length} buildings`);
    for (const k of ['temple', 'inn', 'hall', 'smithy', 'house']) assert.ok(!hamlet.has.has(k as never), `a hamlet with a ${k}`);
    assert.ok(hamlet.t.fixtures.some((f) => f.kind === 'well') && !hamlet.t.fixtures.some((f) => f.kind === 'stall'));
    assert.equal(hamlet.t.streets.filter((s) => s.kind === 'lane').length, 0);
    // A village: its temple, inn and smithy, but no moot hall; bigger than the hamlet, smaller than the town.
    for (const k of ['temple', 'inn', 'smithy']) assert.ok(village.has.has(k as never), `seed ${seed}: a village without a ${k}`);
    assert.ok(!village.has.has('hall'));
    assert.ok(hamlet.people < village.people && village.people < town.people, `${hamlet.people} < ${village.people} < ${town.people} people`);
    assert.ok(hamlet.t.radius < village.t.radius && village.t.radius < town.t.radius);
  }
  // The capital is prepared (plan B3): far bigger, more roads out, planned in well under a second.
  const t0 = performance.now(), capital = kinds('capital', 3), ms = performance.now() - t0;
  assert.ok(capital.t.radius >= 240 && capital.t.buildings.length > 500 && ms < 2000, `capital: ${capital.t.buildings.length} buildings in ${ms.toFixed(0)} ms`);
  assert.ok(capital.t.streets.filter((s) => s.kind === 'road').length >= 5);
});

test('settlement: a capital has a wall with a gate on every road, a seat of rule, quarters and more of each trade', SLOW, () => {
  for (const seed of [3, 4]) {
    const t = planTown({ ...site(seed), size: 'capital' }), w = t.wall!;
    const roads = t.streets.filter((s) => s.kind === 'road');
    // (Roads leaving side by side share a gate.)
    assert.ok(w && w.gates.length >= 4 && w.gates.length <= roads.length, `seed ${seed}: ${w?.gates.length} gates for ${roads.length} roads`);
    assert.ok(w.towers.length >= w.gates.length * 2 + 6, `${w.towers.length} towers`);
    // The whole town is inside the wall, the farms outside it.
    const farmIds = new Set(t.farms.flatMap((f) => [f.house, f.barn, f.stable]));
    for (const b of t.buildings) {
      const inside = pointInPoly(w.ring, b.cx, b.cz), farm = farmIds.has(b.id);
      assert.equal(inside, !farm, `seed ${seed}: ${b.kind} ${b.id} ${inside ? 'inside' : 'outside'} the wall`);
    }
    for (const f of t.fields) assert.ok(!pointInPoly(w.ring, f.poly[0], f.poly[1]), 'no field inside the wall');
    // Its gates stand on the roads, its towers on the ring.
    for (const g of w.gates) assert.ok(Math.min(...roads.map((r) => nearest(r.pts, g.x, g.z))) < 1, 'a gate on its road');
    // The seat of rule: a great stone hall in its own grounds near the market.
    const seat = t.buildings.find((b) => b.trade === 'ruler')!;
    assert.ok(seat && seat.wall === 'stone' && seat.floors === 3 && seat.hu * seat.hv > 60, 'a seat of rule');
    assert.ok(t.seatGrounds && pointInPoly(t.seatGrounds.outer, seat.cx, seat.cz));
    assert.deepEqual(['crafts', 'seat', 'temple'].filter((k) => t.quarters!.some((q) => q.kind === k)), ['crafts', 'seat', 'temple']);
    const n = (k: string) => t.buildings.filter((b) => b.kind === k).length;
    assert.ok(n('inn') >= 2 && n('smithy') >= 2 && n('bakery') >= 2 && n('workshop') >= 12, `${n('inn')} inns, ${n('smithy')} smithies, ${n('bakery')} bakeries, ${n('workshop')} workshops`);
  }
  // Walkers come in through the gates only; the wall and towers stop them, and it is drawn.
  const t = planTown({ ...site(3), size: 'capital' }), w = t.wall!;
  for (const g of w.gates) {
    const ux = Math.cos(g.angle), uz = Math.sin(g.angle), sx = -uz, sz = ux;
    for (const d of [-4, 0, 4]) assert.ok(!wallBlocks(w, g.x + ux * d, g.z + uz * d, 0.4), 'through the gate');
    assert.ok(wallBlocks(w, g.x + sx * (g.half + w.towerHalf), g.z + sz * (g.half + w.towerHalf), 0.4), 'not through its towers');
  }
  const n2 = w.ring.length >> 1;
  for (let i = 0; i < n2; i += 7) {
    const x = w.ring[i * 2], z = w.ring[i * 2 + 1];
    if (w.gates.some((g) => Math.hypot(g.x - x, g.z - z) < g.half + w.towerHalf + 1)) continue;
    assert.ok(wallBlocks(w, x, z, 0.4), 'the wall is solid');
  }
  assert.ok(!wallBlocks(w, t.centre[0], t.centre[1], 0.4), 'the market is free');
  assert.equal(w.ringY.length, n2);
  const near = wallMesh(w, [0, 0, 0]), far = wallMesh(w, [0, 0, 0], false);
  assert.ok(far.index.length > 0 && near.index.length > far.index.length, 'merlons near only');
  assert.equal(near.position.length / 3, near.tint.length / 3);
  assert.ok(near.position.every(Number.isFinite));
  const half = wallMesh(w, [0, 0, 0], true, (x) => x < t.centre[0]);
  assert.ok(half.index.length > 0 && half.index.length < near.index.length, 'picked by cell');
  // A town keeps no wall and no seat (and plans just as before).
  const town = planTown(site(3));
  assert.ok(!town.wall && !town.quarters && !town.buildings.some((b) => b.trade === 'ruler'));
});

test('settlement: a capital gate has an arch over its road and two oak leaves that swing into the town; its houses are tall', SLOW, () => {
  const t = planTown({ ...site(3), size: 'capital' }), w = t.wall!;
  for (const g of w.gates) {
    // The gate's frame: s across the road, d along it (+d into the town).
    const sx = -Math.sin(g.angle), sz = Math.cos(g.angle), ix = -Math.cos(g.angle), iz = -Math.sin(g.angle);
    const local = (x: number, z: number) => [(x - g.x) * sx + (z - g.z) * sz, (x - g.x) * ix + (z - g.z) * iz];
    // Nothing of the gatehouse hangs low over the road: a cart's height free across it, more in the middle.
    const m = wallMesh(w, [0, 0, 0], true, (x, z) => Math.hypot(x - g.x, z - g.z) < 1);
    assert.ok(m.index.length > 0, 'the span is drawn');
    for (let i = 0; i < m.position.length; i += 3) {
      const [s, d] = local(m.position[i], m.position[i + 2]), y = m.position[i + 1] - g.y;
      if (Math.abs(d) < w.thick / 2 + 0.5 && Math.abs(s) < g.half - 1) assert.ok(y > 3.8 + (Math.abs(s) < 1.5 ? 1.5 : 0), `low arch: ${y.toFixed(2)} m at ${s.toFixed(1)}`);
    }
    // Two leaves, shut across the gateway; opened, each lies along its side, inside the town.
    const leaves = gateLeaves(w, g, [0, 0, 0]);
    assert.equal(leaves.length, 2);
    for (const l of leaves) {
      assert.ok(Math.abs(Math.abs(l.open) - Math.PI / 2) < 1e-9);
      const c = Math.cos(l.open), sn = Math.sin(l.open), [hx, , hz] = l.hinge;
      let shutS = 0, openD = Infinity, openS = 0;
      for (let i = 0; i < l.mesh.position.length; i += 3) {
        const x = l.mesh.position[i] - hx, z = l.mesh.position[i + 2] - hz;
        shutS = Math.max(shutS, Math.abs(local(l.mesh.position[i], l.mesh.position[i + 2])[0]));
        // Turned about +y as three.js does: (x, z) -> (x cos + z sin, -x sin + z cos).
        const ox = x * c + z * sn + hx, oz = -x * sn + z * c + hz, [s, d] = local(ox, oz);
        openD = Math.min(openD, d); openS = Math.max(openS, Math.abs(s));
      }
      assert.ok(shutS <= g.half, 'shut in the gateway');
      assert.ok(openD > w.thick / 2 && openS <= g.half, `opened into the town (${openD.toFixed(2)} in, ${openS.toFixed(2)} across)`);
    }
  }
  // Round the market the houses stand three and four storeys high, wall to wall.
  const core = t.buildings.filter((b) => b.kind === 'house' && Math.hypot(b.cx - t.centre[0], b.cz - t.centre[1]) < 70);
  assert.ok(core.length > 20 && core.filter((b) => b.floors >= 3).length > core.length * 0.6, `${core.filter((b) => b.floors >= 3).length} of ${core.length} tall`);
  assert.ok(planTown(site(3)).buildings.every((b) => b.floors <= 3 || b.kind === 'temple'), 'a town keeps its heights');
});

test('settlement: one planner, any size: the named sizes are points on one scale, sizes between and past them blend and grow', SLOW, () => {
  // At each name, its own rules exactly.
  for (const [i, k] of SIZE_SCALE.entries()) assert.equal(sizeRules(i), SETTLEMENT_SIZES[k]);
  assert.equal(sizeRules('village'), SETTLEMENT_SIZES.village);
  // Between a town and a capital: in between, and the town grows smoothly towards a city.
  const m = sizeRules(3.5);
  assert.ok(m.radius[0] > SETTLEMENT_SIZES.town.radius[0] && m.radius[1] < SETTLEMENT_SIZES.capital.radius[1]);
  assert.ok(m.crafts > SETTLEMENT_SIZES.town.crafts && m.crafts < SETTLEMENT_SIZES.capital.crafts);
  const sizes = [3, 3.5, 4, 4.6].map((size) => planTown({ ...site(3), size }));
  const n = sizes.map((t) => t.buildings.length);
  assert.ok(n[0] < n[1] && n[1] < n[2] && n[2] < n[3], `buildings by size: ${n.join(', ')}`);
  // Past a capital: still walled, a gate on every road, more inns, taller round its market.
  const big = sizes[3], roads = big.streets.filter((s) => s.kind === 'road').length;
  assert.ok(big.wall && big.wall.gates.length === roads && roads >= SETTLEMENT_SIZES.capital.roads[0], `${big.wall?.gates.length} gates, ${roads} roads`);
  assert.ok(big.buildings.filter((b) => b.kind === 'inn').length > sizes[2].buildings.filter((b) => b.kind === 'inn').length, 'more inns');
  assert.ok(Math.max(...big.buildings.map((b) => b.floors)) >= 4);
  // Below a hamlet's size: a waystation; and every size plans the same twice.
  assert.equal(sizeRules(-1), SETTLEMENT_SIZES.waystation);
  assert.deepEqual(planTown({ ...site(4), size: 2.4 }).buildings.length, planTown({ ...site(4), size: 2.4 }).buildings.length);
});

const nearest = (pts: number[], x: number, z: number) => { let m = Infinity; for (let i = 0; i < pts.length; i += 2) m = Math.min(m, Math.hypot(pts[i] - x, pts[i + 1] - z)); return m; };

test('settlement: a waystation is an inn and a stable facing each other across the road through it', SLOW, () => {
  for (const seed of [1, 2, 3, 4, 5, 6, 7, 8]) {
    const t = planTown({ ...site(seed), size: 'waystation', farmland: false });
    assert.deepEqual(t.buildings.map((b) => b.kind).sort(), ['inn', 'stable'], `seed ${seed}`);
    assert.equal(t.streets.filter((s) => s.kind === 'road').length, 2);
    const road = shapesToPolys(strokePolylines(t.streets.filter((s) => s.kind === 'road').map((s) => s.pts), 3, 'round', 'round'));
    for (const b of t.buildings) {
      assert.ok(!intersection([b.poly], road).some((x) => shapeArea(x) > 0.5), `seed ${seed}: the ${b.kind} stands off the road`);
      // Its door faces the road, a few steps from it.
      const d = Math.hypot(b.door[0] - t.centre[0], b.door[1] - t.centre[1]);
      assert.ok(d < 16, `seed ${seed}: the ${b.kind}'s door is by the road through the middle (${d.toFixed(1)} m)`);
    }
    const [inn, stable] = [t.buildings.find((b) => b.kind === 'inn')!, t.buildings.find((b) => b.kind === 'stable')!];
    assert.ok(inn.household > 0 && inn.floors >= 2);
    assert.ok(!intersection([inn.poly], [stable.poly]).some((x) => shapeArea(x) > 0.01), 'they do not overlap');
  }
});

test('settlement: two roads leaving side by side go out through one gate, whose towers stand clear of it', () => {
  // A square town 200 m across; two roads leave it east 6 m apart, one west.
  const outline = [-100, -100, 100, -100, 100, 100, -100, 100];
  const roads = [[0, 0, 300, 0], [0, 6, 300, 6], [0, 0, -300, 0]];
  const w = townWall(outline, roads, { out: 10, height: 8, every: 40 }, 5, () => 0);
  assert.equal(w.gates.length, 2);
  for (const g of w.gates) for (const k of [-1, 1]) {
    const sx = -Math.sin(g.angle), sz = Math.cos(g.angle);
    assert.ok(!wallBlocks(w, g.x, g.z, 0.4), 'the gate is open');
    assert.ok(wallBlocks(w, g.x + sx * (g.half + w.towerHalf) * k, g.z + sz * (g.half + w.towerHalf) * k, 0.4), 'its towers stand');
  }
});

test('settlement: no building climbs a cliff or a steep hillside; the town stops at the cliff foot, at every size', SLOW, () => {
  // Level ground with a cliff 40 m high starting 30 m east of the market, and a steep hill to the north.
  const cliff = (x: number, z: number) => 40 + 40 * Math.min(1, Math.max(0, (x - 1030) / 8)) + Math.max(0, (-560 - z) * 0.6);
  for (const size of ['hamlet', 'village', 'town', 'capital'] as const) for (const seed of [1, 2]) {
    const town = planTown({ ...site(seed), size, height: cliff });
    assert.ok(town.buildings.length > 2, `${size} ${seed}: ${town.buildings.length} buildings`);
    for (const b of town.buildings) {
      assert.ok(!tooSteep(b.poly, cliff), `${size} ${seed}: ${b.kind} ${b.id} at ${b.cx.toFixed(0)},${b.cz.toFixed(0)} stands on ${riseUnder(b.poly, cliff).toFixed(1)} m of rise`);
    }
    // The outline keeps off the cliff top.
    for (let i = 0; i < town.outline.length; i += 2) assert.ok(cliff(town.outline[i], town.outline[i + 1]) < 50, `${size} ${seed}: the edge climbs to ${cliff(town.outline[i], town.outline[i + 1]).toFixed(0)} m`);
  }
});

test('settlement: a smithy is of stone, its forge and anvil out before it, the smith between them looking at the street', SLOW, () => {
  for (const seed of [1, 2, 3]) {
    const town = planTown(site(seed));
    for (const b of town.buildings.filter((x) => x.kind === 'smithy')) {
      assert.equal(b.wall, 'stone');
      assert.notEqual(b.cover, 'thatch');
      const own = (k: string) => town.fixtures.find((f) => f.building === b.id && f.kind === k)!;
      const forge = own('forge'), anvil = own('anvil'), out = b.door[2];
      // In front of the front wall (how far out along the door's facing), not inside the house.
      const before = (f: { x: number; z: number }) => (f.x - b.cx) * Math.cos(out) + (f.z - b.cz) * Math.sin(out) - b.hv;
      assert.ok(before(forge) > 0.5 && before(anvil) > before(forge) + 1.4, `seed ${seed} smithy ${b.id}: forge ${before(forge).toFixed(2)} m out, anvil ${before(anvil).toFixed(2)}`);
      // The anvil's user looks out (its yaw is the door's), the forge's looks at the wall.
      assert.ok(Math.abs(Math.cos(anvil.yaw - out) - 1) < 1e-9 && Math.abs(Math.cos(forge.yaw - out) + 1) < 1e-9);
      // The forge's hood and flue stand before no window and no door.
      const fa = (forge.x - b.cx) * Math.cos(b.angle) + (forge.z - b.cz) * Math.sin(b.angle);
      for (const st of houseShape(b).storeys) if (st.y0 < 2.7) for (const w of st.walls) if (w.id === 0) for (const q of w.opens) {
        const da = Math.sign(w.a1 - w.a0), lo = Math.min(w.a0 + da * q.s0, w.a0 + da * q.s1), hi = Math.max(w.a0 + da * q.s0, w.a0 + da * q.s1);
        assert.ok(fa + 0.6 <= lo || fa - 0.6 >= hi, `seed ${seed} smithy ${b.id}: forge at ${fa.toFixed(2)} before an opening ${lo.toFixed(2)}..${hi.toFixed(2)}`);
      }
    }
  }
});

test('settlement: a grown inn and smithy keep their fronts, stand on their own ground, and plain houses give way to them', SLOW, () => {
  for (const seed of [1, 2, 3]) {
    const plain = planTown(site(seed));
    const grown = planTown({ ...site(seed), grow: { inn: 2, smithy: 1.4 }, growMost: { inn: 20 }, growHeight: { inn: 3.4 } });
    for (const kind of ['inn', 'smithy'] as const) {
      const a = plain.buildings.find((b) => b.kind === kind)!, b = grown.buildings.find((x) => x.kind === kind)!;
      // Bigger, never past the most, and its front where it was (the door's wall on the same street).
      assert.ok(b.hu * b.hv > a.hu * a.hv * 1.2, `seed ${seed} ${kind}: ${(4 * a.hu * a.hv).toFixed(0)} -> ${(4 * b.hu * b.hv).toFixed(0)} m²`);
      if (kind === 'inn') assert.ok(2 * b.hu <= 20.01 && 2 * b.hv <= 20.01 && b.floorH === 3.4);
      const front = (x: typeof a) => [x.cx - x.vx * x.hv, x.cz - x.vz * x.hv];
      const [fa, fb] = [front(a), front(b)];
      assert.ok(Math.abs((fb[0] - fa[0]) * a.vx + (fb[1] - fa[1]) * a.vz) < 1e-6, `seed ${seed} ${kind}: its front moved off the street`);
    }
    // No two buildings in one another, ids their places in the list, every fixture's building there.
    grown.buildings.forEach((b, i) => assert.equal(b.id, i));
    for (const b of grown.buildings) for (const o of grown.buildings) if (o.id < b.id && Math.hypot(o.cx - b.cx, o.cz - b.cz) < 40) {
      assert.ok(!intersection([b.poly], [o.poly]).some((x) => shapeArea(x) > 0.05), `seed ${seed}: ${b.kind} #${b.id} in ${o.kind} #${o.id}`);
    }
    for (const f of grown.fixtures) assert.ok(f.building < grown.buildings.length);
    // Nothing grows into a street.
    const inn = grown.buildings.find((x) => x.kind === 'inn')!;
    const streets = shapesToPolys(strokePolylines(grown.streets.filter((s) => s.kind !== 'path').map((s) => s.pts), 1.5, 'round', 'round'));
    assert.ok(!intersection([inn.poly], streets).some((x) => shapeArea(x) > 0.05), `seed ${seed}: the inn stands in a street`);
  }
});

test('settlement: the ground never comes up through a floor, not between the corners of a big building either', SLOW, () => {
  // Short humps (a few metres across) that a building's corners and middle can miss.
  const humpy = (seed: number): TownSite => ({ ...site(seed), height: (x, z) => 40 + 3 * Math.sin(x / 60) + 0.6 * Math.sin(x / 2.3) * Math.cos(z / 2.9) });
  for (const seed of [1, 2]) {
    const town = planTown({ ...humpy(seed), grow: { inn: 2, smithy: 1.4 }, growMost: { inn: 20 }, growHeight: { inn: 3.4 } });
    for (const b of town.buildings.filter((x) => x.kind !== 'barn' && x.kind !== 'stable')) {
      let worst = -Infinity;
      for (let i = 0; i <= 40; i++) for (let j = 0; j <= 40; j++) {
        const u = (i / 40 - 0.5) * 2 * b.hu, v = (j / 40 - 0.5) * 2 * b.hv;
        const x = b.cx + Math.cos(b.angle) * u + b.vx * v, z = b.cz + Math.sin(b.angle) * u + b.vz * v;
        worst = Math.max(worst, humpy(seed).height(x, z) - b.floorY);
      }
      assert.ok(worst < -0.05, `seed ${seed}: ${b.kind} #${b.id} (${(2 * b.hu).toFixed(1)} x ${(2 * b.hv).toFixed(1)} m): ground ${worst.toFixed(2)} m over its floor`);
    }
  }
});
