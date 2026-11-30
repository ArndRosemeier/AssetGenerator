/**
 * Beliefs, not truth.
 *
 * A person holds evidence (what they saw, heard or were told, with its source and time) and believes what the
 * evidence adds up to, worked out when asked. Testimony is weighed by how far the teller is believed; claims that
 * go back to the same pair of eyes count once, independent ones add up; newer claims about things that change beat
 * older ones; a close rival makes the belief a conflict ("some say the mill, some say the ford"). Seeing for oneself
 * settles what one was told, and the teller is trusted more or less for it.
 *
 * Reading is pure: asking a mind what it believes never changes it, so a person watched closely and one left alone
 * stay the same.
 */
import { deriveSeed, hashToFloat } from '@futuremagic/core';
import { type Atom, type AtomQuery, cloneAtom, keyOf, matches, validateAtom, valueOf } from './atoms';
import { halving, rehearse, trace, traceAt } from './fade';
import { appraise } from './affect';
import { credence, impress } from './relations';
import type { Context, Evidence, Mind, Source } from './state';

/** What a person believes about one key. */
export interface Belief {
  key: string;
  atom: Atom;
  /** 0..1: how sure they are, all evidence weighed. */
  confidence: number;
  /** True when a rival claim comes close: they are torn. */
  conflict: boolean;
  /** The evidence behind the belief, strongest first. */
  evidence: Evidence[];
  /** Saw it themselves (some of the evidence is first hand). */
  firstHand: boolean;
  /** The other claims they have heard, with their scores. */
  rivals: { atom: Atom; confidence: number }[];
  /** When the newest evidence behind it is about. */
  aboutTime: number;
}

export interface Learning {
  atom: Atom;
  certainty: Evidence['certainty'];
  source: Source;
  origin: Evidence['origin'];
  via: string[];
  aboutTime: number;
  confidence: number;
  salience: number;
}

/** Strength of a memory at t, 0..1. */
export function strengthAt(ev: { strength: Evidence['strength'] }, t: number): number {
  return traceAt(ev.strength, t);
}

export function alive(ctx: Context, ev: { strength: Evidence['strength'] }, t: number): boolean {
  return traceAt(ev.strength, t) >= ctx.config.forgetBelow;
}

/** How sure the holder is of this one piece at t: fading memories grow doubtful. */
export function confidenceAt(ctx: Context, ev: Evidence, t: number): number {
  return ev.confidence * (1 - ctx.config.fadeDoubt * (1 - strengthAt(ev, t)));
}

/** The weight of one piece of evidence at t: its confidence times how far its teller is believed. */
export function weightOf(ctx: Context, mind: Mind, ev: Evidence, t: number): number {
  const c = confidenceAt(ctx, ev, t);
  return ev.certainty === 'confirmed' || !ev.source.speaker ? c : c * credence(ctx, mind, ev.source.speaker, t);
}

/** A memory's half-life: salience stretches it, retention too, and a seeded spread keeps memories out of step. */
export function halfLifeFor(ctx: Context, base: number, holder: string, id: string, salience: number, retention: number): number {
  const [lo, hi] = ctx.config.salienceStretch;
  const spread = 1 + ctx.config.jitter * (2 * hashToFloat(deriveSeed(ctx.seed, 'fade', holder, id)) - 1);
  return base * (lo + (hi - lo) * salience) * (0.5 + retention) * spread;
}

/** Take in a piece of evidence. Returns the evidence that now holds it (an old one, made stronger, if it repeats). */
export function learn(ctx: Context, mind: Mind, l: Learning, t: number): Evidence {
  validateAtom(ctx.schema, l.atom);
  mind.stamp(t);
  const key = keyOf(ctx.schema, l.atom);
  const value = valueOf(ctx.schema, l.atom);
  const speaker = l.source.speaker;
  const same = mind.byKey.get(key)?.find(
    (e) =>
      e.value === value &&
      e.origin.happening === l.origin.happening &&
      e.origin.witness === l.origin.witness &&
      e.source.speaker === speaker &&
      alive(ctx, e, t),
  );
  if (same) {
    rehearse(same.strength, t, 0.5, ctx.config.spacing, ctx.config.maxHalfLife);
    same.confidence = Math.max(same.confidence, l.confidence);
    return same;
  }
  const id = mind.nextId('e');
  const hl = halfLifeFor(ctx, ctx.config.evidenceHalfLife, mind.id, id, l.salience, mind.state.dispositions.retention);
  const ev: Evidence = {
    id,
    holder: mind.id,
    atom: cloneAtom(l.atom),
    key,
    value,
    certainty: l.certainty,
    source: speaker ? { kind: l.source.kind, speaker } : { kind: l.source.kind },
    origin: { ...l.origin },
    via: l.via.slice(),
    aboutTime: Math.min(l.aboutTime, t),
    learnedAt: t,
    confidence: Math.max(0, Math.min(1, l.confidence)),
    salience: l.salience,
    strength: trace(t, 1, hl),
    toldTo: [],
  };
  makeRoom(ctx, mind, t);
  mind.state.evidence.push(ev);
  mind.index(ev);
  if (ev.certainty === 'confirmed') settle(ctx, mind, ev, t);
  const w = heldWeight(ctx, mind, ev, t);
  judge(ctx, mind, ev, w, t);
  appraise(ctx, mind, ev, w, t);
  return ev;
}

