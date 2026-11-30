/**
 * Feelings: emotions from what a person learns, and the mood they leave behind.
 *
 * After ALMA (Gebhard 2005), cut down to what can be seen: an OCC-lite appraisal turns what a person perceives or
 * is told into a few emotions (joy, distress, fear, anger, gratitude, pity, ...), each with its own target and a
 * strength that fades in minutes to hours. Every emotion pushes the mood, a point in PAD space (pleasure, arousal,
 * dominance), along ALMA's vector for it; the mood then drifts back over hours to where this person's traits make
 * it rest (Mehrabian's trait-to-mood weights). Traits also set how strongly each emotion is felt (the anxious fear
 * more and longer, the warm feel for others and never gloat), and a bad mood makes bad news feel worse.
 *
 * All of it lives in traces read in closed form (`fade.ts`), and only events write: reading a person's feelings
 * never changes them, so a person watched every second feels exactly as one left alone (the follow test).
 */
import { clamp } from '@futuremagic/core';
import { type Atom, byArgs, entitiesOf } from './atoms';
import { trace, traceAt, touch } from './fade';
import { axisAt } from './relations';
import type { Context, Emotion, Evidence, Mind, Mood } from './state';
import type { Traits } from './traits';

export type EmotionKind =
  | 'joy'
  | 'distress'
  | 'fear'
  | 'relief'
  | 'happyFor'
  | 'pity'
  | 'gloating'
  | 'resentment'
  | 'pride'
  | 'shame'
  | 'admiration'
  | 'reproach'
  | 'gratitude'
  | 'anger';

/** A point in mood space, each axis -1..1. */
export interface PAD {
  pleasure: number;
  arousal: number;
  dominance: number;
}

interface EmotionSpec {
  /** ALMA's PAD vector for the emotion (Gebhard 2005, table 1). */
  pad: [number, number, number];
  /** Minutes until half faded, for an ordinary person. */
  halfLife: number;
  /** How traits scale its intensity: 1 + sum of weight * (trait - 0.5). */
  traits: Partial<Record<keyof Traits, number>>;
}

export const EMOTIONS: Record<EmotionKind, EmotionSpec> = {
  joy: { pad: [0.4, 0.2, 0.1], halfLife: 60, traits: { extraversion: 0.8, neuroticism: -0.4 } },
  distress: { pad: [-0.4, -0.2, -0.5], halfLife: 120, traits: { neuroticism: 1.2 } },
  fear: { pad: [-0.64, 0.6, -0.43], halfLife: 30, traits: { neuroticism: 1.6 } },
  relief: { pad: [0.2, -0.3, 0.4], halfLife: 30, traits: { neuroticism: 0.6 } },
  happyFor: { pad: [0.4, 0.2, 0.2], halfLife: 60, traits: { agreeableness: 1.0, extraversion: 0.4 } },
  pity: { pad: [-0.4, -0.2, -0.5], halfLife: 120, traits: { agreeableness: 1.4 } },
  gloating: { pad: [0.3, -0.3, -0.1], halfLife: 45, traits: { agreeableness: -1.6 } },
  resentment: { pad: [-0.2, -0.3, -0.2], halfLife: 120, traits: { agreeableness: -1.0, neuroticism: 0.8 } },
  pride: { pad: [0.4, 0.3, 0.3], halfLife: 120, traits: { extraversion: 0.6, conscientiousness: 0.4 } },
  shame: { pad: [-0.3, 0.1, -0.6], halfLife: 180, traits: { neuroticism: 1.0, conscientiousness: 0.6 } },
  admiration: { pad: [0.5, 0.3, -0.2], halfLife: 120, traits: { openness: 0.6, agreeableness: 0.6 } },
  reproach: { pad: [-0.3, -0.1, 0.4], halfLife: 180, traits: { agreeableness: -0.6, conscientiousness: 0.8 } },
  gratitude: { pad: [0.4, 0.2, -0.3], halfLife: 240, traits: { agreeableness: 1.0 } },
  anger: { pad: [-0.51, 0.59, 0.25], halfLife: 90, traits: { neuroticism: 0.8, agreeableness: -1.2 } },
};

