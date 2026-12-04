/**
 * The world skeleton (docs/design/masterworld-plan.md 5.2): the low-frequency fields of the whole world as
 * pure functions of position. Unbounded, deterministic, cheap: continents and seas, mountain ranges,
 * temperature, moisture and biomes. Regions (5.5) add detail on top; the far horizon is drawn from this alone.
 *
 * Units are metres. x runs east, z runs south (three.js), y is up; the sea surface is y = 0.
 */
import { Noise, deriveSeed, clamp, smoothstep, lerp, smax, hash2i, hashToFloat } from '@futuremagic/core';
import { spiralFind } from './spiral';
import type { Outline } from './outline';
import type { IslandsDef, KindOf, LandBiome, LandKind, LandShape, MesaDef } from './shape';

/** Everything the skeleton knows about one point. */
export interface SkeletonSample {
  /** Height above the sea surface (negative under water). */
  elevation: number;
  /** -1 deep ocean … 0 coast … 1 deep inland. */
  continent: number;
  /** 0..1, how much a mountain range rises here. */
  range: number;
  /** Mean annual temperature, °C. */
  temperature: number;
  /** 0 dry … 1 wet. */
  moisture: number;
  /** Index into `shape.biomes`, or -1 under the sea. */
  biome: number;
}

const LAPSE = 0.0065; // °C per metre of height

/**
 * The shore: the ground runs through the waterline at one slope, levelling off to a berm on land and a
 * shelf in the sea. Where hill country meets the sea, cliffs rise behind a narrow strip of beach.
 */
/** How far inland an outline's lift (outline.ts) has fully risen, metres. */
const LIFT_SHORE = 700;

export const SHORE = {
  /** Rise per metre at the waterline (both sides, so the beach runs smoothly into the sea floor). */
  slope: 0.07,
  /** Height the beach levels off at, metres. */
  berm: 1.8,
  /** Depth the shallows level off at before the deep sea, metres. */
  shelf: 6,
  /** Continent value inside which the shore is shaped (beyond it the land is as it was). */
  band: 0.12,
};

/**
 * An island's rise in the continent field: its top (a little inland of the coast, so it has a beach and some land),
 * and how far below the coast it falls at its rim, so its shore lies at some 0.6 of its radius whatever the depth.
 */
const ISLE_TOP = 0.04, ISLE_FOOT = 0.07;
/** An island's rim wanders in and out this share of its radius. */
const ISLE_RAGGED = 0.22;

/** An island out at sea (S7): the middle of its rise and its radius (m). */
export interface Isle { readonly x: number; readonly z: number; readonly r: number }

/** Kinds of country (D55): stretches round seed points this far apart (metres), so 5-20 km across, unless the shape says. */
const KIND_CELL = 11_000;
/** Width of the border between two kinds (metres) at KIND_CELL: one blends into the other over it. */
const KIND_BORDER = 1600;
/** Slope of a pass up a mesa wall (rise per metre): a ramp of fallen rock, walked at a steady climb. */
const PASS_SLOPE = 0.6;
/** A mesa wall's talus apron and rounded crest, as shares of its height: it stands sheer between. */
const MESA_APRON = 0.28, MESA_CREST = 0.1;
/** How far in from a wall's foot a pass reaches the top (metres). */
const PASS_TOP = 50;
/** The open country when the shape names no kinds. */
const OPEN: readonly LandKind[] = [{ id: 'open', share: 1 }];

export class Skeleton<S extends LandShape = LandShape> {
  private readonly continentNoise: Noise;
  private readonly warpNoise: Noise;
  private readonly rangeNoise: Noise;
  private readonly peakNoise: Noise;
  private readonly hillNoise: Noise;
  private readonly climateNoise: Noise;
  private readonly shoreNoise: Noise;
  /** Continent value at which the coast lies, set so that `landFraction` of the surface is land. */
  private readonly coast: number;
  private readonly kindNoise: Noise;
  private readonly mesaNoise: Noise;
  /** Scratch for the sea cliffs' gully noise with its slope. */
  private readonly cleftNoise = new Float64Array(3);
  private readonly kindSeed: number;
  /** The kinds' stretches: how far apart (`LandShape.kindCell`), their border's width, how far their borders wander and over what. */
  private readonly kindCell: number;
  private readonly kindBorder: number;
  private readonly kindWander: number;
  private readonly kindWave: number;
  /** The kinds of country, and the mesa country's shape (if any kind is one). */
  readonly kinds: readonly KindOf<S>[];
  private readonly mesa: MesaDef | null;
  /** Whether any kind has big shapes of its own, or is bare of plants. */
  private readonly swells: boolean;
  private readonly bares: boolean;
  /** Each kind's weight at the last `kindWeights` point. */
  private readonly weights: Float64Array;
  /** The kinds' shares summed. */
  private readonly shares: number;
  /** The point `weights` were last worked out for. */
  private wx = NaN;
  private wz = NaN;
  /** The cell whose seed points (`seedX9`, `seedZ9`, in cells) and kinds (`kinds9`) are kept, and its one kind if all nine are (else -1). */
  private bi = NaN;
  private bj = NaN;
  private oneKind = -1;
  /** Each sea cell's island, or null (worked out once). */
  private readonly isles = new Map<number, Isle | null>();
  private readonly isleSeed: number;
  private readonly seedX9 = new Float64Array(9);
  private readonly seedZ9 = new Float64Array(9);
  private readonly kinds9 = new Int32Array(9);

