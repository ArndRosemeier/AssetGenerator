/**
 * Utility: what a person would most like to do now, after Dave Mark's Infinite Axis Utility System.
 *
 * Every candidate (an activity at a place, an aim, a response to something that happened) has considerations. Each
 * reads one number from the situation and puts it through its curve; the scores are multiplied, so any one that says
 * no (it is midnight, the inn is shut) says no to the whole. Multiplying many numbers below 1 would punish candidates
 * that simply have more considerations, so each is lifted by the compensation factor (1 - 1/n) of what it lacks. The
 * product is then weighted: by the candidate's weight, by the person's leanings (from traits and mood, `mind`'s
 * `leanings`), against using what is not theirs, by inertia for what they are already doing (so nobody dithers), and
 * by a small seeded variation so two people never act in lockstep. Everything that went into a score is kept in its
 * `Scored`, for a debug view.
 */
import { deriveSeed, hashToFloat } from '@futuremagic/core';
import { type Curve, curveAt } from './curves';
import type { NeedSpec } from './needs';

export type Value = string | number | boolean | null;

/** What a person believes about the world: a world-state the game fills from their beliefs, never ground truth. */
export type Beliefs = Readonly<Record<string, Value>>;

/**
 * One way to do one thing at one place (The Sims' advertisement; `things`' `Chance` maps onto it): where, what,
 * how long, what it relieves and costs, whether it is theirs to do.
 */
export interface Opportunity {
  activity: string;
  /** Where it happens; walks between places come from the game (`World.walk`). */
  place: string;
  /** How long one go takes, game minutes. */
  minutes: number;
  /** How much one go relieves each need (`hunger: 0.7`). */
  relieves?: Readonly<Record<string, number>>;
  /** How much one go adds to each need (a day's work costs `rest`). */
  costs?: Readonly<Record<string, number>>;
  /** Theirs to do. Default true; false is trespass, weighed by the person's `trespass`. */
  lawful?: boolean;
  /** Under the sky (rain matters). */
  outdoors?: boolean;
  /** The game's handle on the thing used (a `things` id), handed back in `World.start` and `World.end`. */
  thing?: string;
  /** Anything else the game wants back (an offer and spot index). */
  data?: Readonly<Record<string, Value>>;
}

/**
 * Something a person believes has gone wrong that bears on them: someone dear taken, a thing of theirs lost, a friend
 * who asked them for help. The game reads it from their beliefs, at event times, and gives it a `stake`: how much it
 * matters to them (whom it touches and how dear they are). A concern is not a plan and not a goal; it is what goals
 * form from (`GoalSpec.on`), as in appraisal theory a goal-relevant event calls for coping (Lazarus & Folkman) and
 * a gap between how things are and how one wants them sets a goal going (Carver & Scheier). Plain data.
 */
export interface Concern {
  /** What kind of trouble (`taken`, `asked`): goals name the kinds they answer. */
  kind: string;
  /** Which one, unique within its kind (`wenna`): a goal formed from it is `goal:key`. */
  key: string;
  /** Handed to the goal's task (who, where): its plan reads them. */
  args?: Readonly<Record<string, Value>>;
  /** How much it matters to them, 0..1. */
  stake: number;
  /** Anything else its goals weigh (`asked: true`, `threat: 0.55`), read with `inputs.concern(key)`. */
  data?: Readonly<Record<string, Value>>;
}

/** What a consideration may read when a person weighs a candidate. */
export interface Situation {
  readonly id: string;
  readonly t: number;
  /** Hour of the day, 0..24. */
  readonly hour: number;
  /** Day number (0 the first day). */
  readonly day: number;
  need(id: string): number;
  /** How pressing a need feels (its `urgency` curve). */
  urgency(id: string): number;
  belief(key: string): Value | undefined;
  weather(kind: string): number;
  leaning(name: string): number;
  /** The opportunity being weighed, or null for an aim. */
  readonly opportunity: Opportunity | null;
  /** Minutes of walking to get there from where the person is. */
  readonly walk: number;
  /** What the person is doing (or has just finished, or had to stop), or null. */
  readonly doing: { readonly activity: string; readonly place: string; readonly outdoors: boolean; readonly aim?: string } | null;
  /** The happening being reacted to, when weighing a response. */
  readonly reaction: { readonly kind: string; readonly place?: string; readonly data?: Readonly<Record<string, Value>> } | null;
  /** The concern a goal being weighed answers (null or missing otherwise). */
  readonly concern?: Concern | null;
}

/** One axis of a decision: an input through a curve. */
export interface Consideration {
  name: string;
  input: (s: Situation) => number;
  curve: Curve;
}

export function consider(name: string, input: (s: Situation) => number, curve: Curve): Consideration {
  return { name, input, curve };
}

