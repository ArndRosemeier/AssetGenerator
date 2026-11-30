import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Rng } from '@futuremagic/core';
import {
  bindPose, forward, frameCount, mirrorClip, qFromScaledAxis, qInvMul, qMul, qMulInv, qNormalize, qRotate, qToScaledAxis, qYaw,
  resampleClip, decaySpring, springTo, twoBoneIk, createMover, stepMover, predictMover, arriveGoal,
} from '../src/index';
import { ANKLE, PLANS, SKELETON, bone, makeClip } from './rig';

const near = (a: number, b: number, eps: number, what = '') => assert.ok(Math.abs(a - b) <= eps, `${what} ${a} vs ${b}`);
function randomQuat(rng: Rng): number[] {
  const q = [rng.range(-1, 1), rng.range(-1, 1), rng.range(-1, 1), rng.range(-1, 1)];
  qNormalize(q, 0);
  return q;
}

test('quaternions: products, inverses and the log/exp maps agree', () => {
  const rng = new Rng(7);
  for (let i = 0; i < 200; i++) {
    const a = randomQuat(rng), b = randomQuat(rng), v = [rng.range(-2, 2), rng.range(-2, 2), rng.range(-2, 2)];
    const ab = [0, 0, 0, 0], back = [0, 0, 0, 0];
    qMul(a, 0, b, 0, ab, 0);
    qMulInv(ab, 0, b, 0, back, 0);
    const dot = Math.abs(back[0] * a[0] + back[1] * a[1] + back[2] * a[2] + back[3] * a[3]);
    near(dot, 1, 1e-9, 'a*b*inv(b)');
    qInvMul(a, 0, ab, 0, back, 0);
    near(Math.abs(back[0] * b[0] + back[1] * b[1] + back[2] * b[2] + back[3] * b[3]), 1, 1e-9, 'inv(a)*a*b');
    // (a*b) v = a (b v)
    const r1 = [0, 0, 0], r2 = [0, 0, 0];
    qRotate(ab, 0, v, 0, r1, 0);
    qRotate(b, 0, v, 0, r2, 0); qRotate(a, 0, r2, 0, r2, 0);
    for (let k = 0; k < 3; k++) near(r1[k], r2[k], 1e-9, 'rotate');
    const s = [0, 0, 0], q = [0, 0, 0, 0];
    qToScaledAxis(a, 0, s, 0);
    assert.ok(Math.hypot(s[0], s[1], s[2]) <= Math.PI + 1e-9, 'shorter way round');
    qFromScaledAxis(s, 0, q, 0);
    near(Math.abs(q[0] * a[0] + q[1] * a[1] + q[2] * a[2] + q[3] * a[3]), 1, 1e-9, 'exp(log)');
  }
  // Yaw: +z turns towards +x.
  const y = [0, 0, 0, 0], out = [0, 0, 0];
  qYaw(Math.PI / 2, y, 0);
  qRotate(y, 0, [0, 0, 1], 0, out, 0);
  near(out[0], 1, 1e-12); near(out[2], 0, 1e-12);
});

test('forward kinematics puts the bind pose where the offsets say', () => {
  const nb = SKELETON.parents.length, wr = new Float64Array(nb * 4), wp = new Float64Array(nb * 3);
  const pose = bindPose(SKELETON);
  forward(SKELETON, pose.rotations, 0, pose.root, 0, wr, wp);
  const f = bone('foot_l') * 3;
  near(wp[f], 0.1, 1e-6); near(wp[f + 1], ANKLE, 1e-6); near(wp[f + 2], 0, 1e-6);
  const h = bone('head') * 3;
  near(wp[h + 1], 0.95 + 0.12 + 0.2 + 0.3, 1e-6);
});

