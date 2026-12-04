/**
 * A coastline the game draws, in place of the noise continents: the skeleton reads its continent field (-1 deep sea …
 * 0 the coast … 1 deep inland) from an `Outline`. Everything else (the shore's profile, sea cliffs, islands, ranges,
 * climate, rivers) follows from that field as it does for the noise continents.
 *
 * `drawnOutline` makes one from pieces of land (polygons, and strokes: a line with a width that may change along it),
 * pieces of sea cut out of them (inlets, harbours), and ridges (lines along which mountains rise, as across a neck that
 * should be hard to pass). The drawn line is only the coast's run: it wanders by seeded noise, and a fractal roughness
 * gives it bays and points from a few kilometres down to a couple of hundred metres, and islets off it, as on a real
 * coast. `peninsula` draws one from a seed after Banks Peninsula (Arnd's model): a body of land in a square map, sea on
 * three sides, drowned valleys running into it from all round, and one isthmus (wide at its ends, narrow and high in
 * its middle) to a mainland beyond the map.
 */
import { Noise, clamp, deriveSeed, hash2i, hashToFloat, lerp, smax, smin, smoothstep } from '@futuremagic/core';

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
  /** Metres the land is lifted at (x, z) besides its mountains (none at the shore, all of it 700 m inland). */
  lift?(x: number, z: number): number;
}

/**
 * A piece of land (or of sea, in `DrawnCoast.sea`): a closed polygon (either winding), or a stroke (a line with round
 * ends, `width` metres wide, or as wide as `width[k]` at its k-th point and in between). `rough` (0..1, default 1):
 * how rough its coast is, as a share of the outline's, as for a neck or an inlet that must not close.
 */
export type LandPiece = (
  | { readonly polygon: readonly Point[] }
  | { readonly stroke: readonly Point[]; readonly width: number | readonly number[] }
) & { readonly rough?: number };

/**
 * A line along which mountains rise: `weight` (0..1) on the line, none `width` / 2 metres from it. `lift`: metres the
 * land stands higher on the line besides (falling off the same way), so a saddle is high whatever the mountains do.
 */
export interface Ridge {
  readonly line: readonly Point[];
  readonly width: number;
  readonly weight: number;
  readonly lift?: number;
}

export interface DrawnCoast {
  readonly land: readonly LandPiece[];
  /** Pieces of sea cut out of the land: inlets, harbours, straits. */
  readonly sea?: readonly LandPiece[];
  readonly ridges?: readonly Ridge[];
  /** Metres inland at which the land is deep inland (continent 1), and offshore at which the sea is deep. Default 8 km. */
  readonly reach?: number;
  /** How far the drawn line wanders, metres (bays and points a few kilometres apart). Default 500. */
  readonly wander?: number;
  /** How smoothly pieces join (metres): a neck widens into the land it joins. Default 400. */
  readonly join?: number;
  /**
   * How far the coast strays from the drawn line, metres: bays and points from about six times this across down to a
   * couple of hundred metres, islets off them. Default 0 (the drawn line, wandering). The coast keeps within
   * `rough` + 2 × `wander` of the drawn line.
   */
  readonly rough?: number;
}

/** Signed distance from (x, z) to a piece, metres, positive inside. */
type Distance = (x: number, z: number) => number;

/** Segments per chunk: a chunk whose box lies farther than the best found so far is skipped whole. */
const CHUNK = 12;

