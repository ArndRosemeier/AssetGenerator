/**
 * Needs, after The Sims' motives: hunger, rest, company, the duty of work, the safety of loved ones, and any a game
 * adds. Each is an urgency between 0 (met) and 1 (pressing).
 *
 * A need is kept as its value when last touched and the rate it is changing at, and read in closed form:
 * value + rate (t - at), held between 0 and 1. The rate changes only at events (arriving to eat, getting up from the
 * table, being interrupted), so a person whose needs are read every frame and one read once a day are the same
 * person. Reading never changes them.
 */
import type { Curve } from './curves';

export interface NeedSpec {
  /** How fast it grows on its own, per game hour (hunger 0.06: pressing about half a day after a meal). 0: only the game sets it. */
  rise?: number;
  /** Where it starts. Default 0.3. */
  start?: number;
  /**
   * How pressing a level feels when weighing what would relieve it (The Sims' motive curves): the advertisement of a
   * meal counts for little when barely hungry. Default `curves.rising` (as it is).
   */
  urgency?: Curve;
}

/** A need's state: plain data, so it goes into snapshots as it is. */
export interface NeedState {
  value: number;
  /** When it was last touched (game minutes). */
  at: number;
  /** Change per game minute from then on. */
  rate: number;
}

/** The need's urgency at t (t before its last touch reads as the last touch). */
export function needAt(n: NeedState, t: number): number {
  const v = t > n.at ? n.value + n.rate * (t - n.at) : n.value;
  return v > 0 ? (v < 1 ? v : 1) : 0;
}

/** Touch the need at t: fix its value there and change at `rate` (per minute) from then on. */
export function retouch(n: NeedState, t: number, rate: number): void {
  if (t > n.at) n.value = needAt(n, t), (n.at = t);
  n.rate = rate;
}

/** Set the need to a value at t, keeping its rate (news that a daughter is taken sets `safety` to 1). */
export function setNeed(n: NeedState, t: number, value: number): void {
  n.value = value > 0 ? (value < 1 ? value : 1) : 0;
  n.at = Math.max(n.at, t);
}

/**
 * The rate of each need while doing something that relieves and costs these amounts over `minutes` (a meal relieves
 * hunger 0.7 over 30 minutes; a day's work costs rest), or while walking or waiting (no relief, no cost).
 */
export function ratesFor(
  specs: Readonly<Record<string, NeedSpec>>,
  doing?: { minutes: number; relieves?: Readonly<Record<string, number>>; costs?: Readonly<Record<string, number>> },
): Record<string, number> {
  const out: Record<string, number> = {};
  for (const id of Object.keys(specs).sort()) {
    let r = (specs[id].rise ?? 0) / 60;
    if (doing && doing.minutes > 0) r += ((doing.costs?.[id] ?? 0) - (doing.relieves?.[id] ?? 0)) / doing.minutes;
    out[id] = r;
  }
  return out;
}