test('two-bone reach puts the ankle on any target in reach, knee forward', () => {
  const rng = new Rng(11);
  const nb = SKELETON.parents.length, wr = new Float64Array(nb * 4), wp = new Float64Array(nb * 3);
  const pose = bindPose(SKELETON);
  const [hip, knee, foot] = ['thigh_l', 'calf_l', 'foot_l'].map(bone);
  for (let i = 0; i < 200; i++) {
    pose.rotations.set(randomQuat(new Rng(i)).map((x, k) => (k === 3 ? 1 : x * 0.3)), hip * 4); qNormalize(pose.rotations, hip * 4);
    forward(SKELETON, pose.rotations, 0, pose.root, 0, wr, wp);
    const a = wp.subarray(hip * 3, hip * 3 + 3);
    // A target 0.3-0.78 m from the hip, below it.
    const r = rng.range(0.3, 0.78), th = rng.range(-0.8, 0.8), ph = rng.range(-0.4, 0.4);
    const t = [a[0] + r * Math.sin(ph), a[1] - r * Math.cos(th) * Math.cos(ph), a[2] + r * Math.sin(th) * Math.cos(ph)];
    const nh = [0, 0, 0, 1], nk = [0, 0, 0, 1];
    twoBoneIk(a, wp.subarray(knee * 3, knee * 3 + 3), wp.subarray(foot * 3, foot * 3 + 3), t,
      wr.subarray(hip * 4, hip * 4 + 4), wr.subarray(knee * 4, knee * 4 + 4),
      pose.rotations.subarray(hip * 4, hip * 4 + 4), pose.rotations.subarray(knee * 4, knee * 4 + 4), nh, nk, [0, 0, 1]);
    const p2 = { rotations: pose.rotations.slice(), root: pose.root };
    p2.rotations.set(nh, hip * 4); p2.rotations.set(nk, knee * 4);
    forward(SKELETON, p2.rotations, 0, p2.root, 0, wr, wp);
    const d = Math.hypot(wp[foot * 3] - t[0], wp[foot * 3 + 1] - t[1], wp[foot * 3 + 2] - t[2]);
    assert.ok(d < 1e-5, `target ${i} missed by ${d}`);
  }
});

test('resampling keeps a clip\'s length and a loop\'s seam', () => {
  const walk = makeClip(PLANS.walk, 30), stop = makeClip(PLANS.stop, 30);
  assert.equal(frameCount(resampleClip(walk, 60)), 2 * frameCount(walk));
  assert.equal(frameCount(resampleClip(stop, 60)), 2 * frameCount(stop) - 1);
  const r = resampleClip(stop, 60), nb4 = SKELETON.parents.length * 4;
  // Every second frame is an original frame.
  for (let f = 0; f < frameCount(stop); f++) for (let k = 0; k < nb4; k++) near(r.rotations[2 * f * nb4 + k], stop.rotations[f * nb4 + k], 1e-6);
});

test('a mirrored clip mirrored again is the clip, and its feet swap sides', () => {
  const clip = makeClip(PLANS.curve, 30);
  const m = mirrorClip(SKELETON, clip), mm = mirrorClip(SKELETON, m);
  const nb = SKELETON.parents.length, n = frameCount(clip);
  const wa = new Float64Array(nb * 4), pa = new Float64Array(nb * 3), wb = new Float64Array(nb * 4), pb = new Float64Array(nb * 3);
  for (let f = 0; f < n; f += 7) {
    forward(SKELETON, clip.rotations, f * nb * 4, clip.roots, f * 3, wa, pa);
    forward(SKELETON, mm.rotations, f * nb * 4, mm.roots, f * 3, wb, pb);
    for (let i = 0; i < nb * 3; i++) near(pa[i], pb[i], 1e-5, `twice f${f}`);
    forward(SKELETON, m.rotations, f * nb * 4, m.roots, f * 3, wb, pb);
    const l = bone('foot_l') * 3, r = bone('foot_r') * 3;
    near(pb[r], -pa[l], 1e-5, 'x'); near(pb[r + 1], pa[l + 1], 1e-5, 'y'); near(pb[r + 2], pa[l + 2], 1e-5, 'z');
  }
});

test('springs: closed form matches small steps, and a decaying offset dies away', () => {
  let x = 1, v = 0;
  for (let i = 0; i < 100; i++) [x, v] = springTo(x, v, 0, 0.2, 0.01);
  const [x1] = springTo(1, 0, 0, 0.2, 1);
  near(x, x1, 1e-9, 'steps vs one');
  const xs = new Float64Array([1]), vs = new Float64Array([0]);
  decaySpring(xs, vs, 0, 0.1, 0.1);
  assert.ok(xs[0] > 0.4 && xs[0] < 0.75, `about halfway after a half-life: ${xs[0]}`);
  for (let i = 0; i < 10; i++) decaySpring(xs, vs, 0, 0.1, 0.1);
  assert.ok(Math.abs(xs[0]) < 0.01);
});

test('a mover predicts where its springs take it, and arrives without overshooting', () => {
  const m = createMover();
  const goal = { vx: 0.8, vz: 1.2, yaw: 1 };
  const out = [0, 0, 0];
  predictMover(m, goal, 0.7, out);
  for (let i = 0; i < 70; i++) stepMover(m, goal, 0.01);
  near(m.x, out[0], 1e-9); near(m.z, out[1], 1e-9); near(m.yaw, out[2], 1e-9);
  const a = createMover();
  let furthest = 0;
  for (let i = 0; i < 600; i++) {
    stepMover(a, arriveGoal(a, 0, 5, 1.4), 1 / 60);
    furthest = Math.max(furthest, a.z);
  }
  assert.ok(Math.abs(a.z - 5) < 0.01, `stops at ${a.z}`);
  assert.ok(furthest < 5.02, `overshoots to ${furthest}`);
});