export const EMOTION_KINDS = Object.keys(EMOTIONS) as EmotionKind[];

/** Mehrabian (1996) via ALMA: where traits make the mood rest, scaled by `rest`. Ordinary traits rest at 0. */
export function restingMood(t: Traits, rest: number): PAD {
  const o = 2 * t.openness - 1;
  const c = 2 * t.conscientiousness - 1;
  const e = 2 * t.extraversion - 1;
  const a = 2 * t.agreeableness - 1;
  const s = 1 - 2 * t.neuroticism; // emotional stability
  return {
    pleasure: clamp(rest * (0.21 * e + 0.59 * a + 0.19 * s), -1, 1),
    arousal: clamp(rest * (0.15 * o + 0.3 * a - 0.57 * s), -1, 1),
    dominance: clamp(rest * (0.25 * o + 0.17 * c + 0.6 * e - 0.32 * a), -1, 1),
  };
}

/** The anxious stay upset longer: negative feelings and the mood fade slower with neuroticism. */
function slowing(t: Traits): number {
  return 1 + 0.8 * (t.neuroticism - 0.5);
}

export function newMood(ctx: Context, t: Traits, at: number): Mood {
  const rest = restingMood(t, ctx.config.moodRest);
  const hl = ctx.config.moodHalfLife * slowing(t);
  return {
    pleasure: trace(at, rest.pleasure, hl, rest.pleasure),
    arousal: trace(at, rest.arousal, hl, rest.arousal),
    dominance: trace(at, rest.dominance, hl, rest.dominance),
  };
}

export function moodAt(mind: Mind, t: number): PAD {
  const m = mind.state.mood;
  return { pleasure: traceAt(m.pleasure, t), arousal: traceAt(m.arousal, t), dominance: traceAt(m.dominance, t) };
}

function emotionAlive(ctx: Context, e: Emotion, t: number): boolean {
  return traceAt(e.strength, t) >= ctx.config.emotionBelow;
}

/** Let go of feelings that are over. Changes nothing a reader can see. */
export function forgetEmotions(ctx: Context, mind: Mind, t: number): void {
  const list = mind.state.emotions;
  let w = 0;
  for (const e of list) if (emotionAlive(ctx, e, t)) list[w++] = e;
  list.length = w;
}

function traitScale(kind: EmotionKind, t: Traits): number {
  let f = 1;
  for (const [k, w] of Object.entries(EMOTIONS[kind].traits)) f += (w as number) * (t[k as keyof Traits] - 0.5);
  return Math.max(0.1, f);
}

/**
 * Feel an emotion at t with a raw intensity (0..1, before traits and mood scale it). An emotion of the same kind
 * toward the same one that is not over yet grows stronger instead of a second one. Returns the intensity felt.
 */
export function emote(ctx: Context, mind: Mind, kind: EmotionKind, intensity: number, t: number, toward?: string): number {
  const spec = EMOTIONS[kind];
  if (!spec) throw new Error(`mind: no emotion "${kind}"`);
  const traits = mind.state.traits;
  const mood = moodAt(mind, t);
  // Mood congruence: in a bad mood bad news hits harder and good news less, and the other way round.
  const congruence = 1 + 0.3 * mood.pleasure * Math.sign(spec.pad[0]);
  const i = clamp(intensity * traitScale(kind, traits) * congruence, 0, 1);
  if (i < 0.01) return 0;
  mind.stamp(t);
  forgetEmotions(ctx, mind, t);
  const list = mind.state.emotions;
  const same = list.find((e) => e.kind === kind && e.toward === toward);
  if (same) touch(same.strength, t, i, 1);
  else {
    if (list.length >= ctx.config.emotionCapacity) {
      let worst = 0;
      for (let k = 1; k < list.length; k++) if (traceAt(list[k].strength, t) < traceAt(list[worst].strength, t)) worst = k;
      list.splice(worst, 1);
    }
    const hl = spec.halfLife * (spec.pad[0] < 0 ? slowing(traits) : 1);
    const e: Emotion = { kind, strength: trace(t, i, hl) };
    if (toward !== undefined) e.toward = toward;
    list.push(e);
  }
  const m = mind.state.mood;
  const push = (tr: Mood['pleasure'], d: number) => {
    tr.value = clamp(traceAt(tr, t) + d * i * ctx.config.moodGain, -1, 1);
    tr.at = Math.max(tr.at, t);
  };
  push(m.pleasure, spec.pad[0]);
  push(m.arousal, spec.pad[1]);
  push(m.dominance, spec.pad[2]);
  return i;
}