  /** `outline`: a coastline the game draws (outline.ts), in place of the noise continents. */
  constructor(readonly seed: number, readonly shape: S, readonly outline?: Outline) {
    this.continentNoise = new Noise(deriveSeed(seed, 'skeleton', 'continent'));
    this.warpNoise = new Noise(deriveSeed(seed, 'skeleton', 'warp'));
    this.rangeNoise = new Noise(deriveSeed(seed, 'skeleton', 'range'));
    this.peakNoise = new Noise(deriveSeed(seed, 'skeleton', 'peak'));
    this.hillNoise = new Noise(deriveSeed(seed, 'skeleton', 'hill'));
    this.climateNoise = new Noise(deriveSeed(seed, 'skeleton', 'climate'));
    this.shoreNoise = new Noise(deriveSeed(seed, 'skeleton', 'shore'));
    // fbm of simplex noise is roughly normal around 0 with sd ≈ 0.25: the coast threshold follows from the land share.
    this.coast = (0.5 - shape.landFraction) * 0.5;
    this.kindNoise = new Noise(deriveSeed(seed, 'skeleton', 'kind'));
    this.mesaNoise = new Noise(deriveSeed(seed, 'skeleton', 'mesa'));
    this.kindSeed = deriveSeed(seed, 'skeleton', 'kinds');
    this.kindCell = shape.kindCell ?? KIND_CELL;
    if (!(this.kindCell > 0)) throw new Error(`land: kindCell ${shape.kindCell} must be over 0`);
    const scale = this.kindCell / KIND_CELL;
    this.kindBorder = KIND_BORDER * scale; this.kindWander = 2600 * scale; this.kindWave = 7000 * scale;
    this.isleSeed = deriveSeed(seed, 'skeleton', 'isles');
    this.kinds = shape.kinds?.length ? shape.kinds : OPEN;
    this.mesa = this.kinds.find((k) => k.mesa)?.mesa ?? null;
    this.swells = this.kinds.some((k) => k.swell);
    this.bares = this.kinds.some((k) => k.bare);
    this.weights = new Float64Array(this.kinds.length);
    this.shares = this.kinds.reduce((a, k) => a + k.share, 0);
  }

  /** The kind of country a stretch round a seed point is (by share, from the seed). */
  private kindOfCell(i: number, j: number): number {
    let roll = hashToFloat(Math.imul(hash2i(this.kindSeed, i, j), 0x9e3779b1)) * this.shares;
    for (let k = 0; k < this.kinds.length; k++) if ((roll -= this.kinds[k].share) < 0) return k;
    return 0;
  }

