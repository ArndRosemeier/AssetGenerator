/**
 * What people can do with things (smart objects, after The Sims): each thing advertises its kind's offers, each
 * offer says who can take it up, what it relieves and where the user stands, sits or kneels. A person asks what
 * is on offer to them and weighs it by their own needs and the walk; the thing, not the person, knows what it is
 * for. Read from tags alone: the forge offers work to a smith because its kind says so, the bench a rest to anyone.
 *
 * Ownership is part of the ground truth. A thing that is someone's offers its use to them and their household;
 * others may still take it up, as trespass, when the game asks for unlawful chances too (a thief, a desperate
 * man). One user per spot, held by a reservation while it is in use.
 */
import { deriveSeed, hashToFloat } from '@futuremagic/core';
import type { Kind, Offer, Posture } from './kinds';
import { offerSpots } from './kinds';
import { place } from './dress';
import { toWorld } from './geometry';
import { tagsMatch } from './tags';
import { sortById, type Thing, type Things } from './things';

/** Whoever wants to use something: a person's id, what they are (trade, kin), the groups they belong to. */
export interface User {
  id: string;
  /** What they are, for offers' `by` (`smith`, `adult`, `adventurer`). */
  tags?: readonly string[];
  /** Groups whose things are theirs too (`household:smith`, `town`). */
  groups?: readonly string[];
  x: number;
  z: number;
  /** How pressing each need is, 0..1 (`rest: 0.8`). */
  needs?: Record<string, number>;
}

export interface OfferQuery {
  /** The game time (minutes), for reservations. */
  t: number;
  /** Only this activity. */
  activity?: string;
  /** Only these things: what the person knows of (from their beliefs), not the whole world. */
  among?: readonly string[];
  /** Only within this distance (m). */
  within?: number;
  /** How quickly a walk makes an offer less attractive: value / (1 + distance / falloff). Default 15 m. */
  falloff?: number;
  /** Include uses that are not theirs to make. Default false. */
  trespass?: boolean;
}

/** One way to do one thing at one place. */
export interface Chance {
  thing: string;
  activity: string;
  /** Index of the offer in the thing's kind. */
  offer: number;
  /** Index of the spot within the offer. */
  spot: number;
  /** Where the user goes and the way they face. */
  x: number;
  z: number;
  yaw: number;
  posture: Posture;
  minutes: number;
  /** How much it relieves the user's needs, discounted by the walk; ties are broken by thing id. */
  value: number;
  distance: number;
  /** Theirs to use (their own, their group's, nobody's, or open to all). */
  lawful: boolean;
}

/** May this user take up this offer of this thing as theirs? */
export function mayUse(user: User, thing: Thing, offer: Offer): boolean {
  if (offer.open || thing.owner === undefined || thing.owner === user.id) return true;
  return !!user.groups?.includes(thing.owner);
}

/** Is the offer open on this thing now: its state as the offer needs, and the user the kind of person it is for? */
export function offerable(user: User, thing: Thing, offer: Offer): boolean {
  if (offer.by !== undefined && !tagsMatch(new Set(user.tags ?? []), offer.by)) return false;
  for (const [k, v] of Object.entries(offer.when ?? {})) if (String(thing.state[k]) !== String(v)) return false;
  return true;
}

/** Does something with these tags stand on `thing` (an offer's `whenOn`)? */
export function bears(things: Things, thing: Thing, tags: Offer['whenOn']): boolean {
  return tags === undefined || things.find({ on: thing.id, tags }).length > 0;
}

/** Where a spot of a thing is in the world, and the way its user faces. */
export function spotPose(thing: Thing, kind: Kind, offer: Offer, spot: number): { x: number; z: number; yaw: number; posture: Posture } {
  const s = offerSpots(kind, offer)[spot];
  const [x, z] = toWorld(thing.x, thing.z, thing.yaw, s.x, s.z);
  const yaw = s.yaw !== undefined ? thing.yaw + s.yaw : s.x === 0 && s.z === 0 ? thing.yaw : Math.atan2(thing.x - x, thing.z - z);
  return { x, z, yaw, posture: s.posture ?? 'stand' };
}