/** How close a person feels to another, 0..1: liking, knowing them, and any tie (kin are close even when cross). */
export function closeness(mind: Mind, other: string, t: number): number {
  const r = mind.relationOf.get(other);
  if (!r) return 0;
  let c = 0.7 * Math.max(0, axisAt(r.liking, t)) + 0.3 * traceAt(r.familiarity, t);
  if (r.ties.length > 0) c = Math.max(c, 0.6);
  return Math.min(1, c);
}

function dislike(mind: Mind, other: string, t: number): number {
  const r = mind.relationOf.get(other);
  return r ? Math.max(0, -axisAt(r.liking, t)) : 0;
}

/** How near a danger feels: to oneself, one's places, the people one is close to, or somewhere out there. */
function nearness(ctx: Context, mind: Mind, atom: Atom, t: number): number {
  let near = ctx.config.distantThreat;
  for (const e of entitiesOf(ctx.schema, atom)) {
    if (e === mind.id) return 1;
    if (mind.state.haunts.includes(e)) near = Math.max(near, 0.8);
    const c = closeness(mind, e, t);
    if (c > 0.05) near = Math.max(near, 0.3 + 0.6 * c);
  }
  return near;
}

const FELT_KEPT = 1024;

/**
 * OCC-lite appraisal of one piece of evidence just taken in, weighed `w` (how sure, and for hearsay how far the
 * teller is believed). Fortunes: good or bad for oneself (joy, distress), for someone close (happy for, pity), for
 * someone disliked (resentment, gloating); a bad thing shown not to be so brings relief. Deeds: one's own (pride,
 * shame), done to oneself (gratitude, anger), to others (admiration, reproach, and anger when it was done to
 * someone close). Danger: fear, by how near it is. One happening is felt once, however many times it is heard.
 */
export function appraise(ctx: Context, mind: Mind, ev: Evidence, w: number, t: number): void {
  const spec = ctx.schema[ev.atom.predicate];
  const ap = spec.appraisal;
  const j = spec.judgement;
  if (!ap && !j) return;
  const mark = `${ev.origin.happening}|${ev.key}`;
  const marks = mind.state.felt;
  if (marks.includes(mark)) return;
  marks.push(mark);
  if (marks.length > FELT_KEPT) marks.splice(0, marks.length - FELT_KEPT);

  const me = mind.id;
  const negated = ev.atom.polarity === false;
  const patient = spec.patient ? String(ev.atom.args[spec.patient]) : undefined;
  const v = clamp(byArgs(ap?.valence, ev.atom), -1, 1);
  if (v !== 0) {
    if (negated) {
      if (v < 0) {
        const c = patient === undefined ? 0.5 : patient === me ? 1 : closeness(mind, patient, t);
        if (c > 0.05) emote(ctx, mind, 'relief', -v * w * c, t, patient === me ? undefined : patient);
      }
    } else if (patient === undefined) emote(ctx, mind, v > 0 ? 'joy' : 'distress', Math.abs(v) * w * 0.5, t);
    else if (patient === me) emote(ctx, mind, v > 0 ? 'joy' : 'distress', Math.abs(v) * w, t);
    else {
      const c = closeness(mind, patient, t);
      const d = dislike(mind, patient, t);
      if (c > 0.05) emote(ctx, mind, v > 0 ? 'happyFor' : 'pity', Math.abs(v) * w * c, t, patient);
      else if (d > 0.2) emote(ctx, mind, v > 0 ? 'resentment' : 'gloating', Math.abs(v) * w * d, t, patient);
    }
  }
  if (j && !negated) {
    const doer = String(ev.atom.args[j.judged]);
    const praise = (j.liking ?? 0) + (j.trust ?? 0) + (j.respect ?? 0);
    const m = Math.min(1, Math.abs(praise)) * w;
    if (doer === me) emote(ctx, mind, praise > 0 ? 'pride' : 'shame', m, t);
    else if (patient === me) emote(ctx, mind, praise > 0 ? 'gratitude' : 'anger', m, t, doer);
    else {
      const c = patient === undefined ? 0.5 : 0.3 + 0.7 * closeness(mind, patient, t);
      emote(ctx, mind, praise > 0 ? 'admiration' : 'reproach', m * c, t, doer);
      if (praise < 0 && patient !== undefined && closeness(mind, patient, t) > 0.5) emote(ctx, mind, 'anger', m * c * 0.7, t, doer);
    }
  }
  const threat = clamp(byArgs(ap?.threat, ev.atom), 0, 1);
  if (threat > 0 && !negated) emote(ctx, mind, 'fear', threat * w * nearness(ctx, mind, ev.atom, t), t);
}

