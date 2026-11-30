/**
 * Inertialization (Bollo, "Inertialization: High-Performance Animation Transitions in Gears of War", GDC 2018, in
 * Holden's spring form): at a jump from one frame to another, the difference between the pose that was showing and
 * the new one becomes an offset, with its velocity, and decays to nothing on a critically damped spring. The body
 * never snaps and never blends two motions: it plays the new one at once, carrying the old one's momentum out.
 */

import { decaySpring } from './spring';
import { type Arr, qFromScaledAxis, qMul, qMulInv, qToScaledAxis } from './quat';

/** The channels a transition carries: the pose's rotations and root position, and the body's travel and turn. */
export interface MotionState {
  rotations: Float32Array;
  /** Rotations' angular velocities (scaled axis per bone, rad/s). */
  angular: Float32Array;
  root: Float32Array;
  rootVelocity: Float32Array;
  /** Travel of the place on the ground in its own frame (3). */
  travel: Float32Array;
  turn: number;
}

export class Inertializer {
  readonly bones: number;
  /** Rotation offsets as scaled axes, and their velocities (bones × 3). */
  readonly rotOffset: Float64Array;
  readonly rotVelocity: Float64Array;
  readonly rootOffset = new Float64Array(3);
  readonly rootVelocity = new Float64Array(3);
  /** Offsets on the travel (3) and turn (1). */
  readonly travelOffset = new Float64Array(4);
  readonly travelVelocity = new Float64Array(4);
  private readonly q = new Float64Array(8);

  constructor(bones: number) {
    this.bones = bones;
    this.rotOffset = new Float64Array(bones * 3);
    this.rotVelocity = new Float64Array(bones * 3);
  }

  /** Forgets any transition in flight (a body put somewhere new). */
  reset(): void {
    this.rotOffset.fill(0); this.rotVelocity.fill(0);
    this.rootOffset.fill(0); this.rootVelocity.fill(0);
    this.travelOffset.fill(0); this.travelVelocity.fill(0);
  }

  /**
   * A jump from `src` (the motion that was playing, before offsets) to `dst`: the offsets become whatever makes
   * src plus the old offsets equal dst plus the new ones, in value and velocity.
   */
  transition(src: MotionState, dst: MotionState): void {
    const q = this.q;
    for (let i = 0; i < this.bones; i++) {
      // new offset = (old offset * src) * inverse(dst)
      qFromScaledAxis(this.rotOffset, i * 3, q, 0);
      qMul(q, 0, src.rotations, i * 4, q, 4);
      qMulInv(q, 4, dst.rotations, i * 4, q, 0);
      qToScaledAxis(q, 0, this.rotOffset, i * 3);
      for (let k = 0; k < 3; k++) this.rotVelocity[i * 3 + k] += src.angular[i * 3 + k] - dst.angular[i * 3 + k];
    }
    for (let k = 0; k < 3; k++) {
      this.rootOffset[k] += src.root[k] - dst.root[k];
      this.rootVelocity[k] += src.rootVelocity[k] - dst.rootVelocity[k];
      this.travelOffset[k] += src.travel[k] - dst.travel[k];
    }
    // Travel's velocity is not tracked per frame; its offset starts at rest and decays.
    this.travelOffset[3] += src.turn - dst.turn;
  }

  /** Decays the offsets by dt (s), halving them about every `halflife` seconds. */
  update(halflife: number, dt: number): void {
    for (let i = 0; i < this.bones * 3; i++) decaySpring(this.rotOffset, this.rotVelocity, i, halflife, dt);
    for (let k = 0; k < 3; k++) decaySpring(this.rootOffset, this.rootVelocity, k, halflife, dt);
    for (let k = 0; k < 4; k++) decaySpring(this.travelOffset, this.travelVelocity, k, halflife, dt);
  }

  /** The pose shown: offsets put onto the playing pose (`rotations`, `root`), into `outRot`, `outRoot`. */
  apply(rotations: Arr, root: Arr, outRot: Arr, outRoot: Arr): void {
    const q = this.q;
    for (let i = 0; i < this.bones; i++) {
      qFromScaledAxis(this.rotOffset, i * 3, q, 0);
      qMul(q, 0, rotations, i * 4, outRot, i * 4);
    }
    for (let k = 0; k < 3; k++) outRoot[k] = root[k] + this.rootOffset[k];
  }

  /** The largest rotation offset left (radians): 0 once a transition has faded. */
  remaining(): number {
    let m = 0;
    for (let i = 0; i < this.bones; i++) m = Math.max(m, Math.hypot(this.rotOffset[i * 3], this.rotOffset[i * 3 + 1], this.rotOffset[i * 3 + 2]));
    return m;
  }
}
