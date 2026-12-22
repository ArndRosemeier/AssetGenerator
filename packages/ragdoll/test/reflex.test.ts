import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Ragdoll, SEG, humanTemplate, len, sub } from '../src/index';
import { standing } from './rig';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const DT = 1 / 60;
const body = () => { const r = new Ragdoll(humanTemplate(standing())); r.pose(standing(), DT); r.update(DT, 0); return r; };
/** Runs for `secs`, the animation standing still; calls `each` every frame. */
function run(r: Ragdoll, secs: number, each?: (t: number) => void): void {
  for (let t = 0; t < secs; t += DT) { r.pose(standing(), DT); r.update(DT, 0); each?.(t); }
}

test('untouched, the body is the animation\'s and nothing is simulated', () => {
  const r = body();
  run(r, 1);
  assert.equal(r.mode, 'still');
  assert.equal(r.weight, 0);
  assert.equal(r.awake, false);
});

test('struck, it staggers, catches itself, steps back and hands the body back', SLOW, () => {
  const r = body();
  r.hit('chest', [0, 0, -45]);
  let lowest = 9, furthest = 0, steps = 0, mode = '';
  const modes = new Set<string>();
  run(r, 5, () => {
    const p = r.at(SEG.pelvis);
    lowest = Math.min(lowest, p[1]); furthest = Math.max(furthest, Math.hypot(p[0], p[2]));
    steps = Math.max(steps, r.steps); modes.add(r.mode); mode = r.mode;
  });
  assert.ok(!modes.has('fall'), `stays up (${[...modes]})`);
  assert.ok(steps >= 1, `takes a step to catch itself (${steps})`);
  assert.ok(furthest > 0.12, `is driven back (${furthest.toFixed(2)} m)`);
  assert.ok(lowest > 0.75, `never sags far (${lowest.toFixed(2)})`);
  assert.equal(mode, 'still', 'gives the body back to the animation');
});

test('a light blow sways it without a step', () => {
  const r = body();
  r.hit('chest', [0, 0, -6]);
  let steps = 0;
  run(r, 2, () => { steps = Math.max(steps, r.steps); });
  assert.equal(steps, 0);
  assert.equal(r.mode, 'still');
});

test('struck too hard, it falls, the hands come up to the head, and it comes to rest', SLOW, () => {
  const r = body();
  r.hit('chest', [0, 0, -110]);
  let fell = false, handsAtLanding = -1, headLow = 9;
  run(r, 7, () => {
    fell ||= r.mode === 'fall';
    const head = r.at(SEG.head);
    headLow = Math.min(headLow, head[1]);
    if (handsAtLanding < 0 && r.at(SEG.chest)[1] < 0.35) {
      handsAtLanding = Math.max(...[SEG.lowerarm_l, SEG.lowerarm_r].map((h) => len(sub(r.at(h), head))));
    }
  });
  assert.ok(fell, 'falls');
  assert.ok(handsAtLanding > 0 && handsAtLanding < 0.3, `forearms by the head as it lands (${handsAtLanding.toFixed(2)} m)`);
  assert.ok(headLow > 0.08, `the head kept off the ground (${headLow.toFixed(2)})`);
  assert.equal(r.mode, 'down');
  assert.equal(r.awake, false, 'at rest, no longer simulated');
});

test('one who must stay up catches even a hard blow', () => {
  const r = body();
  r.hit('chest', [0, 0, -60], undefined, { keepFeet: true });
  const modes = new Set<string>();
  run(r, 2.5, () => modes.add(r.mode));
  assert.ok(!modes.has('fall'), [...modes].join());
});

test('fallen dead, the body is limp and lies still; rising hands it back', SLOW, () => {
  const r = body();
  r.fall(true);
  run(r, 4);
  assert.equal(r.mode, 'down');
  assert.ok(r.at(SEG.pelvis)[1] < 0.3, 'lies on the ground');
  r.rise(0.5);
  run(r, 0.6);
  assert.equal(r.mode, 'still');
});

test('the same blows give the same body', SLOW, () => {
  const a = body(), b = body();
  for (const r of [a, b]) { r.hit('belly', [8, 0, -20]); run(r, 1); }
  assert.deepEqual(Array.from(a.world.state), Array.from(b.world.state));
});

test('a blow from any side, on a body facing any way, is caught', SLOW, () => {
  for (const yaw of [0, 2.2]) for (let k = 0; k < 8; k++) {
    const a = (k * Math.PI) / 4, pose = standing(3, -1, yaw);
    const r = new Ragdoll(humanTemplate(standing()));
    r.pose(pose, DT); r.update(DT, 0);
    r.hit('chest', [Math.sin(a) * 45, 0, Math.cos(a) * 45]);
    let fell = false;
    for (let t = 0; t < 8 && r.mode !== 'still'; t += DT) { r.pose(pose, DT); r.update(DT, 0); fell ||= r.mode === 'fall'; }
    assert.ok(!fell, `yaw ${yaw}, from ${k * 45}°: stays up`);
    assert.equal(r.mode, 'still', `yaw ${yaw}, from ${k * 45}°: back in its stance`);
  }
});

test('a game that moves the person takes the drift, and the body does not walk back', SLOW, () => {
  const r = body();
  r.hit('chest', [0, 0, -50]);
  let moved: number[] | null = null, x = 0, z = 0;
  for (let t = 0; t < 4 && r.mode !== 'still'; t += DT) {
    r.pose(standing(x, z), DT); r.update(DT, 0);
    if (!moved && r.caught) { moved = r.takeDrift(); x += moved[0]; z += moved[2]; }
  }
  assert.ok(moved && moved[2] < -0.15, `driven back ${moved?.[2]}`);
  assert.equal(r.mode, 'still');
  assert.ok(Math.abs(r.at(SEG.pelvis)[2] - (z + 0.0)) < 0.1, 'stands where the game put it');
});

test('settled while reeling, it is the animation\'s again within a moment', () => {
  const r = body();
  r.hit('chest', [0, 0, -45], undefined, { keepFeet: true });
  run(r, 0.3);
  r.settle();
  run(r, 0.6);
  assert.equal(r.mode, 'still');
  r.fall();
  r.settle();
  assert.equal(r.mode, 'fall', 'a falling body is not stood up by it');
});