/** A piece's signed distance (`LandPiece`), with its segments in boxed chunks so far ones cost little. */
function pieceDistance(p: LandPiece): Distance {
  if ('stroke' in p) return strokeDistance(p.stroke, p.width);
  const pts = p.polygon;
  if (pts.length < 3) throw new Error(`drawnOutline: a polygon of ${pts.length} points`);
  const n = pts.length, ax = new Float64Array(n), az = new Float64Array(n), bx = new Float64Array(n), bz = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const a = pts[(i + n - 1) % n]!, b = pts[i]!;
    ax[i] = a[0]; az[i] = a[1]; bx[i] = b[0]; bz[i] = b[1];
  }
  const boxes = chunkBoxes(ax, az, bx, bz, 0);
  return (x, z) => {
    let d2 = Infinity, inside = false;
    for (let c = 0, s = 0; s < n; c++, s += CHUNK) {
      const e = Math.min(n, s + CHUNK), x0 = boxes[c * 4]!, z0 = boxes[c * 4 + 1]!, x1 = boxes[c * 4 + 2]!, z1 = boxes[c * 4 + 3]!;
      // Crossings of the ray from (x, z) towards +x: only chunks it can meet.
      const crosses = z >= z0 && z <= z1 && x <= x1;
      const gx = Math.max(x0 - x, 0, x - x1), gz = Math.max(z0 - z, 0, z - z1);
      const near = gx * gx + gz * gz < d2;
      if (!crosses && !near) continue;
      for (let i = s; i < e; i++) {
        if (near) d2 = Math.min(d2, segmentDistance2(x, z, ax[i]!, az[i]!, bx[i]!, bz[i]!));
        if (crosses && bz[i]! > z !== az[i]! > z && x < ((ax[i]! - bx[i]!) * (z - bz[i]!)) / (az[i]! - bz[i]!) + bx[i]!) inside = !inside;
      }
    }
    const d = Math.sqrt(d2);
    return inside ? d : -d;
  };
}

/** A stroke's signed distance: its width at each point of the line along it, round ends. */
function strokeDistance(line: readonly Point[], width: number | readonly number[]): Distance {
  const w = (k: number): number => (typeof width === 'number' ? width : width[k]!);
  if (typeof width !== 'number' && width.length !== line.length) throw new Error(`drawnOutline: a stroke of ${line.length} points has ${width.length} widths`);
  if (line.length === 1) return (x, z) => w(0) / 2 - Math.hypot(x - line[0]![0], z - line[0]![1]);
  const n = line.length - 1, ax = new Float64Array(n), az = new Float64Array(n), bx = new Float64Array(n), bz = new Float64Array(n);
  const wa = new Float64Array(n), wb = new Float64Array(n);
  let widest = 0;
  for (let i = 0; i < n; i++) {
    ax[i] = line[i]![0]; az[i] = line[i]![1]; bx[i] = line[i + 1]![0]; bz[i] = line[i + 1]![1];
    wa[i] = w(i) / 2; wb[i] = w(i + 1) / 2;
    widest = Math.max(widest, wa[i]!, wb[i]!);
  }
  const boxes = chunkBoxes(ax, az, bx, bz, 0);
  return (x, z) => {
    let best = -Infinity;
    for (let c = 0, s = 0; s < n; c++, s += CHUNK) {
      const gx = Math.max(boxes[c * 4]! - x, 0, x - boxes[c * 4 + 2]!), gz = Math.max(boxes[c * 4 + 1]! - z, 0, z - boxes[c * 4 + 3]!);
      if (widest - Math.hypot(gx, gz) <= best) continue;
      for (let i = s, e = Math.min(n, s + CHUNK); i < e; i++) {
        const vx = bx[i]! - ax[i]!, vz = bz[i]! - az[i]!, l2 = vx * vx + vz * vz;
        const t = l2 > 0 ? clamp(((x - ax[i]!) * vx + (z - az[i]!) * vz) / l2, 0, 1) : 0;
        best = Math.max(best, wa[i]! + (wb[i]! - wa[i]!) * t - Math.hypot(x - ax[i]! - vx * t, z - az[i]! - vz * t));
      }
    }
    return best;
  };
}

/** The bounding box (x0, z0, x1, z1) of each chunk of CHUNK segments, grown by `pad`. */
function chunkBoxes(ax: Float64Array, az: Float64Array, bx: Float64Array, bz: Float64Array, pad: number): Float64Array {
  const n = ax.length, out = new Float64Array(Math.ceil(n / CHUNK) * 4);
  for (let c = 0, s = 0; s < n; c++, s += CHUNK) {
    let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
    for (let i = s; i < Math.min(n, s + CHUNK); i++) {
      x0 = Math.min(x0, ax[i]!, bx[i]!); x1 = Math.max(x1, ax[i]!, bx[i]!);
      z0 = Math.min(z0, az[i]!, bz[i]!); z1 = Math.max(z1, az[i]!, bz[i]!);
    }
    out[c * 4] = x0 - pad; out[c * 4 + 1] = z0 - pad; out[c * 4 + 2] = x1 + pad; out[c * 4 + 3] = z1 + pad;
  }
  return out;
}

