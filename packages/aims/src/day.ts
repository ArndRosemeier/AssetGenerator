/**
 * The day: a person's habits as preferences over the hours, not a timetable.
 *
 * Old towns ran on timetables (Ultima's eight slots a day), and a timetable cannot bend: a man due at the inn at
 * eight goes there hungry, in a storm, with his daughter missing. Here a habit is one more consideration on an
 * activity: how much this person likes doing it at this hour, a curve over the day. The smith's work curve is high
 * from seven to noon and one to six, and low but not nothing outside; his hunger, the weather and the walk weigh in
 * on the same terms. So on most days he keeps his hours, and on some he works late because the duty is pressing, or
 * eats early because he is starving, and the day bends.
 */
import { deriveSeed, hashToFloat } from '@futuremagic/core';
import { type Curve, curveAt } from './curves';
import type { Consideration } from './utility';

export const MINUTES_PER_DAY = 1440;

/** The hour of the day, 0..24, at game minute t. */
export function hourOf(t: number): number {
  const m = t - Math.floor(t / MINUTES_PER_DAY) * MINUTES_PER_DAY;
  return m / 60;
}

/** The day number at game minute t (0 the first day). */
export function dayOf(t: number): number {
  return Math.floor(t / MINUTES_PER_DAY);
}

/** A habit: how much a person likes doing something at each hour, [hour, 0..1] points round the clock. */
export interface Habit {
  hours: readonly (readonly [number, number])[];
  /** Days it is kept less (a day of rest): `day => boolean`, and how much it counts on them (default 0.1). */
  off?: (day: number) => boolean;
  offValue?: number;
}

/** A person's habits by activity id (`work`, `eat`, `sleep`, `inn`). */
export type Habits = Readonly<Record<string, Habit>>;

/** The habit as a consideration: its hour curve, round the clock. */
export function habit(h: Habit, name = 'habit'): Consideration {
  const curve: Curve = { kind: 'points', points: h.hours, wrap: 24 };
  if (!h.off) return { name, input: (s) => s.hour, curve };
  const off = h.off;
  const offValue = h.offValue ?? 0.1;
  // On a day off the habit reads `offValue`; otherwise the hour curve. The input is then the habit's own value.
  return { name, input: (s) => (off(s.day) ? Math.min(offValue, curveAt(curve, s.hour)) : curveAt(curve, s.hour)), curve: { kind: 'linear' } };
}

/**
 * Habits shifted for one person: every hour of every habit moved by the same seeded offset of up to `minutes`
 * either way, so a smith in the next street rises a quarter of an hour earlier and they do not walk in step.
 */
export function habitsFor(base: Habits, seed: number, id: string, minutes = 30): Record<string, Habit> {
  const shift = (2 * hashToFloat(deriveSeed(seed, 'habits', id)) - 1) * (minutes / 60);
  const out: Record<string, Habit> = {};
  for (const k of Object.keys(base).sort()) {
    const h = base[k];
    const hours = h.hours.map(([x, y]) => [x + shift, y] as const);
    // Keep the points in order round the clock.
    const wrapped = hours.map(([x, y]) => [x - Math.floor(x / 24) * 24, y] as const).sort((a, b) => a[0] - b[0]);
    out[k] = { ...h, hours: wrapped };
  }
  return out;
}