/** What things offer this user, best first. */
export function chances(things: Things, user: User, q: OfferQuery): Chance[] {
  const pool = q.among ? q.among.filter((id) => things.has(id)).map((id) => things.get(id)) : things.find(q.within !== undefined ? { near: { x: user.x, z: user.z, r: q.within } } : {});
  const falloff = q.falloff ?? 15;
  const out: Chance[] = [];
  for (const thing of pool) {
    const kind = things.kindOf(thing);
    kind.offers.forEach((offer, oi) => {
      if (q.activity !== undefined && offer.activity !== q.activity) return;
      if (!offerable(user, thing, offer) || !bears(things, thing, offer.whenOn)) return;
      const lawful = mayUse(user, thing, offer);
      if (!lawful && !q.trespass) return;
      const relief = Object.entries(offer.satisfies ?? {}).reduce((sum, [need, amount]) => sum + (user.needs?.[need] ?? 0) * amount, 0);
      offerSpots(kind, offer).forEach((_, si) => {
        const held = things.reservation(thing.id, spotIndex(oi, si), q.t);
        if (held && held.by !== user.id) return;
        const pose = spotPose(thing, kind, offer, si);
        const distance = Math.hypot(pose.x - user.x, pose.z - user.z);
        if (q.within !== undefined && distance > q.within) return;
        out.push({
          thing: thing.id, activity: offer.activity, offer: oi, spot: si, ...pose,
          minutes: offer.minutes ?? 10, value: relief / (1 + distance / falloff), distance, lawful,
        });
      });
    });
  }
  return out.sort((a, b) => b.value - a.value || a.distance - b.distance || (a.thing < b.thing ? -1 : a.thing > b.thing ? 1 : a.offer - b.offer || a.spot - b.spot));
}

/** Spots of all offers of a thing share one numbering for reservations: offer * 64 + spot. */
export function spotIndex(offer: number, spot: number): number {
  return offer * 64 + spot;
}

/** Take up a chance: holds its spot for the offer's minutes. False if someone else holds it or it no longer holds. */
export function begin(things: Things, user: User, c: Chance, t: number): boolean {
  if (!things.has(c.thing)) return false;
  const thing = things.get(c.thing);
  const kind = things.kindOf(thing);
  const offer = kind.offers[c.offer];
  if (!offer || !offerable(user, thing, offer) || !bears(things, thing, offer.whenOn)) return false;
  return things.reserve(c.thing, spotIndex(c.offer, c.spot), user.id, t + c.minutes, t);
}

export interface Done {
  /** State the thing took on. */
  set: Record<string, string | number>;
  /** What the use left behind (a mug on the table), if anything. */
  left: string | null;
  /** What it took away (`clears`: the mugs off the table; `removes`: the thing itself), by id. */
  gone: string[];
}

/**
 * Finish a use: the thing takes on the offer's state, the spot is freed and the use may leave something behind,
 * placed by its kind's own rules on this thing or the nearest fitting one, near where the user was. Seeded by
 * world seed, thing, user and time, so the same day leaves the same mugs. A use that clears takes away what stands
 * on the thing (`clears`), or the thing itself (`removes`); then it leaves nothing.
 */
export function finish(things: Things, user: User, c: Chance, t: number, seed: number): Done {
  const thing = things.get(c.thing);
  const kind = things.kindOf(thing);
  const offer = kind.offers[c.offer];
  const set = { ...(offer.sets ?? {}) };
  things.setState(thing.id, set);
  things.release(thing.id, spotIndex(c.offer, c.spot), user.id);
  const gone: string[] = [];
  const take = (id: string) => {
    for (const on of things.find({ on: id })) take(on.id);
    things.remove(id);
    gone.push(id);
  };
  if (offer.clears !== undefined) for (const on of sortById(things.find({ on: thing.id, tags: offer.clears }))) take(on.id);
  if (offer.removes) {
    take(thing.id);
    return { set, left: null, gone };
  }
  let left: string | null = null;
  const r = offer.leaves;
  const s = deriveSeed(seed, 'leaves', thing.id, user.id, t);
  if (r && hashToFloat(s) < (r.chance ?? 1) && thing.area !== undefined) {
    const rk = things.catalogue.kind(r.kind);
    const area = things.area(thing.area);
    const hosts = r.on === undefined ? [thing] : things.find({ area: area.id, tags: r.on }).sort((a, b) => dist(a, c) - dist(b, c) || (a.id < b.id ? -1 : 1));
    for (const host of hosts.slice(0, 4)) {
      const placed = place(things, area, rk, { seed: deriveSeed(s, host.id), target: host.id, near: { x: c.x, z: c.z }, tries: 24 });
      if (placed) {
        left = placed.id;
        break;
      }
    }
  }
  return { set, left, gone };
}

function dist(t: Thing, c: Chance): number {
  return Math.hypot(t.x - c.x, t.z - c.z);
}
