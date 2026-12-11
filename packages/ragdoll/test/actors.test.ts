/**
 * On a real person's skeleton: the bones of an Actors human (bound with arms out and legs apart) and two of its
 * clips held still (idle: one foot ahead of the other; fight stance: wide), in test/actors.json.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Ragdoll, SEG, humanTemplate, len, sub, type Pose } from '../src/index';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const A = JSON.parse(readFileSync(new URL('./actors.json', import.meta.url), 'utf8')) as Record<'bind' | 'idle' | 'fight stance', Pose>;
const DT = 1 / 60;
const GROUND = Math.min(A.bind.ball_l.p[1], A.bind.foot_l.p[1]) - 0.03;

function body(pose: Pose): Ragdoll {
  const r = new Ragdoll(humanTemplate(A.bind));
  r.pose(pose, DT);
  r.update(DT, GROUND);
  return r;
}
function run(r: Ragdoll, pose: Pose, secs: number, each?: () => void): void {
  for (let t = 0; t < secs; t += DT) { r.pose(pose, DT); r.update(DT, GROUND); each?.(); }
}

for (const clip of ['idle', 'fight stance'] as const) {
  test(`${clip}: struck, it steps, catches itself and is the animation's again within 4 s`, SLOW, () => {
    const r = body(A[clip]);
    r.hit('chest', [0, 0, -45], undefined, { keepFeet: true });
    let low = 9;
    run(r, A[clip], 4, () => { low = Math.min(low, r.at(SEG.pelvis)[1] - GROUND); });
    assert.equal(r.mode, 'still');
    assert.ok(low > 0.5 * r.template.leg, `the hips never sink far (${low.toFixed(2)} m over the ground)`);
  });
}

test('a real skeleton falls guarding its head, lies and comes to rest', SLOW, () => {
  const r = body(A['fight stance']);
  r.fall(false);
  let near = 9;
  run(r, A['fight stance'], 1.2, () => {
    const head = r.at(SEG.head);
    near = Math.min(near, Math.max(len(sub(r.at(SEG.lowerarm_l), head)), len(sub(r.at(SEG.lowerarm_r), head))));
  });
  assert.ok(near < 0.35, `both forearms come up by the head (${near.toFixed(2)} m)`);
  run(r, A['fight stance'], 5);
  assert.equal(r.mode, 'down');
  assert.equal(r.awake, false, 'still, it sleeps');
});

test('a real skeleton falls dead, limp, and comes to rest', SLOW, () => {
  const r = body(A.idle);
  r.fall(true);
  run(r, A.idle, 6);
  assert.equal(r.mode, 'down');
  assert.equal(r.awake, false);
});

test('kept on their feet, however hard the blow, the body never runs away and comes back to its stance', SLOW, () => {
  const r = body(A.idle);
  r.hit('chest', [0, 0, -150], undefined, { keepFeet: true });
  let far = 0;
  run(r, A.idle, 10, () => { const p = r.at(SEG.pelvis); far = Math.max(far, Math.hypot(p[0], p[2])); });
  assert.ok(far < 3, `stays within a few steps (${far.toFixed(2)} m)`);
  assert.equal(r.mode, 'still');
});

test('kept on their feet, blow upon blow never carries the body off: it stays near its stance and comes back', SLOW, () => {
  const r = body(A['fight stance']);
  let far = 0, low = 9;
  for (let i = 0; i < 6; i++) {
    r.hit('chest', [0, 0, -0.7 * r.template.mass], undefined, { keepFeet: true });
    run(r, A['fight stance'], 1, () => { const p = r.at(SEG.pelvis); far = Math.max(far, Math.hypot(p[0], p[2])); low = Math.min(low, p[1] - GROUND); });
  }
  run(r, A['fight stance'], 4);
  assert.ok(far < 0.9 * r.template.leg, `stays near its stance (${far.toFixed(2)} m)`);
  assert.ok(low > 0.5 * r.template.leg, `never sinks to its knees (${low.toFixed(2)} m)`);
  assert.equal(r.mode, 'still');
});
