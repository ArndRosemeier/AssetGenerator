/**
 * Rooms that dress themselves by rules.
 *
 * A dressing list names kinds and how many (or how many per thing of some kind: chairs per table, mugs per table).
 * The list is laid down in layer order: the build and furniture first, then fittings, then what use leaves and the
 * clutter, each fitted round what is already there. Every kind's own placement rules decide where a copy may go:
 * which areas it may be in at all, whether it stands on the floor, against a wall, hung on one, on a surface or
 * round another thing, what it must be near or away from, which way it faces, and how much floor its use needs.
 *
 * Nothing may block a doorway or cut the room apart: after each solid thing every door still reaches every other
 * and every thing people use can still be walked up to. Candidates are drawn from a seed per area, kind and copy,
 * so the same seed dresses the same room, and adding one kind to the list moves nothing placed before it.
 */
import { Rng, deriveSeed } from '@futuremagic/core';
import type { Box, Point } from './geometry';
import { boxDistance, boxInPolygon, boxesOverlap, corners, edgeDistance, inPolygon, pointBoxDistance, segmentDistance, signedArea, toLocal, toWorld, yawTowards } from './geometry';
import type { Kind, Value } from './kinds';
import { offerSpots } from './kinds';
import type { TagQuery } from './tags';
import { tagsMatch } from './tags';
import type { Area, Thing, Things } from './things';

export interface DressItem {
  kind: string;
  /** How many, or a range drawn from the seed. Default 1. */
  count?: number | readonly [number, number];
  /** That many for each thing in the area with these tags, placed at or on it (chairs per table). */
  per?: TagQuery;
  /** Missing: the area's owner. */
  owner?: string;
  state?: Record<string, Value>;
}

export interface DressOptions {
  seed: number;
  /** Candidate places tried per copy. Default 48. */
  tries?: number;
  /** Radius of a walking body (m). Default 0.25. */
  body?: number;
}

export interface Missed {
  kind: string;
  /** `area`: the kind may not be in this area; `abstract`: it has no size; `room`: no place fitted the rules. */
  reason: 'area' | 'abstract' | 'room';
  /** The thing it was meant to go at or on (`per`). */
  at?: string;
}

export interface Dressed {
  placed: string[];
  missed: Missed[];
}

/** Dress an area from a list. Things already in it (laid by hand) stay and are fitted round. */
export function dress(things: Things, areaId: string, items: readonly DressItem[], opts: DressOptions): Dressed {
  const area = things.area(areaId);
  const order = items
    .map((item, i) => ({ item, i, layer: things.catalogue.kind(item.kind).layer }))
    .sort((a, b) => a.layer - b.layer || a.i - b.i);
  const out: Dressed = { placed: [], missed: [] };
  for (const { item, i } of order) {
    const kind = things.catalogue.kind(item.kind);
    if (!kind.size || !kind.place) {
      out.missed.push({ kind: kind.id, reason: 'abstract' });
      continue;
    }
    if (kind.place.areas !== undefined && !tagsMatch(new Set(area.tags), kind.place.areas)) {
      out.missed.push({ kind: kind.id, reason: 'area' });
      continue;
    }
    const targets: (string | undefined)[] = item.per ? things.find({ area: areaId, tags: item.per }).map((t) => t.id) : [undefined];
    for (const target of targets) {
      const rng = new Rng(deriveSeed(opts.seed, 'dress', areaId, i, kind.id, target ?? ''));
      const count = typeof item.count === 'number' ? item.count : item.count ? rng.int(item.count[0], item.count[1]) : 1;
      for (let n = 0; n < count; n++) {
        const t = place(things, area, kind, {
          seed: deriveSeed(opts.seed, 'place', areaId, i, kind.id, target ?? '', n),
          target, owner: item.owner ?? area.owner, state: item.state, tries: opts.tries, body: opts.body,
        });
        if (t) out.placed.push(t.id);
        else out.missed.push(target ? { kind: kind.id, reason: 'room', at: target } : { kind: kind.id, reason: 'room' });
      }
    }
  }
  return out;
}