/** Distance from (x, z) to a polyline, metres. */
export function lineDistance(line: readonly Point[], x: number, z: number): number {
  if (line.length === 1) return Math.hypot(x - line[0]![0], z - line[0]![1]);
  let d2 = Infinity;
  for (let i = 1; i < line.length; i++) d2 = Math.min(d2, segmentDistance2(x, z, line[i - 1]![0], line[i - 1]![1], line[i]![0], line[i]![1]));
  return Math.sqrt(d2);
}

/** `n` + 1 points evenly along a polyline, from its first point to its last. */
export function alongLine(line: readonly Point[], n: number): [number, number][] {
  if (line.length < 2) throw new Error(`alongLine: a line of ${line.length} points`);
  const lens = line.slice(1).map((p, i) => Math.hypot(p[0] - line[i]![0], p[1] - line[i]![1]));
  const total = lens.reduce((a, b) => a + b, 0), out: [number, number][] = [];
  for (let k = 0, i = 0, start = 0; k <= n; k++) {
    const s = (k / n) * total;
    while (i < lens.length - 1 && s > start + lens[i]!) start += lens[i++]!;
    const f = lens[i]! > 0 ? Math.min(1, (s - start) / lens[i]!) : 0, p = line[i]!, q = line[i + 1]!;
    out.push([p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f]);
  }
  return out;
}

function segmentDistance2(x: number, z: number, ax: number, az: number, bx: number, bz: number): number {
  const vx = bx - ax, vz = bz - az, l2 = vx * vx + vz * vz;
  const t = l2 > 0 ? clamp(((x - ax) * vx + (z - az) * vz) / l2, 0, 1) : 0;
  const dx = x - ax - vx * t, dz = z - az - vz * t;
  return dx * dx + dz * dz;
}

/** An outline from drawn pieces of land and sea (see `DrawnCoast`). */
export function drawnOutline(seed: number, coast: DrawnCoast): Outline {
  const reach = coast.reach ?? 8_000, wander = coast.wander ?? 500, join = coast.join ?? 400, rough = coast.rough ?? 0;
  if (!coast.land.length) throw new Error('drawnOutline: no land drawn');
  if (rough < 0 || wander < 0) throw new Error(`drawnOutline: rough ${rough} and wander ${wander} must not be negative`);
  const warp = new Noise(deriveSeed(seed, 'land', 'outline'));
  const roughNoise = new Noise(deriveSeed(seed, 'land', 'outline', 'rough'));
  const land = coast.land.map(pieceDistance), sea = (coast.sea ?? []).map(pieceDistance);
  // The calm pieces (rough under 1): their coast is as rough as they say, the outline's a little way off them.
  const calm = [...coast.land.map((p, i) => [p, land[i]!] as const), ...(coast.sea ?? []).map((p, i) => [p, sea[i]!] as const)]
    .filter(([p]) => (p.rough ?? 1) < 1)
    .map(([p, d]) => ({ rough: clamp(p.rough!, 0, 1), d }));
  const fade = Math.max(rough * 2, 1), scale = rough * 6;
  const ridges = coast.ridges ?? [], lifts = ridges.filter((g) => g.lift);
  const along = (g: Ridge, x: number, z: number): number => 1 - smoothstep(0, g.width / 2, lineDistance(g.line, x, z));
  return {
    key: `drawn|${seed}|${JSON.stringify(coast)}`,
    continent(x, z) {
      // The line wanders: bays and points over a few kilometres, smaller ones over a few hundred metres.
      const wx = x + wander * (warp.fbm2(x / 4_000, z / 4_000, 3) + 0.35 * warp.fbm2(x / 900 + 7.3, z / 900 - 2.1, 2));
      const wz = z + wander * (warp.fbm2(x / 4_000 + 31.7, z / 4_000 - 11.3, 3) + 0.35 * warp.fbm2(x / 900 - 5.9, z / 900 + 4.4, 2));
      let d = land[0]!(wx, wz);
      for (let i = 1; i < land.length; i++) d = smax(d, land[i]!(wx, wz), join);
      for (const s of sea) d = smin(d, -s(wx, wz), join);
      if (rough > 0) {
        // A fractal coast: each octave half as wide and 0.6 as deep, as a real coast's bays within bays.
        let k = 1;
        for (const c of calm) k *= lerp(c.rough, 1, smoothstep(0, fade, -c.d(wx, wz)));
        d += rough * k * roughNoise.fbm2(x / scale, z / scale, 5, 2, 0.6);
      }
      return clamp(d / reach, -1, 1);
    },
    range: ridges.length
      ? (x, z, natural) => {
          let r = natural;
          for (const g of ridges) r = Math.max(r, g.weight * along(g, x, z));
          return r;
        }
      : undefined,
    lift: lifts.length
      ? (x, z) => {
          let l = 0;
          for (const g of lifts) l = Math.max(l, g.lift! * along(g, x, z));
          return l;
        }
      : undefined,
  };
}

