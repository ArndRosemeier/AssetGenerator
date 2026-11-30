/**
 * Word passed from person to person (after Talk of the Town).
 *
 * When two people meet and talk, each may pass on what they believe, more readily to someone liked, known, or who
 * asks: fresh, salient things about people and places the teller knows, nothing private, nothing the other told them
 * or already had from them, and nothing of a friend's faults if the teller is discreet. Told things arrive as testimony, less sure than the teller was, and a
 * detail may change on the way: a troll becomes an ogre, three wolves become five, more often when the teller's own
 * memory is faint and the further the story has travelled. Neither the teller nor the hearer knows it changed.
 * Bystanders overhear, less surely.
 *
 * Every random draw is seeded by who, what and when, never by the order of calls, so the same meeting gives the
 * same talk in any tier.
 */
import { Rng, clamp, deriveSeed } from '@futuremagic/core';
import { type Atom, cloneAtom, entitiesOf } from './atoms';
import { halving } from './fade';
import { type Belief, alive, confidenceAt, learn, rehearseEvidence, resolve, strengthAt } from './knowledge';
import { moodAt } from './affect';
import { familiarity, feeling } from './relations';
import type { Context, Evidence, Mind } from './state';

/** One piece of news passed on, for the game to show (a line through Conversations, a bark, the local chat). */
export interface Telling {
  speaker: string;
  listener: string;
  time: number;
  /** The teller's evidence it came from. */
  from: string;
  /** The hearer's evidence it became. */
  to: string;
  /** What was said (as the hearer took it). */
  atom: Atom;
  /** Who else overheard it. */
  overheard: string[];
}

/** The news a teller would pass to a listener, most worth telling first. */
export function newsFor(ctx: Context, speaker: Mind, listener: string, t: number, place?: string): { belief: Belief; ev: Evidence; score: number }[] {
  const d = speaker.state.dispositions;
  const out: { belief: Belief; ev: Evidence; score: number }[] = [];
  for (const key of speaker.byKey.keys()) {
    const b = resolve(ctx, speaker, key, t);
    if (!b || b.confidence < ctx.config.shareBelow) continue;
    const spec = ctx.schema[b.atom.predicate];
    if (spec.private) continue;
    const ev = b.evidence[0];
    if (ev.toldTo.includes(listener) || ev.via.includes(listener)) continue;
    let relevance = 0.5;
    for (const e of entitiesOf(ctx.schema, b.atom)) {
      if (e === listener) relevance += 1;
      else if (e !== speaker.id) relevance += 0.5 * familiarity(speaker, e, t);
      if (place !== undefined && e === place) relevance += 0.5;
    }
    let tact = 1;
    const j = spec.judgement;
    if (j && (j.liking ?? 0) < 0 && b.atom.polarity !== false) {
      const judged = String(b.atom.args[j.judged]);
      if (judged === listener) tact = 1 - d.discretion;
      else tact = Math.max(0, 1 - 1.5 * d.discretion * Math.max(0, feeling(ctx, speaker, judged, 'liking', t)));
    }
    if (tact < 0.25) continue; // some things one does not say
    const fresh = halving((t - ev.learnedAt) / ctx.config.freshHalfLife);
    const score = ev.salience * (0.25 + fresh) * relevance * tact * (b.conflict ? 0.5 : 1) * b.confidence;
    if (score > 0) out.push({ belief: b, ev, score });
  }
  out.sort((a, b) => b.score - a.score || (a.belief.key < b.belief.key ? -1 : 1));
  return out;
}

/** A detail changed in the retelling, or the atom as it was. */
function retold(ctx: Context, speaker: Mind, ev: Evidence, rng: Rng, t: number): Atom {
  const atom = cloneAtom(ev.atom);
  const hops = ev.via.length - 1;
  const p = ctx.config.mutationBase * (1.5 - strengthAt(ev, t)) * (1 + 0.25 * hops) * (1.5 - speaker.state.dispositions.precision);
  if (!rng.chance(p)) return atom;
  const spec = ctx.schema[atom.predicate];
  const free = Object.keys(spec.roles)
    .filter((r) => !spec.keyRoles.includes(r))
    .filter((r) => typeof atom.args[r] === 'number' || (ctx.confusables[String(atom.args[r])]?.length ?? 0) > 0);
  if (free.length === 0) return atom;
  const role = rng.pick(free);
  const v = atom.args[role];
  if (typeof v === 'number') {
    const k = 1 + rng.sign() * rng.range(0.1, 0.5);
    if (Number.isInteger(v)) {
      let n = Math.round(v * k);
      if (n === v) n = v + (k > 1 ? 1 : -1);
      atom.args[role] = Math.max(0, n);
    } else atom.args[role] = v * k;
  } else atom.args[role] = rng.pick(ctx.confusables[v]);
  return atom;
}

