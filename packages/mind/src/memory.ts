/**
 * Memory of what a person lived through: episodes, after the Generative Agents memory stream without its language
 * model. Each episode is a happening as this person saw it (what kind, who in which role, where, how clearly), with
 * a strength that fades on a seeded clock; salient ones fade slowly, and recalling one makes it strong again.
 * Small things that repeat (buying bread from the same baker) merge into one habit with a count. Recall scores
 * strength, salience and how well an episode fits the cue. A person holds `episodeCapacity` episodes; past that
 * the weakest goes.
 */
import { halfLifeFor } from './knowledge';
import { rehearse, trace, traceAt } from './fade';
import type { Context, Episode, Mind } from './state';

export interface Experience {
  happening: string;
  kind: string;
  roles: Record<string, string>;
  place?: string;
  time: number;
  salience: number;
  clarity: number;
}

/** What to recall by: any of a kind, the people in it, a place. */
export interface Cue {
  kind?: string;
  entities?: string[];
  place?: string;
}

export interface Recollection {
  episode: Episode;
  /** Its strength at the time asked, 0..1. */
  strength: number;
  score: number;
}

function sameRoles(a: Record<string, string>, b: Record<string, string>): boolean {
  const ka = Object.keys(a);
  if (ka.length !== Object.keys(b).length) return false;
  for (const k of ka) if (a[k] !== b[k]) return false;
  return true;
}

function episodeAlive(ctx: Context, e: Episode, t: number): boolean {
  return traceAt(e.strength, t) >= ctx.config.forgetBelow;
}

export function remember(ctx: Context, mind: Mind, x: Experience, t: number): Episode {
  mind.stamp(t);
  const list = mind.state.episodes;
  if (x.salience < ctx.config.habitualBelow) {
    const habit = list.find(
      (e) => e.kind === x.kind && e.place === x.place && e.salience < ctx.config.habitualBelow && sameRoles(e.roles, x.roles) && episodeAlive(ctx, e, t),
    );
    if (habit) {
      habit.count += 1;
      habit.lastTime = x.time;
      habit.clarity = Math.max(habit.clarity, x.clarity);
      rehearse(habit.strength, t, 0.5, ctx.config.spacing, ctx.config.maxHalfLife);
      return habit;
    }
  }
  const id = mind.nextId('m');
  const hl = halfLifeFor(ctx, ctx.config.episodeHalfLife, mind.id, id, x.salience, mind.state.dispositions.retention);
  const ep: Episode = {
    id,
    happening: x.happening,
    kind: x.kind,
    roles: { ...x.roles },
    time: x.time,
    count: 1,
    lastTime: x.time,
    salience: x.salience,
    clarity: x.clarity,
    strength: trace(t, 1, hl),
  };
  if (x.place !== undefined) ep.place = x.place;
  forgetEpisodes(ctx, mind, t);
  if (list.length >= ctx.config.episodeCapacity) {
    let worst = 0;
    let worstScore = Infinity;
    for (let i = 0; i < list.length; i++) {
      const s = traceAt(list[i].strength, t) * (0.25 + list[i].salience);
      if (s < worstScore) (worstScore = s), (worst = i);
    }
    list.splice(worst, 1);
  }
  list.push(ep);
  return ep;
}

/** Remove what can no longer be recalled. Changes nothing a reader can see. */
export function forgetEpisodes(ctx: Context, mind: Mind, t: number): void {
  const list = mind.state.episodes;
  let w = 0;
  for (const e of list) if (episodeAlive(ctx, e, t)) list[w++] = e;
  list.length = w;
}

/** The `n` episodes that come to mind for a cue at t, best first. Pure: recalling for real is `rehearseEpisode`. */
export function recall(ctx: Context, mind: Mind, cue: Cue, t: number, n = 5): Recollection[] {
  const out: Recollection[] = [];
  for (const e of mind.state.episodes) {
    const strength = traceAt(e.strength, t);
    if (strength < ctx.config.forgetBelow) continue;
    let fit = 0;
    if (cue.kind !== undefined) fit += e.kind === cue.kind ? 1 : 0;
    if (cue.place !== undefined) fit += e.place === cue.place ? 0.5 : 0;
    if (cue.entities) {
      const names = Object.values(e.roles);
      for (const id of cue.entities) if (names.includes(id)) fit += 1;
    }
    const asked = (cue.kind !== undefined ? 1 : 0) + (cue.place !== undefined ? 1 : 0) + (cue.entities?.length ?? 0);
    if (asked > 0 && fit === 0) continue;
    out.push({ episode: e, strength, score: strength * (0.25 + e.salience) * (1 + fit) });
  }
  out.sort((a, b) => b.score - a.score || (a.episode.id < b.episode.id ? -1 : 1));
  return out.slice(0, n);
}

export function rehearseEpisode(ctx: Context, e: Episode, t: number, gain = 0.4): void {
  rehearse(e.strength, t, gain, ctx.config.spacing, ctx.config.maxHalfLife);
}
