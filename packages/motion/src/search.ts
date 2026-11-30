/**
 * The pose search: the frame whose features are nearest a query (squared distance over normalized features).
 * One interface for every backend. The CPU backend is exact and authoritative: it prunes with bounding boxes over
 * runs of 16 and 64 frames (Holden's acceleration), which can only skip frames that could not win, so it returns
 * what a full scan returns. A GPU backend takes the same queries in batches (`findMany`) and must agree with it.
 */

import type { Database } from './database';

export interface SearchQuery {
  /** Normalized features (`size` numbers). */
  features: Float32Array;
  /** The frame now playing, or -1: frames near it in its clip are left out, and continuing it is the bar to beat. */
  current: number;
  /** Only frames with all of these tag bits. */
  require?: number;
  /** No frames with any of these tag bits. */
  exclude?: number;
  /** A cost the result must beat (default: none). */
  bound?: number;
}

export interface SearchResult {
  /** The best frame, or -1 when none beat the bound. */
  frame: number;
  cost: number;
}

export interface SearchOptions {
  /** Frames this close to the playing one, in its clip, are left out (s, default 0.2): no stutter back and forth. */
  ignoreNear?: number;
  /** Frames this close to the end of a clip that does not loop are left out (s, default 0.33): its future is cut short. */
  ignoreEnd?: number;
}

export interface PoseSearch {
  readonly backend: 'cpu' | 'gpu';
  /** One query, now (the CPU backend). */
  find(query: SearchQuery): SearchResult;
  /** Many queries at once, e.g. every body that searches this frame (one GPU submission). Same results as `find`. */
  findMany(queries: readonly SearchQuery[]): Promise<SearchResult[]>;
}

const SMALL = 16, LARGE = 64;

/** Bounding boxes (min and max per feature) over runs of `run` frames. */
function boxes(db: Database, run: number): { min: Float32Array; max: Float32Array } {
  const count = Math.ceil(db.frames / run), size = db.size;
  const min = new Float32Array(count * size).fill(Infinity), max = new Float32Array(count * size).fill(-Infinity);
  for (let f = 0; f < db.frames; f++) {
    const b = Math.floor(f / run) * size, o = f * size;
    for (let d = 0; d < size; d++) {
      const v = db.features[o + d];
      if (v < min[b + d]) min[b + d] = v;
      if (v > max[b + d]) max[b + d] = v;
    }
  }
  return { min, max };
}

/** The lower bound of the cost of any frame in a box. */
function boxCost(q: Float32Array, min: Float32Array, max: Float32Array, b: number, size: number, stop: number): number {
  let c = 0;
  for (let d = 0; d < size; d++) {
    const v = q[d], lo = min[b + d], hi = max[b + d];
    const e = v < lo ? lo - v : v > hi ? v - hi : 0;
    c += e * e;
    if (c >= stop) return c;
  }
  return c;
}

export function frameCost(db: Database, q: Float32Array, frame: number, stop = Infinity): number {
  const size = db.size, o = frame * size;
  let c = 0;
  for (let d = 0; d < size; d++) {
    const e = q[d] - db.features[o + d];
    c += e * e;
    if (c >= stop) return c;
  }
  return c;
}

/** Whether the search may jump to a frame (tags, not near the playing frame, not at the end of a clip). */
function allowed(db: Database, f: number, q: SearchQuery, near: number, endFrames: number): boolean {
  const bits = db.tagBits[f];
  if (q.require && (bits & q.require) !== q.require) return false;
  if (q.exclude && (bits & q.exclude) !== 0) return false;
  const clip = db.clips[db.clipOf[f]];
  if (!clip.loop && f >= clip.end - endFrames) return false;
  if (q.current >= 0 && db.clipOf[q.current] === db.clipOf[f]) {
    let d = Math.abs(f - q.current);
    if (clip.loop) d = Math.min(d, clip.end - clip.start - d);
    if (d <= near) return false;
  }
  return true;
}

/** The exact search on the CPU. */
export function cpuSearch(db: Database, options: SearchOptions = {}): PoseSearch {
  const near = Math.round((options.ignoreNear ?? 0.2) * db.fps), endFrames = Math.round((options.ignoreEnd ?? 1 / 3) * db.fps);
  const small = boxes(db, SMALL), large = boxes(db, LARGE), size = db.size;
  const find = (q: SearchQuery): SearchResult => {
    let best = q.bound ?? Infinity, frame = -1;
    const f = q.features;
    let i = 0;
    while (i < db.frames) {
      const L = Math.floor(i / LARGE), largeEnd = Math.min(db.frames, (L + 1) * LARGE);
      if (boxCost(f, large.min, large.max, L * size, size, best) >= best) { i = largeEnd; continue; }
      while (i < largeEnd) {
        const S = Math.floor(i / SMALL), smallEnd = Math.min(db.frames, (S + 1) * SMALL);
        if (boxCost(f, small.min, small.max, S * size, size, best) >= best) { i = smallEnd; continue; }
        for (; i < smallEnd; i++) {
          if (!allowed(db, i, q, near, endFrames)) continue;
          const c = frameCost(db, f, i, best);
          if (c < best) { best = c; frame = i; }
        }
      }
    }
    return { frame, cost: frame < 0 ? Infinity : best };
  };
  return { backend: 'cpu', find, findMany: async (qs) => qs.map(find) };
}

/** Every frame, one by one: the reference the pruned and GPU searches are tested against. */
export function fullScan(db: Database, q: SearchQuery, options: SearchOptions = {}): SearchResult {
  const near = Math.round((options.ignoreNear ?? 0.2) * db.fps), endFrames = Math.round((options.ignoreEnd ?? 1 / 3) * db.fps);
  let best = q.bound ?? Infinity, frame = -1;
  for (let i = 0; i < db.frames; i++) {
    if (!allowed(db, i, q, near, endFrames)) continue;
    const c = frameCost(db, q.features, i);
    if (c < best) { best = c; frame = i; }
  }
  return { frame, cost: frame < 0 ? Infinity : best };
}

/** Tag names to bits for `require` and `exclude`. */
export function tagMask(db: Database, tags: readonly string[]): number {
  let m = 0;
  for (const t of tags) {
    const i = db.tags.indexOf(t);
    if (i < 0) throw new Error(`motion: no tag ${t}`);
    m |= 1 << i;
  }
  return m >>> 0;
}
