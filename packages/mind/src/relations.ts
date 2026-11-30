/**
 * How a person stands with each other person: liking, trust and respect (each -1..1), and familiarity (0..1).
 *
 * After Prom Week's multi-axis relations, with time in it: every impression has a quick part that cools over hours
 * (anger after a slight) and a lasting part that stays (a grudge). Familiarity grows with each meeting and fades
 * over weeks, down to a floor for those one is tied to (kin are never strangers). The player is a person here like
 * any other.
 */
import { clamp } from '@futuremagic/core';
import { trace, traceAt, touch } from './fade';
import type { Axis, Context, Mind, Relation } from './state';

export type AxisName = 'liking' | 'trust' | 'respect';
export const AXES: readonly AxisName[] = ['liking', 'trust', 'respect'];

/** What a relation reads as at a moment. */
export interface RelationView {
  other: string;
  liking: number;
  trust: number;
  respect: number;
  familiarity: number;
  ties: string[];
  meetings: number;
  lastMet: number | null;
}

/** A known person to start from: a tie, and where the relation stands at the start. */
export interface Acquaintance {
  other: string;
  ties?: string[];
  liking?: number;
  trust?: number;
  respect?: number;
  /** 0..1; it never fades below this (kin, a spouse, a master). */
  familiarity?: number;
}

function axis(ctx: Context, at: number, standing: number): Axis {
  return { standing: clamp(standing, -1, 1), heat: trace(at, 0, ctx.config.heatHalfLife) };
}

export function axisAt(a: Axis, t: number): number {
  return clamp(a.standing + traceAt(a.heat, t), -1, 1);
}

/** The relation to `other`, made (as to a stranger) if there is none yet. */
export function relationTo(ctx: Context, mind: Mind, other: string, t: number): Relation {
  let r = mind.relationOf.get(other);
  if (!r) {
    r = {
      other,
      liking: axis(ctx, t, 0),
      trust: axis(ctx, t, ctx.config.strangerTrust),
      respect: axis(ctx, t, 0),
      familiarity: trace(t, 0, ctx.config.familiarityHalfLife),
      ties: [],
      meetings: 0,
      lastMet: null,
    };
    mind.relationOf.set(other, r);
    mind.state.relations.push(r);
  }
  return r;
}

export function acquaint(ctx: Context, mind: Mind, a: Acquaintance, t: number): void {
  const r = relationTo(ctx, mind, a.other, t);
  for (const tie of a.ties ?? []) if (!r.ties.includes(tie)) r.ties.push(tie);
  if (a.liking !== undefined) r.liking.standing = clamp(a.liking, -1, 1);
  if (a.trust !== undefined) r.trust.standing = clamp(a.trust, -1, 1);
  if (a.respect !== undefined) r.respect.standing = clamp(a.respect, -1, 1);
  if (a.familiarity !== undefined) {
    const f = clamp(a.familiarity, 0, 1);
    r.familiarity = trace(t, Math.max(f, traceAt(r.familiarity, t)), ctx.config.familiarityHalfLife, f);
  }
}

export function viewRelation(r: Relation, t: number): RelationView {
  return {
    other: r.other,
    liking: axisAt(r.liking, t),
    trust: axisAt(r.trust, t),
    respect: axisAt(r.respect, t),
    familiarity: traceAt(r.familiarity, t),
    ties: r.ties.slice(),
    meetings: r.meetings,
    lastMet: r.lastMet,
  };
}

/** One axis toward `other` at t, without making a relation (a stranger reads as the stranger defaults). */
export function feeling(ctx: Context, mind: Mind, other: string, name: AxisName, t: number): number {
  const r = mind.relationOf.get(other);
  if (r) return axisAt(r[name], t);
  return name === 'trust' ? ctx.config.strangerTrust : 0;
}

export function familiarity(mind: Mind, other: string, t: number): number {
  const r = mind.relationOf.get(other);
  return r ? traceAt(r.familiarity, t) : 0;
}

/**
 * An impression: deltas on the axes. `lasting` of each stays (default from the config); the rest is heat that
 * cools.
 */
export function impress(
  ctx: Context,
  mind: Mind,
  other: string,
  deltas: Partial<Record<AxisName, number>>,
  t: number,
  lasting = ctx.config.lasting,
): void {
  if (other === mind.id) return;
  const r = relationTo(ctx, mind, other, t);
  for (const name of AXES) {
    const d = deltas[name];
    if (!d) continue;
    const a = r[name];
    a.standing = clamp(a.standing + d * lasting, -1, 1);
    a.heat.value = traceAt(a.heat, t) + d * (1 - lasting);
    a.heat.at = Math.max(a.heat.at, t);
  }
}

/** They met: each knows the other a little better. */
export function met(ctx: Context, mind: Mind, other: string, t: number): void {
  const r = relationTo(ctx, mind, other, t);
  touch(r.familiarity, t, ctx.config.familiarityGain, 1);
  r.meetings += 1;
  r.lastMet = t;
}

/**
 * How far a person believes what `speaker` tells them, 0..1: their credulity sets how far a stranger is believed,
 * trust earned (or lost) moves it up (or down).
 */
export function credence(ctx: Context, mind: Mind, speaker: string, t: number): number {
  const base = 0.2 + 0.5 * mind.state.dispositions.credulity;
  const tr = feeling(ctx, mind, speaker, 'trust', t);
  return tr >= 0 ? base + (1 - base) * tr : base * (1 + tr);
}
