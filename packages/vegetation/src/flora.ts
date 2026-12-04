/**
 * Trees and shrubs drawn round the camera (from MasterWorld's FloraView, shared since World draws its woods the same
 * way): each kind a vegetation model drawn as @futuremagic/instances, its full model (wood and leaf cards) up close,
 * its far canopy hull beyond, and the hulls thinning out at random over their last stretch, where the game's ground
 * takes the woods over (`woodsFromAfar`), so the woods have no edge where they hand over. The levels, and on WebGPU
 * the culling to the view (and to shadows falling into it), are the instances package's.
 *
 * Where the plants grow is the game's (its biomes, a simulation's woods): it hands them over as a set, `begin`, then
 * `add` for each plant, then `end`.
 *
 *   const flora = new FloraDraws(renderer, [{ species: 'oak', variant: 0 }, { species: 'shrub', variant: 0 }], { hullEnd: 1000, thin: 300 });
 *   await flora.prepare((g) => stage.prepare(g)); scene.add(flora.group);
 *   flora.begin(); flora.add(x, y, z, 1, yaw, 0); flora.end();   // when the plants round the camera change
 *   flora.update(dt, camera);                                    // every frame
 */
import { hash2f } from '@futuremagic/core';
import { createInstanceDraws, DITHER, KIND, RECORD, type DrawKind, type DrawPart, type InstanceDraws } from '@futuremagic/instances';
import { Matrix4, Quaternion, Vector3, type BufferGeometry, type Camera, type Group, type Material, type WebGPURenderer } from 'three/webgpu';
import { createBarkMaterial, createFarTreeMaterial, createLeafMaterial, createLeafPasses } from './node';
import { shrubModel, treeModel, vegetationUniforms, type TreeSpecies } from './trees';

/** A kind of plant: one variant of a tree species' model, or of a shrub's. */
export interface FloraKind {
  readonly species: TreeSpecies | 'shrub';
  readonly variant: number;
}

/** Whether a species carries needles (drawn with the needles' leaf material). */
export function isConifer(species: TreeSpecies | 'shrub'): boolean {
  return species === 'pine' || species === 'cypress';
}

export interface FloraOptions {
  /** Full models within this distance (m), hulls beyond; shrubs end here. Default 60. */
  readonly full?: number;
  /** The hulls end here (m), thinning out at random over the last `thin` m (where the ground's woods rise). */
  readonly hullEnd: number;
  readonly thin: number;
  /** Whether the plants cast shadows (default true). */
  readonly shadows?: boolean;
  /**
   * The sun's direction (where it shines to, normalized; the game keeps it current) and how far a shadow falls into
   * view (m, default 80): plants just out of view whose shadows fall into it stay drawn.
   */
  readonly sun?: Vector3;
  readonly shadowReach?: number;
  /** Leaves with a depth pre-pass, each leaf pixel lit once (default true). */
  readonly leafDepth?: boolean;
  /** Plants to make room for at first (default 16384; grows as needed). */
  readonly capacity?: number;
  /** A floating origin the plants are drawn relative to (wind and tints read the world position through it). */
  readonly origin?: Vector3;
}

/** The plants of a set of kinds round the camera (see the file's head). */
export class FloraDraws {
  /** Every plant as an instance; levels (full model, hull) and, on WebGPU, view culling done there. */
  readonly draws: InstanceDraws;
  /** Per kind: whether it has a far hull (trees; a shrub ends with its full model). */
  readonly hasHull: readonly boolean[];
  private records = new Float32Array(0);
  private n = 0;
  private readonly m = new Matrix4();
  private readonly q = new Quaternion();
  private readonly v = new Vector3();
  private readonly s = new Vector3();
  private readonly up = new Vector3(0, 1, 0);

