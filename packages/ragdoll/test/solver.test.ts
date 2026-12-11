import { test } from 'node:test';
import assert from 'node:assert/strict';
import { World, STATE, S_Q } from '../src/world';
import { stepCpu } from '../src/cpu';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const DT = 1 / 60;
const run = (w: World, secs: number) => { for (let t = 0; t < secs; t += DT) stepCpu(w, DT); };
const pos = (w: World, i: number) => [w.state[i * STATE], w.state[i * STATE + 1], w.state[i * STATE + 2]];
const quat = (w: World, i: number) => Array.from(w.state.subarray(i * STATE + S_Q, i * STATE + S_Q + 4));

test('a capsule dropped on the ground comes to rest lying on it', () => {
  const w = new World();
  const i = w.addBody({ mass: 5, radius: 0.1, half: 0.3, at: [0, 2, 0], q: [0, 0, Math.sin(0.4), Math.cos(0.4)] });
  w.groundAt(i, [0, 0, 0]);
  run(w, 3);
  const [x, y, z] = pos(w, i);
  assert.ok(Math.abs(y - 0.1) < 0.01, `rests at its radius, y=${y}`);
  assert.ok(Math.hypot(x, z) < 0.6, 'does not skate off');
  const q = quat(w, i);
  // Lying: its axis (local y) level.
  const ay = 1 - 2 * (q[0] * q[0] + q[2] * q[2]);
  assert.ok(Math.abs(ay) < 0.05, `lies flat (axis y ${ay})`);
});

test('a chain hung from a fixed body keeps its joints together and hangs straight down', SLOW, () => {
  const w = new World();
  const top = w.addBody({ mass: 0, radius: 0.05, half: 0.1, at: [0, 3, 0] });
  let prev = top;
  const links: number[] = [];
  for (let k = 0; k < 5; k++) {
    const b = w.addBody({ mass: 1, radius: 0.04, half: 0.15, damping: 1, spinDamping: 3, at: [0.2 + k * 0.38, 3, 0], q: [0, 0, Math.SQRT1_2, Math.SQRT1_2] });
    w.addJoint({ a: prev, b, onA: prev === top ? [0, 0, 0] : [0, -0.19, 0], onB: [0, 0.19, 0], frameA: [0, 0, 0, 1], frameB: [0, 0, 0, 1], twist: [-9, 9], swingY: [-9, 9], swingZ: [-9, 9] });
    links.push(b); prev = b;
  }
  run(w, 12);
  const end = pos(w, links[4]);
  assert.ok(Math.abs(end[0]) < 0.05 && end[1] < 3 - 1.6, `hangs down: ${end}`);
  // Each pair of neighbours is one link length apart.
  for (let k = 1; k < 5; k++) {
    const a = pos(w, links[k - 1]), b = pos(w, links[k]);
    assert.ok(Math.abs(Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) - 0.38) < 0.01);
  }
});

test('a hinge stays within its range and a motor holds a pose against gravity', () => {
  const w = new World();
  const base = w.addBody({ mass: 0, radius: 0.05, half: 0.2, at: [0, 1, 0] });
  // An arm out along +x from the joint at x=0: frames turn x (twist axis) to the arm.
  const arm = w.addBody({ mass: 2, radius: 0.04, half: 0.2, at: [0.25, 1, 0], q: [0, 0, -Math.SQRT1_2, Math.SQRT1_2] });
  const j = w.addJoint({ a: base, b: arm, onA: [0, 0, 0], onB: [0, -0.25, 0], frameA: [0, 0, 0, 1], frameB: [0, 0, Math.SQRT1_2, Math.SQRT1_2], twist: [-0.1, 0.1], swingY: [-0.05, 0.05], swingZ: [-0.6, 0.6] });
  run(w, 3);
  // Falls about z (swing z) only to its limit: 0.6 rad below level.
  const p = pos(w, arm);
  const angle = Math.atan2(-(p[1] - 1), p[0]);
  assert.ok(Math.abs(angle - 0.6) < 0.06, `stopped at its limit: ${angle}`);
  w.motor(j, [0, 0, 0, 1], 1e-4);
  run(w, 2);
  const p2 = pos(w, arm);
  assert.ok(Math.abs(p2[1] - 1) < 0.02, `motor holds it level: ${p2}`);
});
