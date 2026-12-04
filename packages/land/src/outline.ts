/**
 * A coastline the game draws, in place of the noise continents: the skeleton reads its continent field (-1 deep sea …
 * 0 the coast … 1 deep inland) from an `Outline`. Everything else (the shore's profile, sea cliffs, islands, ranges,
 * climate, rivers) follows from that field as it does for the noise continents.
 *
 * `drawnOutline` makes one from pieces of land (polygons, and strokes: a line with a width, for a neck of land) and
 * ridges (lines along which mountains rise, as across a neck that should be hard to pass); the line wanders by seeded
 * noise, so a drawn shape gets bays and points. `peninsula` draws one from a seed: a lobed body of land in a square
 * map, sea on three sides, joined to a mainland beyond the map by one narrow neck with a ridge across it.
 */
import { Noise, clamp, deriveSeed, hash2i, hashToFloat, smax, smoothstep } from '@futuremagic/core';

export type Point = readonly [x: number, z: number];

export interface Outline {
  /**
   * What the outline is, as text: two outlines with the same key draw the same coast. Traced water is shared between
   * worlds of the same seed, shape and outline key (hydro.ts); an outline without one shares with no other world.
   */
  readonly key?: string;
  /** The continent field at (x, z): -1 deep sea … 0 the coast … 1 deep inland. Smooth: the shore is read off its slope. */
  continent(x: number, z: number): number;
  /** Where mountains rise, 0..1, given what the noise would raise there (`natural`); the noise's alone if absent. */
  range?(x: number, z: number, natural: number): number;
}

/** A piece of land: a closed polygon (either winding), or a stroke (a line `width` metres wide, round ends). */
export type LandPiece = { readonly polygon: readonly Point[] } | { readonly stroke: readonly Point[]; readonly width: number };

/** A line along which mountains rise: `weight` (0..1) on the line, none `width` / 2 metres from it. */
export interface Ridge {
  readonly line: readonly Point[];
  readonly width: number;
  readonly weight: number;
}

export interface DrawnCoast {
  readonly land: readonly LandPiece[];
  readonly ridges?: readonly Ridge[];
  /** Metres inland at which the land is deep inland (continent 1), and offshore at which the sea is deep. Default 8 km. */
  readonly reach?: number;
  /** How far the drawn line wanders, metres (bays and points a few kilometres apart). Default 500. */
  readonly wander?: number;
  /** How smoothly pieces join (metres): a neck widens into the land it joins. Default 400. */
  readonly join?: number;
}

/** Signed distance from (x, z) to a piece, metres, positive inside. */
function pieceDistance(p: LandPiece, x: number, z: number): number {
  if ('stroke' in p) return p.width / 2 - lineDistance(p.stroke, x, z);
  const pts = p.polygon;
  let d2 = Infinity, inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, zi] = pts[i]!, [xj, zj] = pts[j]!;
    d2 = Math.min(d2, segmentDistance2(x, z, xj, zj, xi, zi));
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  const d = Math.sqrt(d2);
  return inside ? d : -d;
}

/** Distance from (x, z) to a polyline, metres. */
export function lineDistance(line: readonly Point[], x: number, z: number): number {
  if (line.length === 1) return Math.hypot(x - line[0]![0], z - line[0]![1]);
  let d2 = Infinity;
  for (let i = 1; i < line.length; i++) d2 = Math.min(d2, segmentDistance2(x, z, line[i - 1]![0], line[i - 1]![1], line[i]![0], line[i]![1]));
  return Math.sqrt(d2);
}

function segmentDistance2(x: number, z: number, ax: number, az: number, bx: number, bz: number): number {
  const vx = bx - ax, vz = bz - az, l2 = vx * vx + vz * vz;
  const t = l2 > 0 ? clamp(((x - ax) * vx + (z - az) * vz) / l2, 0, 1) : 0;
  const dx = x - ax - vx * t, dz = z - az - vz * t;
  return dx * dx + dz * dz;
}

