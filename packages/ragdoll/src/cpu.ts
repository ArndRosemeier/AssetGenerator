/**
 * The CPU solver: XPBD for rigid bodies (Müller et al. 2020, "Detailed Rigid Body Simulation with Extended Position
 * Based Dynamics"), small steps with one pass each (Macklin et al. 2019, "Small Steps in Physics Simulation").
 *
 * Each substep: integrate (gravity, then positions and turns from velocities), the joints colour by colour (motor,
 * limits, then the joint held together), each body's own constraints (pins, the ground with friction), and the
 * velocities taken back from what moved. `./gpu` does the same steps in the same order in WGSL: keep the two alike.
 * Numbers are worked in doubles and stored as floats, as the GPU stores them.
 */
import {
  GRAVITY, GROUND, J_AA, J_AB, J_FA, J_FB, J_DAMP, J_LC, J_MC, J_MQ, J_SY, J_SZ, J_TW, JOINT, N_LOCAL, N_PC, N_QC, PIN,
  P_ADAMP, P_H, P_INVI, P_INVM, P_LDAMP, P_R, PROPS, S_PQ, S_PX, S_Q, S_V, S_W, STATE, STATIC_FRICTION, DYNAMIC_FRICTION,
  World, substepsFor,
} from './world';

/** A solver steps a world by `dt` seconds. The CPU one is done when it returns; the GPU one when its promise is. */
export interface Solver {
  step(world: World, dt: number): void | Promise<void>;
}

/** Fastest a body may move (m/s) and spin (rad/s): a guard against a blow that would tear the body apart. */
export const MAX_SPEED = 25, MAX_SPIN = 50;

export function cpuSolver(): Solver {
  return { step: stepCpu };
}

export function stepCpu(w: World, dt: number): void {
  if (dt <= 0) return;
  w.colour();
  const n = substepsFor(dt), h = dt / n;
  for (let s = 0; s < n; s++) {
    for (let i = 0; i < w.bodies; i++) integrate(w, i, h);
    for (let c = 0; c + 1 < w.colourStart.length; c++) {
      for (let k = w.colourStart[c]; k < w.colourStart[c + 1]; k++) solveJoint(w, w.order[k], h);
    }
    for (let i = 0; i < w.bodies; i++) solveBody(w, i, h);
    for (let i = 0; i < w.bodies; i++) velocities(w, i, h);
    for (let c = 0; c + 1 < w.colourStart.length; c++) {
      for (let k = w.colourStart[c]; k < w.colourStart[c + 1]; k++) dampJoint(w, w.order[k], h);
    }
  }
  w.stateChanged = false;
}

// --- small vector helpers on plain numbers (doubles) -----------------------------------------------------------

type V3 = [number, number, number];
type Q = [number, number, number, number];

function rot(q: Q, v: V3): V3 {
  const [qx, qy, qz, qw] = q;
  const tx = 2 * (qy * v[2] - qz * v[1]), ty = 2 * (qz * v[0] - qx * v[2]), tz = 2 * (qx * v[1] - qy * v[0]);
  return [v[0] + qw * tx + (qy * tz - qz * ty), v[1] + qw * ty + (qz * tx - qx * tz), v[2] + qw * tz + (qx * ty - qy * tx)];
}
const conj = (q: Q): Q => [-q[0], -q[1], -q[2], q[3]];
function mul(a: Q, b: Q): Q {
  return [
    a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
    a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
    a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
  ];
}
function norm(q: Q): Q {
  const l = Math.hypot(q[0], q[1], q[2], q[3]) || 1;
  return [q[0] / l, q[1] / l, q[2] / l, q[3] / l];
}
const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a: V3, b: V3): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
/** The rotation vector (axis × angle, angle in [0, π]) of unit quaternion q. */
function rotVec(q: Q): V3 {
  const s = q[3] < 0 ? -1 : 1;
  const x = q[0] * s, y = q[1] * s, z = q[2] * s, w = q[3] * s;
  const l = Math.hypot(x, y, z);
  if (l < 1e-9) return [2 * x, 2 * y, 2 * z];
  const a = 2 * Math.atan2(l, w) / l;
  return [x * a, y * a, z * a];
}
/** The unit quaternion of rotation vector v. */
function fromVec(v: V3): Q {
  const a = Math.hypot(v[0], v[1], v[2]);
  if (a < 1e-9) return [v[0] / 2, v[1] / 2, v[2] / 2, 1];
  const s = Math.sin(a / 2) / a;
  return [v[0] * s, v[1] * s, v[2] * s, Math.cos(a / 2)];
}

