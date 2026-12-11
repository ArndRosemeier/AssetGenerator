import { test } from 'node:test';
import assert from 'node:assert/strict';
import { FootLock, type FootLockOptions, MotionMatcher, type MoveGoal, cpuSearch, createMover, forward, moverGoal, stepMover } from '../src/index';
import { LEGS, SKELETON, bone, testDatabase } from './rig';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const DT = 1 / 60;

/**
 * Walks a body whose game position wobbles sideways (the pull towards it makes the drawn body drift under its feet),
 * with or without foot locking; returns per frame each foot's world position and whether the data has it planted.
 */
function walk(lock: boolean, ground?: (x: number, z: number) => number, wish: (t: number) => MoveGoal = (t) => ({ vx: 0.5 * Math.sin(t * 2.3), vz: 1.2, yaw: 0 }), options: FootLockOptions = {}) {
  const db = testDatabase(), mm = new MotionMatcher(db, cpuSearch(db)), mover = createMover();
  const locker = new FootLock(SKELETON, LEGS, { ground, ...options });
  mm.place(0, 0, 0);
  const nb = db.bones, wr = new Float64Array(nb * 4), wp = new Float64Array(nb * 3);
  const feet = [bone('foot_l'), bone('foot_r')];
  const out: { pos: number[][]; planted: boolean[]; locked: boolean[]; lowered: number }[] = [];
  for (let t = 0; t < 6; t += DT) {
    const g = wish(t);
    stepMover(mover, g, DT);
    mm.update(DT, moverGoal(mover, g));
    const planted = [mm.planted(0), mm.planted(1)];
    const y = ground ? ground(mm.x, mm.z) : 0;
    if (lock) locker.apply(mm.pose, { x: mm.x, y, z: mm.z, yaw: mm.yaw }, planted, DT);
    forward(SKELETON, mm.pose.rotations, 0, mm.pose.root, 0, wr, wp);
    const c = Math.cos(mm.yaw), s = Math.sin(mm.yaw);
    out.push({
      pos: feet.map((f) => [mm.x + c * wp[f * 3] + s * wp[f * 3 + 2], y + wp[f * 3 + 1], mm.z - s * wp[f * 3] + c * wp[f * 3 + 2]]),
      planted, locked: [locker.locked(0), locker.locked(1)], lowered: locker.lowered(),
    });
  }
  return out;
}

/** The worst slide of a planted foot from one frame to the next (m), over frames where `held` says it is down. */
function slide(frames: ReturnType<typeof walk>, held: (f: ReturnType<typeof walk>[number], k: number) => boolean): number {
  let worst = 0;
  for (let i = 1; i < frames.length; i++) for (let k = 0; k < 2; k++) {
    if (!held(frames[i], k) || !held(frames[i - 1], k)) continue;
    const a = frames[i - 1].pos[k], b = frames[i].pos[k];
    worst = Math.max(worst, Math.hypot(b[0] - a[0], b[2] - a[2]));
  }
  return worst;
}

test('a planted foot stays where it was put down, while the body drifts under it', SLOW, () => {
  const free = walk(false), held = walk(true);
  const before = slide(free, (f, k) => f.planted[k]), after = slide(held, (f, k) => f.locked[k]);
  assert.ok(before > 0.004, `without locking the feet slide (${before} m a frame)`);
  assert.ok(after < 1e-4, `locked feet do not move: ${after} m a frame`);
  // Most planted frames are held.
  let planted = 0, locked = 0;
  for (const f of held) for (let k = 0; k < 2; k++) { planted += +f.planted[k]; locked += +(f.planted[k] && f.locked[k]); }
  assert.ok(locked / planted > 0.9, `held ${locked} of ${planted}`);
});

