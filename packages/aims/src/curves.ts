/**
 * Response curves: how much a consideration counts for a given input (Dave Mark's Infinite Axis Utility System).
 *
 * A consideration reads one number from the situation (how hungry, what hour, how long the walk) and a curve turns it
 * into a score between 0 and 1. The curve is where the character lives: hunger that barely matters until it is
 * pressing is a logistic, a walk that costs a little at once and much later is a power, the hours a man likes to work
 * are points. Curves are plain data, so a debug view can draw them and a game can keep them in JSON.
 *
 * Every curve gives the same bits in every engine: no Math.pow or Math.exp, only `@futuremagic/core`'s exact ones.
 */
import { clamp, exactExp2, exactPow, halving } from '@futuremagic/core';

export type Curve =
  /** y = slope x + offset. */
  | { kind: 'linear'; slope?: number; offset?: number; invert?: boolean }
  /** y = scale (x - shift)^exponent + offset; 0 where x < shift. Exponent 2: slow then steep; 0.5: steep then slow. */
  | { kind: 'power'; exponent: number; scale?: number; shift?: number; offset?: number; invert?: boolean }
  /** The S: low below `mid`, high above, `steepness` how sharp (10: over about half the range). */
  | { kind: 'logistic'; mid?: number; steepness?: number; invert?: boolean }
  /** 1 at `mid`, a half `width` away from it, falling off like a bell. */
  | { kind: 'bell'; mid: number; width: number; invert?: boolean }
  /** `low` below `at`, `high` from it. */
  | { kind: 'step'; at: number; low?: number; high?: number; invert?: boolean }
  /**
   * Straight lines through points [x, y] in order of x, flat beyond the ends; with `wrap` the x axis is a circle of
   * that length (24 for the hours of a day), so the last point runs on into the first.
   */
  | { kind: 'points'; points: readonly (readonly [number, number])[]; wrap?: number; invert?: boolean }
  | { kind: 'constant'; value: number };

/** The curve's score for an input, clamped to 0..1 (NaN reads as 0). */
export function curveAt(curve: Curve, x: number): number {
  let y: number;
  switch (curve.kind) {
    case 'linear':
      y = (curve.slope ?? 1) * x + (curve.offset ?? 0);
      break;
    case 'power': {
      const d = x - (curve.shift ?? 0);
      y = (curve.scale ?? 1) * (d > 0 ? exactPow(d, curve.exponent) : 0) + (curve.offset ?? 0);
      break;
    }
    case 'logistic': {
      // 1 / (1 + e^-z) with e^-z = 2^(-z log2 e), read on the side where it cannot overflow.
      const z = (curve.steepness ?? 10) * (x - (curve.mid ?? 0.5)) * Math.LOG2E;
      y = z >= 0 ? 1 / (1 + halving(z)) : 1 / (1 + exactExp2(-z));
      break;
    }
    case 'bell': {
      const u = (x - curve.mid) / curve.width;
      y = halving(u * u);
      break;
    }
    case 'step':
      y = x >= curve.at ? (curve.high ?? 1) : (curve.low ?? 0);
      break;
    case 'points':
      y = pointsAt(curve.points, x, curve.wrap);
      break;
    case 'constant':
      return clamp(curve.value, 0, 1);
  }
  if ('invert' in curve && curve.invert) y = 1 - y;
  return y > 0 ? (y < 1 ? y : 1) : 0;
}

function pointsAt(pts: readonly (readonly [number, number])[], x: number, wrap?: number): number {
  const n = pts.length;
  if (n === 0) return 0;
  if (n === 1) return pts[0][1];
  if (wrap !== undefined && wrap > 0) {
    x = x - Math.floor(x / wrap) * wrap;
    // Before the first point or after the last, the line runs from the last point round to the first.
    const [lx, ly] = pts[n - 1];
    const [fx, fy] = pts[0];
    if (x < fx || x >= lx) {
      const span = fx + wrap - lx;
      const at = x >= lx ? x - lx : x + wrap - lx;
      return span > 0 ? ly + ((fy - ly) * at) / span : fy;
    }
  } else {
    if (x <= pts[0][0]) return pts[0][1];
    if (x >= pts[n - 1][0]) return pts[n - 1][1];
  }
  for (let i = 1; i < n; i++) {
    const [x1, y1] = pts[i];
    if (x < x1) {
      const [x0, y0] = pts[i - 1];
      return x1 > x0 ? y0 + ((y1 - y0) * (x - x0)) / (x1 - x0) : y1;
    }
  }
  return pts[n - 1][1];
}

/** A handful of curves with names, for the usual shapes. */
export const curves = {
  /** More is more: y = x. */
  rising: { kind: 'linear' } as Curve,
  /** Less is more: y = 1 - x. */
  falling: { kind: 'linear', slope: -1, offset: 1 } as Curve,
  /** Hardly matters until it is pressing, then quickly a lot (hunger, tiredness). */
  pressing: { kind: 'logistic', mid: 0.55, steepness: 12 } as Curve,
  /** Slow at first, then steep (a walk grows costly). */
  quadratic: { kind: 'power', exponent: 2 } as Curve,
  /** 1 when the input is on, 0 when it is off. */
  yes: { kind: 'step', at: 0.5 } as Curve,
  /** 1 when the input is off, 0 when it is on. */
  no: { kind: 'step', at: 0.5, invert: true } as Curve,
};
