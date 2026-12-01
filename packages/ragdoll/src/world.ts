/**
 * The bodies and joints of a physics world, as flat arrays: the same numbers go to the CPU solver (`./cpu`) and to
 * the GPU one (`./gpu`), so either steps it. Every body is a capsule (its axis the body's local y), every joint a
 * ball joint with a twist and two swing ranges and a motor that pulls it towards a target turn.
 *
 * Joints are coloured: no two joints of one colour share a body, so a colour's joints can be solved all at once
 * (the GPU, one thread each) or one after another (the CPU) with the same result. The solver works colour by
 * colour, then the bodies' own constraints (pins and the ground), each body on its own.
 */

/** Per body, the state: position, turn (x y z w), velocity, spin, and the position and turn at the substep's start. */
export const STATE = 24;
export const S_X = 0, S_Q = 3, S_V = 7, S_W = 10, S_PX = 13, S_PQ = 16;

/** Per body, what it is: 1/mass, 1/inertia about its own axes (x y z), capsule radius and half length (along y), damping of its velocity and spin (1/s). */
export const PROPS = 8;
export const P_INVM = 0, P_INVI = 1, P_R = 4, P_H = 5, P_LDAMP = 6, P_ADAMP = 7;

/**
 * Per body, a pin: drawn towards a point and a turn in the world, softly (compliance; < 0 is off). The point on the
 * body that is drawn is given in its own frame.
 */
export const PIN = 16;
export const N_X = 0, N_Q = 3, N_PC = 7, N_QC = 8, N_LOCAL = 9;

/** Per body, the ground under it: a plane n·x = d (nx ny nz d). A body never goes below it. */
export const GROUND = 4;

/**
 * Per joint: where it sits on each body (in their frames), each body's joint frame (its twist axis is the frame's
 * x), the twist range, the two swing ranges (about the frame's y and z), the motor's target turn of B's frame in A's,
 * the motor's compliance (< 0: off), the limits' compliance (0: hard), and the joint's damping of the
 * two bodies' turning against each other (1/s).
 */
export const JOINT = 28;
export const J_AA = 0, J_AB = 3, J_FA = 6, J_FB = 10, J_TW = 14, J_SY = 16, J_SZ = 18, J_MQ = 20, J_MC = 24, J_LC = 25, J_DAMP = 26;

/** Compliance that means off. */
export const OFF = -1;

/** Gravity, m/s². */
export const GRAVITY = -9.81;
/** No substep is longer than this (s): 12 to a 60 Hz frame. */
export const MAX_SUBSTEP = 1 / 720;
/** How many substeps a step of `dt` takes (the CPU and GPU take the same). */
export function substepsFor(dt: number): number {
  return Math.max(1, Math.min(24, Math.ceil(dt / MAX_SUBSTEP - 1e-9)));
}

/** Friction with the ground: static (a contact holds while it slides less than this times its depth) and dynamic. */
export const STATIC_FRICTION = 0.9, DYNAMIC_FRICTION = 0.6;

export interface JointSpec {
  readonly a: number;
  readonly b: number;
  /** Where the joint is on A and on B, in their frames. */
  readonly onA: readonly [number, number, number];
  readonly onB: readonly [number, number, number];
  /** Each body's joint frame (x y z w): its x is the twist axis. */
  readonly frameA: readonly [number, number, number, number];
  readonly frameB: readonly [number, number, number, number];
  readonly twist: readonly [number, number];
  readonly swingY: readonly [number, number];
  readonly swingZ: readonly [number, number];
}

export interface BodySpec {
  readonly mass: number;
  readonly radius: number;
  /** Half the length of the capsule's straight part, along its local y. */
  readonly half: number;
  readonly at?: readonly [number, number, number];
  readonly q?: readonly [number, number, number, number];
  readonly damping?: number;
  readonly spinDamping?: number;
}

/** A capsule's inverse inertia about its own axes (y the long one), as a cylinder with half-sphere ends. */
/** The least turning inertia about a capsule's length, as a share of that across it. */
const MIN_ALONG = 0.25;

export function capsuleInvInertia(mass: number, r: number, half: number): [number, number, number] {
  const len = 2 * half + r;
  const across = (mass * (3 * r * r + len * len)) / 12;
  // (Thin limbs' turn about their length raised to a share of the rest: nearly nothing to turn makes the joints'
  // angular corrections spin them, the solver's usual remedy.)
  const along = Math.max(0.5 * mass * r * r, MIN_ALONG * across);
  return [1 / across, 1 / along, 1 / across];
}

