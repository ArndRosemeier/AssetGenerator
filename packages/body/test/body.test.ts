import { test } from 'node:test';
import assert from 'node:assert/strict';
import { type ActLibrary, type Wardrobe, generateLook, heldThings, libraryClips, resolveAct, restsAt, whoFromTags } from '../src/index';

const WARDROBE: Wardrobe = {
  skins: ['#c99a7c', '#d6a98a', '#8d5a3b'], eyes: ['#4c5a5e', '#5a6a4c'], hairColors: ['#5a3c22', '#2a1d14', '#a0703a'],
  grey: { color: '#9a958e', from: 40, to: 70 },
  hair: { man: ['short', 'messy', null], woman: ['braid', 'bun'] }, beards: ['none', 'full', 'short'],
  outfits: {
    common: { man: [{ wear: [{ garment: 'tunic', colors: ['#b3a68a', '#7a3b2e'] }, { garment: 'hood', chance: 0.3 }] }], woman: [{ wear: [{ garment: 'dress', colors: ['#7a3b2e'] }] }] },
    smith: { man: [{ wear: [{ garment: 'tunic' }, { garment: 'jerkin', colors: ['#3a281a'] }], muscle: 0.85, weight: 0.65 }] },
  },
  under: { man: ['briefs'], woman: ['briefs', 'bra'] },
  height: { man: 1.74, woman: 1.62 }, heightSpread: 0.06, ages: { min: 18, max: 90 },
};

test('who comes from the tags, the rest from the seed', () => {
  const w = whoFromTags(['smith', 'adult', 'man'], 7, ['smith', 'common']);
  assert.equal(w.sex, 'man'); assert.equal(w.trade, 'smith'); assert.ok(w.age >= 26 && w.age <= 54);
  const y = whoFromTags(['woman', 'young', 'stout'], 7, ['smith']);
  assert.equal(y.sex, 'woman'); assert.equal(y.trade, null); assert.equal(y.build, 'stout'); assert.ok(y.age <= 25);
  assert.deepEqual(whoFromTags([], 99, []), whoFromTags([], 99, []));
});

test('a generated look: the same seed the same look, the trade in its clothes, greying with age', () => {
  const smith = generateLook(1, { sex: 'man', age: 50, trade: 'smith', build: null }, WARDROBE);
  assert.deepEqual(smith, generateLook(1, { sex: 'man', age: 50, trade: 'smith', build: null }, WARDROBE));
  assert.deepEqual(smith.wear.map((w) => w.garment), ['briefs', 'tunic', 'jerkin']);
  assert.ok(smith.muscle > 0.6);
  const woman = generateLook(2, { sex: 'woman', age: 20, trade: 'smith', build: 'thin' }, WARDROBE);
  assert.equal(woman.wear[2].garment, 'dress', 'no smith row for a woman: common clothes');
  assert.equal(woman.beard, 'none'); assert.equal(woman.stubble, 0);
  // Many seeds: varied, and the old greyer than the young.
  const looks = Array.from({ length: 40 }, (_, i) => generateLook(i, { sex: 'man', age: 30, trade: null, build: null }, WARDROBE));
  assert.ok(new Set(looks.map((l) => JSON.stringify(l))).size === 40);
  const grey = (age: number) => generateLook(3, { sex: 'woman', age, trade: null, build: null }, WARDROBE).hairColor;
  assert.notEqual(grey(25), grey(80));
  assert.equal(grey(80), '#9a958e');
});

const LIB: ActLibrary = {
  idle: { stand: { loop: [{ clip: 'idle' }] }, sit: { loop: [{ clip: 'sit' }] } },
  hammer: { stand: { loop: [{ clip: 'strike' }], hold: { right: 'hammer', left: 'tongs', rests: 'anvil' }, captured: { loop: [{ clip: 'forge' }], hold: { right: 'hammer' } } } },
  sweep: { stand: { loop: [{ clip: 'idle' }], hold: { right: 'broom' } } },
};

test('acts: own entry, what it is like, the fallback; captured only with every clip', () => {
  assert.equal(resolveAct(LIB, 'hammer', 'stand').def.loop[0].clip, 'strike');
  assert.equal(resolveAct(LIB, 'hammer', 'stand', { has: () => true }).def.loop[0].clip, 'forge');
  assert.equal(resolveAct(LIB, 'scrub', 'stand', { like: { scrub: 'sweep' } }).def.hold?.right, 'broom');
  assert.equal(resolveAct(LIB, 'dance', 'sit').def.loop[0].clip, 'sit');
  assert.equal(resolveAct(LIB, 'sweep', 'kneel').posture, 'stand');
  assert.deepEqual(libraryClips(LIB).sort(), ['idle', 'sit', 'strike']);
  assert.deepEqual(heldThings(LIB).sort(), ['broom', 'hammer', 'tongs']);
});

test('things lying at the work, in the frame of one facing it', () => {
  // Facing +x: the right is +z.
  const r = restsAt({ right: { thing: 'hammer', at: [0.2, -0.1, 0.02], x: 'up', y: 'left' }, left: { thing: 'tongs', at: [-0.2, 0, 0.01], x: 'back', y: 'right' } }, { x: 0, z: 0 }, { x: 1, y: 0.8, z: 0 });
  const h = r.right!, t = r.left!;
  assert.ok(Math.abs(h.grip.x - 0.9) < 1e-9 && Math.abs(h.grip.z - 0.2) < 1e-9 && Math.abs(h.grip.y - 0.82) < 1e-9);
  assert.deepEqual(h.x, [0, 1, 0]); assert.deepEqual([...h.y].map((v) => v + 0), [0, 0, -1]);
  assert.deepEqual([...h.z].map((v) => v + 0), [-1, 0, 0], 'z = x × y');
  assert.deepEqual([...t.z].map((v) => v + 0), [0, 1, 0]);
  assert.ok(h.hand.y > h.grip.y);
});
