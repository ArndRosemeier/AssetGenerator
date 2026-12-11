import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseSeed } from '@futuremagic/core';
import { Land, alongLine, drawnOutline, emptySample, lineDistance, peninsula, type WaterHere } from '../src';
import { SMALL, TEMPERATE } from './temperate';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const seed = parseSeed('masterworld');
/** The land without brooks (their 32 km tiles take a while to trace), as most tests here need. */
const wild = (): Land => new Land(seed, TEMPERATE, { hydro: SMALL, brooks: null });

test('land: the same seed gives the same land, whatever order it is asked in', SLOW, () => {
  const a = wild(), b = wild();
  // b looks somewhere else first, so its caches (drainage tiles, landform cells) fill in another order.
  b.height(-80_000, 60_000);
  for (let k = 0; k < 200; k++) {
    const x = -40_000 + (k % 20) * 731.3, z = 20_000 + Math.floor(k / 20) * 977.1;
    assert.equal(a.height(x, z), b.height(x, z));
  }
});

test('land: pinned heights (a change here changes every world built from a seed)', SLOW, () => {
  const land = wild();
  const pins: [number, number, number, number][] = [
    [-32_000, 32_000, 63.03776292429529, 4],
    [-38_000, 8_000, 1.5534209469225515, 4],
    [-54_000, 20_000, 2540.9453924863483, 0],
    [-72_000, 28_000, 153.86038586418488, 3],
    [-24_000, 33_800, -1.0768251289560866, -1],
    [-80_000, 60_000, 245.66997859052574, 3],
  ];
  for (const [x, z, h, biome] of pins) {
    assert.ok(Math.abs(land.height(x, z) - h) < 1e-6, `height at (${x}, ${z}) is ${land.height(x, z)}, pinned ${h}`);
    assert.equal(land.biomeAt(x, z), biome, `biome at (${x}, ${z})`);
  }
});

test('outline: a world with a drawn coast never takes the water traced for another of the same seed', SLOW, () => {
  // The noise world traces its rivers first; a river of it lies far out in the drawn world's sea.
  const land = wild();
  let river: [number, number] | null = null;
  for (let k = 0; k < 900 && !river; k++) {
    const x = -90_000 + (k % 30) * 1_500, z = 20_000 + Math.floor(k / 30) * 1_000;
    if (land.hydro.riverEdge(x, z, 300, false) < 300) river = [x, z];
  }
  assert.ok(river, 'a river of the noise world');
  const drawn = new Land(seed, TEMPERATE, { hydro: SMALL, brooks: null, outline: drawnOutline(seed, peninsula(seed)) });
  const [x, z] = river;
  assert.ok(drawn.height(x, z) < -100, 'out in the drawn world\'s sea');
  assert.equal(drawn.hydro.riverEdge(x, z, 300, false), Infinity, `the drawn world has the noise world's river at (${x}, ${z})`);
});

test('outline: a drawn island is land inside its line and sea outside, its shore where it was drawn', SLOW, () => {
  const sq: [number, number][] = [[-5_000, -5_000], [5_000, -5_000], [5_000, 5_000], [-5_000, 5_000]];
  const outline = drawnOutline(3, { land: [{ polygon: sq }], wander: 0, reach: 4_000 });
  const land = new Land(3, { ...TEMPERATE, islands: undefined }, { hydro: SMALL, brooks: null, outline });
  const sk = land.skeleton, s = emptySample();
  assert.ok(sk.sample(0, 0, s).elevation > 0 && sk.sample(0, 0, s).continent > 0.9, 'the middle is deep inland');
  for (const [x, z] of [[0, -7_000], [8_000, 0], [0, 9_000], [-12_000, 3_000]] as const) assert.ok(land.height(x, z) < 0, `(${x}, ${z}) off the island is sea`);
  // Along the drawn line the land meets the sea within the shore's own wandering (coves of some tens of metres).
  for (const [x, z] of [[0, -5_000], [5_000, 1_000], [-2_000, 5_000], [-5_000, -3_000]] as const) {
    const d = sk.shoreDistance(x, z, sk.continent(x, z));
    assert.ok(Math.abs(d) < 60, `the shore at (${x}, ${z}) lies ${d.toFixed(0)} m from the drawn line`);
  }
});

