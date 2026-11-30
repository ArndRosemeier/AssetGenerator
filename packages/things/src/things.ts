/**
 * The things of a world: the ground truth of where every object is, what it stands on, whose it is and its state.
 *
 * One store holds them, with the areas they are in (rooms, yards, a stretch of street). People never read it for
 * what they know (that goes through their senses into a mind); it is what their beliefs point at and what they act
 * on. Everything is plain data, listed in id order, so a store saved and restored is the same store.
 */
import type { Catalogue, Kind, Value } from './kinds';
import type { Box, Point } from './geometry';
import { pointBoxDistance, boxDistance } from './geometry';
import type { TagQuery } from './tags';
import { tagsMatch } from './tags';

/** A doorway in an area's outline: where it is, how wide, and the way into the area. */
export interface Door {
  id: string;
  x: number;
  z: number;
  width: number;
  /** The yaw that faces into the area through it. */
  yaw: number;
  /** The area on the other side, if any. */
  to?: string;
}

/** A room, a yard or any stretch of ground things are in. */
export interface Area {
  id: string;
  /** The floor outline (x, z), either winding. */
  outline: Point[];
  /** Height of the floor. */
  floor: number;
  /** Clear height up to the ceiling. Infinity out of doors. */
  height: number;
  doors: Door[];
  /** What kind of place it is, for kinds' `areas` (`inn`, `taproom`, `smithy`, `indoors`). */
  tags: string[];
  /** How people name it (`taproom`), for talk. */
  noun?: string;
  owner?: string;
}

export interface Thing {
  id: string;
  kind: string;
  /** Middle of its foot. */
  x: number;
  y: number;
  z: number;
  yaw: number;
  area?: string;
  /** The thing it stands on, and which of its surfaces. */
  on?: string;
  level?: number;
  /** A person, or a group a person can belong to (`household:smith`, `town`). Missing: nobody's. */
  owner?: string;
  state: Record<string, Value>;
}

export interface Reservation {
  thing: string;
  spot: number;
  by: string;
  until: number;
}

export interface ThingsSnapshot {
  areas: Area[];
  things: Thing[];
  reservations: Reservation[];
  next: number;
}

export interface ThingQuery {
  tags?: TagQuery;
  area?: string;
  /** Standing on this thing. */
  on?: string;
  owner?: string;
  /** Within `r` metres of (x, z), edge of the thing's box to the point. */
  near?: { x: number; z: number; r: number };
}

const CELL = 4;

export class Things {
  readonly catalogue: Catalogue;
  private readonly areaMap = new Map<string, Area>();
  private readonly thingMap = new Map<string, Thing>();
  private readonly reservationMap = new Map<string, Reservation>();
  private readonly grid = new Map<string, Set<string>>();
  private readonly cellOf = new Map<string, string>();
  private next = 0;
  /** The largest half diagonal of any thing, so a search by middles misses no edge. */
  private reach = 0;

  constructor(catalogue: Catalogue, snapshot?: ThingsSnapshot) {
    this.catalogue = catalogue;
    if (snapshot) {
      for (const a of snapshot.areas) this.addArea(structuredClone(a));
      // Supports before what stands on them.
      let left = snapshot.things.map((t) => structuredClone(t));
      while (left.length) {
        const ready = left.filter((t) => t.on === undefined || this.thingMap.has(t.on));
        if (!ready.length) throw new Error(`things: "${left[0].id}" stands on unknown "${left[0].on}"`);
        for (const t of ready) this.add(t);
        left = left.filter((t) => !this.thingMap.has(t.id));
      }
      for (const r of snapshot.reservations) this.reservationMap.set(spotKey(r.thing, r.spot), { ...r });
      this.next = snapshot.next;
    }
  }

  // ---- areas

  addArea(area: Area): Area {
    if (this.areaMap.has(area.id)) throw new Error(`things: area "${area.id}" twice`);
    if (area.outline.length < 3) throw new Error(`things: area "${area.id}" needs an outline`);
    this.areaMap.set(area.id, area);
    return area;
  }

  area(id: string): Area {
    const a = this.areaMap.get(id);
    if (!a) throw new Error(`things: unknown area "${id}"`);
    return a;
  }

  areas(): Area[] {
    return sortById([...this.areaMap.values()]);
  }

  // ---- things

  /** A fresh id for a thing of this kind: `kind#n`. */
  newId(kind: string): string {
    return `${kind}#${this.next++}`;
  }

