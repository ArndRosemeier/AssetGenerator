/**
 * How a person looks: their body, hair and what they wear, in the ids of whatever character pack the game draws with
 * (Actors' human pack in Adventron). A look is written by hand for people who must look a certain way, and generated
 * for everyone else from their seed and who they are (`Who`: sex, age, trade, build) out of the game's `Wardrobe`:
 * the same person looks the same in every game of one world, and nobody is left without a look. Pure data and seeded
 * draws; the game turns a look into a character.
 */
import { Rng, clamp, deriveSeed, hexToRgb, lerp, rgbToHex } from '@futuremagic/core';

export type Sex = 'man' | 'woman';

/** What a person wears: a garment of the pack and its colour. */
export interface Worn {
  readonly garment: string;
  readonly color?: string;
}

export interface PersonLook {
  readonly sex: Sex;
  /** Years. */
  readonly age: number;
  /** Standing height (m). */
  readonly height: number;
  /** Build, 0..1 each (0.5 ordinary). */
  readonly muscle: number;
  readonly weight: number;
  readonly skin: string;
  /** A hairstyle of the pack, or none. */
  readonly hair: string | null;
  readonly hairColor: string;
  /** A beard style of the pack ('none' for none). */
  readonly beard: string;
  /** Painted stubble, 0..1. */
  readonly stubble: number;
  readonly eyes: string;
  readonly wear: readonly Worn[];
  /** How much a seed may still vary it as it is drawn: years either way, and how far a colour's shade may move (0..1). */
  readonly vary: { readonly years: number; readonly colors: number };
}

/** Who a person is, as far as their look goes. */
export interface Who {
  readonly sex: Sex;
  readonly age: number;
  /** Their trade (a row of the wardrobe's `outfits`), or null: ordinary clothes. */
  readonly trade: string | null;
  /** Their build, if it stands out. */
  readonly build: Build | null;
}

export type Build = 'stout' | 'thin' | 'strong';

/** One garment of an outfit: the colours it comes in (one is drawn), or none (the pack's own). */
export interface OutfitPart {
  readonly garment: string;
  readonly colors?: readonly string[];
  /** The chance it is worn at all (default 1): a hood, a mantle, a hat now and then. */
  readonly chance?: number;
}

/** An outfit: what a trade wears, and how the work builds the body. */
export interface Outfit {
  readonly wear: readonly OutfitPart[];
  /** How strong and heavy the work makes them (0..1; default 0.5 each). */
  readonly muscle?: number;
  readonly weight?: number;
}

/** A game's clothes and colourings to draw looks from. */
export interface Wardrobe {
  readonly skins: readonly string[];
  readonly eyes: readonly string[];
  /** Hair colours of the young; greying comes with age (`grey`). */
  readonly hairColors: readonly string[];
  /** The colour hair greys to, and the ages it starts and is all grey. */
  readonly grey: { readonly color: string; readonly from: number; readonly to: number };
  /** Hairstyles by sex (null: bald or shaved). */
  readonly hair: Readonly<Record<Sex, readonly (string | null)[]>>;
  /** A man's beard styles ('none' among them for clean-shaven). */
  readonly beards: readonly string[];
  /** Outfits by trade and sex; `common` is for anyone whose trade has no row (or none for their sex). */
  readonly outfits: Readonly<Record<string, Partial<Record<Sex, readonly Outfit[]>>>>;
  /** Underclothes everyone wears beneath (by sex). */
  readonly under?: Partial<Record<Sex, readonly string[]>>;
  /** Average standing height by sex (m), and how far either way most are. */
  readonly height: Readonly<Record<Sex, number>>;
  readonly heightSpread: number;
  /** The youngest and oldest the pack draws. */
  readonly ages: { readonly min: number; readonly max: number };
}

/** Age words a game's tags may use, and the years they stand for. */
export const AGE_TAGS: Readonly<Record<string, readonly [number, number]>> = {
  young: [18, 25], adult: [26, 54], old: [55, 70], elder: [70, 85],
};
const BUILDS: readonly Build[] = ['stout', 'thin', 'strong'];

/**
 * Who a person is from their tags (as a setting writes them: 'man', 'woman', 'young', 'old', a trade): what the tags
 * do not say is drawn from `seed` (a sex for one without either, years within their age word, an adult's by default).
 * The trade is the first tag that names a row of `trades`.
 */