// --- body access -------------------------------------------------------------------------------------------------

const X = (w: World, i: number): V3 => { const o = i * STATE + 0; return [w.state[o], w.state[o + 1], w.state[o + 2]]; };
const Qof = (w: World, i: number): Q => { const o = i * STATE + S_Q; return [w.state[o], w.state[o + 1], w.state[o + 2], w.state[o + 3]]; };
function setX(w: World, i: number, x: V3): void { const o = i * STATE; w.state[o] = x[0]; w.state[o + 1] = x[1]; w.state[o + 2] = x[2]; }
function setQ(w: World, i: number, q: Q): void { const o = i * STATE + S_Q; w.state[o] = q[0]; w.state[o + 1] = q[1]; w.state[o + 2] = q[2]; w.state[o + 3] = q[3]; }

/** I⁻¹ v in the world, for body i turned q. */
function invI(w: World, i: number, q: Q, v: V3): V3 {
  const p = i * PROPS + P_INVI, l = rot(conj(q), v);
  return rot(q, [l[0] * w.props[p], l[1] * w.props[p + 1], l[2] * w.props[p + 2]]);
}

/** The generalized inverse mass of body i for a push along n at r (from its centre); 0 for a fixed body. */
function wPos(w: World, i: number, q: Q, r: V3, n: V3): number {
  const rn = cross(r, n);
  return w.props[i * PROPS + P_INVM] + dot(rn, invI(w, i, q, rn));
}

/** Pushes body i by p at r: moved and turned. */
function pushPos(w: World, i: number, p: V3, r: V3, sign: number): void {
  const im = w.props[i * PROPS + P_INVM];
  if (im === 0) return;
  const x = X(w, i), q = Qof(w, i);
  setX(w, i, [x[0] + sign * p[0] * im, x[1] + sign * p[1] * im, x[2] + sign * p[2] * im]);
  const o = invI(w, i, q, cross(r, p));
  turnBy(w, i, q, [sign * o[0], sign * o[1], sign * o[2]]);
}

/** Turns body i (now q) by small rotation vector o: q += ½ [o, 0] q. */
function turnBy(w: World, i: number, q: Q, o: V3): void {
  const d = mul([o[0], o[1], o[2], 0], q);
  setQ(w, i, norm([q[0] + 0.5 * d[0], q[1] + 0.5 * d[1], q[2] + 0.5 * d[2], q[3] + 0.5 * d[3]]));
}

/** Turns body i about n by the push λ (angular): rotated by I⁻¹ λn. */
function pushTurn(w: World, i: number, n: V3, lambda: number): void {
  if (w.props[i * PROPS + P_INVM] === 0) return;
  const q = Qof(w, i), o = invI(w, i, q, [n[0] * lambda, n[1] * lambda, n[2] * lambda]);
  turnBy(w, i, q, o);
}

// --- the steps ---------------------------------------------------------------------------------------------------

function integrate(w: World, i: number, h: number): void {
  const s = w.state, o = i * STATE;
  for (let k = 0; k < 3; k++) s[o + S_PX + k] = s[o + k];
  for (let k = 0; k < 4; k++) s[o + S_PQ + k] = s[o + S_Q + k];
  if (w.props[i * PROPS + P_INVM] === 0) return;
  s[o + S_V + 1] += GRAVITY * h;
  const v: V3 = [s[o + S_V], s[o + S_V + 1], s[o + S_V + 2]];
  const om: V3 = [s[o + S_W], s[o + S_W + 1], s[o + S_W + 2]];
  setX(w, i, [s[o] + h * v[0], s[o + 1] + h * v[1], s[o + 2] + h * v[2]]);
  turnBy(w, i, Qof(w, i), [om[0] * h, om[1] * h, om[2] * h]);
}

