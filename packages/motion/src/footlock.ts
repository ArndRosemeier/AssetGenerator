/**
 * Foot locking: a foot the data says is planted stays where it was put down, whatever small drift the body's pull
 * towards its simulation or a fading transition adds, and follows the ground's height. When the data lifts it (or
 * the body has moved too far from it), it is let go smoothly: the gap fades out on a spring. Legs reach with an
 * analytic two-bone solve (hip, knee, ankle; Holden's "Simple Two Joint IK"), the foot keeping its own turn.
 */

import { decaySpring, springTo } from './spring';
import { type Arr, qAxisAngle, qInvMul, qInvRotate, qMul } from './quat';
import { type Pose, type Skeleton, boneIndex, forward } from './skeleton';

export interface Leg {
  /** Thigh, shin and ankle bone names (each the child of the one before). */
  hip: string;
  knee: string;
  foot: string;
}

export interface FootLockOptions {
  /** Let go when the body has moved this far from a planted foot (m, default 0.2). */
  unlockRadius?: number;
  /**
   * Let go sooner when the body has moved this far from a planted foot sideways (m, across the way the body faces;
   * default `unlockRadius`): a foot held well out to the side reads as a lunge, one trailing behind as a long step.
   */
  unlockAcross?: number;
  /** How quickly a released foot returns to the animation (s, default 0.1). */
  halflife?: number;
  /** The ground's height at a point; feet keep their height above it (default: flat at the body's height). */
  ground?: (x: number, z: number) => number;
  /**
   * The most the hips are lowered for a held foot (m, default no limit). A foot that would need more is let go: the
   * body has gone on from it (hurrying after where it should be), and a lower step reaches lower ground anyway; held,
   * the hips sank into a crouch at every step.
   */
  maxDrop?: number;
}

/** Where the body is drawn: its place on the ground (x, y, z) and facing. */
export interface Placement {
  x: number; y: number; z: number; yaw: number;
}

interface LegState {
  hip: number; knee: number; foot: number;
  /** How far the hip may be from the ankle (a hair short of straight). */
  reach: number;
  locked: boolean;
  lock: Float64Array;
  /** The last target, world space. */
  last: Float64Array;
  hasLast: boolean;
  offset: Float64Array;
  offsetVelocity: Float64Array;
}

/** Reaches a two-bone chain a → b → c for target t (all in one frame); returns new local rotations for a and b. */
export function twoBoneIk(
  a: Arr, b: Arr, c: Arr, t: Arr,
  aWorld: Arr, bWorld: Arr, aLocal: Arr, bLocal: Arr,
  outA: Arr, outB: Arr,
  pole?: Arr,
): void {
  const sub = (p: Arr, q: Arr) => [p[0] - q[0], p[1] - q[1], p[2] - q[2]];
  const len = (v: number[]) => Math.hypot(v[0], v[1], v[2]);
  const nrm = (v: number[]) => { const l = len(v) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
  const dot = (p: number[], q: number[]) => p[0] * q[0] + p[1] * q[1] + p[2] * q[2];
  const cross = (p: number[], q: number[]) => [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]];
  const acos = (x: number) => Math.acos(Math.max(-1, Math.min(1, x)));
  const ab = sub(b, a), cb = sub(b, c), ca = sub(c, a), ta = sub(t, a);
  const lab = len(ab), lcb = len(cb), eps = 1e-5;
  const lat = Math.max(eps, Math.min(len(ta), lab + lcb - eps));
  const acab0 = acos(dot(nrm(ca), nrm(ab)));
  const babc0 = acos(dot(nrm(sub(a, b)), nrm(sub(c, b))));
  const acat0 = acos(dot(nrm(ca), nrm(ta)));
  const acab1 = acos((lcb * lcb - lab * lab - lat * lat) / (-2 * lab * lat));
  const babc1 = acos((lat * lat - lab * lab - lcb * lcb) / (-2 * lab * lcb));
  // The leg's bend axis; a straight leg has none, so the pole (the knee's forward) gives it.
  let axis0 = cross(ca, ab);
  if (len(axis0) < 1e-6 * lab * lab && pole) axis0 = cross(ca, [pole[0], pole[1], pole[2]]);
  axis0 = nrm(axis0);
  let axis1 = cross(ca, ta);
  const turn = len(axis1) > 1e-9;
  axis1 = nrm(axis1);
  const la = [0, 0, 0], lb = [0, 0, 0], l1 = [0, 0, 0];
  qInvRotate(aWorld, 0, axis0, 0, la, 0);
  qInvRotate(bWorld, 0, axis0, 0, lb, 0);
  qInvRotate(aWorld, 0, axis1, 0, l1, 0);
  const r0 = [0, 0, 0, 1], r1 = [0, 0, 0, 1], r2 = [0, 0, 0, 1];
  qAxisAngle(la[0], la[1], la[2], acab1 - acab0, r0, 0);
  qAxisAngle(lb[0], lb[1], lb[2], babc1 - babc0, r1, 0);
  if (turn) qAxisAngle(l1[0], l1[1], l1[2], acat0, r2, 0);
  const r20 = [0, 0, 0, 1];
  qMul(r2, 0, r0, 0, r20, 0);
  qMul(aLocal, 0, r20, 0, outA, 0);
  qMul(bLocal, 0, r1, 0, outB, 0);
}

