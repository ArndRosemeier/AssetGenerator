/**
 * What the search compares: a short vector per frame, after Holden's motion matching (the feet's positions and
 * velocities, the hips' velocity, and where the body will be and face a third, two thirds and one second from now,
 * all relative to the body's place on the ground). Each term is normalized as a group, so a weight of 1 means "as
 * much as any other term", whatever its units.
 */

export type FeatureTerm =
  /** A bone's position relative to the body's place on the ground (3 numbers). */
  | { kind: 'position'; bone: string; weight: number }
  /** A bone's velocity relative to the body's place on the ground (3 numbers). */
  | { kind: 'velocity'; bone: string; weight: number }
  /** Where the body's place on the ground will be after each time (2 numbers each: x, z). */
  | { kind: 'trajectory'; times: readonly number[]; weight: number }
  /** Which way the body will face after each time (2 numbers each: x, z of the facing). */
  | { kind: 'facing'; times: readonly number[]; weight: number };

export type FeatureSchema = readonly FeatureTerm[];

/** The future times the trajectory terms look at (s): Holden's 20, 40 and 60 frames at 60 fps. */
export const TRAJECTORY_TIMES: readonly number[] = [1 / 3, 2 / 3, 1];

/** Holden's default terms for a biped with two feet and hips. */
export function bipedSchema(feet: readonly [string, string], hips: string, times: readonly number[] = TRAJECTORY_TIMES): FeatureSchema {
  return [
    { kind: 'position', bone: feet[0], weight: 0.75 },
    { kind: 'position', bone: feet[1], weight: 0.75 },
    { kind: 'velocity', bone: feet[0], weight: 1 },
    { kind: 'velocity', bone: feet[1], weight: 1 },
    { kind: 'velocity', bone: hips, weight: 1 },
    { kind: 'trajectory', times, weight: 1 },
    { kind: 'facing', times, weight: 1.5 },
  ];
}

export function termSize(t: FeatureTerm): number {
  return t.kind === 'position' || t.kind === 'velocity' ? 3 : t.times.length * 2;
}

/** Where each term starts in the feature vector, and the vector's length. */
export function layout(schema: FeatureSchema): { starts: number[]; size: number } {
  const starts: number[] = [];
  let size = 0;
  for (const t of schema) { starts.push(size); size += termSize(t); }
  return { starts, size };
}

/**
 * Normalizes raw features (frames × size) in place, term by term: each dimension less its mean, divided by the
 * term's spread (root of its dimensions' mean variance) over its weight. Returns the offsets and scales, which the
 * query goes through too.
 */
export function normalize(schema: FeatureSchema, raw: Float32Array, frames: number): { offset: Float32Array; scale: Float32Array } {
  const { starts, size } = layout(schema);
  const offset = new Float32Array(size), scale = new Float32Array(size);
  schema.forEach((t, ti) => {
    const s0 = starts[ti], n = termSize(t);
    let variance = 0;
    for (let d = s0; d < s0 + n; d++) {
      let mean = 0;
      for (let f = 0; f < frames; f++) mean += raw[f * size + d];
      mean /= Math.max(1, frames);
      let v = 0;
      for (let f = 0; f < frames; f++) { const e = raw[f * size + d] - mean; v += e * e; }
      variance += v / Math.max(1, frames);
      offset[d] = mean;
    }
    const std = Math.sqrt(variance / n);
    const sc = (std > 1e-6 ? std : 1) / Math.max(t.weight, 1e-6);
    for (let d = s0; d < s0 + n; d++) scale[d] = sc;
  });
  for (let f = 0; f < frames; f++) for (let d = 0; d < size; d++) raw[f * size + d] = (raw[f * size + d] - offset[d]) / scale[d];
  return { offset, scale };
}