export interface PlaceOptions {
  seed: number;
  /** Put it at or on this thing (`around` and `surface` kinds). Otherwise any fitting thing in the area. */
  target?: string;
  owner?: string;
  state?: Record<string, Value>;
  tries?: number;
  body?: number;
  /** For `around` and `surface` kinds: prefer places near this point (where a drinker sat). */
  near?: { x: number; z: number };
}

/** Place one thing of a kind in an area by its rules, or null when nothing fits. */
export function place(things: Things, area: Area, kind: Kind, opts: PlaceOptions): Thing | null {
  const rng = new Rng(opts.seed);
  const tries = opts.tries ?? 48;
  const body = opts.body ?? 0.25;
  const room = new Room(things, area, body);
  const candidates: Candidate[] = [];
  for (let k = 0; k < tries; k++) {
    const c = room.propose(kind, rng, opts.target);
    if (!c || !room.fits(kind, c)) continue;
    c.score = room.score(kind, c) + rng.float() * 0.25 - (opts.near ? Math.hypot(c.x - opts.near.x, c.z - opts.near.z) : 0);
    candidates.push(c);
  }
  candidates.sort((a, b) => b.score - a.score);
  const blocks = kind.solid && room.atFloor(kind, candidates[0] ?? null);
  for (const c of candidates) {
    if (blocks && !room.stillWalkable(kind, c)) continue;
    const t = things.create(kind.id, {
      x: c.x, y: c.y, z: c.z, yaw: c.yaw, area: area.id,
      ...(c.on !== undefined ? { on: c.on, level: c.level } : {}),
      ...(opts.owner !== undefined ? { owner: opts.owner } : {}),
      state: { ...(opts.state ?? {}) },
    });
    return t;
  }
  return null;
}

interface Candidate {
  x: number;
  y: number;
  z: number;
  yaw: number;
  on?: string;
  level?: number;
  /** For `around`: the thing it is placed round. */
  at?: string;
  score: number;
}

const DOOR_DEPTH = 1.0;
const DOOR_HEIGHT = 2.1;

/** An area with what is in it, for one placement. */
class Room {
  readonly poly: readonly Point[];
  readonly ccw: boolean;
  readonly present: Thing[];
  readonly doorZones: Box[];
  private readonly edges: { a: Point; b: Point; len: number }[];

  constructor(readonly things: Things, readonly area: Area, readonly body: number) {
    this.poly = area.outline;
    this.ccw = signedArea(this.poly) > 0;
    this.present = things.find({ area: area.id });
    this.edges = this.poly.map((a, i) => {
      const b = this.poly[(i + 1) % this.poly.length];
      return { a, b, len: Math.hypot(b[0] - a[0], b[1] - a[1]) };
    });
    this.doorZones = area.doors.map((d) => {
      const [x, z] = toWorld(d.x, d.z, d.yaw, 0, DOOR_DEPTH / 2);
      return { x, z, hw: d.width / 2, hd: DOOR_DEPTH / 2, yaw: d.yaw };
    });
  }

  /** The inward normal of an edge, as a yaw. */
  private inward(e: { a: Point; b: Point }): number {
    const vx = e.b[0] - e.a[0];
    const vz = e.b[1] - e.a[1];
    const [nx, nz] = this.ccw ? [-vz, vx] : [vz, -vx];
    return Math.atan2(nx, nz);
  }

  private pickEdge(rng: Rng): { a: Point; b: Point; len: number } {
    return rng.weighted(this.edges, (e) => e.len);
  }

  /** A place with its back to edge `e`, `t` of the way along it, facing into the room (turned by `turn`). */
  private againstWall(e: { a: Point; b: Point }, t: number, s: { d: number }, y: number, turn: number): Candidate {
    const yaw = this.inward(e);
    const off = s.d / 2 + 0.002;
    const ex = e.a[0] + (e.b[0] - e.a[0]) * t;
    const ez = e.a[1] + (e.b[1] - e.a[1]) * t;
    return { x: ex + Math.sin(yaw) * off, y, z: ez + Math.cos(yaw) * off, yaw: yaw + turn, score: 0 };
  }

