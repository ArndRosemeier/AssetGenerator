import { test } from 'node:test';
import assert from 'node:assert/strict';
import { forward, layout, samplePose, createPose } from '../src/index';
import { SKELETON, bone, testDatabase } from './rig';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const clipNamed = (name: string) => { const db = testDatabase(); return db.clips.find((c) => c.name === name)!; };
const mean = (from: number, to: number, f: (i: number) => number) => { let s = 0; for (let i = from; i < to; i++) s += f(i); return s / (to - from); };

test('the database holds every clip and its mirror image at 60 fps', SLOW, () => {
  const db = testDatabase();
  assert.equal(db.fps, 60);
  assert.equal(db.clips.length, 16);
  assert.equal(db.clips.filter((c) => c.mirrored).length, 8);
  assert.equal(db.clips.at(-1)!.end, db.frames);
  const walk = clipNamed('walk');
  assert.equal(walk.end - walk.start, 120, 'a 2 s loop at 60 fps');
  assert.equal(db.next[walk.end - 1], walk.start, 'a loop runs on into its start');
  assert.equal(db.next[clipNamed('stop').end - 1], -1);
});

test('features are normalized: every dimension averages 0, each term spreads by 1/weight', SLOW, () => {
  const db = testDatabase();
  const { starts } = layout(db.schema);
  for (let d = 0; d < db.size; d++) assert.ok(Math.abs(mean(0, db.frames, (f) => db.features[f * db.size + d])) < 1e-4, `dim ${d}`);
  db.schema.forEach((t, ti) => {
    const n = t.kind === 'position' || t.kind === 'velocity' ? 3 : t.times.length * 2;
    let v = 0;
    for (let d = starts[ti]; d < starts[ti] + n; d++) v += mean(0, db.frames, (f) => db.features[f * db.size + d] ** 2);
    assert.ok(Math.abs(Math.sqrt(v / n) - t.weight) < 1e-3, `term ${ti}: ${Math.sqrt(v / n)}`);
  });
});

test('travel and turning come from the root motion, mirrored turns turn the other way', SLOW, () => {
  const db = testDatabase();
  const walk = clipNamed('walk'), idle = clipNamed('idle'), left = clipNamed('turn left'), right = clipNamed('turn left (mirrored)');
  assert.ok(Math.abs(mean(walk.start, walk.end, (f) => db.travel[f * 3 + 2]) - 1.4) < 0.01, 'walks forward at 1.4 m/s');
  assert.ok(Math.abs(mean(walk.start, walk.end, (f) => db.travel[f * 3])) < 0.01, 'and not sideways');
  assert.ok(mean(idle.start, idle.end, (f) => Math.hypot(db.travel[f * 3], db.travel[f * 3 + 2])) < 0.01, 'idle stays put');
  const turned = (c: typeof left) => mean(c.start, c.end, (f) => db.turn[f]) * (c.end - c.start) / db.fps;
  assert.ok(Math.abs(turned(left) - Math.PI / 2) < 0.05, `left turns a quarter: ${turned(left)}`);
  assert.ok(Math.abs(turned(right) + Math.PI / 2) < 0.05, 'its mirror turns right');
});

test('poses are stored relative to the place on the ground: the hips stay over it facing +z', SLOW, () => {
  const db = testDatabase();
  const nb = db.bones, wr = new Float64Array(nb * 4), wp = new Float64Array(nb * 3), pose = createPose(SKELETON);
  for (const c of [clipNamed('walk curving left'), clipNamed('run'), clipNamed('stop')]) {
    for (let f = c.start; f < c.end; f += 5) {
      samplePose(db, f, 0, pose);
      forward(SKELETON, pose.rotations, 0, pose.root, 0, wr, wp);
      const p = bone('pelvis');
      assert.ok(Math.hypot(wp[p * 3], wp[p * 3 + 2]) < 0.08, `${c.name} ${f}: hips ${wp[p * 3]}, ${wp[p * 3 + 2]}`);
      // Pelvis forward close to +z.
      const q = wr.subarray(p * 4, p * 4 + 4), fx = 2 * (q[0] * q[2] + q[3] * q[1]), fz = 1 - 2 * (q[0] * q[0] + q[1] * q[1]);
      assert.ok(Math.abs(Math.atan2(fx, fz)) < 0.2, `${c.name} ${f}: faces ${Math.atan2(fx, fz)}`);
    }
  }
});

test('feet are planted while still and low, lifted while they swing', SLOW, () => {
  const db = testDatabase(), nf = db.feet.length;
  const idle = clipNamed('idle'), walk = clipNamed('walk'), run = clipNamed('run');
  assert.equal(mean(idle.start, idle.end, (f) => db.contacts[f * nf] & db.contacts[f * nf + 1]), 1, 'standing: both down');
  for (const c of [walk, run]) for (let k = 0; k < nf; k++) {
    const share = mean(c.start, c.end, (f) => db.contacts[f * nf + k]);
    assert.ok(share > 0.15 && share < 0.7, `${c.name} foot ${k}: down ${share}`);
  }
  // Walking always has a foot down.
  for (let f = walk.start; f < walk.end; f++) assert.ok(db.contacts[f * nf] || db.contacts[f * nf + 1], `frame ${f} has no foot down`);
});
