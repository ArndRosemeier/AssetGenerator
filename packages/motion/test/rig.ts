/**
 * A small biped and synthetic "motion capture" for the tests: a planned path of the body's place (speed and turn
 * over time), hips over it, feet stepping on a gait clock and planted exactly where they land (legs solved with the
 * package's own two-bone reach), arms swinging against the legs. Real clips come from Actors; these stand in until
 * then and make every property measurable.
 */

import { type Database, buildDatabase, bipedSchema, type MotionClip, type Pose, type Skeleton, bindPose, clipFromPoses, createPose, forward, makeSkeleton, qMul, qInvMul, qYaw, twoBoneIk } from '../src/index';

const B: [string, string, number[]][] = [
  ['root', '', [0, 0, 0]],
  ['pelvis', 'root', [0, 0.95, 0]],
  ['spine', 'pelvis', [0, 0.12, 0]],
  ['chest', 'spine', [0, 0.2, 0]],
  ['head', 'chest', [0, 0.3, 0]],
  ['upperarm_l', 'chest', [0.18, 0.15, 0]],
  ['lowerarm_l', 'upperarm_l', [0, -0.28, 0]],
  ['hand_l', 'lowerarm_l', [0, -0.25, 0]],
  ['upperarm_r', 'chest', [-0.18, 0.15, 0]],
  ['lowerarm_r', 'upperarm_r', [0, -0.28, 0]],
  ['hand_r', 'lowerarm_r', [0, -0.25, 0]],
  ['thigh_l', 'pelvis', [0.1, -0.05, 0]],
  ['calf_l', 'thigh_l', [0, -0.42, 0]],
  ['foot_l', 'calf_l', [0, -0.38, 0]],
  ['ball_l', 'foot_l', [0, -0.08, 0.12]],
  ['thigh_r', 'pelvis', [-0.1, -0.05, 0]],
  ['calf_r', 'thigh_r', [0, -0.42, 0]],
  ['foot_r', 'calf_r', [0, -0.38, 0]],
  ['ball_r', 'foot_r', [0, -0.08, 0.12]],
];

export const NAMES = B.map((b) => b[0]);
export const SKELETON: Skeleton = makeSkeleton({
  names: NAMES,
  parents: B.map((b) => NAMES.indexOf(b[1])),
  offsets: B.map((b) => b[2]),
  root: 'pelvis',
});
export const bone = (n: string) => NAMES.indexOf(n);
export const FEET = ['foot_l', 'foot_r'] as const;
export const TOES = ['ball_l', 'ball_r'] as const;
export const LEGS = [{ hip: 'thigh_l', knee: 'calf_l', foot: 'foot_l' }, { hip: 'thigh_r', knee: 'calf_r', foot: 'foot_r' }];
/** Ankle height when the foot is flat on the ground. */
export const ANKLE = 0.1;

export interface Plan {
  name: string;
  seconds: number;
  /** Speed along the facing (m/s) and turn rate (rad/s) at time t. */
  speed(t: number): number;
  turn(t: number): number;
  /** Gait cycle (s, two steps). */
  cycle?: number;
  loop?: boolean;
  tags?: string[];
}

const smooth = (a: number, b: number, t: number) => { const x = Math.max(0, Math.min(1, (t - a) / (b - a))); return x * x * (3 - 2 * x); };

export const PLANS: Record<string, Plan> = {
  idle: { name: 'idle', seconds: 4, speed: () => 0, turn: () => 0, loop: true, tags: ['still'] },
  walk: { name: 'walk', seconds: 2, speed: () => 1.4, turn: () => 0, loop: true },
  run: { name: 'run', seconds: 1.4, speed: () => 3.5, turn: () => 0, cycle: 0.7, loop: true, tags: ['run'] },
  start: { name: 'start', seconds: 3.5, speed: (t) => 1.4 * smooth(0.7, 1.7, t), turn: () => 0 },
  stop: { name: 'stop', seconds: 3, speed: (t) => 1.4 * (1 - smooth(1, 1.8, t)), turn: () => 0 },
  turnLeft: { name: 'turn left', seconds: 3, speed: () => 0, turn: (t) => (Math.PI / 2) * (smooth(0.6, 1.8, t) - smooth(0.6, 1.8, t - 1e-3)) / 1e-3 },
  curve: { name: 'walk curving left', seconds: 4, speed: () => 1.3, turn: () => 0.6 },
  strafe: { name: 'walk turning about', seconds: 4, speed: (t) => 1.4 * (1 - 0.8 * smooth(1.2, 1.8, t) + 0.8 * smooth(2.2, 2.8, t)), turn: (t) => Math.PI * (smooth(1.3, 2.7, t) - smooth(1.3, 2.7, t - 1e-3)) / 1e-3 },
};

