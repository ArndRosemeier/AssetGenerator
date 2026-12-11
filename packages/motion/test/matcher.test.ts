import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  MotionMatcher, type MoveGoal, type Mover, arriveGoal, cpuSearch, createMover, forward, moverGoal, stepMover, tagMask,
} from '../src/index';
import { SKELETON, testDatabase } from './rig';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const DT = 1 / 60;

/** Runs a body for `seconds`, its wishes from `wish(t, mover)`; records the clip played and the world joints each frame. */
function run(seconds: number, wish: (t: number, m: Mover) => MoveGoal, opts: { exclude?: string[]; dt?: number; halflife?: number } = {}) {
  const db = testDatabase(), dt = opts.dt ?? DT;
  const mm = new MotionMatcher(db, cpuSearch(db), opts.halflife ? { halflife: opts.halflife } : {});
  const mover = createMover();
  mm.place(0, 0, 0);
  const nb = db.bones, wr = new Float64Array(nb * 4), wp = new Float64Array(nb * 3);
  const frames: { clip: string; joints: Float64Array; x: number; z: number; yaw: number; mover: [number, number] }[] = [];
  const exclude = opts.exclude ? tagMask(db, opts.exclude) : 0;
  for (let t = 0; t < seconds; t += dt) {
    const goal = wish(t, mover);
    stepMover(mover, goal, dt);
    mm.update(dt, moverGoal(mover, goal, {}, { exclude }));
    forward(SKELETON, mm.pose.rotations, 0, mm.pose.root, 0, wr, wp);
    const joints = new Float64Array(nb * 3), c = Math.cos(mm.yaw), s = Math.sin(mm.yaw);
    for (let i = 0; i < nb; i++) {
      joints[i * 3] = mm.x + c * wp[i * 3] + s * wp[i * 3 + 2];
      joints[i * 3 + 1] = wp[i * 3 + 1];
      joints[i * 3 + 2] = mm.z - s * wp[i * 3] + c * wp[i * 3 + 2];
    }
    frames.push({ clip: db.clips[db.clipOf[mm.frame]].name, joints, x: mm.x, z: mm.z, yaw: mm.yaw, mover: [mover.x, mover.z] });
  }
  return { mm, frames, mover };
}

const share = (frames: { clip: string }[], test: (c: string) => boolean) => frames.filter((f) => test(f.clip)).length / frames.length;

test('a body told to stand stands: an idle frame, in place', SLOW, () => {
  const { frames } = run(3, (_, m) => ({ vx: 0, vz: 0, yaw: m.yaw }));
  assert.ok(share(frames, (c) => c.startsWith('idle')) > 0.9, 'plays idle');
  const last = frames.at(-1)!;
  assert.ok(Math.hypot(last.x, last.z) < 0.05, `drifted to ${last.x}, ${last.z}`);
});

test('a body told to walk walks: walking frames at walking speed, keeping with where it should be', SLOW, () => {
  const { frames, mm } = run(5, () => ({ vx: 0, vz: 1.4, yaw: 0 }));
  const late = frames.slice(120);
  assert.ok(share(late, (c) => c.startsWith('walk') || c.startsWith('start')) > 0.9, `walks: ${[...new Set(late.map((f) => f.clip))]}`);
  const a = frames[180], b = frames.at(-1)!;
  const speed = Math.hypot(b.x - a.x, b.z - a.z) / ((frames.length - 1 - 180) * DT);
  assert.ok(Math.abs(speed - 1.4) < 0.1, `speed ${speed}`);
  for (const f of late) assert.ok(Math.hypot(f.x - f.mover[0], f.z - f.mover[1]) <= 0.3 + 1e-9, 'stays near where it should be');
  assert.ok(Math.abs(mm.yaw) < 0.15, `faces ahead: ${mm.yaw}`);
});

test('a body walks off from a stand and stops on its spot, through starts and stops', SLOW, () => {
  const target = 4;
  const { frames } = run(9, (t, m) => (t < 0.5 ? { vx: 0, vz: 0, yaw: 0 } : arriveGoal(m, 0, target, 1.4, 0)));
  const last = frames.at(-1)!;
  assert.ok(Math.abs(last.z - target) < 0.12 && Math.abs(last.x) < 0.12, `ends at ${last.x}, ${last.z}`);
  assert.ok(frames.slice(-60).every((f) => f.clip.startsWith('idle') || f.clip.startsWith('stop')), `stands at the end: ${frames.at(-1)!.clip}`);
  const used = new Set(frames.map((f) => f.clip.replace(' (mirrored)', '')));
  assert.ok(used.has('start') || used.has('stop'), `uses a start or stop: ${[...used]}`);
});

test('a body turns on the spot with the turn clips and turns its whole facing', SLOW, () => {
  const { frames, mm } = run(4, (t) => ({ vx: 0, vz: 0, yaw: t < 0.3 ? 0 : Math.PI / 2 }));
  assert.ok(Math.abs(mm.yaw - Math.PI / 2) < 0.2, `faces ${mm.yaw}`);
  assert.ok(frames.some((f) => f.clip.startsWith('turn left')), 'uses the turn');
  const last = frames.at(-1)!;
  assert.ok(Math.hypot(last.x, last.z) < 0.3, 'stays about where it was');
});