  propose(kind: Kind, rng: Rng, target?: string): Candidate | null {
    const p = kind.place!;
    const s = kind.size!;
    const floor = this.area.floor;
    const stand = p.stand;
    if (stand === 'floor' && p.corner && rng.chance(0.75)) {
      // Snug into a corner: back to one wall, side to the next.
      const e = this.pickEdge(rng);
      if (e.len < s.w) return null;
      const end = rng.chance(0.5);
      const t = (end ? e.len - s.w / 2 - 0.002 : s.w / 2 + 0.002) / e.len;
      return this.againstWall(e, t, s, floor, rng.int(0, 1) * Math.PI);
    }
    if (stand === 'floor') {
      const [x0, z0, x1, z1] = bounds(this.poly);
      const x = rng.range(x0, x1);
      const z = rng.range(z0, z1);
      if (!inPolygon(this.poly, x, z)) return null;
      const face = p.face !== undefined ? this.nearest(p.face, x, z) : null;
      const base = this.inward(this.edges.reduce((a, b) => (b.len > a.len ? b : a)));
      const yaw = face ? snapYaw(yawTowards(x, z, face.x, face.z), base, rng) : base + (rng.int(0, 3) * Math.PI) / 2;
      return { x, y: floor, z, yaw, score: 0 };
    }
    if (stand === 'wall' || stand === 'hang') {
      const e = this.pickEdge(rng);
      if (e.len < s.w) return null;
      const t = rng.range(s.w / 2, e.len - s.w / 2) / e.len;
      return this.againstWall(e, t, s, stand === 'hang' ? floor + (p.hang ?? 1.2) : floor, 0);
    }
    if ('surface' in stand) {
      const supports = (target ? [this.things.get(target)] : this.present).filter(
        (t) => tagsMatch(this.things.kindOf(t).tags, stand.surface) && this.things.kindOf(t).surfaces.length > 0,
      );
      if (!supports.length) return null;
      const sup = rng.weighted(supports, (t) => {
        const k = this.things.kindOf(t);
        return k.size!.w * k.size!.d * k.surfaces.length;
      });
      const sk = this.things.kindOf(sup);
      const level = rng.int(0, sk.surfaces.length - 1);
      const surf = sk.surfaces[level];
      const inset = surf.inset ?? 0.03;
      const hw = sk.size!.w / 2 - inset;
      const hd = sk.size!.d / 2 - inset;
      if (hw <= 0 || hd <= 0) return null;
      const [x, z] = toWorld(sup.x, sup.z, sup.yaw, rng.range(-hw, hw), rng.range(-hd, hd));
      const yaw = sup.yaw + (rng.int(0, 3) * Math.PI) / 2 + (kind.movable ? rng.range(-0.4, 0.4) : 0);
      return { x, y: sup.y + surf.height, z, yaw, on: sup.id, level, score: 0 };
    }
    // around
    const hosts = (target ? [this.things.get(target)] : this.present).filter((t) => tagsMatch(this.things.kindOf(t).tags, stand.around));
    if (!hosts.length) return null;
    const host = rng.pick(hosts);
    const hs = this.things.kindOf(host).size!;
    const side = rng.int(0, 3);
    const along = side % 2 === 0 ? hs.w : hs.d;
    const reach = (side % 2 === 0 ? hs.d : hs.w) / 2 + (stand.gap ?? 0.1) + s.d / 2;
    const slack = Math.max(0, along / 2 - s.w / 2);
    const u = rng.range(-slack, slack);
    const local: [number, number] = side === 0 ? [u, reach] : side === 1 ? [reach, u] : side === 2 ? [u, -reach] : [-reach, u];
    const [x, z] = toWorld(host.x, host.z, host.yaw, local[0], local[1]);
    const yaw = host.yaw + [Math.PI, -Math.PI / 2, 0, Math.PI / 2][side];
    return { x, y: floor, z, yaw, at: host.id, score: 0 };
  }

