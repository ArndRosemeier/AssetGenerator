/**
 * Kinds of things: one description per kind drives where a thing may stand, what people can do with it and the
 * words they use for it (after Rockstar's tag-driven world building, as read from its patents, and The Sims' smart
 * objects, where the object, not the person, knows what it is for).
 *
 * A kind may extend others: tags, offers, state and words are inherited, the child's own fields win. Kinds without
 * a size are abstract (`seat`, `vessel`): they carry tags, offers and words for others but are never placed.
 */
import type { TagQuery } from './tags';
import { tagsNamed } from './tags';

export type Value = string | number;

/** Size of a thing's box in metres: width across its front, depth front to back, height. */
export interface Size {
  w: number;
  d: number;
  h: number;
}

/** A flat top that other things may stand on (a table at 0.75 m, each board of a shelf). */
export interface Surface {
  /** Height above the thing's foot. */
  height: number;
  /** How far in from the box's edges things must keep (m). Default 0.03. */
  inset?: number;
}

export type Posture = 'stand' | 'sit' | 'lie' | 'kneel' | 'lean';

/** Where a user is while using a thing, in the thing's own frame (+z is its front; yaw 0 faces the thing). */
export interface Spot {
  x: number;
  z: number;
  /** The way the user faces, relative to the thing's yaw. Default: towards the thing's middle. */
  yaw?: number;
  posture?: Posture;
}

/** What a thing leaves behind after use: a mug on the table, ash in the hearth. */
export interface Residue {
  kind: string;
  /** Where it is put: on this thing (default) or on the nearest thing with these tags. */
  on?: TagQuery;
  /** How often, 0..1 (seeded per use). Default 1. */
  chance?: number;
}

/**
 * Something people can do with a thing (an affordance). The forge offers smithing to a smith, the bench a rest
 * to anyone. Offers advertise what they satisfy, so a person weighs them against their own needs (The Sims).
 */
export interface Offer {
  activity: string;
  /** Who can do it: tags the user must carry (`smith`). Missing: anyone. */
  by?: TagQuery;
  /** How much one use relieves each need, 0..1 (`rest: 0.6`). */
  satisfies?: Record<string, number>;
  /** How long one use takes, game minutes. Default 10. */
  minutes?: number;
  /** Where users go; each spot takes one user. Default one standing spot a step in front. */
  spots?: Spot[];
  /** The thing's state must match (`lit: 1` for smithing at the forge). */
  when?: Record<string, Value>;
  /** State after use (`lit: 1` after lighting it). */
  sets?: Record<string, Value>;
  leaves?: Residue;
  /** Offered only while something with these tags stands on it (a table with mugs on it to clear). */
  whenOn?: TagQuery;
  /** Finishing takes away what stands on it with these tags, and whatever stands on those (the mugs cleared off a table). */
  clears?: TagQuery;
  /** Finishing takes the thing itself away (a puddle mopped up, a notice taken down). */
  removes?: boolean;
  /** Anyone may do it whoever owns the thing (a bench in the inn's taproom). Otherwise it is the owner's. */
  open?: boolean;
}

/** Where a thing stands. */
export type Stand =
  /** On the floor, anywhere it fits. */
  | 'floor'
  /** On the floor with its back to a wall, facing into the room (a bar, a dresser, a bench). */
  | 'wall'
  /** Hung on a wall at `hang` metres (a notice board, a shelf, a coat peg). */
  | 'hang'
  /** On the top of a thing with these tags (a mug on a table). */
  | { surface: TagQuery }
  /** On the floor round a thing with these tags, facing it, `gap` metres off its edge (a chair at a table). */
  | { around: TagQuery; gap?: number };

export interface Near {
  tags: TagQuery;
  /** Within this distance, edge to edge (m). */
  within: number;
  /** Must be: no place without it. Otherwise only preferred. */
  need?: boolean;
  /** How much the preference counts. Default 1. */
  weight?: number;
}