test('nothing snaps: no joint jumps between frames, whatever the wishes do', SLOW, () => {
  // A restless wish: walk, run, swerve, stop, turn back.
  const wish = (t: number): MoveGoal => {
    const phase = Math.floor(t / 1.3) % 6;
    const yaw = [0, 0.8, -0.6, 2.5, 2.5, -2][phase], speed = [1.4, 3.5, 1.2, 0, 1.4, 0.6][phase];
    return { vx: Math.sin(yaw) * speed, vz: Math.cos(yaw) * speed, yaw };
  };
  // The worst jolt (second difference of a joint's position over three frames): a snap shows as a spike.
  const jolt = (frames: { joints: Float64Array }[]) => {
    let worst = 0;
    for (let i = 2; i < frames.length; i++) {
      const a = frames[i - 2].joints, b = frames[i - 1].joints, c = frames[i].joints;
      for (let k = 0; k < a.length; k += 3) worst = Math.max(worst, Math.hypot(c[k] - 2 * b[k] + a[k], c[k + 1] - 2 * b[k + 1] + a[k + 1], c[k + 2] - 2 * b[k + 2] + a[k + 2]));
    }
    return worst;
  };
  const { frames, mm } = run(12, wish);
  assert.ok(mm.jumps > 10, `searched and jumped (${mm.jumps})`);
  // A running foot's own swing peaks at about 0.14 m per frame²; the same run without inertialization snaps far past it.
  const smooth = jolt(frames), raw = jolt(run(12, wish, { halflife: 1e-4 }).frames);
  assert.ok(smooth < 0.2, `worst jolt ${smooth}`);
  assert.ok(raw > 2 * smooth, `the test sees snaps: ${raw} without inertialization`);
});

test('the same wishes give the same body, bit for bit, whatever the frame rate', SLOW, () => {
  const wish = (t: number): MoveGoal => ({ vx: Math.sin(t) * 1.2, vz: Math.cos(t * 0.7) * 1.2, yaw: Math.sin(t * 0.5) });
  const a = run(3, wish), b = run(3, wish);
  assert.deepEqual(a.frames.at(-1)!.joints, b.frames.at(-1)!.joints);
  // At 30 fps it ends close to where it ends at 60.
  const c = run(3, wish, { dt: 1 / 30 });
  const pa = a.frames.at(-1)!, pc = c.frames.at(-1)!;
  assert.ok(Math.hypot(pa.x - pc.x, pa.z - pc.z) < 0.35, `60 vs 30 fps: ${Math.hypot(pa.x - pc.x, pa.z - pc.z)}`);
});

test('tags keep frames out: a body that may not run walks fast instead', SLOW, () => {
  const { frames } = run(4, () => ({ vx: 0, vz: 3.5, yaw: 0 }), { exclude: ['run'] });
  assert.equal(frames.filter((f) => f.clip.startsWith('run')).length, 0);
  const free = run(4, () => ({ vx: 0, vz: 3.5, yaw: 0 }));
  assert.ok(share(free.frames.slice(90), (c) => c.startsWith('run')) > 0.8, 'without the tag it runs');
});

test('a transition is inertialized: the pose right after a jump is the pose right before it', SLOW, () => {
  const { frames } = run(6, (t) => (t < 2 ? { vx: 0, vz: 1.4, yaw: 0 } : { vx: 0, vz: 3.5, yaw: 0 }));
  const i = frames.findIndex((f, k) => k > 0 && f.clip.startsWith('run') && !frames[k - 1].clip.startsWith('run'));
  assert.ok(i > 0, 'switched to running');
  const a = frames[i - 1].joints, b = frames[i].joints;
  let worst = 0;
  for (let j = 0; j < a.length / 3; j++) worst = Math.max(worst, Math.hypot(b[j * 3] - a[j * 3], b[j * 3 + 1] - a[j * 3 + 1], b[j * 3 + 2] - a[j * 3 + 2]));
  assert.ok(worst < 0.1, `at the jump: ${worst}`);
});

test('a steady walk goes on with what it plays: no jumping between near twins (the continuing bias)', SLOW, () => {
  const steady = (options: { stay?: number; stayMargin?: number }) => {
    const db = testDatabase(), mm = new MotionMatcher(db, cpuSearch(db), options), mover = createMover();
    mm.place(0, 0, 0);
    let at2 = 0;
    for (let t = 0; t < 8; t += DT) {
      const goal = { vx: 0, vz: 1.4, yaw: 0 };
      stepMover(mover, goal, DT);
      mm.update(DT, moverGoal(mover, goal));
      if (t < 2) at2 = mm.jumps;
    }
    return mm.jumps - at2;
  };
  const biased = steady({}), free = steady({ stay: 1, stayMargin: 0 });
  assert.ok(biased <= 2 && biased <= free, `jumps in 6 s of a steady walk: ${biased} (unbiased ${free})`);
});