export class World {
  bodies = 0;
  joints = 0;
  state: Float32Array;
  props: Float32Array;
  pins: Float32Array;
  ground: Float32Array;
  joint: Float32Array;
  /** Each joint's two bodies (a, b). */
  pair: Int32Array;
  /** Joints in colour order: `order[colourStart[c] .. colourStart[c+1]]` are colour c's joints. */
  order: Int32Array = new Int32Array(0);
  colourStart: number[] = [0];
  /** The state was set from outside (a body placed, struck): a GPU copy takes it up again. */
  stateChanged = true;
  private coloured = false;

  constructor(private capBodies = 16, private capJoints = 16) {
    this.state = new Float32Array(capBodies * STATE);
    this.props = new Float32Array(capBodies * PROPS);
    this.pins = new Float32Array(capBodies * PIN);
    this.ground = new Float32Array(capBodies * GROUND);
    this.joint = new Float32Array(capJoints * JOINT);
    this.pair = new Int32Array(capJoints * 2);
  }

  addBody(s: BodySpec): number {
    if (this.bodies === this.capBodies) this.growBodies();
    const i = this.bodies++;
    const ii = s.mass > 0 ? capsuleInvInertia(s.mass, s.radius, s.half) : [0, 0, 0];
    const p = this.props, o = i * PROPS;
    p[o + P_INVM] = s.mass > 0 ? 1 / s.mass : 0;
    p[o + P_INVI] = ii[0]; p[o + P_INVI + 1] = ii[1]; p[o + P_INVI + 2] = ii[2];
    p[o + P_R] = s.radius; p[o + P_H] = s.half;
    p[o + P_LDAMP] = s.damping ?? 0.1; p[o + P_ADAMP] = s.spinDamping ?? 1;
    this.place(i, s.at ?? [0, 0, 0], s.q ?? [0, 0, 0, 1]);
    this.pins[i * PIN + N_PC] = OFF; this.pins[i * PIN + N_QC] = OFF;
    this.pins[i * PIN + N_Q + 3] = 1;
    // No ground until one is given: far below.
    this.ground[i * GROUND + 1] = 1; this.ground[i * GROUND + 3] = -1e6;
    return i;
  }

  addJoint(s: JointSpec): number {
    if (this.joints === this.capJoints) this.growJoints();
    const j = this.joints++;
    this.pair[j * 2] = s.a; this.pair[j * 2 + 1] = s.b;
    const f = this.joint, o = j * JOINT;
    f.set(s.onA, o + J_AA); f.set(s.onB, o + J_AB);
    f.set(s.frameA, o + J_FA); f.set(s.frameB, o + J_FB);
    f.set(s.twist, o + J_TW); f.set(s.swingY, o + J_SY); f.set(s.swingZ, o + J_SZ);
    f[o + J_MQ + 3] = 1; f[o + J_MC] = OFF; f[o + J_LC] = 0;
    this.coloured = false;
    return j;
  }

  /** Puts a body at `at`, turned `q`, at rest. */
  place(i: number, at: readonly number[], q: readonly number[], v: readonly number[] = [0, 0, 0], w: readonly number[] = [0, 0, 0]): void {
    const s = this.state, o = i * STATE;
    for (let k = 0; k < 3; k++) { s[o + S_X + k] = at[k]; s[o + S_PX + k] = at[k]; s[o + S_V + k] = v[k]; s[o + S_W + k] = w[k]; }
    for (let k = 0; k < 4; k++) { s[o + S_Q + k] = q[k]; s[o + S_PQ + k] = q[k]; }
    this.stateChanged = true;
  }

  /** A push (N·s) on body `i` at world point `p`: its velocity and spin change at once. */
  push(i: number, impulse: readonly number[], p: readonly number[]): void {
    const s = this.state, o = i * STATE, pr = this.props, po = i * PROPS;
    const im = pr[po + P_INVM];
    for (let k = 0; k < 3; k++) s[o + S_V + k] += impulse[k] * im;
    const r = [p[0] - s[o], p[1] - s[o + 1], p[2] - s[o + 2]];
    const t = cross(r, impulse);
    const dw = invInertiaTimes(s, o, pr, po, t);
    for (let k = 0; k < 3; k++) s[o + S_W + k] += dw[k];
    this.stateChanged = true;
  }

