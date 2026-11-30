/**
 * Who a person is underneath: five lasting traits after the Big Five (openness, conscientiousness, extraversion,
 * agreeableness, neuroticism), each 0..1 with 0.5 ordinary.
 *
 * The research behind Adventron's plan says a trait earns its place only if it visibly changes something within
 * about 30 seconds (The Sims, RimWorld, CK3: legibility beats psychological depth). So traits here do three things
 * and nothing hidden: they set the dispositions the rest of the mind reads (who passes news on, who believes it),
 * they set where a person's mood rests and how strongly events move it (`affect.ts`), and they shape what shows on
 * the body, in the voice and in choices (`expression.ts`). `test/traits.test.ts` proves each trait shows.
 */
import { Rng, clamp, deriveSeed } from '@futuremagic/core';
import type { Dispositions } from './config';

export interface Traits {
  /** Curious about the new: looks at strangers and odd things, asks for news, tries another road. */
  openness: number;
  /** Careful and steady: keeps at work, remembers and retells exactly, keeps quiet about what is private. */
  conscientiousness: number;
  /** Outgoing: talks, gestures, seeks company, stands close, speaks up. */
  extraversion: number;
  /** Warm: believes and forgives, feels for others, gives a fair price; slow to anger, never gloats. */
  agreeableness: number;
  /** Easily shaken: frightened and upset sooner and longer, fidgets, flees early. */
  neuroticism: number;
}

export type TraitName = keyof Traits;
export const TRAITS: readonly TraitName[] = ['openness', 'conscientiousness', 'extraversion', 'agreeableness', 'neuroticism'];
export const ORDINARY_TRAITS: Traits = { openness: 0.5, conscientiousness: 0.5, extraversion: 0.5, agreeableness: 0.5, neuroticism: 0.5 };

export function traitsOf(t: Partial<Traits> = {}): Traits {
  const out = { ...ORDINARY_TRAITS };
  for (const k of TRAITS) if (t[k] !== undefined) out[k] = clamp(t[k], 0, 1);
  return out;
}

/**
 * Seeded traits for a person, spread round `lean` (ordinary where not given): each the lean plus a bell-shaped
 * offset (mean of three draws, about +-0.17 for one in three people), so most people are near ordinary and a few
 * stand out. Uses no Math.log or Math.cos, so the same seed gives the same person in every engine.
 */
export function rollTraits(seed: number, id: string, lean: Partial<Traits> = {}): Traits {
  const rng = new Rng(deriveSeed(seed, 'traits', id));
  const out = { ...ORDINARY_TRAITS };
  for (const k of TRAITS) {
    const bell = (rng.float() + rng.float() + rng.float()) / 3 - 0.5;
    out[k] = clamp((lean[k] ?? 0.5) + bell, 0.02, 0.98);
  }
  return out;
}

/**
 * The dispositions the beliefs and talk read, from traits (ordinary traits give ordinary dispositions). A game may
 * still set any disposition by hand; that wins.
 */
export function dispositionsFrom(t: Traits): Dispositions {
  const o = t.openness - 0.5;
  const c = t.conscientiousness - 0.5;
  const e = t.extraversion - 0.5;
  const a = t.agreeableness - 0.5;
  const s = (v: number) => clamp(0.5 + v, 0, 1);
  return {
    credulity: s(0.7 * a - 0.3 * o),
    talkativeness: s(0.9 * e),
    inquisitiveness: s(0.6 * o + 0.4 * e),
    discretion: s(0.5 * a + 0.5 * c - 0.3 * e),
    retention: s(0.4 * c + 0.3 * o),
    precision: s(0.8 * c),
  };
}
