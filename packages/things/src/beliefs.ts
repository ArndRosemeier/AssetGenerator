/**
 * Things as what people's beliefs point at. A person never reads the store: the game's senses decide who saw a
 * thing, and what they saw goes into their mind as atoms in the shape `@futuremagic/mind` (and Conversations)
 * use, `{ predicate, args, polarity }`, over the predicates below. So a drinker who saw the mug on the bar still
 * believes it there after it was cleared, until they look again or are told.
 *
 * No dependency on the mind package: the predicates are plain data that fits its `Schema`; a game merges them
 * into its own schema.
 */
import type { Things } from './things';

export interface ThingAtom {
  predicate: string;
  args: Record<string, string | number>;
  polarity?: boolean;
}

/** A predicate in the shape of mind's `PredicateSpec`. */
export interface ThingPredicate {
  roles: Record<string, 'entity' | 'string' | 'number'>;
  keyRoles: string[];
  salience: number;
  staleness: number;
}

/** The predicates of things. Staleness in game minutes. */
export const THING_PREDICATES: Record<'thing_kind' | 'thing_in' | 'thing_on' | 'fixture_in' | 'thing_owner' | 'thing_state', ThingPredicate> = {
  /** What a thing is (a hammer). Never changes. */
  thing_kind: { roles: { thing: 'entity', kind: 'string' }, keyRoles: ['thing'], salience: 0.02, staleness: Infinity },
  /** Where a loose thing is; it may be carried off, so the belief ages in hours. */
  thing_in: { roles: { thing: 'entity', area: 'entity' }, keyRoles: ['thing'], salience: 0.05, staleness: 360 },
  /** What a loose thing stands on (the mug on the bar). */
  thing_on: { roles: { thing: 'entity', support: 'entity' }, keyRoles: ['thing'], salience: 0.05, staleness: 360 },
  /** Where a thing that stays is (the forge in the smithy): it does not go out of date. */
  fixture_in: { roles: { thing: 'entity', area: 'entity' }, keyRoles: ['thing'], salience: 0.02, staleness: Infinity },
  /** Whose it is. */
  thing_owner: { roles: { thing: 'entity', owner: 'entity' }, keyRoles: ['thing'], salience: 0.1, staleness: Infinity },
  /** One aspect of its state (`lit` is `1`), as text. */
  thing_state: { roles: { thing: 'entity', aspect: 'string', value: 'string' }, keyRoles: ['thing', 'aspect'], salience: 0.05, staleness: 120 },
};

/** What someone takes in on seeing a thing now: what it is, where, on what, whose, and its state. */
export function sightOf(things: Things, id: string, opts: { state?: boolean } = {}): ThingAtom[] {
  const t = things.get(id);
  const k = things.kindOf(t);
  const out: ThingAtom[] = [{ predicate: 'thing_kind', args: { thing: id, kind: t.kind } }];
  if (t.area !== undefined) out.push({ predicate: k.movable ? 'thing_in' : 'fixture_in', args: { thing: id, area: t.area } });
  if (k.movable && t.on !== undefined) out.push({ predicate: 'thing_on', args: { thing: id, support: t.on } });
  if (t.owner !== undefined) out.push({ predicate: 'thing_owner', args: { thing: id, owner: t.owner } });
  if (opts.state !== false) for (const key of Object.keys(t.state).sort()) out.push({ predicate: 'thing_state', args: { thing: id, aspect: key, value: String(t.state[key]) } });
  return out;
}

/** What someone takes in on looking where a thing was and not finding it (the hammer is not on the bench). */
export function absence(id: string, where: { area?: string; on?: string }): ThingAtom[] {
  const out: ThingAtom[] = [];
  if (where.on !== undefined) out.push({ predicate: 'thing_on', args: { thing: id, support: where.on }, polarity: false });
  if (where.area !== undefined) out.push({ predicate: 'thing_in', args: { thing: id, area: where.area }, polarity: false });
  return out;
}
