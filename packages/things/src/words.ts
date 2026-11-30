/**
 * How people name things in talk, from the same description that places them.
 *
 * `describe` says which thing is meant so a listener can pick it out, and no more: the noun, then only those words
 * that rule out something else the listener could mean, in a fixed order of preference (Dale and Reiter's
 * incremental algorithm for referring expressions): its state (the cold forge), its lasting look (the oak chest),
 * size among its like (the big kettle), whose it is (Brannoc's hammer), what it stands on (the mug on the bar),
 * what it is by (the stool by the hearth), the room it is in. `resolve` goes the other way, from what someone
 * said to the things it can mean, best first. The words themselves come from the game's kinds; the package only
 * combines them, so it knows no language beyond a few English prepositions and articles.
 */
import type { Kind } from './kinds';
import type { Thing, Things } from './things';

export interface Naming {
  /** A person's or group's name for a possessive (`Brannoc`), or undefined when the speaker would not use one. */
  names?: (owner: string) => string | undefined;
  /** The things the listener could mean. Default: every thing in the target's area (for `resolve`: every thing). */
  among?: readonly string[];
  /** How many relations deep a description may go (the mug on the table by the hearth: 2). Default 2. */
  depth?: number;
}

export type Relation = 'on' | 'by' | 'in';

export interface Description {
  text: string;
  /** Picks out exactly this thing among those the listener could mean. */
  unique: boolean;
  noun: string;
  adjectives: string[];
  owner?: string;
  relations: { relation: Relation; to: string; text: string }[];
}

/** How close (m, edge to edge) a thing must be to another to be "by" it. */
export const BY = 1.0;

/** The words that always or now hold for a thing: state words first, then its lasting adjectives. */
export function adjectivesOf(things: Things, t: Thing): string[] {
  const w = things.kindOf(t).words;
  if (!w) return [];
  const out: string[] = [];
  for (const key of Object.keys(w.states ?? {}).sort()) {
    const word = w.states![key][String(t.state[key])];
    if (word) out.push(word);
  }
  for (const a of w.adjectives ?? []) if (!out.includes(a)) out.push(a);
  return out;
}

/** Every noun that names a kind, singular and plural. */
export function nounsOf(kind: Kind): string[] {
  const w = kind.words;
  if (!w) return [];
  const sing = [w.noun, ...(w.also ?? [])];
  return [...sing, ...(w.plural ? [w.plural] : []), ...sing.slice(w.plural ? 1 : 0).map((n) => `${n}s`)];
}

function namedBy(things: Things, t: Thing, noun: string): boolean {
  const w = things.kindOf(t).words;
  return !!w && (w.noun === noun || (w.also ?? []).includes(noun));
}

function isBy(things: Things, a: Thing, b: Thing): boolean {
  return a.id !== b.id && a.on !== b.id && b.on !== a.id && things.distance(a, b) <= BY;
}

/** The thing that best stands for where `t` is: the nearest solid thing on the floor within BY, not what carries it. */
function landmarkOf(things: Things, t: Thing): Thing | null {
  let best: Thing | null = null;
  let bd = Infinity;
  const pool = things.find({ near: { x: t.x, z: t.z, r: BY + 3 } });
  for (const o of pool) {
    const k = things.kindOf(o);
    if (!k.solid || o.on !== undefined || o.id === t.id || things.carries(o.id, t.id) || o.area !== t.area || !k.words) continue;
    if (t.on !== undefined && things.get(t.on).kind === o.kind) continue;
    const d = things.distance(t.on !== undefined ? things.get(t.on) : t, o);
    if (d <= BY && d < bd) [bd, best] = [d, o];
  }
  return best;
}

/** Describe a thing so a listener can pick it out from `among`. */
export function describe(things: Things, id: string, naming: Naming = {}): Description {
  const t = things.get(id);
  const kind = things.kindOf(t);
  if (!kind.words) throw new Error(`things: kind "${kind.id}" has no words`);
  const depth = naming.depth ?? 2;
  const among = (naming.among ?? things.find(t.area !== undefined ? { area: t.area } : {}).map((o) => o.id)).filter((o) => things.has(o)).map((o) => things.get(o));
  const noun = kind.words.noun;
  let rest = among.filter((o) => o.id !== id && namedBy(things, o, noun));

  const adjectives: string[] = [];
  const own = adjectivesOf(things, t);
  for (const a of own) {
    const left = rest.filter((o) => adjectivesOf(things, o).includes(a));
    if (left.length < rest.length) {
      adjectives.push(a);
      rest = left;
    }
  }
  let size: string | undefined;
  if (rest.length) {
    const vol = (o: Thing) => {
      const s = things.kindOf(o).size!;
      return s.w * s.d * s.h;
    };
    const v = vol(t);
    if (rest.every((o) => v >= vol(o) * 1.25)) size = 'big';
    else if (rest.every((o) => v * 1.25 <= vol(o))) size = 'small';
    if (size) rest = [];
  }
  let owner: string | undefined;
  const ownerName = t.owner !== undefined ? naming.names?.(t.owner) : undefined;
  if (rest.length && ownerName) {
    const left = rest.filter((o) => o.owner === t.owner);
    if (left.length < rest.length) {
      owner = ownerName;
      rest = left;
    }
  }
  const relations: Description['relations'] = [];
  const relate = (relation: Relation, to: Thing, holds: (o: Thing, l: Thing) => boolean) => {
    if (!rest.length || depth <= 0) return;
    const d = describe(things, to.id, { ...naming, among: undefined, depth: depth - 1 });
    const fits = (l: Thing) => (d.unique ? l.id === to.id : namedBy(things, l, things.kindOf(to).words!.noun));
    const left = rest.filter((o) => things.find(o.area !== undefined ? { area: o.area } : {}).some((l) => fits(l) && holds(o, l)));
    if (left.length < rest.length) {
      relations.push({ relation, to: to.id, text: `${relation} ${d.text}` });
      rest = left;
    }
  };
  if (t.on !== undefined) relate('on', things.get(t.on), (o, l) => o.on === l.id);
  const mark = landmarkOf(things, t);
  if (mark) relate('by', mark, (o, l) => isBy(things, o.on !== undefined ? things.get(o.on) : o, l) || isBy(things, o, l));
  if (rest.length && t.area !== undefined) {
    const area = things.area(t.area);
    const left = rest.filter((o) => o.area === t.area);
    if (area.noun && left.length < rest.length) {
      relations.push({ relation: 'in', to: area.id, text: `in the ${area.noun}` });
      rest = left;
    }
  }
  const unique = rest.length === 0;
  const det = owner ? `${owner}'s` : unique ? 'the' : 'a';
  const words = [det, ...(size ? [size] : []), ...adjectives, noun, ...relations.map((r) => r.text)];
  return { text: words.join(' '), unique, noun, adjectives: size ? [size, ...adjectives] : adjectives, ...(owner ? { owner } : {}), relations };
}