test('peninsula: sea on three sides of the map, one neck to the mainland beyond it, and a saddle across the neck', SLOW, () => {
  const pen = peninsula(11);
  const land = new Land(11, { ...TEMPERATE, islands: undefined }, { hydro: SMALL, brooks: null, outline: drawnOutline(11, pen) });
  const h = pen.size / 2;
  // The map's edges are sea, but where the neck crosses its northern edge.
  let land0 = 0, edge = 0;
  for (let k = 0; k <= 60; k++) {
    const u = -h + (k / 60) * pen.size;
    for (const [x, z] of [[u, h], [-h, u], [h, u], [u, -h]] as const) {
      if (lineDistance(pen.neckLine, x, z) < 2_500) continue;
      edge++;
      if (land.height(x, z) > 0) land0++;
    }
  }
  assert.equal(land0, 0, `${land0} of ${edge} points on the map's edge are land`);
  // Inside, a good share of the map is land.
  let dry = 0;
  for (let j = 0; j < 24; j++) for (let i = 0; i < 24; i++) if (land.height(-h + (i + 0.5) * 1_000, -h + (j + 0.5) * 1_000) > 0) dry++;
  assert.ok(dry > 576 * 0.25 && dry < 576 * 0.75, `${dry} of 576 square kilometres are land`);
  // The neck is land all the way, and high at its saddle; beyond it the mainland.
  let top = 0;
  for (const [x, z] of alongLine(pen.neckLine, 60)) {
    const y = land.height(x, z);
    assert.ok(y > 0, `the neck is under water at (${x.toFixed(0)}, ${z.toFixed(0)})`);
    top = Math.max(top, y);
  }
  assert.ok(top > 150, `the saddle across the neck rises only ${top.toFixed(0)} m`);
  // The saddle stands high whatever the mountains' noise does there (its lift).
  assert.ok(land.height(pen.saddle[0], pen.saddle[1]) > 400, `the saddle rises only ${land.height(pen.saddle[0], pen.saddle[1]).toFixed(0)} m`);
  assert.ok(land.height(0, -h - pen.size * 0.5) > 0, 'the mainland lies beyond the neck');
});

test('kinds of country: a smaller kindCell gives smaller stretches, the default is as it was', () => {
  const switches = (kindCell?: number): number => {
    const sk = new Land(seed, { ...TEMPERATE, ...(kindCell ? { kindCell } : {}) }, { hydro: SMALL, brooks: null }).skeleton;
    let n = 0, last = sk.kindAt(0, 0);
    for (let x = 250; x <= 60_000; x += 250) {
      const k = sk.kindAt(x, 0);
      if (k !== last) n++;
      last = k;
    }
    return n;
  };
  const wide = switches(), fine = switches(4_000);
  assert.ok(fine > wide * 1.8, `60 km cross ${fine} borders between kinds with 4 km stretches, ${wide} with the default`);
  assert.equal(switches(11_000), wide, 'the default is 11 km');
});

/** A spot of dry land well away from water near (x0, z0): the first on a seeded walk round it. */
function drySpot(land: Land, x0: number, z0: number): { x: number; z: number } {
  for (let k = 0; k < 400; k++) {
    const x = x0 + (k % 20) * 211, z = z0 + Math.floor(k / 20) * 197;
    if (land.height(x, z) > 20 && land.hydro.riverEdge(x, z, 300, false) === Infinity && Number.isNaN(land.hydro.query(x, z).lake)) return { x, z };
  }
  throw new Error(`no dry land near (${x0}, ${z0})`);
}

test('land: a settlement calms its ground and levels its middle', SLOW, () => {
  const land = wild(), { x, z } = drySpot(land, -40_000, 30_000), before = land.height(x, z);
  land.calmAround([{ x, z, radius: 80, level: before + 7 }]);
  assert.ok(Math.abs(land.height(x, z) - (before + 7)) < 1e-9, 'the middle stands at its level');
  // Its landforms are gone: none stands within it.
  assert.deepEqual(land.landforms.within(x, z, 80), []);
  land.calmAround([]);
  assert.equal(land.height(x, z), before);
});

test('land: a game lays its own ground after the water, and everything reads the height through it', SLOW, () => {
  class Raised extends Land {
    protected override shapeBuilt(_x: number, _z: number, level: number, _r: WaterHere, _bk: WaterHere): number {
      return level + 2;
    }
  }
  const plain = wild(), raised = new Raised(seed, TEMPERATE, { hydro: SMALL, brooks: null });
  for (const [x, z] of [[-32_000, 32_000], [-72_000, 28_000], [-80_000, 60_000]] as const) {
    assert.ok(Math.abs(raised.height(x, z) - plain.height(x, z) - 2) < 1e-9);
    assert.equal(raised.steepness(x, z, 5), plain.steepness(x, z, 5));
  }
});

test('land: brooks run on the land: running water lies within 400 m of much of it', SLOW, () => {
  const land = new Land(seed, TEMPERATE, { hydro: SMALL });
  let wet = 0, n = 0;
  for (let j = 0; j < 12; j++) {
    for (let i = 0; i < 12; i++) {
      const x = -34_000 + i * 330, z = 30_000 + j * 330;
      if (land.height(x, z) <= 0) continue;
      n++;
      if (land.hydro.riverEdge(x, z, 400) < 400) wet++;
    }
  }
  assert.ok(n > 50 && wet > n * 0.3, `${wet} of ${n} points lie within 400 m of running water`);
});