export function whoFromTags(tags: readonly string[], seed: number, trades: readonly string[]): Who {
  const r = new Rng(deriveSeed(seed, 'who'));
  const sex: Sex = tags.includes('woman') ? 'woman' : tags.includes('man') ? 'man' : r.chance(0.5) ? 'man' : 'woman';
  const word = (['young', 'old', 'elder'] as const).find((w) => tags.includes(w)) ?? 'adult';
  const [lo, hi] = AGE_TAGS[word];
  return {
    sex, age: Math.round(r.range(lo, hi)),
    trade: tags.find((t) => trades.includes(t) && t !== 'common') ?? null,
    build: BUILDS.find((b) => tags.includes(b)) ?? null,
  };
}

/** A colour's shade moved by `k` (1 the same; 0.9 darker, 1.1 lighter). */
export function shadeHex(c: string, k: number): string {
  const [r, g, b] = hexToRgb(parseInt(c.slice(1), 16)).map((v) => clamp(v * k, 0, 1));
  return `#${rgbToHex(r, g, b).toString(16).padStart(6, '0')}`;
}

/** Between two colours. */
export function mixHex(a: string, b: string, t: number): string {
  const ca = hexToRgb(parseInt(a.slice(1), 16)), cb = hexToRgb(parseInt(b.slice(1), 16));
  return `#${rgbToHex(lerp(ca[0], cb[0], t), lerp(ca[1], cb[1], t), lerp(ca[2], cb[2], t)).toString(16).padStart(6, '0')}`;
}

/**
 * A look for `who`, drawn from `seed` out of `wardrobe`: an outfit of their trade (else common clothes) in colours it
 * comes in, a build their work and `build` give them, a height about their sex's, hair greying with their years, a
 * man's beard. The same seed always gives the same look.
 */
export function generateLook(seed: number, who: Who, wardrobe: Wardrobe): PersonLook {
  const r = new Rng(deriveSeed(seed, 'look'));
  const { sex } = who;
  const age = clamp(who.age, wardrobe.ages.min, wardrobe.ages.max);
  const rows = (who.trade ? wardrobe.outfits[who.trade]?.[sex] : undefined) ?? wardrobe.outfits.common?.[sex];
  if (!rows?.length) throw new Error(`body: the wardrobe has no common outfit for a ${sex}`);
  const outfit = r.pick(rows);
  const wear: Worn[] = (wardrobe.under?.[sex] ?? []).map((garment) => ({ garment }));
  for (const p of outfit.wear) {
    if (p.chance !== undefined && !r.chance(p.chance)) continue;
    wear.push(p.colors?.length ? { garment: p.garment, color: shadeHex(r.pick(p.colors), r.range(0.9, 1.1)) } : { garment: p.garment });
  }
  // Age softens and thickens a little; the build words push further.
  const old = clamp((age - 45) / 30, 0, 1);
  let muscle = clamp((outfit.muscle ?? 0.5) + r.range(-0.12, 0.12) - old * 0.15, 0, 1);
  let weight = clamp((outfit.weight ?? 0.5) + r.range(-0.12, 0.12) + old * 0.08, 0, 1);
  if (who.build === 'stout') weight = clamp(weight + 0.3, 0, 1);
  if (who.build === 'thin') weight = clamp(weight - 0.3, 0, 1);
  if (who.build === 'strong') muscle = clamp(muscle + 0.3, 0, 1);
  const height = wardrobe.height[sex] + clamp(r.gaussian(0, wardrobe.heightSpread), -2.2 * wardrobe.heightSpread, 2.2 * wardrobe.heightSpread) - old * 0.03;
  const g = wardrobe.grey, greying = clamp((age - g.from + r.range(-6, 6)) / (g.to - g.from), 0, 1);
  let hair = r.pick(wardrobe.hair[sex]);
  // (Many an old man has lost it.)
  if (sex === 'man' && hair && r.chance(old * 0.4)) hair = null;
  const beard = sex === 'man' ? r.pick(wardrobe.beards) : 'none';
  return {
    sex, age, height: Math.round(height * 100) / 100, muscle, weight,
    skin: shadeHex(r.pick(wardrobe.skins), r.range(0.95, 1.05)), eyes: r.pick(wardrobe.eyes),
    hair, hairColor: mixHex(r.pick(wardrobe.hairColors), g.color, greying), beard,
    stubble: sex === 'man' ? (beard === 'none' ? r.range(0, 0.6) : r.range(0.2, 0.6)) : 0,
    wear, vary: { years: 0, colors: 0 },
  };
}