test('a foot let go returns to the animation smoothly', SLOW, () => {
  const held = walk(true), free = walk(false);
  let worstGap = 0, worstJolt = 0;
  for (let i = 2; i < held.length; i++) for (let k = 0; k < 2; k++) {
    const a = held[i - 2].pos[k], b = held[i - 1].pos[k], c = held[i].pos[k];
    worstJolt = Math.max(worstJolt, Math.hypot(c[0] - 2 * b[0] + a[0], c[1] - 2 * b[1] + a[1], c[2] - 2 * b[2] + a[2]));
    const f = free[i].pos[k];
    worstGap = Math.max(worstGap, Math.hypot(c[0] - f[0], c[2] - f[2]));
  }
  assert.ok(worstGap < 0.2, `never far from the animation: ${worstGap}`);
  assert.ok(worstJolt < 0.05, `no pop when a foot is let go: ${worstJolt}`);
});

test('feet stand on sloping ground at their own height above it', SLOW, () => {
  const slope = (x: number, z: number) => 0.15 * z + 0.05 * x;
  const frames = walk(true, slope, () => ({ vx: 0, vz: 1.2, yaw: 0 }));
  // The matcher does not see the ground, so the body plays the same either way: on the slope each held ankle must sit
  // exactly as high above the ground as on flat ground, the hips coming down where a leg would not reach.
  const flat = walk(true, () => 0, () => ({ vx: 0, vz: 1.2, yaw: 0 }));
  let worst = 0, held = 0;
  frames.forEach((f, i) => {
    for (let k = 0; k < 2; k++) if (f.locked[k] && flat[i].locked[k]) {
      const [x, y, z] = f.pos[k];
      worst = Math.max(worst, Math.abs(y - slope(x, z) - flat[i].pos[k][1]));
      held++;
    }
  });
  assert.ok(held > 300, `held feet: ${held}`);
  assert.ok(worst < 0.003, `an ankle is off its height above the slope by ${worst}`);
});

test('the hips sink no further than maxDrop: a foot that would need more is let go', SLOW, () => {
  // A body pulled hard sideways gets far from its held feet: held to the end, they drag the hips down into a crouch.
  const wish = (t: number): MoveGoal => ({ vx: 1.6 * Math.sin(t * 2.3), vz: 1.2, yaw: 0 });
  const deep = Math.max(...walk(true, undefined, wish, { unlockRadius: 0.5 }).map((f) => f.lowered));
  const capped = walk(true, undefined, wish, { unlockRadius: 0.5, maxDrop: 0.02 });
  const most = Math.max(...capped.map((f) => f.lowered));
  assert.ok(deep > 0.04, `without a limit the hips sink (${deep} m)`);
  assert.ok(most <= 0.02 + 1e-9, `with one they sink at most 0.02 m: ${most}`);
  // Most planted frames are still held.
  let planted = 0, locked = 0;
  for (const f of capped) for (let k = 0; k < 2; k++) { planted += +f.planted[k]; locked += +(f.planted[k] && f.locked[k]); }
  assert.ok(locked / planted > 0.5, `held ${locked} of ${planted}`);
});

test('a foot held out to the side further than unlockAcross is let go', SLOW, () => {
  // Pulled sideways, held feet end up out to the side of where the step has them: a lunge, unless let go sooner.
  const wish = (t: number): MoveGoal => ({ vx: 1.2 * Math.sin(t * 2.3), vz: 1.2, yaw: 0 });
  const across = (frames: ReturnType<typeof walk>) => {
    const free = walk(false, undefined, wish);
    let worst = 0;
    frames.forEach((f, i) => { for (let k = 0; k < 2; k++) if (f.locked[k]) worst = Math.max(worst, Math.abs(f.pos[k][0] - free[i].pos[k][0])); });
    return worst;
  };
  const wide = across(walk(true, undefined, wish, { unlockRadius: 0.5 }));
  const kept = across(walk(true, undefined, wish, { unlockRadius: 0.5, unlockAcross: 0.05 }));
  assert.ok(wide > 0.06, `without it a held foot goes out to the side (${wide} m)`);
  assert.ok(kept <= 0.05 + 1e-6, `with it, at most 0.05 m: ${kept}`);
});