/**
 * Turns A and B so that B's joint frame comes `target` in A's (B's frame times target⁻¹... at its goal):
 * the error is the world rotation from where B's frame is to where it should be, shared by their inertia.
 */
function turnToward(w: World, a: number, b: number, fa: Q, fb: Q, target: Q, compliance: number, h: number): void {
  const qa = mul(Qof(w, a), fa), qb = mul(Qof(w, b), fb);
  const want = mul(qa, target);
  const err = rotVec(mul(want, conj(qb)));
  const ang = Math.hypot(err[0], err[1], err[2]);
  if (ang < 1e-7) return;
  const n: V3 = [err[0] / ang, err[1] / ang, err[2] / ang];
  const wa = dot(n, invI(w, a, Qof(w, a), n)) * (w.props[a * PROPS + P_INVM] === 0 ? 0 : 1);
  const wb = dot(n, invI(w, b, Qof(w, b), n)) * (w.props[b * PROPS + P_INVM] === 0 ? 0 : 1);
  const denom = wa + wb + compliance / (h * h);
  if (denom < 1e-12) return;
  const lambda = ang / denom;
  pushTurn(w, a, n, -lambda);
  pushTurn(w, b, n, lambda);
}

const clamp = (x: number, lo: number, hi: number) => (x < lo ? lo : x > hi ? hi : x);

export function solveJoint(w: World, j: number, h: number): void {
  const f = w.joint, o = j * JOINT;
  const a = w.pair[j * 2], b = w.pair[j * 2 + 1];
  const fa: Q = [f[o + J_FA], f[o + J_FA + 1], f[o + J_FA + 2], f[o + J_FA + 3]];
  const fb: Q = [f[o + J_FB], f[o + J_FB + 1], f[o + J_FB + 2], f[o + J_FB + 3]];
  // The motor: towards the target turn, softly.
  const mc = f[o + J_MC];
  if (mc >= 0) turnToward(w, a, b, fa, fb, [f[o + J_MQ], f[o + J_MQ + 1], f[o + J_MQ + 2], f[o + J_MQ + 3]], mc, h);
  // The limits: B's turn in A's frame split into a twist about x and a swing, each clamped to its ranges.
  const rel = mul(conj(mul(Qof(w, a), fa)), mul(Qof(w, b), fb));
  let tw: Q = [rel[0], 0, 0, rel[3]];
  const tl = Math.hypot(tw[0], tw[3]);
  tw = tl < 1e-9 ? [0, 0, 0, 1] : [tw[0] / tl, 0, 0, tw[3] / tl];
  if (tw[3] < 0) tw = [-tw[0], 0, 0, -tw[3]];
  const twist = 2 * Math.atan2(tw[0], tw[3]);
  const sv = rotVec(mul(rel, conj(tw)));
  const t2 = clamp(twist, f[o + J_TW], f[o + J_TW + 1]);
  const sy = clamp(sv[1], f[o + J_SY], f[o + J_SY + 1]);
  const sz = clamp(sv[2], f[o + J_SZ], f[o + J_SZ + 1]);
  if (t2 !== twist || sy !== sv[1] || sz !== sv[2]) {
    const target = mul(fromVec([0, sy, sz]), [Math.sin(t2 / 2), 0, 0, Math.cos(t2 / 2)]);
    turnToward(w, a, b, fa, fb, target, f[o + J_LC], h);
  }
  // Held together: B's point of the joint on A's.
  const qa = Qof(w, a), qb = Qof(w, b), xa = X(w, a), xb = X(w, b);
  const ra = rot(qa, [f[o + J_AA], f[o + J_AA + 1], f[o + J_AA + 2]]);
  const rb = rot(qb, [f[o + J_AB], f[o + J_AB + 1], f[o + J_AB + 2]]);
  const d: V3 = [xb[0] + rb[0] - xa[0] - ra[0], xb[1] + rb[1] - xa[1] - ra[1], xb[2] + rb[2] - xa[2] - ra[2]];
  const c = Math.hypot(d[0], d[1], d[2]);
  if (c < 1e-9) return;
  const n: V3 = [d[0] / c, d[1] / c, d[2] / c];
  const denom = wPos(w, a, qa, ra, n) + wPos(w, b, qb, rb, n);
  if (denom < 1e-12) return;
  const l = c / denom, p: V3 = [n[0] * l, n[1] * l, n[2] * l];
  pushPos(w, a, p, ra, 1);
  pushPos(w, b, p, rb, -1);
}