  add(thing: Thing): Thing {
    const kind = this.catalogue.kind(thing.kind);
    if (!kind.size) throw new Error(`things: kind "${thing.kind}" is abstract and cannot be placed`);
    if (this.thingMap.has(thing.id)) throw new Error(`things: thing "${thing.id}" twice`);
    if (thing.area !== undefined) this.area(thing.area);
    if (thing.on !== undefined && !this.thingMap.has(thing.on)) throw new Error(`things: "${thing.id}" stands on unknown "${thing.on}"`);
    for (const [k, v] of Object.entries(kind.state)) if (!(k in thing.state)) thing.state[k] = v;
    this.thingMap.set(thing.id, thing);
    this.reach = Math.max(this.reach, Math.hypot(kind.size.w, kind.size.d) / 2);
    this.index(thing);
    return thing;
  }

  /** A new thing of a kind, its state from the kind. */
  create(kind: string, at: Omit<Thing, 'id' | 'kind' | 'state'> & { id?: string; state?: Record<string, Value> }): Thing {
    const { id, state, ...pose } = at;
    return this.add({ ...pose, id: id ?? this.newId(kind), kind, state: { ...(state ?? {}) } });
  }

  has(id: string): boolean {
    return this.thingMap.has(id);
  }

  get(id: string): Thing {
    const t = this.thingMap.get(id);
    if (!t) throw new Error(`things: unknown thing "${id}"`);
    return t;
  }

  kindOf(id: string | Thing): Kind {
    return this.catalogue.kind((typeof id === 'string' ? this.get(id) : id).kind);
  }

  is(id: string | Thing, q: TagQuery): boolean {
    return tagsMatch(this.kindOf(id).tags, q);
  }

  /** Things matching a query, in id order. */
  find(q: ThingQuery = {}): Thing[] {
    let pool: Iterable<Thing> = this.thingMap.values();
    if (q.near) pool = this.around(q.near.x, q.near.z, q.near.r + this.reach);
    const out: Thing[] = [];
    for (const t of pool) {
      if (q.area !== undefined && t.area !== q.area) continue;
      if (q.on !== undefined && t.on !== q.on) continue;
      if (q.owner !== undefined && t.owner !== q.owner) continue;
      if (q.tags !== undefined && !tagsMatch(this.kindOf(t).tags, q.tags)) continue;
      if (q.near && pointBoxDistance(this.box(t), q.near.x, q.near.z) > q.near.r) continue;
      out.push(t);
    }
    return sortById(out);
  }

  /** The box a thing covers on the floor plane. */
  box(t: Thing | string, grow = 0): Box {
    const th = typeof t === 'string' ? this.get(t) : t;
    const s = this.kindOf(th).size!;
    return { x: th.x, z: th.z, hw: s.w / 2 + grow, hd: s.d / 2 + grow, yaw: th.yaw };
  }

  /** Bottom and top height of a thing. */
  span(t: Thing | string): [number, number] {
    const th = typeof t === 'string' ? this.get(t) : t;
    return [th.y, th.y + this.kindOf(th).size!.h];
  }

  /** Edge-to-edge distance between two things on the floor plane. */
  distance(a: Thing | string, b: Thing | string): number {
    return boxDistance(this.box(a), this.box(b));
  }

  /** Move a thing. What stands on it moves with it, turned with it. */
  move(id: string, to: { x: number; y?: number; z: number; yaw?: number; area?: string; on?: string | null; level?: number }): void {
    const t = this.get(id);
    if (to.on !== undefined && to.on !== null) {
      if (!this.thingMap.has(to.on)) throw new Error(`things: unknown thing "${to.on}"`);
      if (to.on === id || this.carries(id, to.on)) throw new Error(`things: "${id}" cannot stand on "${to.on}"`);
    }
    if (to.area !== undefined) this.area(to.area);
    const dy = (to.y ?? t.y) - t.y;
    const dyaw = (to.yaw ?? t.yaw) - t.yaw;
    const [ox, oz] = [t.x, t.z];
    t.x = to.x;
    t.z = to.z;
    t.y += dy;
    t.yaw += dyaw;
    if (to.area !== undefined) t.area = to.area;
    if (to.on === null) {
      delete t.on;
      delete t.level;
    } else if (to.on !== undefined) {
      t.on = to.on;
      t.level = to.level ?? 0;
    }
    this.index(t);
    const c = Math.cos(dyaw);
    const s = Math.sin(dyaw);
    for (const child of this.find({ on: id })) {
      const lx = child.x - ox;
      const lz = child.z - oz;
      this.move(child.id, { x: t.x + lx * c + lz * s, z: t.z - lx * s + lz * c, y: child.y + dy, yaw: child.yaw + dyaw, area: t.area });
    }
  }