export class FootLock {
  readonly skeleton: Skeleton;
  private readonly legs: LegState[];
  private readonly options: Required<Omit<FootLockOptions, 'ground' | 'unlockAcross'>> & { ground?: FootLockOptions['ground']; unlockAcross?: number };
  private readonly wr: Float64Array;
  private readonly wp: Float64Array;
  /** How far the hips are lowered so legs reach feet on lower ground, and its rate. */
  private drop = 0;
  private dropVelocity = 0;
  private readonly targets: Float64Array;
  private readonly anim = new Float64Array(3);
  private readonly v = new Float64Array(3);
  private readonly q = new Float64Array(24);

  constructor(skeleton: Skeleton, legs: readonly Leg[], options: FootLockOptions = {}) {
    this.skeleton = skeleton;
    this.options = { unlockRadius: 0.2, halflife: 0.1, maxDrop: Infinity, ...options };
    const length = (b: number) => Math.hypot(skeleton.offsets[b * 3], skeleton.offsets[b * 3 + 1], skeleton.offsets[b * 3 + 2]);
    this.legs = legs.map((l) => {
      const hip = boneIndex(skeleton, l.hip), knee = boneIndex(skeleton, l.knee), foot = boneIndex(skeleton, l.foot);
      if (skeleton.parents[knee] !== hip || skeleton.parents[foot] !== knee) throw new Error(`footlock: ${l.hip} → ${l.knee} → ${l.foot} is not a chain`);
      return {
        hip, knee, foot, reach: 0.995 * (length(knee) + length(foot)),
        locked: false, lock: new Float64Array(3), last: new Float64Array(3), hasLast: false,
        offset: new Float64Array(3), offsetVelocity: new Float64Array(3),
      };
    });
    const n = skeleton.parents.length;
    this.wr = new Float64Array(n * 4);
    this.wp = new Float64Array(n * 3);
    this.targets = new Float64Array(legs.length * 3);
  }

  /** Lets every foot go at once (a body put somewhere new). */
  reset(): void {
    for (const l of this.legs) { l.locked = false; l.hasLast = false; l.offset.fill(0); l.offsetVelocity.fill(0); }
    this.drop = 0; this.dropVelocity = 0;
  }

  /** Whether leg k's foot is held. */
  locked(k: number): boolean { return this.legs[k].locked; }

  /** How far the hips are lowered now (m). */
  lowered(): number { return this.drop; }

  /** Where leg k's foot was put in the world by the last `apply`. */
  footAt(k: number, out: number[] = [0, 0, 0]): number[] {
    const l = this.legs[k];
    out[0] = l.last[0]; out[1] = l.last[1]; out[2] = l.last[2];
    return out;
  }

