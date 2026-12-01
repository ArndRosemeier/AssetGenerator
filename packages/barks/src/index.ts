/**
 * Barks: the short things a person says on their own (a word about the rain, a mutter as a stranger passes, a cry
 * when foes are near), picked by rules after Valve's dynamic dialogue (Elan Ruskin, GDC 2012). The game sums up the
 * moment as flat facts (what the speaker believes, feels and does, whom they face, the hour, the weather); every rule
 * whose tests all hold matches, and the most specific one wins, so a rule for one person or one mood beats a general
 * one without anyone ordering them. The rule names a moment; the game gives the speaker's lines for it (their own
 * first, then shared ones), and a line is not said again by the same person too soon.
 *
 * Pure and seeded: the same rules, facts, speaker and time give the same line in every engine, whatever was asked
 * before. What was said is kept per speaker (it is part of a save) and forgotten after `forget` minutes.
 */
import { deriveSeed, hashToFloat } from '@futuremagic/core';

/** A fact's value. Lists hold several (the kinds of foe believed near, the speaker's tags). */
export type Value = string | number | boolean;
export type Facts = Readonly<Record<string, Value | readonly Value[] | undefined>>;

/**
 * One test on a fact. `is`: equals (one of) it; `not`: equals none of it (an absent fact passes); `min`/`max`: a
 * number within (inclusive); `has`: a list that holds it; `set`: the fact is there (true) or not (false).
 */
export type Test =
  | { readonly key: string; readonly is: Value | readonly Value[] }
  | { readonly key: string; readonly not: Value | readonly Value[] }
  | { readonly key: string; readonly min?: number; readonly max?: number }
  | { readonly key: string; readonly has: Value }
  | { readonly key: string; readonly set: boolean };

export interface Rule<M extends string = string> {
  readonly id: string;
  /** The moment whose lines answer it. */
  readonly say: M;
  /** All must hold. More tests: more specific, preferred. */
  readonly when: readonly Test[];
  /** Added to the number of tests when rules are compared (a rule that matters more, or a fallback with less). */
  readonly weight?: number;
  /** Game minutes before the same speaker answers this rule again. */
  readonly again?: number;
  /** The chance it fires when it is the best match (0..1, default 1): some moments are worth a word only now and then. */
  readonly chance?: number;
}

export interface BarksOptions {
  readonly seed: number;
  /** Game minutes before a speaker says the same line again (unless it is their only one). Default 6 hours. */
  readonly lineAgain?: number;
  /** Game minutes after which a speaker's record of what they said is dropped. Default a day. */
  readonly forget?: number;
}

/** What one speaker said lately: line or rule key to game minute. */
export type BarksSnapshot = Record<string, Record<string, number>>;

const asList = (v: Value | readonly Value[] | undefined): readonly Value[] => (v === undefined ? [] : Array.isArray(v) ? v : [v as Value]);

/** Does `test` hold in `facts`? */
export function holds(test: Test, facts: Facts): boolean {
  const v = facts[test.key];
  if ('is' in test) { const want = asList(test.is); return asList(v).some((x) => want.includes(x)); }
  if ('not' in test) { const no = asList(test.not); return !asList(v).some((x) => no.includes(x)); }
  if ('has' in test) return asList(v).includes(test.has);
  if ('set' in test) return (v !== undefined) === test.set;
  if (typeof v !== 'number') return false;
  return (test.min === undefined || v >= test.min) && (test.max === undefined || v <= test.max);
}

/** How specific a rule is: its tests, plus its weight. */
export const specificity = (r: Rule): number => r.when.length + (r.weight ?? 0);

/** Every rule that matches, most specific first (ties in id order). */
export function matches<M extends string>(rules: readonly Rule<M>[], facts: Facts): Rule<M>[] {
  return rules.filter((r) => r.when.every((t) => holds(t, facts))).sort((a, b) => specificity(b) - specificity(a) || (a.id < b.id ? -1 : 1));
}

export class Barks<M extends string = string> {
  private readonly said: Map<string, Map<string, number>>;
  private readonly lineAgain: number;
  private readonly forget: number;