export interface Placement {
  /** Dressing order: lower layers go first, later ones fit round them (0 the build, 1 furniture, 2 fittings, 3 what use leaves, 4 clutter). Default 1. */
  layer?: number;
  stand: Stand;
  /** The tags an area must have for this to be there at all (a forge in a smithy, not a taproom). */
  areas?: TagQuery;
  /** Close to things with these tags (the notice board by the door, the woodpile by the hearth). Doors carry the tag `door`. */
  near?: Near[];
  /** Kept away from things with these tags (m, edge to edge). Doors carry `door`. */
  far?: { tags: TagQuery; beyond: number }[];
  /** Turned towards the nearest thing with these tags (a settle facing the hearth). */
  face?: TagQuery;
  /** Free floor kept in front of it for its use (m). Default 0.6 for things with offers, else 0. */
  front?: number;
  /** For `hang`: height of its foot above the floor. Default 1.2. */
  hang?: number;
  /** Prefer corners (a broom, a barrel). */
  corner?: boolean;
}

/** The words people use for a kind; Adventron's setting supplies them, the package only combines them. */
export interface Words {
  noun: string;
  /** Default noun + "s". */
  plural?: string;
  /** Other nouns that name it (`tankard` for a mug). */
  also?: string[];
  /** Words that always hold (`oak`, `iron`, `long`). */
  adjectives?: string[];
  /** Words from its state: `{ lit: { 1: 'lit', 0: 'cold' } }`. */
  states?: Record<string, Record<string, string>>;
}

export interface KindSpec {
  id: string;
  extends?: string | string[];
  tags?: string[];
  /** Missing: abstract, never placed. */
  size?: Size;
  /** Bodies cannot walk through it. Default true for placed kinds on the floor, false for things on surfaces and walls. */
  solid?: boolean;
  /** Small and loose: people pick it up, carry it off, leave it somewhere (a mug, a hammer). Default false. */
  movable?: boolean;
  surfaces?: Surface[];
  place?: Placement;
  offers?: Offer[];
  words?: Words;
  /** State a new thing starts with (`lit: 0`). */
  state?: Record<string, Value>;
}

/** A kind with everything inherited worked out. */
export interface Kind {
  readonly id: string;
  /** Its own id, its ancestors' ids and every tag they declare. */
  readonly tags: ReadonlySet<string>;
  /** Ancestors nearest first. */
  readonly lineage: readonly string[];
  readonly size: Size | null;
  readonly solid: boolean;
  readonly movable: boolean;
  readonly surfaces: readonly Surface[];
  readonly place: Placement | null;
  readonly layer: number;
  readonly offers: readonly Offer[];
  readonly words: Words | null;
  readonly state: Readonly<Record<string, Value>>;
}

/** All kinds of a game, checked once. */
export class Catalogue {
  private readonly specs = new Map<string, KindSpec>();
  private readonly resolved = new Map<string, Kind>();

  constructor(specs: readonly KindSpec[]) {
    for (const s of specs) {
      if (this.specs.has(s.id)) throw new Error(`things: kind "${s.id}" twice`);
      this.specs.set(s.id, s);
    }
    for (const id of [...this.specs.keys()].sort()) this.resolve(id, []);
    this.check();
  }

  has(id: string): boolean {
    return this.resolved.has(id);
  }

  kind(id: string): Kind {
    const k = this.resolved.get(id);
    if (!k) throw new Error(`things: unknown kind "${id}"`);
    return k;
  }

  /** Every kind, sorted by id. */
  all(): Kind[] {
    return [...this.resolved.values()].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  }