export function solveBody(w: World, i: number, h: number): void {
  if (w.props[i * PROPS + P_INVM] === 0) return;
  const pn = w.pins, po = i * PIN;
  // The pin: a point of the body drawn towards its place, the body turned towards its turn.
  if (pn[po + N_PC] >= 0) {
    const q = Qof(w, i), x = X(w, i);
    const r = rot(q, [pn[po + N_LOCAL], pn[po + N_LOCAL + 1], pn[po + N_LOCAL + 2]]);
    const d: V3 = [pn[po] - x[0] - r[0], pn[po + 1] - x[1] - r[1], pn[po + 2] - x[2] - r[2]];
    const c = Math.hypot(d[0], d[1], d[2]);
    if (c > 1e-9) {
      const n: V3 = [d[0] / c, d[1] / c, d[2] / c];
      const l = c / (wPos(w, i, q, r, n) + pn[po + N_PC] / (h * h));
      pushPos(w, i, [n[0] * l, n[1] * l, n[2] * l], r, 1);
    }
  }
  if (pn[po + N_QC] >= 0) {
    const q = Qof(w, i);
    const err = rotVec(mul([pn[po + 3], pn[po + 4], pn[po + 5], pn[po + 6]], conj(q)));
    const ang = Math.hypot(err[0], err[1], err[2]);
    if (ang > 1e-7) {
      const n: V3 = [err[0] / ang, err[1] / ang, err[2] / ang];
      const l = ang / (dot(n, invI(w, i, q, n)) + pn[po + N_QC] / (h * h));
      pushTurn(w, i, n, l);
    }
  }
  // The ground: each end of the capsule kept above the plane, and held where it touched unless it slides.
  const g = w.ground, go = i * GROUND, gn: V3 = [g[go], g[go + 1], g[go + 2]], gd = g[go + 3];
  const rad = w.props[i * PROPS + P_R], half = w.props[i * PROPS + P_H];
  for (let e = -1; e <= 1; e += 2) {
    const q = Qof(w, i), x = X(w, i);
    const end = rot(q, [0, e * half, 0]);
    const dist = dot(gn, [x[0] + end[0], x[1] + end[1], x[2] + end[2]]) - gd;
    const pen = rad - dist;
    if (pen <= 0) continue;
    const r: V3 = [end[0] - gn[0] * rad, end[1] - gn[1] * rad, end[2] - gn[2] * rad];
    const l = pen / wPos(w, i, q, r, gn);
    pushPos(w, i, [gn[0] * l, gn[1] * l, gn[2] * l], r, 1);
    // Friction: how far the touching point moved over the ground this substep.
    const s = w.state, o = i * STATE;
    const pq: Q = [s[o + S_PQ], s[o + S_PQ + 1], s[o + S_PQ + 2], s[o + S_PQ + 3]];
    const pe = rot(pq, [0, e * half, 0]);
    const q2 = Qof(w, i), x2 = X(w, i), e2 = rot(q2, [0, e * half, 0]);
    const r2: V3 = [e2[0] - gn[0] * rad, e2[1] - gn[1] * rad, e2[2] - gn[2] * rad];
    const moved: V3 = [x2[0] + r2[0] - (s[o + S_PX] + pe[0] - gn[0] * rad), x2[1] + r2[1] - (s[o + S_PX + 1] + pe[1] - gn[1] * rad), x2[2] + r2[2] - (s[o + S_PX + 2] + pe[2] - gn[2] * rad)];
    const mn = dot(moved, gn);
    const t: V3 = [moved[0] - gn[0] * mn, moved[1] - gn[1] * mn, moved[2] - gn[2] * mn];
    const tl = Math.hypot(t[0], t[1], t[2]);
    if (tl < 1e-9) continue;
    const back = tl < STATIC_FRICTION * pen ? tl : Math.min(tl, DYNAMIC_FRICTION * pen);
    const tn: V3 = [-t[0] / tl, -t[1] / tl, -t[2] / tl];
    const lt = back / wPos(w, i, q2, r2, tn);
    pushPos(w, i, [tn[0] * lt, tn[1] * lt, tn[2] * lt], r2, 1);
  }
}

