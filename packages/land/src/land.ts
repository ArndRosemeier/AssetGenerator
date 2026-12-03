/**
 * The land's surface: the skeleton's elevation, the water traced over it (rivers, lakes, brooks), the small shapes
 * (landforms), the volcanoes and the local detail, as one height field. Pure, deterministic, evaluated in workers for
 * meshes and on the main thread for walking.
 *
 * What people build on it stays the game's: a game extends `Land` and tells it where its settlements calm the ground
 * (`calmAround`: less small relief, a level middle) and what it lays on the ground after the water has shaped it
 * (`shapeBuilt`: a road's bed). It overrides `height` for what stands on top (holds, ruins); everything here reads the
 * height through it.
 */
import { Noise, deriveSeed, lerp, smoothstep } from '@futuremagic/core';
import { BROOKS, HYDRO, Hydrology, emptyWater, shapeByWater, type HydroOptions, type WaterHere } from './hydro';
import { Landforms, type Landform } from './landforms';
import type { Lake } from './lakes';
import type { Outline } from './outline';
import type { BiomeOf, LandShape } from './shape';
import { SHORE, Skeleton, emptySample } from './skeleton';
import { Volcanoes, lavaIn, lowestCrest, type Volcano } from './volcano';

/** How far (m) from a brook a dell keeps above its water (`Hydrology.brookFloor`). */
const DELL_REACH = 120;
/** Rings (times its half length) on which a dell's rim is looked at; how far (m) its pond keeps below it; least depth (m) it keeps. */
const POND_RIM = [1, 1.15, 1.4] as const;
const POND_FREEBOARD = 0.3;
const POND_MIN_DEPTH = 0.8;
/** From how far past a brook's edge (m) to how far the land's small shapes ease in beside it. */
const BROOK_CLEAR = [4, 40] as const;

/**
 * How far out from a calm spot's middle (a town) the landforms are eased away, metres: its outlying ground stands on
 * calm land (a town's planner places its farms before it knows of any landform).
 */
export const calmReach = (radius: number): number => radius * 2.5 + 130;

/** Ground a settlement calms: its middle, its radius (m) and the level (m) its middle is evened to. */
export interface CalmSpot {
  readonly x: number;
  readonly z: number;
  readonly radius: number;
  readonly level: number;
}

export interface LandOptions {
  /** The rivers' drainage tiles (tests use small ones). */
  readonly hydro?: HydroOptions;
  /** The brooks' drainage tiles; null: no brooks. */
  readonly brooks?: HydroOptions | null;
  /** A coastline the game draws (outline.ts) instead of the noise continents. */
  readonly outline?: Outline;
}

export class Land<S extends LandShape = LandShape> {
  readonly skeleton: Skeleton<S>;
  private readonly detail: Noise;
  readonly hydro: Hydrology;
  /** The shape's biomes (skeleton samples index them). */
  readonly biomes: readonly BiomeOf<S>[];
  /** The small shapes of the land: knolls, dells, gullies … and the middle band of relief. */
  readonly landforms: Landforms;
  /** The volcanoes of volcanic country. */
  readonly volcanoes: Volcanoes;
  private readonly here: WaterHere = emptyWater();
  private readonly brook: WaterHere = emptyWater();
  private readonly wetProbe: WaterHere = emptyWater();
  private readonly probe = emptySample();
  private readonly wet = { river: 0, lake: 0 };
  private calm: readonly CalmSpot[] = [];

  constructor(readonly seed: number, readonly shape: S, o: LandOptions = {}) {
    this.skeleton = new Skeleton(seed, shape, o.outline);
    this.detail = new Noise(deriveSeed(seed, 'terrain', 'detail'));
    this.hydro = new Hydrology(this.skeleton, o.hydro ?? HYDRO, o.brooks === undefined ? BROOKS : o.brooks);
    this.biomes = shape.biomes;
    this.landforms = new Landforms(
      seed, shape, this.skeleton,
      (x, z) => this.hydro.riverAt(x, z, this.wetProbe).river || this.hydro.brookFloor(x, z, DELL_REACH) < Infinity,
      (x, z) => this.erodedLand(x, z),
    );
    this.volcanoes = new Volcanoes(seed, this.skeleton, (x, z) => this.hydro.riverAt(x, z, this.wetProbe).river || this.hydro.brookFloor(x, z, DELL_REACH) < Infinity);
  }