export interface Resolved {
  thing: string;
  /** How many of the words said it matches. */
  score: number;
}

const PREPOSITIONS: Record<string, Relation> = { on: 'on', upon: 'on', atop: 'on', by: 'by', near: 'by', beside: 'by', at: 'by', in: 'in', inside: 'in' };
const IGNORED = new Set(['the', 'a', 'an', 'that', 'this', 'one', 'there', 'over', 'of', 'to', 'next']);

/** The things a phrase can mean (`Brannoc's hammer`, `the mug on the bar`), best first; empty when no noun fits. */
export function resolve(things: Things, phrase: string, naming: Naming = {}): Resolved[] {
  const pool = (naming.among ?? things.find().map((t) => t.id)).filter((id) => things.has(id)).map((id) => things.get(id));
  const tokens = phrase
    .toLowerCase()
    .replace(/[^a-z0-9'\s-]/g, ' ')
    .replace(/\bnext to\b/g, 'by')
    .split(/\s+/)
    .filter((w) => w && !IGNORED.has(w));
  const segments: { relation?: Relation; words: string[] }[] = [{ words: [] }];
  for (const w of tokens) {
    if (w in PREPOSITIONS) segments.push({ relation: PREPOSITIONS[w], words: [] });
    else segments[segments.length - 1].words.push(w);
  }
  return match(things, segments, pool, naming);
}

function match(things: Things, segments: { relation?: Relation; words: string[] }[], pool: Thing[], naming: Naming): Resolved[] {
  const [head, ...tail] = segments;
  let nounAt = -1;
  for (let i = head.words.length - 1; i >= 0 && nounAt < 0; i--) if (pool.some((t) => nounsOf(things.kindOf(t)).includes(head.words[i]))) nounAt = i;
  if (nounAt < 0) return [];
  const noun = head.words[nounAt];
  let found = pool.filter((t) => nounsOf(things.kindOf(t)).includes(noun)).map((t) => ({ t, score: 1 }));
  for (const w of head.words.filter((_, i) => i !== nounAt)) {
    const hit = (t: Thing) => wordFits(things, t, w, found.map((f) => f.t), naming);
    if (found.some((f) => hit(f.t))) found = found.filter((f) => hit(f.t)).map((f) => ({ t: f.t, score: f.score + 1 }));
  }
  if (tail.length && tail[0].relation) {
    const rel = tail[0].relation;
    if (rel === 'in') {
      const words = tail[0].words;
      const kept = found.filter((f) => f.t.area !== undefined && words.includes(things.area(f.t.area).noun ?? ''));
      if (kept.length) found = kept.map((f) => ({ t: f.t, score: f.score + 1 }));
    } else {
      const marks = match(things, tail, things.find(), { ...naming, among: undefined });
      const top = marks.length ? marks[0].score : 0;
      const ls = marks.filter((m) => m.score === top).map((m) => things.get(m.thing));
      const holds = (o: Thing, l: Thing) => (rel === 'on' ? o.on === l.id : isBy(things, o, l) || (o.on !== undefined && isBy(things, things.get(o.on), l)));
      const kept = found.filter((f) => ls.some((l) => holds(f.t, l)));
      if (kept.length) found = kept.map((f) => ({ t: f.t, score: f.score + top }));
    }
  }
  return found
    .map((f) => ({ thing: f.t.id, score: f.score }))
    .sort((a, b) => b.score - a.score || (a.thing < b.thing ? -1 : a.thing > b.thing ? 1 : 0));
}

function wordFits(things: Things, t: Thing, w: string, peers: Thing[], naming: Naming): boolean {
  if (adjectivesOf(things, t).includes(w)) return true;
  if (w.endsWith("'s") && t.owner !== undefined) return naming.names?.(t.owner)?.toLowerCase() === w.slice(0, -2);
  if (w === 'big' || w === 'small' || w === 'large' || w === 'little') {
    const vol = (o: Thing) => {
      const s = things.kindOf(o).size!;
      return s.w * s.d * s.h;
    };
    const vs = peers.map(vol);
    const v = vol(t);
    return w === 'big' || w === 'large' ? v === Math.max(...vs) : v === Math.min(...vs);
  }
  return false;
}
