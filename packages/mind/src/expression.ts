/**
 * What traits and feelings look like from outside: the body's bearing, the voice, and leanings that weight a
 * person's choices. This is where the plan's 30-second test is met: every trait and every strong feeling moves
 * something here that a player can see or hear, and `test/traits.test.ts` checks that each trait does.
 *
 * Engine-neutral numbers, no animation in it: a body system reads `bearing` (walk speed, posture, gestures, where
 * the eyes go, how close they stand), a voice or bark system reads `voice` and the mood label, and the utility
 * scoring of needs and goals multiplies its considerations by `leanings` (flee sooner, greet first, keep at work).
 * Pure: the same traits and feelings give the same expression.
 */
import { clamp, saturate } from '@futuremagic/core';
import { type AffectView, feelingOf } from './affect';
import type { Traits } from './traits';

export interface Bearing {
  /** Walking speed, times ordinary (0.6..1.5): brisk when stirred up or hurrying away, dragging when low. */
  pace: number;
  /** 0 slumped, head down; 1 upright, chin up. 0.5 ordinary. */
  upright: number;
  /** How big and how often the hands move, 0..1. */
  gesture: number;
  /** Shifting weight, touching face and clothes, small restless moves, 0..1. */
  fidget: number;
  /** How often the eyes go to people passing and to anything new, 0..1. */
  glance: number;
  /** How long they hold someone's eyes, 0..1. */
  eyeContact: number;
  /** How far they stand from someone they talk to, times ordinary (0.6..1.6). */
  distance: number;
  /** The face: -1 grim or tearful, 0 at rest, 1 smiling. */
  smile: number;
}

export interface Voice {
  /** Higher (afraid, excited) or lower than their ordinary pitch, -1..1. */
  pitch: number;
  /** Speech rate, times ordinary (0.7..1.4). */
  rate: number;
  /** 0 mutter, 1 loud. 0.5 ordinary. */
  loudness: number;
}

/** Multipliers on utility considerations, 1 ordinary. */
export interface Leanings {
  /** Weight on danger: flee sooner, keep to the road, bar the door. */
  caution: number;
  /** Weight on company: greet first, join a talk, go to the inn. */
  sociability: number;
  /** Weight on work and duty over a break. */
  diligence: number;
  /** Weight on the new: look into a noise, take another road, ask a stranger. */
  curiosity: number;
  /** Weight on others' good: help, give, a fair price, forgive. */
  kindness: number;
  /** Weight on standing one's ground when wronged or in a quarrel, against backing off. */
  boldness: number;
}

export interface Expression {
  bearing: Bearing;
  voice: Voice;
  leanings: Leanings;
}

/** How a person with these traits, feeling this, shows it. */
export function expressionOf(traits: Traits, affect: AffectView): Expression {
  const o = traits.openness - 0.5;
  const c = traits.conscientiousness - 0.5;
  const e = traits.extraversion - 0.5;
  const a = traits.agreeableness - 0.5;
  const n = traits.neuroticism - 0.5;
  const { pleasure: p, arousal: ar, dominance: d } = affect.mood;
  const f = (k: Parameters<typeof feelingOf>[1]) => feelingOf(affect, k);
  const fear = f('fear');
  const anger = f('anger');
  const shame = f('shame');
  const sorrow = Math.max(f('distress'), f('pity'));
  const warmth = Math.max(f('joy'), f('happyFor'), f('gratitude'), f('pride'));
  return {
    bearing: {
      pace: clamp(1 + 0.25 * ar + 0.2 * e + 0.15 * c + 0.3 * fear - 0.15 * sorrow, 0.6, 1.5),
      upright: saturate(0.5 + 0.3 * d + 0.15 * p + 0.2 * e - 0.3 * shame - 0.2 * sorrow + 0.15 * f('pride')),
      gesture: saturate(0.4 + 0.8 * e + 0.3 * ar + 0.3 * anger),
      fidget: saturate(0.2 + 0.6 * n - 0.4 * c + 0.3 * Math.max(0, ar) + 0.4 * fear),
      glance: saturate(0.4 + 0.5 * o + 0.4 * e + 0.5 * fear),
      eyeContact: saturate(0.5 + 0.3 * d + 0.4 * e - 0.4 * shame - 0.3 * fear + 0.2 * anger),
      distance: clamp(1 - 0.5 * e + 0.4 * fear - 0.15 * p, 0.6, 1.6),
      smile: clamp(p + 0.4 * warmth - 0.5 * sorrow - 0.4 * anger - 0.2 * fear, -1, 1),
    },
    voice: {
      pitch: clamp(0.3 * ar + 0.4 * fear - 0.2 * d, -1, 1),
      rate: clamp(1 + 0.2 * ar + 0.3 * e + 0.15 * fear, 0.7, 1.4),
      loudness: saturate(0.5 + 0.3 * d + 0.4 * e + 0.3 * anger - 0.3 * fear - 0.2 * shame),
    },
    leanings: {
      caution: clamp(1 + 1.2 * n + 1.5 * fear - 0.4 * d, 0.3, 2.5),
      sociability: clamp(1 + 1.4 * e + 0.4 * p - 0.4 * shame - 0.3 * sorrow, 0.3, 2),
      diligence: clamp(1 + 1.4 * c - 0.3 * Math.max(0, -p), 0.3, 2),
      curiosity: clamp(1 + 1.4 * o - 0.8 * fear, 0.3, 2),
      kindness: clamp(1 + 1.2 * a + 0.3 * p - 0.5 * anger + 0.3 * f('gratitude'), 0.3, 2),
      boldness: clamp(1 - 0.9 * a + 0.3 * e + 0.4 * d + 0.8 * anger - 0.8 * fear, 0.3, 2.5),
    },
  };
}