  /**
   * The settlements' grounds, in the order they were founded: each calms its ground (less small relief, a level
   * middle), and no landform or volcano stands within `calmReach` of it. Call it again whenever one is added.
   */
  calmAround(spots: readonly CalmSpot[]): void {
    this.calm = spots;
    this.landforms.setFree(spots.map((s) => ({ x: s.x, z: s.z, r: calmReach(s.radius) * 0.7, calm: calmReach(s.radius) })));
    this.volcanoes.keepFree(spots.map((s) => ({ x: s.x, z: s.z, r: calmReach(s.radius) })));
  }

  /** The level a volcano's lava lake stands at (m; null: it holds none): under its rim's lowest crest, which a spilling lake brims. */
  private readonly lakeLevels = new WeakMap<Volcano, number | null>();
  lakeLevel(v: Volcano): number | null {
    if (v.state === 'steaming') return null;
    let y = this.lakeLevels.get(v);
    if (y === undefined) {
      const low = lowestCrest(v, (x, z) => this.height(x, z));
      y = low - (v.state === 'erupting' ? 0.35 : v.drop);
      if (y - this.height(v.x, v.z) < 3) y = null;
      this.lakeLevels.set(v, y);
    }
    return y;
  }

  /**
   * The height of the lava's surface at (x, z) when lava lies there (a volcano's lake, or a flow in its channel), else
   * null.
   */
  lavaAt(x: number, z: number): number | null {
    const v = this.volcanoes.holding(x, z);
    if (!v || v.state === 'steaming') return null;
    const ground = this.height(x, z), lake = this.lakeLevel(v), kind = lavaIn(v, x, z, ground, lake);
    return kind === 'lake' ? lake : kind === 'flow' ? ground + 0.3 : null;
  }

  /** Each pond's level as the land drawn round it holds it (NaN: it holds none), by dell. */
  private readonly pondLevels = new WeakMap<Landform, number>();

  /**
   * A dell pond's water level at (x, z), NaN where there is none. The pond was set on the land before settlements,
   * roads and the water's banks shaped it; checked here against the land as drawn: where that rim lies lower, the pond
   * sinks below it, or holds no water at all (else it floats over the land with its edge hanging down to the ground).
   */
  pondAt(x: number, z: number): number {
    const f = this.landforms.pondOf(x, z);
    if (!f) return NaN;
    let level = this.pondLevels.get(f);
    if (level === undefined) {
      let rim = Infinity;
      for (const r of POND_RIM) for (let a = 0; a < 24; a++) rim = Math.min(rim, this.height(f.x + Math.cos((a * Math.PI) / 12) * f.L * r, f.z + Math.sin((a * Math.PI) / 12) * f.L * r));
      level = Math.min(f.pond, rim - POND_FREEBOARD);
      if (level - this.height(f.x, f.z) < POND_MIN_DEPTH) level = NaN;
      this.pondLevels.set(f, level);
    }
    return level;
  }

  /** The biome at a point (an index into `biomes`; -1 under the sea). */
  biomeAt(x: number, z: number): number {
    return this.skeleton.sample(x, z, this.probe).biome;
  }

  /** The id of the biome at a point (null under the sea). */
  biomeIdAt(x: number, z: number): string | null {
    const b = this.biomeAt(x, z);
    return b < 0 ? null : this.biomes[b]!.id;
  }

  /** Depth of open water at a point (> 0: sea, lake or river), roughly: for keeping things out of it. `h`: its height, when known. */
  waterDepth(x: number, z: number, h = this.height(x, z)): number {
    if (h < 0.3) return 0.3 - h;
    const w = this.clearOfWater(x, z, h, this.wet);
    return Math.max(-w.river, 0.3 - w.lake, 0);
  }