function velocities(w: World, i: number, h: number): void {
  const s = w.state, o = i * STATE, p = i * PROPS;
  if (w.props[p + P_INVM] === 0) { for (let k = 0; k < 3; k++) { s[o + S_V + k] = 0; s[o + S_W + k] = 0; } return; }
  const ld = Math.max(0, 1 - w.props[p + P_LDAMP] * h), ad = Math.max(0, 1 - w.props[p + P_ADAMP] * h);
  let v: V3 = [(s[o] - s[o + S_PX]) / h, (s[o + 1] - s[o + S_PX + 1]) / h, (s[o + 2] - s[o + S_PX + 2]) / h];
  const sp = Math.hypot(v[0], v[1], v[2]), vk = (sp > MAX_SPEED ? MAX_SPEED / sp : 1) * ld;
  v = [v[0] * vk, v[1] * vk, v[2] * vk];
  const dq = mul(Qof(w, i), conj([s[o + S_PQ], s[o + S_PQ + 1], s[o + S_PQ + 2], s[o + S_PQ + 3]]));
  const sg = dq[3] < 0 ? -1 : 1;
  let om: V3 = [(2 * dq[0] * sg) / h, (2 * dq[1] * sg) / h, (2 * dq[2] * sg) / h];
  const ss = Math.hypot(om[0], om[1], om[2]), wk = (ss > MAX_SPIN ? MAX_SPIN / ss : 1) * ad;
  om = [om[0] * wk, om[1] * wk, om[2] * wk];
  for (let k = 0; k < 3; k++) { s[o + S_V + k] = v[k]; s[o + S_W + k] = om[k]; }
}

/** The joint's friction: the two bodies' turning against each other slowed, shared by their inertia. */
export function dampJoint(w: World, j: number, h: number): void {
  const k = w.joint[j * JOINT + J_DAMP];
  if (!(k > 0)) return;
  const a = w.pair[j * 2], b = w.pair[j * 2 + 1], s = w.state, oa = a * STATE + S_W, ob = b * STATE + S_W;
  const rel: V3 = [s[ob] - s[oa], s[ob + 1] - s[oa + 1], s[ob + 2] - s[oa + 2]];
  const m = Math.hypot(rel[0], rel[1], rel[2]);
  if (m < 1e-9) return;
  const n: V3 = [rel[0] / m, rel[1] / m, rel[2] / m];
  const fa = w.props[a * PROPS + P_INVM] === 0 ? 0 : 1, fb = w.props[b * PROPS + P_INVM] === 0 ? 0 : 1;
  const ia = invI(w, a, Qof(w, a), n), ib = invI(w, b, Qof(w, b), n);
  const denom = fa * dot(n, ia) + fb * dot(n, ib);
  if (denom < 1e-12) return;
  const l = (m * Math.min(1, k * h)) / denom;
  for (let c = 0; c < 3; c++) { s[oa + c] += fa * ia[c] * l; s[ob + c] -= fb * ib[c] * l; }
}
