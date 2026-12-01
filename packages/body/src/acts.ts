/**
 * What a body does at a spot, by activity: the clips it plays going into it, while at it and coming out of it, what it
 * holds, and what the hands add on top. A game keeps one library of acts (`ActLibrary`), built from shared parts (a sit
 * down, a stand up, a kneel), so many activities play the same clips; an activity the library has no entry for is
 * played as the one it is `like`, else as the fallback. Clip names are the game's; times in seconds of the clip. Pure.
 */

/** How a body is at its spot. */
export type Posture = 'stand' | 'sit' | 'lie' | 'kneel';

/** A stretch of a clip. */
export interface Segment {
  readonly clip: string;
  /** From and to (s; default the whole clip). */
  readonly from?: number;
  readonly to?: number;
  /** Hold its first frame (breathing over it) instead of playing it. */
  readonly hold?: boolean;
}

/**
 * What the hands hold while at an act (thing ids of the game's catalogue). With `rests` (a rest layout of the game:
 * an anvil, a forge) the things lie at the work and are taken up from there as the body gets to it and laid down there
 * as it leaves; without, they are in hand while at the act.
 */
export interface Holds {
  readonly right?: string;
  readonly left?: string;
  readonly rests?: string;
}

export interface ActDef {
  /** Going into it (once, in order). */
  readonly enter?: readonly Segment[];
  /** While at it: one of these, chosen per person, played over and over (a loop from a seeded phase). */
  readonly loop: readonly Segment[];
  /** Coming out of it (once, in order). */
  readonly exit?: readonly Segment[];
  /** What the hands hold. */
  readonly hold?: Holds;
  /** The body stands this far further back from its spot than the spot says (m): a captured stance that steps in to the work. */
  readonly back?: number;
  /** The loop's clip played at the pace and reach of a procedural motion the game lays over it (by name). */
  readonly drive?: string;
  /** Now and then the arms and head play this clip over the rest (a spoon to the mouth). */
  readonly upper?: string;
  /** How long between plays of `upper` (s, least and most). */
  readonly upperRest?: readonly [number, number];
  /** What the hands do on the top worked at (by the game's name: at a meal, sewing). */
  readonly hands?: string;
  /** Its clips may be played as their mirror image (nothing held in one hand that must stay there). */
  readonly mirror?: boolean;
  /** The act as a better capture plays it: played instead when the game has every clip it names. */
  readonly captured?: ActDef;
  /** When the hands are at things lying at the work (s into the way in, taking them up; s into the way out, laying them down). */
  readonly tools?: { readonly take: number; readonly lay: number };
}

/** Acts by activity id and posture. */
export type ActLibrary = Readonly<Record<string, Partial<Record<Posture, ActDef>>>>;

export interface ActLookup {
  /** Whether the game has a clip (for an act's captured form). */
  readonly has?: (clip: string) => boolean;
  /** Activities played as another (its id), when the library has no entry of their own. */
  readonly like?: Readonly<Record<string, string>>;
  /** Played when neither the activity nor what it is like has an entry (default 'idle'). */
  readonly fallback?: string;
}

/**
 * The act for an activity and posture: its own entry (else what it is like, else the fallback), for the posture if it
 * has one, else its first; its captured form when `has` says every clip of that is there.
 */
export function resolveAct(lib: ActLibrary, id: string, posture: Posture, o: ActLookup = {}): { def: ActDef; posture: Posture; id: string } {
  let key = id;
  for (let i = 0; i < 4 && !lib[key] && o.like?.[key]; i++) key = o.like[key];
  if (!lib[key]) key = o.fallback ?? 'idle';
  const a = lib[key];
  if (!a) throw new Error(`body: no act ${id}, nor ${key}`);
  const p = a[posture] ? posture : (Object.keys(a) as Posture[])[0];
  const def = a[p]!, c = def.captured;
  return { def: c && o.has && segmentsOf(c).every((g) => o.has!(g.clip)) ? c : def, posture: p, id: key };
}

/** Every segment an act plays. */
export function segmentsOf(d: ActDef): Segment[] {
  return [...(d.enter ?? []), ...d.loop, ...(d.exit ?? [])];
}

/** Every clip the library's acts play (their captured forms left out: those are the game's own extras). */
export function libraryClips(lib: ActLibrary): string[] {
  const s = new Set<string>();
  for (const by of Object.values(lib)) for (const d of Object.values(by)) {
    for (const g of segmentsOf(d!)) s.add(g.clip);
    if (d!.upper) s.add(d!.upper);
  }
  return [...s];
}

/** Every thing any act holds. */
export function heldThings(lib: ActLibrary): string[] {
  const s = new Set<string>();
  for (const by of Object.values(lib)) for (const d of Object.values(by)) for (const x of [d!, d!.captured]) {
    if (x?.hold?.right) s.add(x.hold.right);
    if (x?.hold?.left) s.add(x.hold.left);
  }
  return [...s];
}