  /**
   * Adjusts `pose` (relative to `place`) in place so planted feet stay put. `planted[k]` says whether the data has
   * leg k's foot on the ground now (`MotionMatcher.planted`). A planted foot is held where it came down on the
   * ground; it may still lift its heel (its height follows the animation over the ground). Hips are lowered, smoothly,
   * as far as a leg needs to reach its foot.
   */
  apply(pose: Pose, place: Placement, planted: readonly boolean[], dt: number): void {
    const { skeleton, wr, wp, options, anim, targets, v } = this;
    forward(skeleton, pose.rotations, 0, pose.root, 0, wr, wp);
    const c = Math.cos(place.yaw), s = Math.sin(place.yaw);
    let need = 0;
    this.legs.forEach((l, k) => {
      const f = l.foot * 3;
      anim[0] = place.x + c * wp[f] + s * wp[f + 2]; anim[1] = place.y + wp[f + 1]; anim[2] = place.z - s * wp[f] + c * wp[f + 2];
      const floor = (x: number, z: number) => (options.ground ? options.ground(x, z) : place.y);
      anim[1] = floor(anim[0], anim[2]) + wp[f + 1];
      const down = planted[k];
      if (down && !l.locked) {
        l.locked = true;
        l.lock.set(l.hasLast ? l.last : anim);
      }
      // (Across: along the body's right, x in its frame.)
      const ox = l.lock[0] - anim[0], oz = l.lock[2] - anim[2], across = Math.abs(c * ox - s * oz);
      if (l.locked && (!down || Math.hypot(ox, oz) > options.unlockRadius || across > (options.unlockAcross ?? options.unlockRadius))) {
        l.locked = false;
        // Let go from where the foot is now, the gap fading out.
        for (let i = 0; i < 3; i++) { l.offset[i] = l.last[i] - anim[i]; l.offsetVelocity[i] = 0; }
      }
      const t = targets.subarray(k * 3, k * 3 + 3);
      // How far the hips must come down for this leg to reach t (body frame); and t into the body's frame.
      const lower = () => {
        const dx = t[0] - place.x, dz = t[2] - place.z;
        t[0] = c * dx - s * dz; t[1] -= place.y; t[2] = s * dx + c * dz;
        const h = l.hip * 3, hx = t[0] - wp[h], hz = t[2] - wp[h + 2], across = hx * hx + hz * hz;
        return across < l.reach * l.reach ? wp[h + 1] - t[1] - Math.sqrt(l.reach * l.reach - across) : 0;
      };
      let legNeed = 0;
      if (l.locked) {
        t[0] = l.lock[0]; t[1] = floor(l.lock[0], l.lock[2]) + wp[f + 1]; t[2] = l.lock[2];
        for (let i = 0; i < 3; i++) { l.offset[i] = t[i] - anim[i]; l.offsetVelocity[i] = 0; }
        l.last.set(t);
        legNeed = lower();
        // Held, it would pull the hips down too far: let go from where it is.
        if (legNeed > options.maxDrop) { l.locked = false; l.offsetVelocity.fill(0); }
      }
      if (!l.locked) {
        for (let i = 0; i < 3; i++) { decaySpring(l.offset, l.offsetVelocity, i, options.halflife, dt); t[i] = anim[i] + l.offset[i]; }
        l.last.set(t);
        // (A foot let go is in the air, coming back to the motion's step: the hips are not lowered for it.)
        lower(); legNeed = 0;
      }
      l.hasLast = true;
      need = Math.max(need, legNeed);
    });
    // Lower the hips (quickly down, gently back up).
    const goal = Math.max(0, need);
    if (goal > this.drop) { this.drop = goal; this.dropVelocity = 0; }
    else [this.drop, this.dropVelocity] = springTo(this.drop, this.dropVelocity, goal, 0.15, dt);
    if (this.drop > 1e-6) {
      const r = skeleton.root, p = skeleton.parents[r];
      v[0] = 0; v[1] = -this.drop; v[2] = 0;
      if (p >= 0) qInvRotate(wr, p * 4, v, 0, v, 0);
      pose.root[0] += v[0]; pose.root[1] += v[1]; pose.root[2] += v[2];
      forward(skeleton, pose.rotations, 0, pose.root, 0, wr, wp);
    }
    this.legs.forEach((l, k) => this.reach(pose, l, targets.subarray(k * 3, k * 3 + 3)));
  }

  private reach(pose: Pose, l: LegState, t: Float64Array): void {
    const { wr, wp, skeleton, q } = this;
    const footWorld = q.subarray(0, 4), newHip = q.subarray(4, 8), newKnee = q.subarray(8, 12);
    const hipWorld = q.subarray(12, 16), kneeWorld = q.subarray(16, 20), footLocal = q.subarray(20, 24);
    footWorld.set(wr.subarray(l.foot * 4, l.foot * 4 + 4));
    twoBoneIk(
      wp.subarray(l.hip * 3, l.hip * 3 + 3), wp.subarray(l.knee * 3, l.knee * 3 + 3), wp.subarray(l.foot * 3, l.foot * 3 + 3), t,
      wr.subarray(l.hip * 4, l.hip * 4 + 4), wr.subarray(l.knee * 4, l.knee * 4 + 4),
      pose.rotations.subarray(l.hip * 4, l.hip * 4 + 4), pose.rotations.subarray(l.knee * 4, l.knee * 4 + 4),
      newHip, newKnee, POLE,
    );
    // The foot keeps its turn in the world: its local rotation under the knee's new one.
    const p = skeleton.parents[l.hip];
    if (p >= 0) qMul(wr, p * 4, newHip, 0, hipWorld, 0); else hipWorld.set(newHip);
    qMul(hipWorld, 0, newKnee, 0, kneeWorld, 0);
    qInvMul(kneeWorld, 0, footWorld, 0, footLocal, 0);
    pose.rotations.set(newHip, l.hip * 4);
    pose.rotations.set(newKnee, l.knee * 4);
    pose.rotations.set(footLocal, l.foot * 4);
  }
}

/** The knee's forward for a straight leg, in the body's frame. */
const POLE = [0, 0, 1];