/** The place on the ground over a plan, at a fine step, then read at any time. */
function integrate(plan: Plan): (t: number) => [number, number, number, number] {
  const h = 1 / 1200, n = Math.ceil(plan.seconds / h) + 2400;
  const xs = new Float64Array(n), zs = new Float64Array(n), ys = new Float64Array(n);
  let x = 0, z = 0, yaw = 0;
  for (let i = 0; i < n; i++) {
    xs[i] = x; zs[i] = z; ys[i] = yaw;
    const t = Math.min(i * h, plan.seconds);
    const v = plan.speed(t), w = plan.turn(t);
    yaw += w * h;
    x += Math.sin(yaw) * v * h; z += Math.cos(yaw) * v * h;
  }
  return (t) => {
    const i = Math.max(0, Math.min(n - 1, Math.round(t / h)));
    return [xs[i], zs[i], ys[i], plan.speed(Math.min(t, plan.seconds))];
  };
}

/** A clip made from a plan at `fps`. */
export function makeClip(plan: Plan, fps = 30): MotionClip {
  const cycle = plan.cycle ?? 1, dt = 1 / fps;
  // A loop is recorded after two cycles of walking in, so its first frame is mid-gait like its last.
  const pre = plan.loop ? Math.round(2 * cycle * fps) : 0;
  const place = integrate({ ...plan, seconds: plan.seconds + pre * dt });
  const n = Math.round(plan.seconds * fps) + pre;
  const STANCE = 0.6;
  const feet = [-1, 1].map((sideSign, k) => {
    const side = k === 0 ? 0.1 : -0.1;
    const [x, z, yaw] = place(0);
    return { side, sideSign, x: x + Math.cos(yaw) * side, z: z - Math.sin(yaw) * side, yaw, fromX: 0, fromZ: 0, fromYaw: 0, toX: 0, toZ: 0, toYaw: 0, swinging: false, lift: 0 };
  });
  const ideal = (t: number, side: number): [number, number, number] => {
    const [x, z, yaw] = place(t);
    return [x + Math.cos(yaw) * side, z - Math.sin(yaw) * side, yaw];
  };
  let phase = 0.05;
  const poses: Pose[] = [];
  const pose = createPose(SKELETON);
  const wr = new Float64Array(NAMES.length * 4), wp = new Float64Array(NAMES.length * 3);
  for (let f = 0; f < n; f++) {
    const t = f * dt;
    const [px, pz, yaw, speed] = place(t);
    const turning = Math.abs(plan.turn(t)) > 0.15;
    const local = (k: number) => (k === 0 ? phase : (phase + 0.5) % 1);
    const settled = feet.every((ft) => { const [ix, iz] = ideal(t, ft.side); return !ft.swinging && Math.hypot(ft.x - ix, ft.z - iz) < 0.03; });
    const doubleSupport = (phase % 0.5) < 0.1;
    const moving = speed > 0.05 || turning || !(settled && doubleSupport);
    if (moving && f > 0) phase = (phase + dt / cycle) % 1;
    feet.forEach((ft, k) => {
      const lp = local(k);
      if (lp >= STANCE && !ft.swinging && moving) {
        ft.swinging = true;
        ft.fromX = ft.x; ft.fromZ = ft.z; ft.fromYaw = ft.yaw;
        const land = t + (1 - lp) * cycle + STANCE * 0.5 * cycle;
        [ft.toX, ft.toZ, ft.toYaw] = ideal(Math.min(land, plan.loop ? land : plan.seconds), ft.side);
      }
      if (ft.swinging) {
        if (lp < STANCE) { ft.swinging = false; ft.x = ft.toX; ft.z = ft.toZ; ft.yaw = ft.toYaw; ft.lift = 0; }
        else {
          const s = (lp - STANCE) / (1 - STANCE), e = s * s * (3 - 2 * s);
          ft.x = ft.fromX + (ft.toX - ft.fromX) * e; ft.z = ft.fromZ + (ft.toZ - ft.fromZ) * e;
          ft.yaw = ft.fromYaw + (ft.toYaw - ft.fromYaw) * e;
          ft.lift = 0.09 * Math.sin(Math.PI * s);
        }
      }
    });
    // Hips and upper body.
    bindPose(SKELETON, pose);
    const bob = moving ? 0.012 * Math.cos(4 * Math.PI * phase) : 0.004 * Math.sin(2 * Math.PI * t / 3);
    pose.root[0] = px; pose.root[1] = 0.9 + bob; pose.root[2] = pz;
    qYaw(yaw, pose.rotations, bone('pelvis') * 4);
    const swing = moving ? Math.sin(2 * Math.PI * phase) : 0;
    const ax = (i: number, angle: number) => { const o = bone(NAMES[i]) * 4; pose.rotations[o] = Math.sin(angle / 2); pose.rotations[o + 3] = Math.cos(angle / 2); };
    ax(bone('upperarm_l'), 0.35 * swing);
    ax(bone('upperarm_r'), -0.35 * swing);
    ax(bone('lowerarm_l'), -0.2); ax(bone('lowerarm_r'), -0.2);
    ax(bone('spine'), 0.03 * Math.sin(2 * Math.PI * t / 3));
    // Legs reach for the feet.
    forward(SKELETON, pose.rotations, 0, pose.root, 0, wr, wp);
    feet.forEach((ft, k) => {
      const [hip, knee, foot] = [LEGS[k].hip, LEGS[k].knee, LEGS[k].foot].map(bone);
      const target = [ft.x, ANKLE + ft.lift, ft.z];
      const pole = [Math.sin(yaw), 0, Math.cos(yaw)];
      const nh = new Float64Array(4), nk = new Float64Array(4);
      twoBoneIk(wp.subarray(hip * 3, hip * 3 + 3), wp.subarray(knee * 3, knee * 3 + 3), wp.subarray(foot * 3, foot * 3 + 3), target,
        wr.subarray(hip * 4, hip * 4 + 4), wr.subarray(knee * 4, knee * 4 + 4),
        pose.rotations.subarray(hip * 4, hip * 4 + 4), pose.rotations.subarray(knee * 4, knee * 4 + 4), nh, nk, pole);
      pose.rotations.set(nh, hip * 4); pose.rotations.set(nk, knee * 4);
      const hw = new Float64Array(4), kw = new Float64Array(4), fw = new Float64Array(4), fl = new Float64Array(4);
      qMul(wr, bone('pelvis') * 4, nh, 0, hw, 0);
      qMul(hw, 0, nk, 0, kw, 0);
      qYaw(ft.yaw, fw, 0);
      qInvMul(kw, 0, fw, 0, fl, 0);
      pose.rotations.set(fl, foot * 4);
    });
    if (f >= pre) poses.push({ rotations: pose.rotations.slice(), root: pose.root.slice() });
  }
  return clipFromPoses(plan.name, fps, poses, { loop: plan.loop, tags: plan.tags });
}

export function allClips(fps = 30): MotionClip[] {
  return Object.values(PLANS).map((p) => makeClip(p, fps));
}

let cached: Database | undefined;
/** The test database: every plan at 30 fps, resampled to 60, with mirror images. */
export function testDatabase(): Database {
  cached ??= buildDatabase(SKELETON, allClips(), { schema: bipedSchema(['foot_l', 'foot_r'], 'pelvis'), feet: FEET, toes: TOES });
  return cached;
}