  /**
   * How much of each kind of country (index into `kinds`) is at (x, z), summing to 1: one inside a stretch,
   * blended over a border `kindBorder` wide. The stretches are the cells round seed points `kindCell` apart,
   * their borders wandering. The array is reused: read it before the next call.
   */
  kindWeights(x: number, z: number): Float64Array {
    const w = this.weights;
    // Asked again for the same point (the mesas and the kinds' swells both ask, one after the other): as it was.
    if (x === this.wx && z === this.wz) return w;
    this.wx = x; this.wz = z;
    w.fill(0);
    if (this.kinds.length === 1) { w[0] = 1; return w; }
    const n = this.kindNoise;
    const v = this.kindWave, cell = this.kindCell;
    const px = (x + n.fbm2(x / v + 1.7, z / v - 4.2, 2) * this.kindWander) / cell;
    const pz = (z + n.fbm2(x / v - 6.3, z / v + 2.8, 2) * this.kindWander) / cell;
    const xi = Math.floor(px), zi = Math.floor(pz);
    const ds = near9, ks = this.kinds9, sx = this.seedX9, sz = this.seedZ9;
    // The 3 × 3 seed points and their kinds, kept from the last call in the same cell (nearly every call).
    if (xi !== this.bi || zi !== this.bj) {
      this.bi = xi; this.bj = zi;
      let m = 0;
      for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
        const i = xi + di, j = zi + dj, h = hash2i(this.kindSeed, i, j);
        sx[m] = i + 0.15 + 0.7 * hashToFloat(h); sz[m] = j + 0.15 + 0.7 * hashToFloat(Math.imul(h, 2654435761));
        ks[m++] = this.kindOfCell(i, j);
      }
      this.oneKind = ks.every((k) => k === ks[0]) ? ks[0] : -1;
    }
    // All nine of one kind: it is all there is here.
    if (this.oneKind >= 0) { w[this.oneKind] = 1; return w; }
    let f1 = Infinity;
    for (let m = 0; m < 9; m++) {
      const dx = sx[m] - px, dz = sz[m] - pz;
      const d = Math.sqrt(dx * dx + dz * dz) * cell;
      ds[m] = d;
      f1 = Math.min(f1, d);
    }
    let sum = 0;
    for (let k = 0; k < 9; k++) {
      // Seed points about as near as the nearest share the point (d - f1 is about twice the way to their border).
      const a = Math.max(0, 1 - (ds[k] - f1) / (2 * this.kindBorder));
      w[ks[k]] += a * a;
      sum += a * a;
    }
    for (let k = 0; k < w.length; k++) w[k] /= sum;
    return w;
  }

  /** The kind of country at (x, z) (index into `kinds`): the one with the most weight. */
  kindAt(x: number, z: number): number {
    const w = this.kindWeights(x, z);
    let best = 0;
    for (let k = 1; k < w.length; k++) if (w[k] > w[best]) best = k;
    return best;
  }

  /** How much of the kind of country `id` is at (x, z), 0..1 (0 for a kind the setting does not have). */
  kindShare(id: string, x: number, z: number): number {
    const k = this.kinds.findIndex((d) => d.id === id);
    return k < 0 ? 0 : this.kindWeights(x, z)[k];
  }

  /** The kinds' own big shapes at (x, z), metres, each as much as its kind is there. */
  private swellAt(x: number, z: number): number {
    const w = this.kindWeights(x, z);
    let h = 0;
    for (let i = 0; i < w.length; i++) {
      const s = this.kinds[i].swell;
      if (!s || w[i] <= 0) continue;
      const n = this.hillNoise.fbm2(x / s.size + 31.7 * (i + 1), z / s.size - 17.3 * (i + 1), 3);
      // Rounded hills stand on the land; knife ridges are what is left between gullies cut down into it.
      // (The crest is rounded a little, over some metres: a cusp sharper than the far ground's mesh cuts it into saw teeth.)
      h += w[i] * s.height * (s.sharp ? Math.pow(1 - Math.min(1, Math.sqrt(n * n + 0.0064) * 2.2), 2) : 0.5 + n);
    }
    return h;
  }

  /** How bare of plants the land is at (x, z), 0..1 (its kinds' `bare`, blended by the plants they leave). */
  bareAt(x: number, z: number): number {
    if (!this.bares) return 0;
    // Blended as the share of plants left, on a log scale: across a kind's border the woods thin out evenly by
    // orders of magnitude, so a moor's edge (95% moor) is nearly as bare as its heart, not left with 5% of a wood.
    const w = this.kindWeights(x, z);
    let left = 0;
    for (let i = 0; i < w.length; i++) if (w[i] > 0) left += w[i] * Math.log(Math.max(1e-3, 1 - (this.kinds[i].bare ?? 0)));
    return 1 - Math.exp(left);
  }

  /**
   * The nearest land well inside the kind of country `id` from (x, z), along a spiral walked out from there
   * (turns 2 km apart, a step every 250 m, out to some 40 km); null if none is met. For shots and checks.
   */
  nearestKind(id: string, x: number, z: number, share = 0.99): { x: number; z: number } | null {
    const k = this.kinds.findIndex((d) => d.id === id);
    if (k < 0) return null;
    return spiralFind(x, z, (px, pz) => (this.elevation(px, pz) >= 5 && this.kindWeights(px, pz)[k] > share ? { x: px, z: pz } : null), 1000, 2000, 250, 12000);
  }

  /**
   * The nearest land well inside the biome `id` from (x, z) (the biome holding all round it, 120 m out), along a spiral walked out from
   * there: first close (turns 2 km apart, a step every 500 m, out to some 160 km), then wide (8 km apart, a step every 4 km, out to
   * some 1000 km: the warm biomes lie hundreds of kilometres to the south of the start, `northCooling`). Null if none is met.
   * It looks for the biome as it is meant to be seen, in plain country (a kind with no swell, bareness or mesa: a meadow on a moor's
   * bare hills or a badland's ridges is not a meadow to look at), and takes any country only where there is no such place.
   * `also(x, z)`: a further wish for the spot (a wood: thick trees there), kept in the first two tries. For the debug menu and checks.
   */
  nearestBiome(id: string, x: number, z: number, also?: (x: number, z: number) => boolean): { x: number; z: number } | null {
    const k = this.shape.biomes.findIndex((b) => b.id === id);
    if (k < 0) return null;
    const plain = this.kinds.find((d) => !d.swell && !d.bare && !d.mesa)?.id;
    const out = emptySample(), is = (px: number, pz: number): boolean => this.sample(px, pz, out).biome === k;
    const find = (inPlain: boolean, extra: boolean): { x: number; z: number } | null => {
      const inside = (px: number, pz: number) => (is(px, pz) && is(px + 120, pz) && is(px - 120, pz) && is(px, pz + 120) && is(px, pz - 120)
        && (!inPlain || (plain !== undefined && this.kindShare(plain, px, pz) > 0.99)) && (!extra || also!(px, pz)) ? { x: px, z: pz } : null);
      return spiralFind(x, z, inside, 1000, 2000, 500, 80000) ?? spiralFind(x, z, inside, 160000, 8000, 4000, 100000);
    };
    // The best look first (plain country, and what `also` asks), then less.
    return (plain !== undefined && also ? find(true, true) : null) ?? (also ? find(false, true) : null) ?? (plain !== undefined ? find(true, false) : null) ?? find(false, false);
  }

  /** How much of mesa country is at (x, z), 0..1. */
  mesaWeight(x: number, z: number): number {
    if (!this.mesa) return 0;
    const w = this.kindWeights(x, z);
    let k = 0;
    for (let i = 0; i < w.length; i++) if (this.kinds[i].mesa) k += w[i];
    return k;
  }

  /**
   * Of the last `mesaRise` point (or `elevation`, `sample` point): metres in from the wall's foot (negative out on the valley floor, -Infinity
   * without mesa country), the plateau's full height there, how much of a pass it is (0..1), how much its wall
   * offers holds to climb by (0..1), the way into the plateau (nx, nz: a unit vector across the wall), and the
   * rise there (`elevation` and `sample` only).
   */
  readonly lastMesa = { u: -Infinity, tall: 0, pass: 0, rise: 0, climb: 0, nx: 0, nz: 0 };
  /** The plateaus' share of the last `landAt` (their rise there, weighted by how much mesa country it is). */
  private lastRise = 0;

  /**
   * The rise of mesa country's plateaus over its valley floors at (x, z), metres (0 on the floors), and where
   * the wall is (`mesaWall`). A plateau is where a low-frequency field stands over a threshold (so the
   * plateaus cover `cover` of the land); its edge's distance comes from the field over its slope (as the
   * shore's does), wandering in buttresses and bays. The wall rises in up to `tiers` steps with a bench
   * between, each step the sea cliff's profile (a talus apron, the face, a rounded crest). Along a share of
   * the edge (`passes`) a ramp of fallen rock climbs it instead.
   */
  mesaRise(x: number, z: number): number {
    const m = this.mesa, at = this.lastMesa;
    at.u = -Infinity; at.tall = 0; at.pass = 0; at.climb = 0;
    if (!m) return 0;
    const n = this.mesaNoise, s = 1 / m.size;
    const wx = n.fbm2(x / 1100 + 3.3, z / 1100 - 1.4, 1) * 160, wz = n.fbm2(x / 1100 - 7.6, z / 1100 + 5.2, 1) * 160;
    // (The plateaus' field: n.fbm2(px * s, pz * s, 3, 2, 0.5), written out, as no closure is made on every call.)
    const D = 40, f = n.fbm2((x + wx) * s, (z + wz) * s, 3, 2, 0.5), t = (0.5 - m.cover) * 0.5;
    // Quick out: far down in a valley (some hundreds of metres from any wall or pass; a pass's ramp ends before it).
    if (f < t - 0.25) return 0;
    const gx = (n.fbm2((x + wx + D) * s, (z + wz) * s, 3, 2, 0.5) - f) / D, gz = (n.fbm2((x + wx) * s, (z + wz + D) * s, 3, 2, 0.5) - f) / D;
    const g = Math.max(1e-7, Math.hypot(gx, gz));
    // Bays and buttresses (hundreds of metres), alcoves and spurs (tens).
    const edge = n.fbm2(x / 320 + 9.1, z / 320 - 2.2, 2) * 26 + n.fbm2(x / 60 - 4.7, z / 60 + 8.3, 2) * 4;
    const u1 = (at.u = (f - t) / g + edge);
    // A pass: a ramp of fallen rock heaped against the wall from the valley floor, reaching the top a little
    // in from the wall's foot (so it ends on the plateau even where that is narrow).
    const tp = (0.5 - m.passes) * 0.5;
    // Read where the wall's foot is, straight across from here: a pass runs straight up, the same all along it.
    const fx = x - (gx / g) * u1, fz = z - (gz / g) * u1;
    const p = (at.pass = smoothstep(tp, tp + 0.06, n.fbm2(fx / 420 + 1.1, fz / 420 - 9.4, 2)));
    // Stretches of broken rock, read at the foot too, so a climb up them finds holds all the way.
    const tc = (0.5 - m.climbable) * 0.5;
    at.climb = smoothstep(tc, tc + 0.05, n.fbm2(fx / 230 - 4.4, fz / 230 + 6.2, 2));
    at.nx = gx / g; at.nz = gz / g;
    // Quick out: well down in a valley.
    if (u1 < -60 - (p > 0 ? m.height[1] / PASS_SLOPE : 0)) return 0;
    const tall = at.tall = lerp(m.height[0], m.height[1], smoothstep(-0.4, 0.4, n.fbm2(x / 6500 + 2.4, z / 6500 + 7.1, 1)));
    const steep = lerp(m.steep[0], m.steep[1], smoothstep(-0.4, 0.4, n.fbm2(x / 700 - 1.8, z / 700 + 3.6, 1)));
    let wall: number;
    if (m.tiers >= 2 && tall >= 70) {
      // A bench part way up: wide in places, gone in others (the two steps make one wall there).
      const bench = lerp(0, 240, smoothstep(-0.3, 0.4, n.fbm2(x / 1800 + 6.6, z / 1800 - 3.9, 1)));
      // Each step at least 30 m (a lower one would be a bank, walked up).
      const split = clamp(lerp(0.35, 0.65, smoothstep(-0.4, 0.4, n.fbm2(x / 2500 - 5.5, z / 2500 + 0.4, 1))), 30 / tall, 1 - 30 / tall);
      const u2 = u1 - bench + n.fbm2(x / 160 + 2.7, z / 160 - 6.1, 2) * 20;
      wall = cliffProfile(u1, tall * split, steep, MESA_APRON, MESA_CREST) + cliffProfile(u2, tall * (1 - split), steep, MESA_APRON, MESA_CREST);
    } else wall = cliffProfile(u1, tall, steep, MESA_APRON, MESA_CREST);
    if (p <= 0) return wall;
    // It comes down to nothing by the line of the valley's quick out above (else it ended there in a step tens of
    // metres high: the hero met a wall the mesh drew as a slope, or stood in the drawn one).
    const toQuick = (f - t + 0.25) / g;
    const ramp = clamp(Math.min(u1 - PASS_TOP + tall / PASS_SLOPE, toQuick) * PASS_SLOPE, 0, tall);
    return lerp(wall, ramp, p);
  }

  /** Continent field: -1 deep ocean … 0 coast … 1 deep inland; the islands out at sea (S7) rise in it. */
  continent(x: number, z: number): number {
    const c = this.mainland(x, z), d = this.shape.islands;
    return d ? this.withIsle(x, z, c, d) : c;
  }

  /**
   * The island in the sea cell (i, j) of `d` (S7), or null: by the seed a share of the cells has one, its middle and
   * radius inside the cell, where the mainland's shore is at least `d.off` beyond its rim.
   */
  isleOf(i: number, j: number, d: IslandsDef): Isle | null {
    const key = (i + 0x80000) * 0x100000 + (j + 0x80000);
    const had = this.isles.get(key);
    if (had !== undefined) return had;
    let isle: Isle | null = null;
    const h = hash2i(this.isleSeed, i, j);
    if (hashToFloat(h) < d.chance) {
      const m = d.radius[1] * (1 + ISLE_RAGGED), span = d.cell - 2 * m;
      const x = i * d.cell + m + hashToFloat(hash2i(h, 1, 7)) * span, z = j * d.cell + m + hashToFloat(hash2i(h, 2, 11)) * span;
      const r = lerp(d.radius[0], d.radius[1], hashToFloat(hash2i(h, 3, 13)));
      const c0 = this.mainland(x, z), D = 50;
      // How far the mainland's shore is: its field over its slope (none in the open ocean, where the field is flat).
      const g = Math.hypot(this.mainland(x + D, z) - c0, this.mainland(x, z + D) - c0) / D;
      if (c0 < -0.005 && -c0 > g * (d.off + r)) isle = { x, z, r };
    }
    this.isles.set(key, isle);
    return isle;
  }

  /** The continent field `c` at (x, z), lifted by its cell's island. */
  private withIsle(x: number, z: number, c: number, d: IslandsDef): number {
    const isle = this.isleOf(Math.floor(x / d.cell), Math.floor(z / d.cell), d);
    if (!isle) return c;
    const dx = x - isle.x, dz = z - isle.z, d2 = dx * dx + dz * dz, most = isle.r * (1 + ISLE_RAGGED);
    if (d2 >= most * most) return c;
    // A ragged rim: bays and points, so it is no round blob.
    const t = Math.sqrt(d2) / (isle.r * (1 + ISLE_RAGGED * this.shoreNoise.fbm2(x / 300 + 11.7, z / 300 - 4.2, 2)));
    if (t >= 1) return c;
    // Its field falls from the top at its middle to under the coast at its rim, and blends into the sea's beyond.
    return smax(c, ISLE_TOP - (ISLE_TOP + ISLE_FOOT) * t * t, 0.04);
  }

  /** The mainland's continent field, before the islands. */
  private mainland(x: number, z: number): number {
    if (this.outline) return this.outline.continent(x, z);
    const s = 1 / this.shape.continentSpacing;
    // Domain warp: coasts with bays and peninsulas instead of round blobs.
    const wx = this.warpNoise.fbm2(x * s * 2, z * s * 2, 3) * 0.35;
    const wz = this.warpNoise.fbm2(x * s * 2 + 41.3, z * s * 2 - 17.9, 3) * 0.35;
    const c = this.continentNoise.fbm2(x * s + wx, z * s + wz, 6, 2.1, 0.52) - this.coast;
    return clamp(c * 4, -1, 1);
  }

  /** 0..1: where mountain ranges rise. Long chains, more of them inland than at the coast. */
  range(x: number, z: number, continent: number): number {
    const s = 1 / this.shape.rangeSpacing;
    const chain = this.rangeNoise.ridged2(x * s, z * s, 3, 2, 0.5, 2.2);
    const natural = smoothstep(0.42, 0.8, chain) * smoothstep(0.02, 0.25, continent);
    return this.outline?.range ? this.outline.range(x, z, natural) : natural;
  }

  elevation(x: number, z: number): number {
    const c = this.continent(x, z);
    return this.heightAt(x, z, c, this.range(x, z, c));
  }

  /**
   * Metres from the shoreline (positive inland) of the last `elevation` or `sample` call, ±Infinity away
   * from the coast. The terrain reads it to keep beaches smooth.
   */
  lastShore = Infinity;

  /**
   * Distance to the shoreline, metres, positive inland: the continent value over its slope (the field is
   * smooth over hundreds of metres), shifted a little so the shore has coves and points.
   */
  shoreDistance(x: number, z: number, c: number): number {
    if (c > SHORE.band) return Infinity;
    if (c < -SHORE.band) return -Infinity;
    const D = 25;
    const g = Math.hypot(this.continent(x + D, z) - c, this.continent(x, z + D) - c) / D;
    const coves = this.shoreNoise.fbm2(x / 420 + 3.1, z / 420 - 8.4, 3) * 28;
    return c / Math.max(g, 1e-7) + coves;
  }

  private heightAt(x: number, z: number, c: number, r: number): number {
    const w = this.shape;
    const s = (this.lastShore = this.shoreDistance(x, z, c));
    this.lastMesa.u = -Infinity;
    this.lastMesa.tall = 0;
    this.lastMesa.rise = 0;
    this.lastRise = 0;
    // The shore profile: one slope through the waterline, a berm on land, a shelf in the sea.
    let floor = s >= 0 ? SHORE.berm * (1 - Math.exp((-s * SHORE.slope) / SHORE.berm)) : -SHORE.shelf * (1 - Math.exp((s * SHORE.slope) / SHORE.shelf));
    // Well inland the shore no longer has a say (it hands over to the land as it is beyond the band).
    const inland = s > 0 ? Math.max(smoothstep(300, 600, s), smoothstep(SHORE.band * 0.65, SHORE.band, c)) : 0;
    floor = lerp(floor, 1, inland);
    if (c <= 0) {
      // Then the deep sea.
      const d = smoothstep(0, 0.35, -c);
      const sea = floor - lerp(0, w.seaDepth - SHORE.shelf, d * d);
      return s > 0 ? Math.max(sea, this.cliff(x, z, s, this.landAt(x, z, c, this.relief(x, z)))) : sea;
    }
    const relief = this.relief(x, z);
    const amp = amplitude(relief, w.drama);
    const land = this.landAt(x, z, c, relief);
    // Mountains: ridged peaks inside the ranges, sharper with drama.
    const peaks = r > 0 ? this.peakNoise.ridgedTerrain2(x / 14_000, z / 14_000, 6, 1.4 + w.drama * 0.8) : 0;
    // The land comes down to the coast, flattening out into the beach right at the water.
    // The plateaus of mesa country keep their height until a few hundred metres from the coast (where the
    // land is high, the sea cliffs take over from there).
    const rise = this.lastRise;
    let h = smoothstep(0, 60, s) * (smoothstep(0, SHORE.band, c) * (land - rise) + rise * smoothstep(80, 500, s)) + r * peaks * (w.mountainHeight - amp);
    // A drawn coast's lift (a saddle that must stand high, whatever the mountains' noise does there), down to nothing at the shore.
    if (this.outline?.lift) h += this.outline.lift(x, z) * smoothstep(0, LIFT_SHORE, s);
    // High ground gets broad steps too (benches and cliffs below the peaks).
    if (w.drama > 0 && h > 600) {
      const step = 160;
      const terraced = Math.floor(h / step) * step + step * smoothstep(0.25, 0.75, (h % step) / step);
      h = lerp(h, terraced, w.drama * 0.45 * smoothstep(600, 1200, h));
    }
    if (s === Infinity) return Math.max(1, h);
    // The land rises behind the beach (softly blended in, but not at the waterline itself).
    const soft = 1.2 * smoothstep(0, 40, s) * (1 - inland);
    h = soft > 1e-3 ? smax(floor, h, soft) : Math.max(floor, h);
    return Math.max(h, this.cliff(x, z, s, land));
  }

  /** Relief amplitude: some country is gentle, some rugged, changing over tens of kilometres. */
  private relief(x: number, z: number): number {
    return smoothstep(-0.35, 0.55, this.hillNoise.fbm2(x / 40_000 + 5.3, z / 40_000 - 2.1, 3));
  }

  /** The land before it meets the coast and the mountains: lowlands, ridged hills, terraces. */
  private landAt(x: number, z: number, c: number, relief: number): number {
    const w = this.shape;
    const amp = amplitude(relief, w.drama);
    // Lowlands: broad swells, ridged hills with real valleys between them, and rolling ground.
    const plains = 20 + 120 * c + this.hillNoise.fbm2(x / 12_000, z / 12_000, 3) * 60;
    const ridges = this.hillNoise.ridgedTerrain2(x / 5200 + 13.1, z / 5200 - 7.7, 5, 1.2 + w.drama * 0.6);
    const rolling = this.hillNoise.fbm2(x / 1500 - 3.7, z / 1500 + 8.2, 3) * 0.15;
    let land = plains + amp * (ridges + rolling);
    // Drama: escarpments and mesas: terraces cut into rugged hill country.
    if (w.drama > 0) {
      const step = 70;
      const terraced = Math.floor(land / step) * step + step * smoothstep(0.3, 0.7, (land % step) / step);
      land = lerp(land, terraced, w.drama * 0.7 * smoothstep(0.45, 0.8, relief));
    }
    // Each kind's own big shapes (downs' rounded hills, badlands' knife ridges), as much as the kind is here.
    if (this.swells) land += this.swellAt(x, z);
    // Mesa country: broad, gentler valley floors and the plateaus over them.
    const k = this.mesa ? this.mesaWeight(x, z) : 0;
    this.lastRise = 0;
    if (k > 0) {
      const floor = plains + Math.min(amp, 160) * (0.3 * ridges + 0.6 * rolling);
      this.lastMesa.rise = this.mesaRise(x, z);
      this.lastRise = k * this.lastMesa.rise;
      land = lerp(land, floor, k) + this.lastRise;
    }
    return land;
  }

  /**
   * Sea cliffs: along some stretches of coast where the land behind is high, it rises steeply behind a
   * narrow beach instead of sloping down to it. The foot wanders (buttresses, coves), the height tapers
   * in and out along the coast. 0 where there is no cliff.
   */
  private cliff(x: number, z: number, s: number, land: number): number {
    if (s < 0 || land < 8 || this.shape.drama <= 0) return 0;
    const n = this.shoreNoise;
    // Cliffs come and go along the coast within a few hundred metres, so few low half-cliffs stand on beaches.
    const k = smoothstep(0.18, 0.28, n.fbm2(x / 5000 - 17.3, z / 5000 + 4.6, 2)) * smoothstep(8, 16, land) * Math.min(1, this.shape.drama * 1.5);
    if (k <= 0) return 0;
    // Height: set over kilometres, varied by headlands and dips over a few hundred metres.
    const tall = lerp(12, 65, smoothstep(-0.45, 0.45, n.fbm2(x / 9000 + 2.2, z / 9000 + 9.9, 2)));
    const top = Math.min(land, tall * (1 + 0.45 * n.fbm2(x / 300 - 6.1, z / 300 + 1.3, 2) + 0.12 * n.fbm2(x / 45 + 4.4, z / 45 - 2.6, 2))) * k;
    // The foot wanders (buttresses and coves), and some stretches lean back more than others.
    const foot = Math.max(3, 11 + n.fbm2(x / 70 + 0.7, z / 70 - 5.5, 2) * 5 + n.fbm2(x / 240 - 3.3, z / 240 + 2.9, 2) * 8 + n.fbm2(x / 24 - 9.1, z / 24 + 7.7, 2) * 1.8);
    const steep = lerp(1.7, 3, smoothstep(-0.4, 0.4, n.fbm2(x / 600 + 8.8, z / 600, 2)));
    // Gullies: clefts every few dozen metres, cut deeper into the top of the face than at its foot. Their floor is
    // rounded, and none is deeper than its width allows: where the noise turned fast a cleft was a V-shaped slot a
    // metre or two wide and metres deep, which the ground's mesh (a vertex every 2 m) stepped over, so the hero sank
    // into the drawn ground.
    // (The noise is fbm2(x / CLEFT_SPACING, z / CLEFT_SPACING, 2), written out with its slope.)
    const px = x / CLEFT_SPACING + 1.9, pz = z / CLEFT_SPACING - 4.2, o = this.cleftNoise;
    n.n2d(px, pz, o);
    const v0 = o[0], dx0 = o[1], dz0 = o[2];
    n.n2d(px * 2 + 17.31, pz * 2 - 9.17, o);
    const cn = (v0 + 0.5 * o[0]) / 1.5;
    const cleft = 1 - smoothstep(0, CLEFT_BAND, Math.abs(cn));
    let depth = 0;
    if (cleft > 0) {
      // Its full depth where its half width (the band over the noise's slope) is at least CLEFT_MIN and its depth
      // over CLEFT_STEEP, none where it is CLEFT_MIN or less; eased between by the slope (by the width, it turned at
      // once where the noise flattens out).
      const most = 4 + 0.25 * top, slope = Math.hypot(dx0 + o[1], dz0 + o[2]) / (1.5 * CLEFT_SPACING);
      depth = cleft * most * (1 - smoothstep(CLEFT_BAND / (CLEFT_MIN + most / CLEFT_STEEP), CLEFT_BAND / CLEFT_MIN, slope));
    }
    const u = s - foot;
    return cliffProfile(u - depth * (0.25 + 0.75 * smoothstep(0, 0.9 * top + 12, u)), top, steep);
  }


  temperature(x: number, z: number, elevation: number): number {
    const w = this.shape;
    const t = w.baseTemperature + z * 0.001 * w.northCooling + this.climateNoise.fbm2(x / 400_000, z / 400_000, 3) * 4;
    return t - Math.max(0, elevation) * LAPSE;
  }

  moisture(x: number, z: number, continent: number): number {
    // Wetter near the coasts, drier deep inland, with broad wet and dry belts.
    const belts = this.climateNoise.fbm2(x / 250_000 + 91.7, z / 250_000 - 33.1, 4) * 0.45;
    return clamp(0.7 - continent * 0.3 + belts, 0, 1);
  }

  sample(x: number, z: number, out: SkeletonSample = emptySample()): SkeletonSample {
    const c = this.continent(x, z);
    const r = this.range(x, z, c);
    const e = this.heightAt(x, z, c, r);
    out.continent = c;
    out.range = r;
    out.elevation = e;
    out.temperature = this.temperature(x, z, e);
    out.moisture = this.moisture(x, z, c);
    out.biome = e <= 0 ? -1 : pickBiome(this.shape.biomes, out.temperature, out.moisture, e);
    return out;
  }
}