  private resolve(id: string, path: string[]): Kind {
    const done = this.resolved.get(id);
    if (done) return done;
    if (path.includes(id)) throw new Error(`things: kind "${id}" extends itself (${[...path, id].join(' > ')})`);
    const spec = this.specs.get(id);
    if (!spec) throw new Error(`things: unknown kind "${id}"${path.length ? ` (extended by "${path[path.length - 1]}")` : ''}`);
    const parents = (typeof spec.extends === 'string' ? [spec.extends] : spec.extends ?? []).map((p) => this.resolve(p, [...path, id]));

    const tags = new Set<string>([id]);
    const lineage: string[] = [];
    const offers: Offer[] = [];
    const state: Record<string, Value> = {};
    let size: Size | null = null;
    let movable = false;
    let surfaces: readonly Surface[] = [];
    let place: Placement | null = null;
    let words: Words | null = null;
    for (const p of parents) {
      for (const t of p.tags) tags.add(t);
      for (const a of [p.id, ...p.lineage]) if (!lineage.includes(a)) lineage.push(a);
      offers.push(...p.offers);
      Object.assign(state, p.state);
      size = p.size ?? size;
      movable = p.movable || movable;
      if (p.surfaces.length) surfaces = p.surfaces;
      place = p.place ? { ...(place ?? {}), ...p.place } : place;
      words = p.words ? { ...(words ?? {}), ...p.words } : words;
    }
    for (const t of spec.tags ?? []) tags.add(t);
    // A kind's own offer of an activity replaces what it inherits for that activity (a bench's three seats, not a chair's one).
    const own = spec.offers ?? [];
    const kept = offers.filter((o) => !own.some((m) => m.activity === o.activity));
    offers.length = 0;
    offers.push(...kept, ...own);
    Object.assign(state, spec.state ?? {});
    size = spec.size ?? size;
    if (spec.movable !== undefined) movable = spec.movable;
    if (spec.surfaces) surfaces = spec.surfaces;
    if (spec.place) place = { ...(place ?? {}), ...spec.place };
    if (spec.words) words = { ...(words ?? {}), ...spec.words };
    const stand = place?.stand;
    const onFloor = stand === 'floor' || stand === 'wall' || (typeof stand === 'object' && 'around' in stand);
    const solid = this.declared(id, 'solid') ?? onFloor;

    const kind: Kind = {
      id, tags, lineage, size, solid, movable, surfaces, place,
      layer: place?.layer ?? 1, offers, words, state,
    };
    this.resolved.set(id, kind);
    return kind;
  }

  /** A field the kind or its nearest ancestor declares (depth first, in `extends` order). */
  private declared<K extends keyof KindSpec>(id: string, field: K): KindSpec[K] | undefined {
    const spec = this.specs.get(id)!;
    if (spec[field] !== undefined) return spec[field];
    for (const p of typeof spec.extends === 'string' ? [spec.extends] : spec.extends ?? []) {
      const v = this.declared(p, field);
      if (v !== undefined) return v;
    }
    return undefined;
  }

  /** Every name a kind uses must exist, and a placed kind needs a size, a place and words. */
  private check(): void {
    const known = new Set<string>();
    for (const k of this.resolved.values()) for (const t of k.tags) known.add(t);
    known.add('door');
    const tagsOk = (q: TagQuery | undefined, where: string) => {
      if (q === undefined) return;
      for (const t of tagsNamed(q)) if (!known.has(t)) throw new Error(`things: ${where} names tag "${t}" that no kind carries`);
    };
    for (const k of this.resolved.values()) {
      if (k.size && (k.size.w <= 0 || k.size.d <= 0 || k.size.h <= 0)) throw new Error(`things: kind "${k.id}" has an empty size`);
      if (k.size && !k.place) throw new Error(`things: kind "${k.id}" has a size but no place`);
      if (k.size && !k.words) throw new Error(`things: kind "${k.id}" has no words`);
      for (const s of k.surfaces) if (k.size && s.height > k.size.h + 1e-9) throw new Error(`things: kind "${k.id}" has a surface above its top`);
      const p = k.place;
      if (p) {
        if (typeof p.stand === 'object') tagsOk('surface' in p.stand ? p.stand.surface : p.stand.around, `kind "${k.id}" stand`);
        for (const n of p.near ?? []) tagsOk(n.tags, `kind "${k.id}" near`);
        for (const f of p.far ?? []) tagsOk(f.tags, `kind "${k.id}" far`);
        tagsOk(p.face, `kind "${k.id}" face`);
      }
      for (const o of k.offers) {
        if (o.leaves && !this.specs.has(o.leaves.kind)) throw new Error(`things: kind "${k.id}" offer "${o.activity}" leaves unknown kind "${o.leaves.kind}"`);
        if (o.leaves) tagsOk(o.leaves.on, `kind "${k.id}" offer "${o.activity}" leaves`);
      }
    }
  }
}

/** Where users of an offer go, in the thing's frame: its own spots, or one standing spot a step in front. */
export function offerSpots(kind: Kind, offer: Offer): Spot[] {
  if (offer.spots && offer.spots.length) return offer.spots;
  return [{ x: 0, z: (kind.size?.d ?? 0) / 2 + 0.45, posture: 'stand' }];
}