  constructor(renderer: WebGPURenderer, readonly kinds: readonly FloraKind[], opts: FloraOptions) {
    const U = vegetationUniforms, full = opts.full ?? 60, shadows = opts.shadows ?? true, leafDepth = opts.leafDepth ?? true;
    if (opts.origin) U.uOrigin.value = opts.origin;
    const bark = createBarkMaterial(U), hull = createFarTreeMaterial(U);
    const reversed = !!(renderer as unknown as { backend?: { parameters?: { reversedDepthBuffer?: boolean } } }).backend?.parameters?.reversedDepthBuffer;
    const leafPass = (conifer: boolean) => (leafDepth ? createLeafPasses(U, conifer, reversed) : { depth: null, color: createLeafMaterial(U, conifer) });
    const leaf = leafPass(false), needles = leafPass(true);
    // The hulls' baked colours read lighter than the leaf cards they stand in for.
    hull.color.setScalar(0.75);
    const part = (geometry: BufferGeometry, material: Material, renderOrder = 0, castShadow = shadows): DrawPart => ({ geometry, material, castShadow, receiveShadow: true, renderOrder });
    const leaves = (geometry: BufferGeometry, p: typeof leaf): DrawPart[] =>
      p.depth ? [part(geometry, p.depth, -1, false), part(geometry, p.color, 1)] : [part(geometry, p.color)];
    const drawKinds: DrawKind[] = kinds.map((k) => {
      const m = k.species === 'shrub' ? shrubModel(k.variant) : treeModel(k.species, k.variant);
      const lods: DrawKind['lods'] = [{ far: full, parts: [part(m.wood, bark), ...leaves(m.leaves, isConifer(k.species) ? needles : leaf)] }];
      if (!m.isShrub) lods.push({ near: full, far: opts.hullEnd, fade: [opts.hullEnd - opts.thin, opts.hullEnd], parts: [part(m.far, hull)] });
      return { lods };
    });
    this.hasHull = drawKinds.map((k) => k.lods.length > 1);
    this.draws = createInstanceDraws(renderer, drawKinds, {
      horizontal: true, capacity: opts.capacity ?? 16384,
      ...(opts.sun ? { shadow: { dir: opts.sun, reach: opts.shadowReach ?? 80 } } : {}),
      ...(opts.origin ? { origin: opts.origin } : {}),
    });
    this.draws.group.name = 'flora';
  }

  /** Every mesh; add it to the scene once `prepare` has built its shaders. */
  get group(): Group {
    return this.draws.group;
  }

  /** Plants in the last set handed over. */
  get count(): number {
    return this.n;
  }

  /** Starts a new set of plants (the old one stays drawn until `end`). */
  begin(): void {
    this.n = 0;
  }

  /** One plant of the set: its foot at (x, y, z) (world, m), its size (1: the model's own), its turn about +Y, its kind (index into `kinds`). */
  add(x: number, y: number, z: number, scale: number, yaw: number, kind: number): void {
    if (this.records.length < (this.n + 1) * RECORD) {
      const grown = new Float32Array(Math.ceil((this.n + 1) * 1.5 + 1024) * RECORD);
      grown.set(this.records.subarray(0, this.n * RECORD));
      this.records = grown;
    }
    this.m.compose(this.v.set(x, y, z), this.q.setFromAxisAngle(this.up, yaw), this.s.setScalar(scale));
    const o = this.n++ * RECORD;
    this.m.toArray(this.records, o);
    this.records[o + KIND] = kind;
    // Where it fades out (the hulls thinning, a level's dithered hand-over): fixed by where it stands, so it never flickers.
    this.records[o + DITHER] = hash2f(7, Math.round(x * 8), Math.round(z * 8));
  }

  /** Hands the set over to be drawn. */
  end(): void {
    this.draws.set(this.records, this.n);
  }

  /** Every frame before rendering: the wind's clock runs on by `dt` seconds, and the levels and culling follow `camera`. */
  update(dt: number, camera: Camera): void {
    vegetationUniforms.uTime.value += dt;
    this.draws.update(camera);
  }

  /** Builds every part's shaders with `compile` (e.g. a Stage's prepare), kinds not placed yet included. */
  prepare(compile: (group: Group) => Promise<void>): Promise<void> {
    return this.draws.prepare(compile);
  }
}