  /**
   * A mesa wall with holds at (x, z) (a stretch of broken rock, cracks and ledges): the way into it, as a unit vector
   * (reused: read it before the next call); null where the rock is sheer or there is no wall.
   */
  climbable(x: number, z: number): { readonly nx: number; readonly nz: number } | null {
    const sk = this.skeleton;
    if (sk.mesaWeight(x, z) < 0.5) return null;
    sk.mesaRise(x, z);
    const m = sk.lastMesa;
    if (m.climb < 0.5 || m.u < -5) return null;
    this.grip.nx = m.nx;
    this.grip.nz = m.nz;
    return this.grip;
  }

  private readonly grip = { nx: 0, nz: 0 };

  /**
   * How far a spot of ground `h` high is from open water: metres beyond the nearest river's edge, and metres above the
   * lake it lies by (Infinity where there is none). For what grows near the water.
   */
  clearOfWater(x: number, z: number, h: number, out: { river: number; lake: number }): { river: number; lake: number } {
    const w = this.hydro.query(x, z, this.here);
    out.river = w.river ? w.dist - w.half : Infinity;
    out.lake = Number.isNaN(w.lake) ? Infinity : h - w.lake;
    const pond = this.pondAt(x, z);
    if (!Number.isNaN(pond)) out.lake = Math.min(out.lake, h - pond);
    return out;
  }

  /** How steep the ground is at (x, z), roughly: the larger rise per metre over `d` metres east or south (`h`: its height, when known). */
  steepness(x: number, z: number, d: number, h = this.height(x, z)): number {
    return Math.max(Math.abs(this.height(x + d, z) - h), Math.abs(this.height(x, z + d) - h)) / d;
  }

  /** Ground height above the sea surface, metres. A game that stands things on the land overrides it. */
  height(x: number, z: number): number {
    return this.landHeight(x, z);
  }

  /**
   * The land's big shape as erosion left it, before its small shapes: the skeleton, with the hollows' sediment floors
   * and the brooks' valleys carved into it.
   */
  protected erodedLand(x: number, z: number, big = this.skeleton.elevation(x, z)): number {
    return big > 0 ? Math.min(this.hydro.onFloors(x, z, big), this.hydro.valeAt(x, z)) : big;
  }

  /**
   * The land before rivers and brooks dig their beds: `r`, `bk` the river and brook here (null: as if there were no
   * water, `dryLand`), which ease the landforms away from their banks.
   */
  private landShape(x: number, z: number, r: WaterHere | null, bk: WaterHere | null, lake: Lake | null = null): number {
    const big = this.skeleton.elevation(x, z), shore = this.skeleton.lastShore, base = this.erodedLand(x, z, big);
    // The swash: low swells along the waterline (beach cusps), so the water's edge curves gently instead of
    // running dead straight; they die out on dry sand and in deeper water.
    const swash = Math.abs(base) < 2.5 ? (1 - smoothstep(0.6, 2.5, Math.abs(base))) * this.detail.fbm2(x / 22 - 40.1, z / 22 + 8.8, 2) * 0.15 : 0;
    const e = base + swash;
    if (e <= 0) return e;
    // Small undulations everywhere, rougher where the land is high; none on the beach, so it runs smoothly
    // into the water instead of the waterline wandering over bumps.
    let calm = Math.max(smoothstep(SHORE.berm + 0.6, SHORE.berm + 5, e), smoothstep(350, 700, shore));
    // Landforms keep further from the beach, and out of settlements altogether.
    let forms = Math.max(smoothstep(SHORE.berm + 3, SHORE.berm + 10, e), smoothstep(350, 700, shore));
    let level = e;
    for (const s of this.calm) {
      // A settlement calms its ground: most of the small relief goes, and its middle is level.
      const d = Math.hypot(x - s.x, z - s.z), R = s.radius;
      if (d > Math.max(R * 1.8, calmReach(R))) continue;
      const market = smoothstep(40, 22, d);
      calm *= (1 - 0.75 * smoothstep(R * 1.8, R * 1.1, d)) * (1 - market);
      forms *= smoothstep(R * 1.1, calmReach(R), d);
      level = lerp(level, s.level, market);
    }
    // The water was traced over the land without them: by a river or brook they give way to its banks, and by a
    // lake to its shore (its rim holds it as the land's big shape has it).
    if (forms > 0 && r?.river) forms *= smoothstep(r.half + 10, r.half + 80, r.dist);
    // By a brook what they raise gives way closer in: its bed lies on its valley's floor, not under a knoll or a swell
    // of the detail (a trench dug through them). What they lower stays (dells keep above its water, below): faded
    // too, the land by the brook stood up as a strip with a bare drop where the dells came back.
    const clear = bk?.river ? smoothstep(bk.half + BROOK_CLEAR[0], bk.half + BROOK_CLEAR[1], bk.dist) : 1;
    if (lake) { const keep = 1 - lake.calm(x, z); forms *= keep; calm *= keep; }
    if (forms > 0) {
      const off = this.landforms.offset(x, z) * (1 - this.volcanoes.shield(x, z)) + this.volcanoes.lift(x, z);
      let shaped = Math.max(Math.min(level, 1), level + off * forms * (off > 0 ? clear : 1));
      // By a brook they dig no lower than its water (a gully runs down into it, a dell beside it stays dry).
      if (bk?.river && bk.dist < bk.valley && shaped < level) shaped = Math.max(shaped, Math.min(level, bk.level + 0.6 + (bk.dist - bk.half) * 0.04));
      // Nor, past its valley, a dell beside it lower than its water (it left the brook on a bank above the dell).
      else if (bk && shaped < level) shaped = Math.max(shaped, Math.min(level, this.hydro.brookFloor(x, z, DELL_REACH, -Infinity)));
      level = shaped;
    }
    if (calm > 0) {
      const rough = 1 + Math.min(4, e / 600);
      const d = this.detail.fbm2(x / 70, z / 70, 3) * 2.2 + this.detail.fbm2(x / 9 + 71.3, z / 9 - 12.9, 2) * 0.25;
      level = Math.max(Math.min(level, 0.5), level + d * rough * calm * (d > 0 ? clear : 1));
    }
    return level;
  }