/**
 * The teller passes one piece of evidence to the listener (and whoever overhears). Returns null if the teller no
 * longer remembers it. This is also the door for talk run elsewhere (Conversations): what a person says there must
 * be evidence they hold.
 */
export function tell(
  ctx: Context,
  speaker: Mind,
  listener: Mind,
  ev: Evidence,
  t: number,
  bystanders: Mind[] = [],
): Telling | null {
  if (ev.holder !== speaker.id || !alive(ctx, ev, t)) return null;
  const rng = new Rng(deriveSeed(ctx.seed, 'tell', speaker.id, listener.id, ev.id, t));
  const atom = retold(ctx, speaker, ev, rng, t);
  const confidence = confidenceAt(ctx, ev, t) * ctx.config.tellFidelity;
  rehearseEvidence(ctx, ev, t, ctx.config.rehearseOnTell);
  speaker.stamp(t);
  const pass = (to: Mind, clarity: number) =>
    learn(
      ctx,
      to,
      {
        atom,
        certainty: 'reported',
        source: { kind: 'told', speaker: speaker.id },
        origin: ev.origin,
        via: [...ev.via, to.id],
        aboutTime: ev.aboutTime,
        confidence: confidence * clarity,
        salience: ev.salience,
      },
      t,
    );
  const got = pass(listener, 1);
  if (!ev.toldTo.includes(listener.id)) ev.toldTo.push(listener.id);
  const overheard: string[] = [];
  for (const b of bystanders) {
    if (b.id === speaker.id || b.id === listener.id || ev.via.includes(b.id)) continue;
    pass(b, ctx.config.overhearClarity);
    if (!ev.toldTo.includes(b.id)) ev.toldTo.push(b.id);
    overheard.push(b.id);
  }
  return { speaker: speaker.id, listener: listener.id, time: t, from: ev.id, to: got.id, atom: cloneAtom(atom), overheard };
}

/**
 * A talk of `minutes` between two people: turns go to the more talkative more often (one with nothing to tell asks
 * instead); on each turn the speaker may pass on news, more readily in a good mood, chosen among the best few with
 * seeded variety.
 */
export function converse(
  ctx: Context,
  a: Mind,
  b: Mind,
  t: number,
  minutes: number,
  place: string | undefined,
  bystanders: Mind[],
): Telling[] {
  const rng = new Rng(deriveSeed(ctx.seed, 'talk', a.id, b.id, t));
  const turns = Math.max(1, Math.floor(minutes / ctx.config.minutesPerTelling));
  const out: Telling[] = [];
  const ta = 0.2 + a.state.dispositions.talkativeness;
  const tb = 0.2 + b.state.dispositions.talkativeness;
  for (let i = 0; i < turns; i++) {
    let [s, l] = rng.chance(ta / (ta + tb)) ? [a, b] : [b, a];
    const roll = rng.float();
    const pickRoll = rng.float();
    let news = newsFor(ctx, s, l.id, t, place);
    if (news.length === 0) {
      // Nothing to tell: they ask instead, and the turn is the other's.
      [s, l] = [l, s];
      news = newsFor(ctx, s, l.id, t, place);
      if (news.length === 0) continue;
    }
    const willing = clamp(
      0.5 * s.state.dispositions.talkativeness +
        0.3 * l.state.dispositions.inquisitiveness +
        0.35 * Math.max(0, feeling(ctx, s, l.id, 'liking', t)) +
        0.2 * familiarity(s, l.id, t) +
        0.15 * moodAt(s, t).pleasure,
      0,
      0.95,
    );
    if (roll >= willing) continue;
    news = news.slice(0, 3);
    let total = 0;
    for (const n of news) total += n.score;
    let r = pickRoll * total;
    let chosen = news[news.length - 1];
    for (const n of news) {
      r -= n.score;
      if (r <= 0) {
        chosen = n;
        break;
      }
    }
    const told = tell(ctx, s, l, chosen.ev, t, bystanders);
    if (told) out.push(told);
  }
  return out;
}