/** How much a piece just taken in counts for judging and feeling: as sure as it was seen, hearsay less, and only as far as the teller is believed. */
function heldWeight(ctx: Context, mind: Mind, ev: Evidence, t: number): number {
  return ev.certainty === 'confirmed'
    ? ev.confidence
    : ev.confidence * ctx.config.hearsayWeight * (ev.source.speaker ? credence(ctx, mind, ev.source.speaker, t) : 1);
}

/** Past capacity, the weakest memory goes: forgotten ones first, then the faintest and least salient. */
function makeRoom(ctx: Context, mind: Mind, t: number): void {
  const list = mind.state.evidence;
  let live = 0;
  for (const e of list) if (alive(ctx, e, t)) live++;
  if (live < ctx.config.evidenceCapacity) {
    // Drop the forgotten while here; they can no longer be read, so dropping them changes nothing visible.
    if (list.length >= ctx.config.evidenceCapacity) forgetEvidence(ctx, mind, t);
    return;
  }
  forgetEvidence(ctx, mind, t);
  let worst = -1;
  let worstScore = Infinity;
  for (let i = 0; i < list.length; i++) {
    const s = strengthAt(list[i], t) * (0.25 + list[i].salience);
    if (s < worstScore) (worstScore = s), (worst = i);
  }
  if (worst >= 0) {
    mind.unindex(list[worst]);
    list.splice(worst, 1);
  }
}

/** Remove what can no longer be recalled. Changes nothing a reader can see. */
export function forgetEvidence(ctx: Context, mind: Mind, t: number): void {
  const list = mind.state.evidence;
  let w = 0;
  for (const e of list) {
    if (alive(ctx, e, t)) list[w++] = e;
    else mind.unindex(e);
  }
  list.length = w;
}

function stalenessOf(ctx: Context, predicate: string): number {
  return ctx.schema[predicate]?.staleness ?? ctx.config.staleness;
}

/**
 * Seeing settles hearsay: every report on the same key not yet settled is proved true (the teller is trusted a
 * little more) or false (less), unless it was about a time long enough before that the thing may simply have changed.
 */
function settle(ctx: Context, mind: Mind, seen: Evidence, t: number): void {
  const window = stalenessOf(ctx, seen.atom.predicate);
  for (const ev of mind.byKey.get(seen.key) ?? []) {
    if (ev === seen || ev.settled || ev.certainty !== 'reported' || !ev.source.speaker || !alive(ctx, ev, t)) continue;
    const w = confidenceAt(ctx, ev, t);
    if (ev.value === seen.value) {
      impress(ctx, mind, ev.source.speaker, { trust: ctx.config.trustGain * w }, t, 1);
      ev.settled = true;
    } else if (Math.abs(seen.aboutTime - ev.aboutTime) <= window) {
      impress(ctx, mind, ev.source.speaker, { trust: -ctx.config.trustLoss * w }, t, 1);
      ev.settled = true;
    }
  }
}

const JUDGED_KEPT = 1024;

/**
 * Judging the doer of a deed the holder learned of (balance theory): harm done to the holder counts double, to
 * someone they like it counts more the more they like them (half for a stranger), to someone they dislike it turns
 * round. Hearsay counts `hearsayWeight` of what was seen, and only as far as the teller is believed. One deed is
 * judged once, however many times it is heard.
 */