  /** Sets body `i`'s pin (compliance < 0 turns that part off). */
  pin(i: number, at: readonly number[] | null, q: readonly number[] | null, posCompliance: number, turnCompliance: number, local: readonly number[] = [0, 0, 0]): void {
    const p = this.pins, o = i * PIN;
    if (at) { p[o] = at[0]; p[o + 1] = at[1]; p[o + 2] = at[2]; }
    if (q) { p[o + 3] = q[0]; p[o + 4] = q[1]; p[o + 5] = q[2]; p[o + 6] = q[3]; }
    p[o + N_PC] = at ? posCompliance : OFF;
    p[o + N_QC] = q ? turnCompliance : OFF;
    p[o + N_LOCAL] = local[0]; p[o + N_LOCAL + 1] = local[1]; p[o + N_LOCAL + 2] = local[2];
  }

  /** The ground under body `i`: the plane through `at` facing `n` (unit). */
  groundAt(i: number, at: readonly number[], n: readonly number[] = [0, 1, 0]): void {
    const g = this.ground, o = i * GROUND;
    g[o] = n[0]; g[o + 1] = n[1]; g[o + 2] = n[2];
    g[o + 3] = n[0] * at[0] + n[1] * at[1] + n[2] * at[2];
  }

  /** Joint `j`'s motor: drive B's joint frame to turn `q` in A's, with this compliance (< 0: off). */
  motor(j: number, q: readonly number[] | null, compliance: number): void {
    const f = this.joint, o = j * JOINT;
    if (q) { f[o + J_MQ] = q[0]; f[o + J_MQ + 1] = q[1]; f[o + J_MQ + 2] = q[2]; f[o + J_MQ + 3] = q[3]; }
    f[o + J_MC] = q ? compliance : OFF;
  }

  /** Puts the joints in colour order (done by the solvers before a step after joints were added). */
  colour(): void {
    if (this.coloured) return;
    const colourOf = new Int32Array(this.joints).fill(-1);
    const used: Set<number>[] = Array.from({ length: this.bodies }, () => new Set<number>());
    let colours = 0;
    for (let j = 0; j < this.joints; j++) {
      const a = this.pair[j * 2], b = this.pair[j * 2 + 1];
      let c = 0;
      while (used[a].has(c) || used[b].has(c)) c++;
      colourOf[j] = c; used[a].add(c); used[b].add(c);
      colours = Math.max(colours, c + 1);
    }
    this.order = new Int32Array(this.joints);
    this.colourStart = [0];
    let n = 0;
    for (let c = 0; c < colours; c++) {
      for (let j = 0; j < this.joints; j++) if (colourOf[j] === c) this.order[n++] = j;
      this.colourStart.push(n);
    }
    this.coloured = true;
  }

  private growBodies(): void {
    this.capBodies *= 2;
    this.state = grow(this.state, this.capBodies * STATE);
    this.props = grow(this.props, this.capBodies * PROPS);
    this.pins = grow(this.pins, this.capBodies * PIN);
    this.ground = grow(this.ground, this.capBodies * GROUND);
  }

  private growJoints(): void {
    this.capJoints *= 2;
    this.joint = grow(this.joint, this.capJoints * JOINT);
    const p = new Int32Array(this.capJoints * 2);
    p.set(this.pair);
    this.pair = p;
  }
}

function grow(a: Float32Array, n: number): Float32Array {
  const b = new Float32Array(n);
  b.set(a);
  return b;
}

function cross(a: readonly number[], b: readonly number[]): number[] {
  return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
}

/** I⁻¹ t for body at state offset `o`: t into the body's frame, scaled, and back. */
function invInertiaTimes(s: Float32Array, o: number, pr: Float32Array, po: number, t: readonly number[]): number[] {
  const qx = s[o + S_Q], qy = s[o + S_Q + 1], qz = s[o + S_Q + 2], qw = s[o + S_Q + 3];
  const l = rotate(-qx, -qy, -qz, qw, t[0], t[1], t[2]);
  return rotate(qx, qy, qz, qw, l[0] * pr[po + P_INVI], l[1] * pr[po + P_INVI + 1], l[2] * pr[po + P_INVI + 2]);
}

/** v turned by unit quaternion q. */
export function rotate(qx: number, qy: number, qz: number, qw: number, vx: number, vy: number, vz: number): [number, number, number] {
  const tx = 2 * (qy * vz - qz * vy), ty = 2 * (qz * vx - qx * vz), tz = 2 * (qx * vy - qy * vx);
  return [vx + qw * tx + (qy * tz - qz * ty), vy + qw * ty + (qz * tx - qx * tz), vz + qw * tz + (qx * ty - qy * tx)];
}
