/**
 * Word carried from one community to another by a person who goes between them: a carter, a pedlar, someone back
 * from market. Each settlement's people can be a community of their own; a traveller belongs to both and takes what
 * they believe along. `carried` packs what they hold as they leave, as plain data (to save with the place they left,
 * or to hand to a worker); `arrive` gives it to their own mind in the community they come to.
 *
 * Nothing is made up on the way: the packet holds the happening each belief comes from, as the ground truth logged
 * it, and who perceived it then, so the audit there can still trace every belief to someone who saw or heard it.
 * The arrival is logged; the part of a chain before it is taken on trust, as the community it came from vouches for
 * it (its own audit). Seeded and in closed form like the rest: the same leaving gives the same packet.
 */
import { type Atom, cloneAtom, keyOf, valueOf } from './atoms';
import type { Happening } from './community';
import { type Context, type Evidence, type Mind, type Source } from './state';
import { alive, confidenceAt, learn } from './knowledge';

/** One belief as it is carried: the evidence's claim and its history, and the happening it goes back to. */
export interface CarriedPiece {
  atom: Atom;
  certainty: Evidence['certainty'];
  source: Source;
  origin: Evidence['origin'];
  via: string[];
  aboutTime: number;
  /** How sure the carrier was as they left (faded as it was by then). */
  confidence: number;
  salience: number;
  happening: Happening;
  /** When the witness perceived it, and how. */
  seen: { time: number; sense: 'sight' | 'hearing' };
}

/** What a person takes with them from one community to another. Plain data. */
export interface CarriedWord {
  holder: string;
  /** The community they left (the game's name for it). */
  from: string;
  /** When they left. */
  time: number;
  pieces: CarriedPiece[];
}

export interface CarryOptions {
  /** The game's name for the community they leave. */
  from: string;
  /** At most this many beliefs, the ones that matter most to them first. Default 24. */
  most?: number;
  /** Which claims are worth taking elsewhere (news of people and the land, not where the spoons are kept). Default: all. */
  keep?: (atom: Atom) => boolean;
}

/** A clone of plain data. */
const copy = <T>(x: T): T => JSON.parse(JSON.stringify(x)) as T;

/**
 * What `mind` carries away at t: the evidence they still remember and would speak of (nothing private, nothing they
 * doubt below `shareBelow`), the most salient and surest first, with the happenings it comes from.
 */
export function packCarried(
  ctx: Context,
  mind: Mind,
  t: number,
  happening: (id: string) => { happening: Happening; perceived: readonly { holder: string; time: number; sense: 'sight' | 'hearing' }[] } | undefined,
  opts: CarryOptions,
): CarriedWord {
  const out: { piece: CarriedPiece; score: number; key: string }[] = [];
  for (const ev of mind.state.evidence) {
    if (!alive(ctx, ev, t) || ctx.schema[ev.atom.predicate]?.private || (opts.keep && !opts.keep(ev.atom))) continue;
    const confidence = confidenceAt(ctx, ev, t);
    if (confidence < ctx.config.shareBelow) continue;
    const entry = happening(ev.origin.happening);
    const seen = entry?.perceived.filter((p) => p.holder === ev.origin.witness).sort((a, b) => a.time - b.time)[0];
    if (!entry || !seen) continue;
    out.push({
      key: `${ev.key}|${ev.value}|${ev.id}`,
      score: ev.salience * confidence,
      piece: {
        atom: cloneAtom(ev.atom), certainty: ev.certainty, source: { ...ev.source }, origin: { ...ev.origin }, via: ev.via.slice(), aboutTime: ev.aboutTime,
        confidence, salience: ev.salience, happening: copy(entry.happening), seen: { time: seen.time, sense: seen.sense },
      },
    });
  }
  out.sort((a, b) => b.score - a.score || (a.key < b.key ? -1 : 1));
  return { holder: mind.id, from: opts.from, time: t, pieces: out.slice(0, opts.most ?? 24).map((x) => x.piece) };
}

/** `mind` takes in what they carried (`w`) at t: what they already hold from the same happening, the same, is left as it is. */
export function takeCarried(ctx: Context, mind: Mind, w: CarriedWord, t: number): Evidence[] {
  const got: Evidence[] = [];
  for (const p of w.pieces) {
    const key = keyOf(ctx.schema, p.atom), value = valueOf(ctx.schema, p.atom);
    if (mind.byKey.get(key)?.some((e) => e.value === value && e.origin.happening === p.origin.happening && alive(ctx, e, t))) continue;
    got.push(learn(ctx, mind, {
      atom: p.atom, certainty: p.certainty, source: { ...p.source }, origin: { ...p.origin }, via: p.via.slice(), aboutTime: p.aboutTime,
      confidence: p.confidence, salience: p.salience,
    }, t));
  }
  return got;
}