  /**
   * The land as it is before any water shapes it: skeleton, landforms and detail, as the settlements calm it. Water
   * reads this; nothing in it reads water.
   */
  dryLand(x: number, z: number): number {
    return this.landShape(x, z, null, null);
  }

  /**
   * The land the water folds into: as `dryLand`, but with the landforms giving way to the rivers' and brooks' banks,
   * before the water shapes its channels and banks into it.
   */
  landBeforeBanks(x: number, z: number): number {
    return this.landShape(x, z, this.hydro.riverAt(x, z, this.here), this.hydro.brookAt(x, z, this.brook), this.hydro.lakeNear(x, z));
  }

  /** The land with its water: what `height` gives before a game stands anything on it. */
  protected landHeight(x: number, z: number): number {
    const r = this.hydro.riverAt(x, z, this.here), bk = this.hydro.brookAt(x, z, this.brook);
    const lake = this.hydro.lakeNear(x, z);
    let level = this.landShape(x, z, r, bk, lake);
    if (level <= 0) return level;
    if (lake) level = lake.rim(x, z, level);
    const land = level;
    // Rivers shape their valleys, then brooks theirs in the land the rivers left (their levels come from it),
    // each blending out to the edge of its own valley, so where two meet the land stays whole.
    const byRiver = shapeByWater(r, level);
    level = shapeByWater(bk, byRiver);
    // A brook coming down into a river's gorge never banks the land up in the river's bed: from the river's edge it
    // may raise it at most as steeply as it rises away from it (else it dams the river).
    if (r.river && level > byRiver) level = Math.min(level, byRiver + Math.max(0, r.dist - r.half - 1));
    // In a lake the water banks nothing up: a river's or brook's levee there would dam the lake off from it.
    if (lake && level > land && lake.holds(x, z)) level = Math.max(land, Math.min(level, lake.level - 0.5));
    return this.shapeBuilt(x, z, level, r, bk);
  }

  /**
   * What a game lays on the ground after the water has shaped it (a road's bed): `level` the land with its water,
   * `r` and `bk` the river and brook here. The land itself lays nothing.
   */
  protected shapeBuilt(_x: number, _z: number, level: number, _r: WaterHere, _bk: WaterHere): number {
    return level;
  }
}