function judge(ctx: Context, mind: Mind, ev: Evidence, w: number, t: number): void {
  const spec = ctx.schema[ev.atom.predicate];
  const j = spec.judgement;
  if (!j || ev.atom.polarity === false) return;
  const judged = String(ev.atom.args[j.judged]);
  if (judged === mind.id) return;
  const mark = `${ev.origin.happening}|${ev.key}|${ev.value}`;
  const marks = mind.state.judged;
  if (marks.includes(mark)) return;
  marks.push(mark);
  if (marks.length > JUDGED_KEPT) marks.splice(0, marks.length - JUDGED_KEPT);
  const patient = spec.patient ? String(ev.atom.args[spec.patient]) : undefined;
  let forLiking = 1;
  let forOthers = 1;
  if (patient === mind.id) forLiking = forOthers = 2;
  else if (patient !== undefined) {
    const r = mind.relationOf.get(patient);
    forLiking = r ? Math.max(-1, Math.min(2, 0.5 + 1.5 * (r.liking.standing + traceAt(r.liking.heat, t)))) : 0.5;
  }
  impress(
    ctx,
    mind,
    judged,
    { liking: (j.liking ?? 0) * w * forLiking, trust: (j.trust ?? 0) * w * forOthers, respect: (j.respect ?? 0) * w * forOthers },
    t,
  );
}

/** Retelling or recalling a piece: it grows strong again and fades slower. */
export function rehearseEvidence(ctx: Context, ev: Evidence, t: number, gain: number): void {
  rehearse(ev.strength, t, gain, ctx.config.spacing, ctx.config.maxHalfLife);
}

/** What the evidence on one key adds up to at t, or null if nothing about it is remembered. */
export function resolve(ctx: Context, mind: Mind, key: string, t: number): Belief | null {
  const list = mind.byKey.get(key);
  if (!list) return null;
  type Group = { atom: Atom; evs: { ev: Evidence; w: number }[]; byOrigin: Map<string, number>; newest: number; firstHand: boolean };
  const groups = new Map<string, Group>();
  for (const ev of list) {
    if (!alive(ctx, ev, t)) continue;
    const w = weightOf(ctx, mind, ev, t);
    let g = groups.get(ev.value);
    if (!g) groups.set(ev.value, (g = { atom: ev.atom, evs: [], byOrigin: new Map(), newest: -Infinity, firstHand: false }));
    g.evs.push({ ev, w });
    const o = `${ev.origin.happening}|${ev.origin.witness}`;
    g.byOrigin.set(o, Math.max(g.byOrigin.get(o) ?? 0, w));
    if (ev.aboutTime > g.newest) g.newest = ev.aboutTime;
    if (ev.certainty === 'confirmed') g.firstHand = true;
  }
  if (groups.size === 0) return null;
  let tMax = -Infinity;
  for (const g of groups.values()) tMax = Math.max(tMax, g.newest);
  const stale = stalenessOf(ctx, list[0].atom.predicate);
  const scored: { g: Group; score: number }[] = [];
  for (const g of groups.values()) {
    let disbelief = 1;
    for (const w of g.byOrigin.values()) disbelief *= 1 - w;
    const timely = stale === Infinity ? 1 : halving((tMax - g.newest) / stale);
    scored.push({ g, score: (1 - disbelief) * timely });
  }
  scored.sort((a, b) => b.score - a.score || (a.g.evs[0].ev.value < b.g.evs[0].ev.value ? -1 : 1));
  const best = scored[0];
  const evs = best.g.evs.sort((a, b) => b.w - a.w || (a.ev.id < b.ev.id ? -1 : 1)).map((x) => x.ev);
  const rivals = scored.slice(1).map((s) => ({ atom: cloneAtom(s.g.atom), confidence: s.score }));
  return {
    key,
    atom: cloneAtom(evs[0].atom),
    confidence: best.score,
    conflict: rivals.length > 0 && rivals[0].confidence >= ctx.config.conflictRatio * best.score && best.score > 0,
    evidence: evs,
    firstHand: best.g.firstHand,
    rivals,
    aboutTime: best.g.newest,
  };
}

/** Everything a person believes that matches the query, at t, ordered by key (the same order in every tier). */
export function beliefs(ctx: Context, mind: Mind, q: AtomQuery | undefined, t: number): Belief[] {
  const out: Belief[] = [];
  for (const [key, list] of mind.byKey) {
    if (!list.some((e) => matches(e.atom, q) && alive(ctx, e, t))) continue;
    const b = resolve(ctx, mind, key, t);
    if (b && matches(b.atom, q)) out.push(b);
  }
  return out.sort((a, b) => (a.key < b.key ? -1 : a.key > b.key ? 1 : 0));
}
