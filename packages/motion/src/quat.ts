/**
 * Quaternion and vector arithmetic on flat arrays (x, y, z, w; x, y, z), read and written at offsets, so poses,
 * databases and offsets live in typed arrays and nothing allocates per frame. Rotations compose left to right as
 * in three.js: `mul(a, b)` applies b first, then a.
 */

/** Any flat numeric array the runtime reads or writes. */
export type Arr = Float32Array | Float64Array | number[];

const EPS = 1e-8;

/** out[o..o+4] = a[ai..] * b[bi..]. `out` may alias either input. */
export function qMul(a: Arr, ai: number, b: Arr, bi: number, out: Arr, o: number): void {
  const ax = a[ai], ay = a[ai + 1], az = a[ai + 2], aw = a[ai + 3];
  const bx = b[bi], by = b[bi + 1], bz = b[bi + 2], bw = b[bi + 3];
  out[o] = aw * bx + ax * bw + ay * bz - az * by;
  out[o + 1] = aw * by - ax * bz + ay * bw + az * bx;
  out[o + 2] = aw * bz + ax * by - ay * bx + az * bw;
  out[o + 3] = aw * bw - ax * bx - ay * by - az * bz;
}

/** out = a * inverse(b) (unit quaternions). */
export function qMulInv(a: Arr, ai: number, b: Arr, bi: number, out: Arr, o: number): void {
  const ax = a[ai], ay = a[ai + 1], az = a[ai + 2], aw = a[ai + 3];
  const bx = -b[bi], by = -b[bi + 1], bz = -b[bi + 2], bw = b[bi + 3];
  out[o] = aw * bx + ax * bw + ay * bz - az * by;
  out[o + 1] = aw * by - ax * bz + ay * bw + az * bx;
  out[o + 2] = aw * bz + ax * by - ay * bx + az * bw;
  out[o + 3] = aw * bw - ax * bx - ay * by - az * bz;
}

/** out = inverse(a) * b (unit quaternions). */
export function qInvMul(a: Arr, ai: number, b: Arr, bi: number, out: Arr, o: number): void {
  const ax = -a[ai], ay = -a[ai + 1], az = -a[ai + 2], aw = a[ai + 3];
  const bx = b[bi], by = b[bi + 1], bz = b[bi + 2], bw = b[bi + 3];
  out[o] = aw * bx + ax * bw + ay * bz - az * by;
  out[o + 1] = aw * by - ax * bz + ay * bw + az * bx;
  out[o + 2] = aw * bz + ax * by - ay * bx + az * bw;
  out[o + 3] = aw * bw - ax * bx - ay * by - az * bz;
}

/** out = v rotated by q. `out` may alias v. */
export function qRotate(q: Arr, qi: number, v: Arr, vi: number, out: Arr, o: number): void {
  const x = q[qi], y = q[qi + 1], z = q[qi + 2], w = q[qi + 3];
  const vx = v[vi], vy = v[vi + 1], vz = v[vi + 2];
  // t = 2 * cross(q.xyz, v); v' = v + w * t + cross(q.xyz, t)
  const tx = 2 * (y * vz - z * vy), ty = 2 * (z * vx - x * vz), tz = 2 * (x * vy - y * vx);
  out[o] = vx + w * tx + (y * tz - z * ty);
  out[o + 1] = vy + w * ty + (z * tx - x * tz);
  out[o + 2] = vz + w * tz + (x * ty - y * tx);
}

/** out = v rotated by inverse(q). */
export function qInvRotate(q: Arr, qi: number, v: Arr, vi: number, out: Arr, o: number): void {
  const x = -q[qi], y = -q[qi + 1], z = -q[qi + 2], w = q[qi + 3];
  const vx = v[vi], vy = v[vi + 1], vz = v[vi + 2];
  const tx = 2 * (y * vz - z * vy), ty = 2 * (z * vx - x * vz), tz = 2 * (x * vy - y * vx);
  out[o] = vx + w * tx + (y * tz - z * ty);
  out[o + 1] = vy + w * ty + (z * tx - x * tz);
  out[o + 2] = vz + w * tz + (x * ty - y * tx);
}

/** Normalizes q in place (identity if it is degenerate). */
export function qNormalize(q: Arr, i: number): void {
  const l = Math.hypot(q[i], q[i + 1], q[i + 2], q[i + 3]);
  if (l < EPS) { q[i] = 0; q[i + 1] = 0; q[i + 2] = 0; q[i + 3] = 1; return; }
  q[i] /= l; q[i + 1] /= l; q[i + 2] /= l; q[i + 3] /= l;
}