export interface PeninsulaOptions {
  /** Side of the square map the peninsula fills, metres. Default 24 km. */
  readonly size?: number;
  /** How much of the map's width the body of land spans, 0..1. Default 0.72. */
  readonly span?: number;
  /** The isthmus's width at its narrowest, metres (it widens towards both ends). Default 900. */
  readonly neck?: number;
  /** How high the ridge across the isthmus rises (a range weight, 0..1). Default 0.85. */
  readonly ridge?: number;
  /** Metres the saddle stands high besides the ridge's mountains (`Ridge.lift`). Default 2% of the size. */
  readonly lift?: number;
  /** How far the coast strays from the drawn line, metres (`DrawnCoast.rough`). Default 4% of the size. */
  readonly rough?: number;
  /** How many drowned valleys run into the body from the sea, two of them long harbours. Default 8 to 12, by the seed. */
  readonly inlets?: number;
}

/** A drawn peninsula and where its isthmus is. */
export interface Peninsula extends DrawnCoast {
  /** The isthmus's line, from inside the body of land to inside the mainland beyond the map. */
  readonly neckLine: readonly Point[];
  /** Where the isthmus is narrowest and the ridge crosses it: the saddle. */
  readonly saddle: Point;
  /** The side of the square map, metres (the map is centred on the origin). */
  readonly size: number;
}

/**
 * A peninsula drawn from a seed, in a square map centred on the origin, after Banks Peninsula: a body of land with sea
 * on three sides, drowned valleys (narrow inlets, two long harbours) running into it from all round with ridges between
 * them, and at the north (negative z) one isthmus to a mainland beyond the map's edge: wide where it leaves the body and
 * where it meets the mainland, narrowest at a high saddle with a ridge across it. The coast is fractal (`rough`).
 */