/** A feeling as it reads at a moment. */
export interface Feeling {
  kind: EmotionKind;
  toward?: string;
  intensity: number;
}

/** Mehrabian's eight mood octants, the names ALMA gives them. */
export type MoodLabel = 'exuberant' | 'bored' | 'dependent' | 'disdainful' | 'relaxed' | 'anxious' | 'docile' | 'hostile' | 'neutral';

export interface AffectView {
  mood: PAD;
  label: MoodLabel;
  /** How far from neutral: slightly, moderately, fully (ALMA's three intensities). */
  degree: 'neutral' | 'slightly' | 'moderately' | 'fully';
  /** What they feel now, strongest first. */
  feelings: Feeling[];
}

export function moodLabel(m: PAD): { label: MoodLabel; degree: AffectView['degree'] } {
  const n = Math.sqrt(m.pleasure * m.pleasure + m.arousal * m.arousal + m.dominance * m.dominance);
  if (n < 0.1) return { label: 'neutral', degree: 'neutral' };
  const p = m.pleasure >= 0;
  const a = m.arousal >= 0;
  const d = m.dominance >= 0;
  const label: MoodLabel = p
    ? a
      ? d ? 'exuberant' : 'dependent'
      : d ? 'relaxed' : 'docile'
    : a
      ? d ? 'hostile' : 'anxious'
      : d ? 'disdainful' : 'bored';
  return { label, degree: n < 0.4 ? 'slightly' : n < 0.8 ? 'moderately' : 'fully' };
}

export function affectAt(ctx: Context, mind: Mind, t: number): AffectView {
  const mood = moodAt(mind, t);
  const feelings: Feeling[] = [];
  for (const e of mind.state.emotions) {
    if (!emotionAlive(ctx, e, t)) continue;
    const f: Feeling = { kind: e.kind, intensity: traceAt(e.strength, t) };
    if (e.toward !== undefined) f.toward = e.toward;
    feelings.push(f);
  }
  feelings.sort((a, b) => b.intensity - a.intensity || (a.kind < b.kind ? -1 : a.kind > b.kind ? 1 : (a.toward ?? '') < (b.toward ?? '') ? -1 : 1));
  return { mood, ...moodLabel(mood), feelings };
}

/** The strongest feeling of a kind (toward anyone, or toward `toward`), 0 if none. */
export function feelingOf(view: AffectView, kind: EmotionKind, toward?: string): number {
  let best = 0;
  for (const f of view.feelings) if (f.kind === kind && (toward === undefined || f.toward === toward)) best = Math.max(best, f.intensity);
  return best;
}