/** Sea cliffs' gullies: about how far apart (m), the noise's band that makes one, the least half width (m) one is cut in, and how much deeper it may be cut (as the face is set back) than it is wide beyond that. */
const CLEFT_SPACING = 76, CLEFT_BAND = 0.3, CLEFT_MIN = 2, CLEFT_STEEP = 0.7;

/**
 * A cliff's height `u` metres in from its foot: a concave apron of scree easing into the face, the face at
 * `steep` (rise per metre), and a rounded crest. The slope changes over metres, not between two vertices,
 * so rock, sand and grass meet along smooth lines on the mesh. Low cliffs come out as steep banks. `apron`
 * and `crest`: their widths as shares of the height (a mesa's wall stands sheer, on a shorter apron).
 */
export function cliffProfile(u: number, top: number, steep: number, apron = 0.4, crest = 0.3): number {
  if (u <= 0 || top <= 0) return 0;
  const L1 = Math.max(apron * 25, apron * top), L2 = Math.max((crest * 70) / 3, crest * top);
  const S = Math.min(steep, top / ((L1 + L2) / 2));
  const h1 = (S * L1) / 2, Lm = (top - h1 - (S * L2) / 2) / S;
  if (u < L1) return (S * u * u) / (2 * L1);
  if (u < L1 + Lm) return h1 + S * (u - L1);
  const v = Math.max(0, L2 - (u - L1 - Lm));
  return top - (S * v * v) / (2 * L2);
}

/** Height scale of the hills for a relief (0 gentle … 1 rugged). */
const amplitude = (relief: number, drama: number): number => lerp(45, 560, relief) * (0.55 + 0.45 * drama);

const near9 = new Float64Array(9);

export function emptySample(): SkeletonSample {
  return { elevation: 0, continent: 0, range: 0, temperature: 0, moisture: 0, biome: -1 };
}

const outside = (v: number, r: readonly [number, number]): number => (v < r[0] ? r[0] - v : v > r[1] ? v - r[1] : 0);

/** The first biome whose ranges all hold, else the one closest to fitting. */
export function pickBiome(biomes: readonly LandBiome[], temperature: number, moisture: number, elevation: number): number {
  let best = 0, bestMiss = Infinity;
  for (let i = 0; i < biomes.length; i++) {
    const b = biomes[i];
    const miss = outside(temperature, b.temperature) / 10 + outside(moisture, b.moisture) + (b.elevation ? outside(elevation, b.elevation) / 1000 : 0);
    if (miss === 0) return i;
    if (miss < bestMiss) { bestMiss = miss; best = i; }
  }
  return best;
}