/** The usual inputs. */
export const inputs = {
  /** A need's urgency, 0..1. */
  need: (id: string) => (s: Situation) => s.need(id),
  /**
   * How much the opportunity relieves what presses (The Sims): the sum of each need's urgency times the relief,
   * 0..1. A meal is worth a lot to the hungry and little to the full.
   */
  relief: () => (s: Situation) => {
    const r = s.opportunity?.relieves;
    if (!r) return 0;
    let sum = 0;
    for (const k of Object.keys(r).sort()) sum += s.urgency(k) * r[k];
    return sum;
  },
  /** The walk there as a share of `max` minutes (1 at max and beyond). */
  walk: (max: number) => (s: Situation) => Math.min(1, s.walk / max),
  /** The hour of the day, 0..24 (for `points` curves with `wrap: 24`). */
  hour: () => (s: Situation) => s.hour,
  /** The weather's strength of this kind (`rain`), 0..1, from the game. */
  weather: (kind: string) => (s: Situation) => s.weather(kind),
  /** Rain on the person if they do this: the weather's `kind` where the opportunity is outdoors. */
  exposed: (kind = 'rain') => (s: Situation) => (s.opportunity?.outdoors ? s.weather(kind) : 0),
  /** 1 if what the person is doing now is outdoors. */
  outdoorsNow: () => (s: Situation) => (s.doing?.outdoors ? 1 : 0),
  /** A belief: true 1, false or missing 0, a number as it is, anything else through `map`. */
  belief: (key: string, map?: (v: Value | undefined) => number) => (s: Situation) => {
    const v = s.belief(key);
    if (map) return map(v);
    return typeof v === 'number' ? v : v === true ? 1 : v === undefined || v === null || v === false ? 0 : 1;
  },
  /** A value in the happening being reacted to (`near: 0.8`). */
  reaction: (key: string) => (s: Situation) => {
    const v = s.reaction?.data?.[key];
    return typeof v === 'number' ? v : v ? 1 : 0;
  },
  /**
   * The concern a goal answers: its stake (no key), or a value in its data (true 1, false or missing 0, a number as
   * it is). 0 when not weighing a goal.
   */
  concern: (key?: string) => (s: Situation) => {
    const c = s.concern;
    if (!c) return 0;
    if (key === undefined) return c.stake;
    const v = c.data?.[key];
    return typeof v === 'number' ? v : v === true ? 1 : v === undefined || v === null || v === false ? 0 : 1;
  },
  /** 1 if the opportunity is theirs to take. */
  lawful: () => (s: Situation) => (s.opportunity?.lawful === false ? 0 : 1),
};

/** A candidate's weights beyond its considerations. */
export interface Weighing {
  /** Decision weight (Dave Mark's: 1 ordinary, 2 important, 3 urgent...). Default 1. */
  weight?: number;
  /**
   * Leanings that scale it and by how much: `{ diligence: 1 }` multiplies by the person's diligence; 0.5 by half
   * its distance from ordinary (1 + 0.5 (L - 1)); a negative strength works the other way (`{ caution: -1 }`:
   * the cautious less).
   */
  leans?: Readonly<Record<string, number>>;
}

/** One consideration's part in a score. */
export interface Part {
  name: string;
  input: number;
  /** The curve's score. */
  value: number;
  /** After compensation for the number of considerations. */
  compensated: number;
}

/** A candidate scored, with everything that went into it. */
export interface Scored {
  /** Unique within a decision: `activity@place`, `aim:id`, `response:kind:id`. */
  key: string;
  kind: 'activity' | 'aim' | 'response';
  activity: string;
  place: string;
  aim?: string;
  response?: string;
  opportunity: Opportunity | null;
  walk: number;
  parts: Part[];
  /** The considerations' compensated product. */
  base: number;
  weight: number;
  leanings: number;
  /** 1 if lawful, the person's trespass weight if not. */
  lawful: number;
  /** 1, or 1 + inertia for what they are already doing. */
  inertia: number;
  /** The seeded variation, about 1. */
  variation: number;
  score: number;
}

/** The compensated product of considerations (IAUS): each score lifted by (1 - 1/n) of what it lacks. */
export function considerAll(cs: readonly Consideration[], s: Situation, parts?: Part[]): number {
  const n = cs.length;
  if (n === 0) return 1;
  const mod = 1 - 1 / n;
  let score = 1;
  for (const c of cs) {
    const input = c.input(s);
    const value = curveAt(c.curve, input);
    const compensated = value + (1 - value) * mod * value;
    parts?.push({ name: c.name, input, value, compensated });
    score *= compensated;
    if (score === 0 && !parts) return 0;
  }
  return score;
}

/** The leanings multiplier for a candidate. */
export function leaningsFactor(leans: Weighing['leans'], leaning: (name: string) => number): number {
  if (!leans) return 1;
  let m = 1;
  for (const k of Object.keys(leans).sort()) {
    const w = leans[k];
    const l = leaning(k);
    m *= w >= 0 ? 1 + w * (l - 1) : 1 / Math.max(0.05, 1 - w * (l - 1));
  }
  return m > 0 ? m : 0;
}

/** A seeded variation of `spread` round 1, by who, when, what: the same in every tier, different for each person. */
export function variation(seed: number, id: string, t: number, key: string, spread: number): number {
  if (!(spread > 0)) return 1;
  return 1 + spread * (2 * hashToFloat(deriveSeed(seed, 'vary', id, Math.floor(t), key)) - 1);
}

/**
 * The pick, after The Sims: not always the best, but one of those close to it, weighted by score. Candidates within
 * `band` of the best (0.1: within 10%) may be chosen. Seeded by who and when. Null if nothing scores above 0.
 */
export function pick(scored: readonly Scored[], band: number, seed: number, id: string, t: number, n: number): Scored | null {
  const live = scored.filter((s) => s.score > 0);
  if (live.length === 0) return null;
  const best = live[0].score;
  const near = live.filter((s) => s.score >= best * (1 - band));
  if (near.length === 1) return near[0];
  const total = near.reduce((a, s) => a + s.score, 0);
  let r = hashToFloat(deriveSeed(seed, 'pick', id, Math.floor(t), n)) * total;
  for (const s of near) if ((r -= s.score) < 0) return s;
  return near[near.length - 1];
}

/** Best first; ties by key, so the order never depends on how candidates were listed. */
export function byScore(a: Scored, b: Scored): number {
  return b.score - a.score || (a.key < b.key ? -1 : a.key > b.key ? 1 : 0);
}

/** The urgency curve of a need, defaulting to as it is. */
export function urgencyOf(spec: NeedSpec | undefined, level: number): number {
  return spec?.urgency ? curveAt(spec.urgency, level) : level;
}
