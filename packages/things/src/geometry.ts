/**
 * Flat geometry on the floor plane (x, z; y is up). A thing's box seen from above is a rectangle turned by its yaw;
 * yaw 0 faces +z, and its front is the way it faces. Pure arithmetic, no allocation in the hot tests.
 */

export type Point = readonly [number, number];

/** A turned rectangle: middle, half width along its own x, half depth along its own z, yaw. */
export interface Box {
  x: number;
  z: number;
  hw: number;
  hd: number;
  yaw: number;
}

/** A point in a frame at (x, z) turned by yaw, to the world. */
export function toWorld(x: number, z: number, yaw: number, lx: number, lz: number): [number, number] {
  const c = Math.cos(yaw);
  const s = Math.sin(yaw);
  return [x + lx * c + lz * s, z - lx * s + lz * c];
}

/** A world point into the frame at (x, z) turned by yaw. */
export function toLocal(x: number, z: number, yaw: number, wx: number, wz: number): [number, number] {
  const c = Math.cos(yaw);
  const s = Math.sin(yaw);
  const dx = wx - x;
  const dz = wz - z;
  return [dx * c - dz * s, dx * s + dz * c];
}

/** The yaw that faces from (x, z) towards (tx, tz). */
export function yawTowards(x: number, z: number, tx: number, tz: number): number {
  return Math.atan2(tx - x, tz - z);
}

export function corners(b: Box): Point[] {
  return [
    toWorld(b.x, b.z, b.yaw, -b.hw, -b.hd),
    toWorld(b.x, b.z, b.yaw, b.hw, -b.hd),
    toWorld(b.x, b.z, b.yaw, b.hw, b.hd),
    toWorld(b.x, b.z, b.yaw, -b.hw, b.hd),
  ];
}

/** Do two turned rectangles overlap by more than `eps` (separating axes)? Touching is not overlapping. */
export function boxesOverlap(a: Box, b: Box, eps = 1e-6): boolean {
  for (const yaw of [a.yaw, b.yaw]) {
    const ax = [Math.cos(yaw), -Math.sin(yaw)];
    const az = [Math.sin(yaw), Math.cos(yaw)];
    for (const axis of [ax, az]) {
      const ra = extent(a, axis[0], axis[1]);
      const rb = extent(b, axis[0], axis[1]);
      const d = Math.abs((b.x - a.x) * axis[0] + (b.z - a.z) * axis[1]);
      if (d >= ra + rb - eps) return false;
    }
  }
  return true;
}

function extent(b: Box, ux: number, uz: number): number {
  const c = Math.cos(b.yaw);
  const s = Math.sin(b.yaw);
  return b.hw * Math.abs(c * ux - s * uz) + b.hd * Math.abs(s * ux + c * uz);
}

/** Distance from a point to a turned rectangle (0 inside). */
export function pointBoxDistance(b: Box, px: number, pz: number): number {
  const [lx, lz] = toLocal(b.x, b.z, b.yaw, px, pz);
  const dx = Math.max(Math.abs(lx) - b.hw, 0);
  const dz = Math.max(Math.abs(lz) - b.hd, 0);
  return Math.hypot(dx, dz);
}

/** Edge-to-edge distance between two turned rectangles (0 when they touch or overlap). */
export function boxDistance(a: Box, b: Box): number {
  if (boxesOverlap(a, b, 0)) return 0;
  let d = Infinity;
  for (const [x, z] of corners(a)) d = Math.min(d, pointBoxDistance(b, x, z));
  for (const [x, z] of corners(b)) d = Math.min(d, pointBoxDistance(a, x, z));
  // Edges crossing without a corner inside cannot happen once the boxes do not overlap; corner to box is exact.
  return d;
}

/** Is the point inside the polygon (even-odd)? */
export function inPolygon(poly: readonly Point[], x: number, z: number): boolean {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, zi] = poly[i];
    const [xj, zj] = poly[j];
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
}

/** Distance from a point to the nearest edge of a polygon. */
export function edgeDistance(poly: readonly Point[], x: number, z: number): number {
  let d = Infinity;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) d = Math.min(d, segmentDistance(poly[j], poly[i], x, z));
  return d;
}

export function segmentDistance(a: Point, b: Point, x: number, z: number): number {
  const vx = b[0] - a[0];
  const vz = b[1] - a[1];
  const len2 = vx * vx + vz * vz;
  const t = len2 > 0 ? Math.max(0, Math.min(1, ((x - a[0]) * vx + (z - a[1]) * vz) / len2)) : 0;
  return Math.hypot(a[0] + t * vx - x, a[1] + t * vz - z);
}

/** Is the whole box inside the polygon, at least `margin` from every edge? */
export function boxInPolygon(poly: readonly Point[], b: Box, margin = 0): boolean {
  for (const [x, z] of corners(b)) {
    if (!inPolygon(poly, x, z)) return false;
    if (margin > 0 && edgeDistance(poly, x, z) < margin - 1e-9) return false;
  }
  // A concave wall corner can poke into a box whose corners are all inside.
  for (const [px, pz] of poly) if (pointBoxDistance(b, px, pz) < Math.max(margin, 1e-9) - 1e-9) return false;
  return true;
}

/** Signed area; positive when the outline runs counter-clockwise seen from above with x right and z up. */
export function signedArea(poly: readonly Point[]): number {
  let a = 0;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) a += poly[j][0] * poly[i][1] - poly[i][0] * poly[j][1];
  return a / 2;
}