  /** The kind's rules hold at this place. */
  fits(kind: Kind, c: Candidate): boolean {
    const p = kind.place!;
    const s = kind.size!;
    const box: Box = { x: c.x, z: c.z, hw: s.w / 2, hd: s.d / 2, yaw: c.yaw };
    const y0 = c.y;
    const y1 = c.y + s.h;
    if (y1 > this.area.floor + this.area.height + 1e-9) return false;
    if (c.on !== undefined) {
      const sup = this.things.get(c.on);
      const sk = this.things.kindOf(sup);
      const inset = sk.surfaces[c.level!].inset ?? 0.03;
      for (const [cx, cz] of corners(box)) {
        const [lx, lz] = toLocal(sup.x, sup.z, sup.yaw, cx, cz);
        if (Math.abs(lx) > sk.size!.w / 2 - inset + 1e-9 || Math.abs(lz) > sk.size!.d / 2 - inset + 1e-9) return false;
      }
    } else if (!boxInPolygon(this.poly, box)) return false;

    for (const o of this.present) {
      if (c.on !== undefined && (o.id === c.on || this.things.carries(o.id, c.on))) continue;
      const [o0, o1] = this.things.span(o);
      if (o1 <= y0 + 1e-9 || o0 >= y1 - 1e-9) continue;
      if (boxesOverlap(box, this.things.box(o))) return false;
    }
    const low = c.on === undefined && y0 < this.area.floor + DOOR_HEIGHT;
    if (low) for (const d of this.doorZones) if (boxesOverlap(box, d)) return false;

    // Floor kept free for use: this thing's own, and that of every thing already here.
    const atFloor = c.on === undefined && p.stand !== 'hang';
    if (atFloor) {
      const front = this.frontOf(kind);
      if (front > 0) {
        const fz = frontBox(c.x, c.z, c.yaw, s, front);
        if (!boxInPolygon(this.poly, fz)) return false;
        for (const o of this.present) {
          const ok = this.things.kindOf(o);
          if (ok.solid && o.on === undefined && this.things.span(o)[0] < this.area.floor + 1 && boxesOverlap(fz, this.things.box(o))) return false;
        }
      }
      if (kind.solid) {
        for (const o of this.present) {
          if (o.id === c.at) continue;
          const ok = this.things.kindOf(o);
          if (o.on !== undefined || ok.place?.stand === 'hang') continue;
          const of = this.frontOf(ok);
          if (of > 0 && boxesOverlap(box, frontBox(o.x, o.z, o.yaw, ok.size!, of))) return false;
        }
      }
    }

    for (const n of p.near ?? []) if (n.need && this.nearestDistance(n.tags, box) > n.within) return false;
    for (const f of p.far ?? []) if (this.nearestDistance(f.tags, box) < f.beyond) return false;
    return true;
  }

  score(kind: Kind, c: Candidate): number {
    const p = kind.place!;
    const s = kind.size!;
    const box: Box = { x: c.x, z: c.z, hw: s.w / 2, hd: s.d / 2, yaw: c.yaw };
    let score = 0;
    for (const n of p.near ?? []) {
      const d = this.nearestDistance(n.tags, box);
      if (d <= n.within) score += (n.weight ?? 1) * (1 - d / Math.max(n.within, 1e-6));
    }
    if (p.corner && c.on === undefined) {
      const close = this.edges.filter((e) => corners(box).some(([x, z]) => segmentDistance(e.a, e.b, x, z) < 0.05)).length;
      if (close >= 2) score += 1;
    }
    return score;
  }

  frontOf(kind: Kind): number {
    const p = kind.place;
    if (!p) return 0;
    if (p.front !== undefined) return p.front;
    if (typeof p.stand === 'object' || p.stand === 'hang') return 0;
    return kind.offers.length ? 0.6 : 0;
  }

  atFloor(kind: Kind, c: Candidate | null): boolean {
    return !!c && c.on === undefined && kind.place!.stand !== 'hang';
  }

  /** Nearest thing (or door, for the tag `door`) with these tags, edge to edge from a box. */
  nearestDistance(q: TagQuery, box: Box): number {
    let d = Infinity;
    for (const o of this.present) if (tagsMatch(this.things.kindOf(o).tags, q)) d = Math.min(d, boxDistance(box, this.things.box(o)));
    if (tagsMatch(DOOR_TAGS, q)) for (const z of this.area.doors) d = Math.min(d, pointBoxDistance(box, z.x, z.z));
    return d;
  }