/** Puts q on the w >= 0 hemisphere in place (the shorter way round), so its log is the smaller angle. */
export function qAbs(q: Arr, i: number): void {
  if (q[i + 3] < 0) { q[i] = -q[i]; q[i + 1] = -q[i + 1]; q[i + 2] = -q[i + 2]; q[i + 3] = -q[i + 3]; }
}

/** out = a → b by t, normalized lerp on the shorter arc (smooth and cheap for the small steps between frames). */
export function qNlerp(a: Arr, ai: number, b: Arr, bi: number, t: number, out: Arr, o: number): void {
  const dot = a[ai] * b[bi] + a[ai + 1] * b[bi + 1] + a[ai + 2] * b[bi + 2] + a[ai + 3] * b[bi + 3];
  const s = dot < 0 ? -t : t, u = 1 - t;
  out[o] = u * a[ai] + s * b[bi];
  out[o + 1] = u * a[ai + 1] + s * b[bi + 1];
  out[o + 2] = u * a[ai + 2] + s * b[bi + 2];
  out[o + 3] = u * a[ai + 3] + s * b[bi + 3];
  qNormalize(out, o);
}

/** The rotation as a scaled axis (axis times angle in radians, the log map times two). */
export function qToScaledAxis(q: Arr, qi: number, out: Arr, o: number): void {
  let x = q[qi], y = q[qi + 1], z = q[qi + 2], w = q[qi + 3];
  if (w < 0) { x = -x; y = -y; z = -z; w = -w; }
  const s = Math.hypot(x, y, z);
  if (s < EPS) { out[o] = 2 * x; out[o + 1] = 2 * y; out[o + 2] = 2 * z; return; }
  const k = (2 * Math.atan2(s, w)) / s;
  out[o] = x * k; out[o + 1] = y * k; out[o + 2] = z * k;
}

/** The rotation of a scaled axis (axis times angle; the exp map). */
export function qFromScaledAxis(v: Arr, vi: number, out: Arr, o: number): void {
  const x = v[vi], y = v[vi + 1], z = v[vi + 2];
  const a = Math.hypot(x, y, z);
  if (a < EPS) {
    out[o] = 0.5 * x; out[o + 1] = 0.5 * y; out[o + 2] = 0.5 * z; out[o + 3] = 1;
    qNormalize(out, o);
    return;
  }
  const s = Math.sin(0.5 * a) / a;
  out[o] = x * s; out[o + 1] = y * s; out[o + 2] = z * s; out[o + 3] = Math.cos(0.5 * a);
}

/** out = rotation by `angle` radians round a unit axis. */
export function qAxisAngle(ax: number, ay: number, az: number, angle: number, out: Arr, o: number): void {
  const s = Math.sin(0.5 * angle);
  out[o] = ax * s; out[o + 1] = ay * s; out[o + 2] = az * s; out[o + 3] = Math.cos(0.5 * angle);
}

/** out = rotation by `yaw` radians round +y (0 faces +z, positive turns +z towards +x). */
export function qYaw(yaw: number, out: Arr, o: number): void {
  out[o] = 0; out[o + 1] = Math.sin(0.5 * yaw); out[o + 2] = 0; out[o + 3] = Math.cos(0.5 * yaw);
}

/** out = the shortest-arc rotation taking unit vector a onto unit vector b. */
export function qFromTo(a: Arr, ai: number, b: Arr, bi: number, out: Arr, o: number): void {
  const ax = a[ai], ay = a[ai + 1], az = a[ai + 2], bx = b[bi], by = b[bi + 1], bz = b[bi + 2];
  const d = ax * bx + ay * by + az * bz;
  if (d < -1 + 1e-7) {
    // Opposite: half a turn round any axis at right angles to a.
    let px = 0, py = -az, pz = ay;
    if (Math.abs(ax) > 0.9) { px = -az; py = 0; pz = ax; }
    const l = Math.hypot(px, py, pz);
    out[o] = px / l; out[o + 1] = py / l; out[o + 2] = pz / l; out[o + 3] = 0;
    return;
  }
  out[o] = ay * bz - az * by; out[o + 1] = az * bx - ax * bz; out[o + 2] = ax * by - ay * bx; out[o + 3] = 1 + d;
  qNormalize(out, o);
}

/** The heading of a direction on the ground (radians; 0 along +z, positive towards +x). */
export function yawOf(x: number, z: number): number {
  return Math.atan2(x, z);
}