  constructor(readonly rules: readonly Rule<M>[], private readonly opts: BarksOptions, saved?: BarksSnapshot) {
    this.lineAgain = opts.lineAgain ?? 6 * 60;
    this.forget = Math.max(opts.forget ?? 24 * 60, this.lineAgain, ...rules.map((r) => r.again ?? 0));
    this.said = new Map(Object.entries(saved ?? {}).map(([k, v]) => [k, new Map(Object.entries(v))]));
    const ids = new Set<string>();
    for (const r of rules) {
      if (ids.has(r.id)) throw new Error(`barks: two rules named ${r.id}`);
      ids.add(r.id);
    }
  }

  /** A draw in 0..1 for `speaker` at minute `t`, by what it is for: never by call order. */
  draw(speaker: string, t: number, ...what: (string | number)[]): number {
    return hashToFloat(deriveSeed(this.opts.seed, speaker, Math.floor(t * 60), ...what));
  }

  /** When `speaker` last said `key` (a line, or `rule:<id>`), if they remember. */
  lastSaid(speaker: string, key: string, t: number): number | undefined {
    const at = this.said.get(speaker)?.get(key);
    return at !== undefined && t - at < this.forget && at <= t ? at : undefined;
  }

  /**
   * What `speaker` says now, if anything: the most specific rule that matches `facts`, is not resting and has a line
   * to give (`lines` of its moment, with their own first is the game's affair); the line not said lately, picked by
   * seed. Rules of equal specificity take turns by draw. Recorded as said.
   */
  say(speaker: string, facts: Facts, t: number, lines: (moment: M) => readonly string[]): { rule: Rule<M>; line: string } | null {
    const found = matches(this.rules, facts).filter((r) => {
      const last = this.lastSaid(speaker, `rule:${r.id}`, t);
      return last === undefined || t - last >= (r.again ?? 0);
    });
    // Within a specificity, shuffled by draw so equals share the speaking.
    const ranked = found
      .map((r) => ({ r, k: this.draw(speaker, t, 'rank', r.id) }))
      .sort((a, b) => specificity(b.r) - specificity(a.r) || a.k - b.k)
      .map((x) => x.r);
    for (const r of ranked) {
      const line = this.pick(speaker, lines(r.say), t, r.id);
      if (line === null) continue;
      // The best match passes up its turn by chance: nothing is said (a lesser rule does not speak in its place).
      if (r.chance !== undefined && this.draw(speaker, t, 'chance', r.id) >= r.chance) return null;
      this.mark(speaker, `rule:${r.id}`, t);
      this.mark(speaker, line, t);
      return { rule: r, line };
    }
    return null;
  }

  /**
   * One of `lines` for `speaker`, not one they said within `lineAgain` (the longest unsaid if all were), picked by
   * seed and `what`. Not recorded: `mark` it if it is said. Null when there are none.
   */
  pick(speaker: string, lines: readonly string[], t: number, ...what: (string | number)[]): string | null {
    if (!lines.length) return null;
    const fresh = lines.filter((l) => { const at = this.lastSaid(speaker, l, t); return at === undefined || t - at >= this.lineAgain; });
    if (!fresh.length) {
      // All said lately: the one said longest ago, so a person with few lines still talks, but in turn.
      return [...lines].sort((a, b) => (this.lastSaid(speaker, a, t) ?? -Infinity) - (this.lastSaid(speaker, b, t) ?? -Infinity) || (a < b ? -1 : 1))[0];
    }
    return fresh[Math.floor(this.draw(speaker, t, 'line', ...what) * fresh.length) % fresh.length];
  }

  /** `speaker` said `key` (a line) at `t`. */
  mark(speaker: string, key: string, t: number): void {
    let m = this.said.get(speaker);
    if (!m) this.said.set(speaker, (m = new Map()));
    m.set(key, t);
    for (const [k, at] of m) if (t - at >= this.forget) m.delete(k);
  }

  /** What everyone said within `forget` of `t`, for a save. */
  snapshot(t: number): BarksSnapshot {
    const out: BarksSnapshot = {};
    for (const [who, m] of [...this.said].sort((a, b) => (a[0] < b[0] ? -1 : 1))) {
      const kept = [...m].filter(([, at]) => t - at < this.forget && at <= t).sort((a, b) => (a[0] < b[0] ? -1 : 1));
      if (kept.length) out[who] = Object.fromEntries(kept);
    }
    return out;
  }
}

/** A line's `{slot}`s filled from `values`; a slot with no value is left as it is (the tests find those). */
export const fillSlots = (line: string, values: Readonly<Record<string, string | undefined>>): string =>
  line.replace(/\{(\w+)\}/g, (slot, key: string) => values[key] ?? slot);