  nearest(q: TagQuery, x: number, z: number): { x: number; z: number } | null {
    let best: { x: number; z: number } | null = null;
    let bd = Infinity;
    for (const o of this.present) {
      if (!tagsMatch(this.things.kindOf(o).tags, q)) continue;
      const d = pointBoxDistance(this.things.box(o), x, z);
      if (d < bd) [bd, best] = [d, { x: o.x, z: o.z }];
    }
    if (tagsMatch(DOOR_TAGS, q)) for (const o of this.area.doors) {
      const d = Math.hypot(o.x - x, o.z - z);
      if (d < bd) [bd, best] = [d, o];
    }
    return best;
  }

  /** With this solid thing added, does every door still reach every other and every used thing? */
  stillWalkable(kind: Kind, c: Candidate): boolean {
    const extra = { box: { x: c.x, z: c.z, hw: kind.size!.w / 2, hd: kind.size!.d / 2, yaw: c.yaw } };
    const grid = walkGrid(this.things, this.area, this.body, [extra.box]);
    const users = [...this.present.filter((t) => t.on === undefined), { id: '', kind: kind.id, x: c.x, y: c.y, z: c.z, yaw: c.yaw, state: {} }];
    return grid.connected(this.area, this.things, users);
  }
}

const DOOR_TAGS: ReadonlySet<string> = new Set(['door']);

/** The floor a body of radius `body` can stand on, on a 0.2 m grid. */
export class WalkGrid {
  constructor(
    readonly x0: number,
    readonly z0: number,
    readonly nx: number,
    readonly nz: number,
    readonly step: number,
    readonly free: Uint8Array,
  ) {}

  cell(x: number, z: number): number {
    const i = Math.floor((x - this.x0) / this.step);
    const j = Math.floor((z - this.z0) / this.step);
    return i < 0 || j < 0 || i >= this.nx || j >= this.nz ? -1 : j * this.nx + i;
  }

  /** Free cells reachable from a cell (flood fill). */
  reach(from: number): Uint8Array {
    const seen = new Uint8Array(this.free.length);
    if (from < 0 || !this.free[from]) return seen;
    const stack = [from];
    seen[from] = 1;
    while (stack.length) {
      const c = stack.pop()!;
      const i = c % this.nx;
      const j = (c - i) / this.nx;
      for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) {
        const a = i + di;
        const b = j + dj;
        if (a < 0 || b < 0 || a >= this.nx || b >= this.nz) continue;
        const n = b * this.nx + a;
        if (this.free[n] && !seen[n]) {
          seen[n] = 1;
          stack.push(n);
        }
      }
    }
    return seen;
  }

  /** Is some reached cell within `r` of (x, z)? */
  reaches(seen: Uint8Array, x: number, z: number, r: number): boolean {
    const i0 = Math.max(0, Math.floor((x - r - this.x0) / this.step));
    const i1 = Math.min(this.nx - 1, Math.floor((x + r - this.x0) / this.step));
    const j0 = Math.max(0, Math.floor((z - r - this.z0) / this.step));
    const j1 = Math.min(this.nz - 1, Math.floor((z + r - this.z0) / this.step));
    for (let j = j0; j <= j1; j++)
      for (let i = i0; i <= i1; i++) {
        const cx = this.x0 + (i + 0.5) * this.step;
        const cz = this.z0 + (j + 0.5) * this.step;
        if (seen[j * this.nx + i] && Math.hypot(cx - x, cz - z) <= r) return true;
      }
    return false;
  }

  /**
   * Every door reaches every other, and every thing on the floor that offers something can be walked up to
   * (one of its spots is within 0.6 m of floor reached from the first door, or from the first such spot when
   * the area has no doors).
   */
  connected(area: Area, things: Things, onFloor: readonly Thing[]): boolean {
    const entries = area.doors.map((d) => toWorld(d.x, d.z, d.yaw, 0, 0.35));
    const spots: [number, number][][] = [];
    for (const t of onFloor) {
      const k = things.catalogue.kind(t.kind);
      if (!k.offers.length || k.place?.stand === 'hang') continue;
      spots.push(k.offers.flatMap((o) => offerSpots(k, o)).map((s) => toWorld(t.x, t.z, t.yaw, s.x, s.z)));
    }
    let start = entries.length ? this.near(entries[0][0], entries[0][1], 0.6) : -1;
    if (start < 0 && !entries.length) for (const s of spots.flat()) if ((start = this.near(s[0], s[1], 0.6)) >= 0) break;
    if (start < 0) return entries.length === 0 && spots.length === 0;
    const seen = this.reach(start);
    for (const [x, z] of entries) if (!this.reaches(seen, x, z, 0.6)) return false;
    for (const s of spots) if (!s.some(([x, z]) => this.reaches(seen, x, z, 0.6))) return false;
    return true;
  }

  private near(x: number, z: number, r: number): number {
    let best = -1;
    let bd = Infinity;
    const i0 = Math.max(0, Math.floor((x - r - this.x0) / this.step));
    const i1 = Math.min(this.nx - 1, Math.floor((x + r - this.x0) / this.step));
    const j0 = Math.max(0, Math.floor((z - r - this.z0) / this.step));
    const j1 = Math.min(this.nz - 1, Math.floor((z + r - this.z0) / this.step));
    for (let j = j0; j <= j1; j++)
      for (let i = i0; i <= i1; i++) {
        const c = j * this.nx + i;
        if (!this.free[c]) continue;
        const d = Math.hypot(this.x0 + (i + 0.5) * this.step - x, this.z0 + (j + 0.5) * this.step - z);
        if (d <= r && d < bd) [bd, best] = [d, c];
      }
    return best;
  }
}