export function peninsula(seed: number, o: PeninsulaOptions = {}): Peninsula {
  const size = o.size ?? 24_000, span = o.span ?? 0.72, neck = o.neck ?? 900, h = size / 2, TAU = Math.PI * 2;
  const rough = o.rough ?? size * 0.04, wander = size * 0.02;
  const rnd = (a: number, b: number): number => hashToFloat(hash2i(deriveSeed(seed, 'land', 'peninsula'), a, b));
  // Sea kept between the drawn land and the map's edge: the coast strays up to rough + 2 wander from the drawn line.
  const margin = rough + 2 * wander + size * 0.015, inner = h - margin;

  // The body: a ring of harmonics (k = 2..12, each smaller), a little south of the middle. Where it would reach past
  // the map's edges, the whole of it is drawn smaller (a coast clipped to the edge would run along it as if ruled).
  const R = (size * span) / 2, cz = size * 0.04, cx = (rnd(1, 0) - 0.5) * size * 0.06, oval = 1 + (rnd(1, 1) - 0.5) * 0.3;
  const harmonics = Array.from({ length: 11 }, (_, i) => ({ k: i + 2, a: (0.2 / (i + 2) ** 0.9) * (0.4 + rnd(2, i)), p: rnd(3, i) * TAU }));
  const drawn = (t: number): number => {
    const sx = Math.sin(t), sz = Math.cos(t);
    let r = 1;
    for (const m of harmonics) r += m.a * Math.cos(m.k * t + m.p);
    return R * r * Math.hypot(sx * oval, sz / oval);
  };
  const edge = (t: number): number => {
    const sx = Math.sin(t), sz = -Math.cos(t);
    return Math.min(sx ? (Math.sign(sx) * inner - cx) / sx : Infinity, sz ? (Math.sign(sz) * inner - cz) / sz : Infinity);
  };
  let fit = 1;
  for (let s = 0; s < 360; s++) fit = Math.min(fit, edge((s / 360) * TAU) / drawn((s / 360) * TAU));
  const radius = (t: number): number => drawn(t) * fit;
  const at = (t: number, r: number): Point => [cx + Math.sin(t) * r, cz - Math.cos(t) * r];
  const body: Point[] = [];
  for (let s = 0; s < 192; s++) body.push(at((s / 192) * TAU, radius((s / 192) * TAU)));

  // The mainland's shore, beyond the map's north edge: a fractal line (each wave about half as long and as deep as the
  // last), coming south or falling back north beyond the map's sides. Over the map's columns the whole line moves north
  // as far as it must to keep off the map, its shape kept.
  const outer = h + margin;
  const waves = [40, 22, 12, 6.5, 3.5, 1.9].map((l, i) => ({ l: (l * size) / 24, a: ((l * size) / 24) * 0.05 * (0.5 + rnd(5, i)), p: rnd(6, i) * TAU }));
  const sides = [(rnd(7, 0) - 0.35) * size * 0.6, (rnd(7, 1) - 0.35) * size * 0.6];
  const line = (x: number): number => {
    let z = -outer - size * 0.03 + sides[x < 0 ? 0 : 1]! * smoothstep(outer, h + size * 0.6, Math.abs(x));
    for (const w of waves) z += w.a * Math.sin((x / w.l) * TAU + w.p);
    return z;
  };
  let lift = 0;
  for (let x = -outer; x <= outer; x += size / 240) lift = Math.max(lift, line(x) + outer);
  const shoreAt = (x: number): number => line(x) - lift * (1 - smoothstep(outer, outer + size * 0.5, Math.abs(x)));
  const far = size * 4, main: Point[] = [[-far, -far], [far, -far]];
  for (let x = far; x >= -far; ) {
    main.push([x, shoreAt(x)]);
    x -= Math.abs(x) > size * 1.6 ? size * 0.2 : size * 0.0125;
  }

  // The isthmus: from inside the body at its north, bending on its way, narrowest at the saddle a little south of the
  // map's edge, widening into the mainland.
  const tn = (rnd(4, 0) - 0.5) * 0.35, rim = at(tn, radius(tn)), deep = at(tn, radius(tn) - neck * 2);
  const bend = (rnd(4, 1) - 0.5) * size * 0.1, end = rim[0] + bend * (0.4 + rnd(4, 2));
  const saddle: Point = [rim[0] + bend * 0.6, lerp(rim[1], -h, 0.75)];
  const beyond: Point = [lerp(saddle[0], end, 0.5), lerp(-h, shoreAt(end), 0.5)];
  const inMain: Point = [end, shoreAt(end) - neck * 2];
  const neckLine: Point[] = [deep, rim, saddle, beyond, inMain];
  const neckWidths = [neck * 5, neck * (2.5 + 2 * rnd(4, 3)), neck, neck * (1.3 + 0.5 * rnd(4, 4)), neck * (4 + 3 * rnd(4, 5))];

  // Drowned valleys from all round but the isthmus: narrow inlets, two of them long harbours, wide inside their heads.
  const n = o.inlets ?? 10 + Math.floor(rnd(8, 0) * 5), clear = 0.8, arc = (TAU - 2 * clear) / n;
  const big = Math.floor(rnd(8, 1) * n), big2 = (big + Math.floor(n / 2) + (rnd(8, 2) < 0.5 ? 0 : 1)) % n;
  const sea: LandPiece[] = [], angles: number[] = [];
  for (let i = 0; i < n; i++) {
    const t = tn + clear + (i + 0.5 + (rnd(9, i) - 0.5) * 0.6) * arc, r = radius(t), harbour = i === big || i === big2;
    angles.push(t);
    const len = r * (harbour ? 0.5 + 0.2 * rnd(10, i) : 0.2 + 0.25 * rnd(10, i));
    const w0 = size * (harbour ? 0.06 + 0.025 * rnd(11, i) : 0.025 + 0.015 * rnd(11, i));
    const sway = (k: number): number => (rnd(12, i * 8 + k) - 0.5) * len * 0.25;
    const line: Point[] = [at(t, r + margin), at(t, r)];
    for (let k = 1; k <= 3; k++) {
      const p = at(t, r - (len * k) / 3), side = sway(k);
      line.push([p[0] + Math.cos(t) * side, p[1] + Math.sin(t) * side]);
    }
    const width = harbour ? [w0 * 1.6, w0 * 0.75, w0 * 1.3, w0, w0 * 0.3] : [w0 * 1.8, w0, w0 * 0.8, w0 * 0.55, w0 * 0.25];
    sea.push({ stroke: line, width, rough: harbour ? 0.45 : 0.3 });
    if (harbour) {
      // An arm off the harbour's middle.
      const [mx, mz] = line[2]!, turn = t + (rnd(13, i) < 0.5 ? -1 : 1) * (0.9 + 0.5 * rnd(13, i + 1)) + Math.PI;
      const arm = len * (0.3 + 0.2 * rnd(14, i));
      const tip: Point = [mx + Math.sin(turn) * arm, mz - Math.cos(turn) * arm];
      sea.push({ stroke: [[mx, mz], [lerp(mx, tip[0], 0.5), lerp(mz, tip[1], 0.5)], tip], width: [w0 * 0.8, w0 * 0.5, w0 * 0.2], rough: 0.4 });
    }
  }

  // Ridges: down the spurs between the valleys, from the high middle out to the coast, and across the saddle.
  const ridges: Ridge[] = [];
  const spurs = [tn + clear * 0.6, ...angles, tn + TAU - clear * 0.6];
  for (let i = 1; i < spurs.length; i++) {
    const t = (spurs[i - 1]! + spurs[i]!) / 2, r = radius(t);
    const from = R * (0.1 + 0.3 * rnd(15, i * 4)), to = r * (0.55 + 0.3 * rnd(15, i * 4 + 1)), bow = (rnd(15, i * 4 + 2) - 0.5) * 0.5;
    const line = [0, 1, 2, 3].map((k) => at(t + bow * Math.sin((k / 3) * Math.PI) + (rnd(16, i * 4 + k) - 0.5) * 0.12, lerp(from, to, k / 3)));
    ridges.push({ line, width: Math.min(Math.max(arc * r * 0.7, size * 0.07), size * 0.14), weight: 0.2 + 0.25 * rnd(15, i * 4 + 3) });
  }
  const along = [beyond[0] - rim[0], beyond[1] - rim[1]], len = Math.hypot(along[0]!, along[1]!);
  const nx = -along[1]! / len, nz = along[0]! / len, half = neck * 3;
  ridges.push({ line: [[saddle[0] - nx * half, saddle[1] - nz * half], [saddle[0] + nx * half, saddle[1] + nz * half]], width: neck * 2.5, weight: o.ridge ?? 0.85, lift: o.lift ?? size * 0.02 });

  return {
    land: [{ polygon: body }, { stroke: neckLine, width: neckWidths, rough: 0.35 }, { polygon: main }],
    sea,
    ridges,
    rough,
    wander,
    neckLine,
    saddle,
    size,
  };
}