  /** Does `a` carry `b`, directly or through what stands on it? */
  carries(a: string, b: string): boolean {
    for (let cur = this.thingMap.get(b); cur?.on !== undefined; cur = this.thingMap.get(cur.on)) if (cur.on === a) return true;
    return false;
  }

  /** Take a thing out of the world. What stood on it falls to the floor where it was; their ids are returned. */
  remove(id: string): string[] {
    const t = this.get(id);
    const fell: string[] = [];
    for (const child of this.find({ on: id })) {
      const floor = child.area !== undefined ? this.area(child.area).floor : t.y;
      this.move(child.id, { x: child.x, z: child.z, y: floor, on: null });
      fell.push(child.id);
    }
    this.unindex(id);
    this.thingMap.delete(id);
    for (const [k, r] of this.reservationMap) if (r.thing === id) this.reservationMap.delete(k);
    return fell;
  }

  setState(id: string, changes: Record<string, Value>): void {
    Object.assign(this.get(id).state, changes);
  }

  setOwner(id: string, owner: string | undefined): void {
    const t = this.get(id);
    if (owner === undefined) delete t.owner;
    else t.owner = owner;
  }

  // ---- reservations: one user per spot, so two people do not sit on one stool

  reservation(thing: string, spot: number, t: number): Reservation | null {
    const r = this.reservationMap.get(spotKey(thing, spot));
    return r && r.until > t ? r : null;
  }

  reserve(thing: string, spot: number, by: string, until: number, t: number): boolean {
    this.get(thing);
    const held = this.reservation(thing, spot, t);
    if (held && held.by !== by) return false;
    this.reservationMap.set(spotKey(thing, spot), { thing, spot, by, until });
    return true;
  }

  release(thing: string, spot: number, by: string): void {
    const k = spotKey(thing, spot);
    if (this.reservationMap.get(k)?.by === by) this.reservationMap.delete(k);
  }

  /** Plain data, in id order: the same world gives the same bytes. Lapsed reservations are left out. */
  snapshot(t = -Infinity): ThingsSnapshot {
    return {
      areas: this.areas().map((a) => structuredClone(a)),
      things: sortById([...this.thingMap.values()]).map((th) => ({ ...th, state: sortKeys(th.state) })),
      reservations: [...this.reservationMap.values()]
        .filter((r) => r.until > t)
        .sort((a, b) => (spotKey(a.thing, a.spot) < spotKey(b.thing, b.spot) ? -1 : 1))
        .map((r) => ({ ...r })),
      next: this.next,
    };
  }

  // ---- spatial index

  private index(t: Thing): void {
    const key = `${Math.floor(t.x / CELL)},${Math.floor(t.z / CELL)}`;
    const old = this.cellOf.get(t.id);
    if (old === key) return;
    if (old !== undefined) this.grid.get(old)!.delete(t.id);
    let cell = this.grid.get(key);
    if (!cell) this.grid.set(key, (cell = new Set()));
    cell.add(t.id);
    this.cellOf.set(t.id, key);
  }

  private unindex(id: string): void {
    const old = this.cellOf.get(id);
    if (old !== undefined) this.grid.get(old)!.delete(id);
    this.cellOf.delete(id);
  }

  private *around(x: number, z: number, r: number): Iterable<Thing> {
    const x0 = Math.floor((x - r) / CELL);
    const x1 = Math.floor((x + r) / CELL);
    const z0 = Math.floor((z - r) / CELL);
    const z1 = Math.floor((z + r) / CELL);
    if ((x1 - x0 + 1) * (z1 - z0 + 1) > this.grid.size) {
      yield* this.thingMap.values();
      return;
    }
    for (let i = x0; i <= x1; i++) for (let j = z0; j <= z1; j++) for (const id of this.grid.get(`${i},${j}`) ?? []) yield this.thingMap.get(id)!;
  }
}

function spotKey(thing: string, spot: number): string {
  return `${thing}@${spot}`;
}

export function sortById<T extends { id: string }>(xs: T[]): T[] {
  return xs.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
}

function sortKeys<V>(o: Record<string, V>): Record<string, V> {
  const out: Record<string, V> = {};
  for (const k of Object.keys(o).sort()) out[k] = o[k];
  return out;
}