/** The walkable floor of an area: inside the outline, a body's radius from walls and from solid things on the floor. */
export function walkGrid(things: Things, area: Area, body = 0.25, extra: readonly Box[] = [], step = 0.2): WalkGrid {
  const [x0, z0, x1, z1] = bounds(area.outline);
  const nx = Math.max(1, Math.ceil((x1 - x0) / step));
  const nz = Math.max(1, Math.ceil((z1 - z0) / step));
  const free = new Uint8Array(nx * nz);
  const solids: Box[] = [...extra];
  for (const t of things.find({ area: area.id })) {
    const k = things.kindOf(t);
    if (k.solid && t.on === undefined && t.y < area.floor + 1 && k.place?.stand !== 'hang') solids.push(things.box(t));
  }
  for (let j = 0; j < nz; j++)
    for (let i = 0; i < nx; i++) {
      const x = x0 + (i + 0.5) * step;
      const z = z0 + (j + 0.5) * step;
      if (!inPolygon(area.outline, x, z) || edgeDistance(area.outline, x, z) < body) continue;
      let ok = true;
      for (const b of solids) if (pointBoxDistance(b, x, z) < body) { ok = false; break; }
      if (ok) free[j * nx + i] = 1;
    }
  return new WalkGrid(x0, z0, nx, nz, step, free);
}

function bounds(poly: readonly Point[]): [number, number, number, number] {
  let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
  for (const [x, z] of poly) {
    x0 = Math.min(x0, x); x1 = Math.max(x1, x);
    z0 = Math.min(z0, z); z1 = Math.max(z1, z);
  }
  return [x0, z0, x1, z1];
}

/** The free floor in front of a thing: its width, `depth` deep. */
function frontBox(x: number, z: number, yaw: number, s: { w: number; d: number }, depth: number): Box {
  const [cx, cz] = toWorld(x, z, yaw, 0, s.d / 2 + depth / 2);
  return { x: cx, z: cz, hw: s.w / 2, hd: depth / 2, yaw };
}

/** A facing turned to the nearest quarter of the room's own axes, so furniture lines up, with a seeded wobble. */
function snapYaw(yaw: number, base: number, rng: Rng): number {
  const q = Math.round((yaw - base) / (Math.PI / 2));
  return base + (q * Math.PI) / 2 + rng.range(-0.05, 0.05);
}
