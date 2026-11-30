/**
 * Fading in closed form.
 *
 * Everything in a mind that changes with time alone (a memory growing faint, anger cooling, a face being forgotten)
 * is stored as its value at the moment it was last touched plus a half-life, and read as a function of the time
 * asked. Nothing is stepped. So a mind looked at every second and one looked at once a day are the same mind: only
 * events (seeing, being told, meeting) change state, and they carry their own times. This is what lets a person run
 * in the near tier and the far tier and come out identical (the follow test).
 *
 * `halving` is 2^-x from additions and multiplications only, so it gives the same bits in every JavaScript engine
 * (Math.pow and Math.exp are not pinned by the spec).
 */

const C = [
  1, -0.693147180424239, 0.24022650394768688, -0.05550408032565433, 0.009617989602805172,
  -0.0013329601084498088, 0.0001533631221486128, -1.4573244820177244e-5, 9.374334403616321e-7,
];
const POW2: number[] = [1];
for (let i = 1; i < 64; i++) POW2.push(POW2[i - 1] * 0.5);

/** 2^-x for x >= 0 (x < 0 counts as 0), to about 4e-12 relative, exact at whole numbers, the same bits everywhere. */
export function halving(x: number): number {
  if (!(x > 0)) return 1;
  const n = Math.floor(x);
  if (n >= 64) return 0;
  const f = x - n;
  let p = C[8];
  for (let i = 7; i >= 0; i--) p = p * f + C[i];
  return p * POW2[n];
}

/**
 * A value that fades towards a floor: `value` at time `at`, halving its distance to `floor` every `halfLife`.
 * Plain data, so it goes into snapshots as it is.
 */
export interface Trace {
  at: number;
  value: number;
  halfLife: number;
  floor: number;
}

export function trace(at: number, value: number, halfLife: number, floor = 0): Trace {
  return { at, value, halfLife, floor };
}

/** The trace's value at time t (never before its last touch: earlier times read as the last touch). */
export function traceAt(tr: Trace, t: number): number {
  if (!(tr.halfLife > 0) || tr.halfLife === Infinity) return tr.value;
  return tr.floor + (tr.value - tr.floor) * halving((t - tr.at) / tr.halfLife);
}

/** Touch the trace at t: read it, move it `gain` of the way to `towards`, and keep fading from there. */
export function touch(tr: Trace, t: number, gain: number, towards = 1): void {
  const v = traceAt(tr, t);
  tr.value = v + (towards - v) * gain;
  tr.at = Math.max(tr.at, t);
}

/**
 * Rehearsal (the spacing effect): recalling or retelling something makes it strong again and slower to fade.
 * Each rehearsal lengthens the half-life by `spacing`, up to `maxHalfLife`.
 */
export function rehearse(tr: Trace, t: number, gain: number, spacing: number, maxHalfLife: number): void {
  touch(tr, t, gain, 1);
  tr.halfLife = Math.min(maxHalfLife, tr.halfLife * spacing);
}