/** An outline from drawn pieces of land (see `DrawnCoast`). */
export function drawnOutline(seed: number, coast: DrawnCoast): Outline {
  const reach = coast.reach ?? 8_000, wander = coast.wander ?? 500, join = coast.join ?? 400;
  if (!coast.land.length) throw new Error('drawnOutline: no land drawn');
  const warp = new Noise(deriveSeed(seed, 'land', 'outline'));
  const ridges = coast.ridges ?? [];
  return {
    key: `drawn|${seed}|${JSON.stringify(coast)}`,
    continent(x, z) {
      // The line wanders: bays and points over a few kilometres, smaller ones over a few hundred metres.
      const wx = x + wander * (warp.fbm2(x / 4_000, z / 4_000, 3) + 0.35 * warp.fbm2(x / 900 + 7.3, z / 900 - 2.1, 2));
      const wz = z + wander * (warp.fbm2(x / 4_000 + 31.7, z / 4_000 - 11.3, 3) + 0.35 * warp.fbm2(x / 900 - 5.9, z / 900 + 4.4, 2));
      let d = -Infinity;
      for (const p of coast.land) {
        const di = pieceDistance(p, wx, wz);
        d = d === -Infinity ? di : smax(d, di, join);
      }
      return clamp(d / reach, -1, 1);
    },
    range: ridges.length
      ? (x, z, natural) => {
          let r = natural;
          for (const g of ridges) r = Math.max(r, g.weight * (1 - smoothstep(0, g.width / 2, lineDistance(g.line, x, z))));
          return r;
        }
      : undefined,
  };
}

export interface PeninsulaOptions {
  /** Side of the square map the peninsula fills, metres. Default 24 km. */
  readonly size?: number;
  /** How much of the map's width the body of land spans, 0..1. Default 0.72. */
  readonly span?: number;
  /** The neck's width, metres. Default 900. */
  readonly neck?: number;
  /** How high the ridge across the neck rises (a range weight, 0..1). Default 0.85. */
  readonly ridge?: number;
}

/** A drawn peninsula and where its neck is. */
export interface Peninsula extends DrawnCoast {
  /** The neck's line, from the body of land to the mainland beyond the map. */
  readonly neckLine: readonly Point[];
  /** The side of the square map, metres (the map is centred on the origin). */
  readonly size: number;
}

/**
 * A peninsula drawn from a seed, in a square map centred on the origin: a lobed body of land with sea on three sides,
 * joined at the north (negative z) by one narrow neck to a mainland beyond the map's edge. A ridge crosses the neck,
 * so the way over it is a high saddle.
 */
export function peninsula(seed: number, o: PeninsulaOptions = {}): Peninsula {
  const size = o.size ?? 24_000, span = o.span ?? 0.72, neckWidth = o.neck ?? 900, h = size / 2;
  const rnd = (a: number, b: number): number => hashToFloat(hash2i(deriveSeed(seed, 'land', 'peninsula'), a, b));
  // The body: a lobed ring, a little south of the middle (the neck comes in from the north).
  const R = (size * span) / 2, cz = size * 0.04, cx = (rnd(1, 0) - 0.5) * size * 0.06;
  const lobes = [2, 3, 4, 5, 7].map((k, i) => ({ k, a: (0.16 / Math.sqrt(k)) * (0.5 + rnd(2, i)), p: rnd(3, i) * Math.PI * 2 }));
  const body: Point[] = [];
  for (let s = 0; s < 96; s++) {
    const t = (s / 96) * Math.PI * 2;
    let r = 1;
    for (const l of lobes) r += l.a * Math.cos(l.k * t + l.p);
    // Kept inside the map with a margin of sea.
    r = Math.min(r * R, h * 0.92);
    body.push([cx + Math.sin(t) * r, cz - Math.cos(t) * r]);
  }
  // The neck leaves the body's northernmost point and bends a little on its way to the mainland.
  const top = body.reduce((a, b) => (b[1] < a[1] ? b : a));
  const shore = -h - size * 0.12;
  const bend = (rnd(4, 0) - 0.5) * size * 0.08;
  const neckLine: Point[] = [[top[0], top[1] + neckWidth], [top[0] + bend, (top[1] + shore) / 2], [top[0] + bend * 0.5, shore - neckWidth]];
  // The mainland: everything north of a wavy shore beyond the map's edge.
  const far = size * 4, main: Point[] = [[-far, -far], [far, -far]];
  for (let s = 0; s <= 24; s++) {
    const x = far - (s / 24) * 2 * far;
    main.push([x, shore + (rnd(5, s) - 0.5) * size * 0.05]);
  }
  // The ridge crosses the neck halfway, square to it.
  const mid = neckLine[1]!, a = neckLine[0]!, b = neckLine[2]!;
  const dx = b[0] - a[0], dz = b[1] - a[1], len = Math.hypot(dx, dz);
  const nx = -dz / len, nz = dx / len, half = neckWidth * 3;
  const ridge: Ridge = { line: [[mid[0] - nx * half, mid[1] - nz * half], [mid[0] + nx * half, mid[1] + nz * half]], width: neckWidth * 2.5, weight: o.ridge ?? 0.85 };
  return {
    land: [{ polygon: body }, { stroke: neckLine, width: neckWidth }, { polygon: main }],
    ridges: [ridge],
    neckLine,
    size,
  };
}
