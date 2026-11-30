/**
 * A person's mind as plain data: what they hold as evidence, what they lived through, how they stand with others.
 * Everything here goes into a snapshot as it is, so moving a person between tiers, workers or saves is a copy.
 */
import type { Atom, Schema } from './atoms';
import type { Dispositions, MindConfig } from './config';
import type { Trace } from './fade';
import type { EmotionKind } from './affect';
import type { Traits } from './traits';

/** How a piece of evidence reached its holder. */
export interface Source {
  /** saw or heard it happen (first hand), or was told (by `speaker`). */
  kind: 'saw' | 'heard' | 'told';
  speaker?: string;
}

/**
 * One thing a person holds to be so, and why. Seen things are `confirmed`, told things `reported`
 * (Conversations' certainties). `origin` is the happening it goes back to and who saw it there; `via` is everyone
 * it passed through, the witness first and the holder last, so every piece of knowledge can be traced to a pair of
 * eyes and a chain of meetings (the audit).
 */
export interface Evidence {
  id: string;
  holder: string;
  atom: Atom;
  key: string;
  value: string;
  certainty: 'confirmed' | 'reported';
  source: Source;
  origin: { happening: string; witness: string };
  via: string[];
  /** When the claim is about (when it happened, as the holder has it). */
  aboutTime: number;
  learnedAt: number;
  /** How sure the holder was on learning it, 0..1, before fading and before weighing the teller. */
  confidence: number;
  salience: number;
  strength: Trace;
  /** Whom the holder has passed it to. */
  toldTo: string[];
  /** Proved true or false by the holder's own eyes, and the teller judged for it. */
  settled?: boolean;
}

/** Something a person lived through or saw happen, as they remember it. */
export interface Episode {
  id: string;
  happening: string;
  kind: string;
  roles: Record<string, string>;
  place?: string;
  time: number;
  /** A habit: how many times it happened and the last time. */
  count: number;
  lastTime: number;
  salience: number;
  /** How clearly it was perceived. */
  clarity: number;
  strength: Trace;
}

/** One axis of how a person stands with another: a lasting part and a quick part that cools. */
export interface Axis {
  standing: number;
  heat: Trace;
}

export interface Relation {
  other: string;
  liking: Axis;
  trust: Axis;
  respect: Axis;
  familiarity: Trace;
  /** What they are to each other, in the game's words (kin, spouse, master, neighbour). */
  ties: string[];
  meetings: number;
  lastMet: number | null;
}

/** A feeling about something that just happened, strong at first and fading in minutes to hours. */
export interface Emotion {
  kind: EmotionKind;
  /** Whom it is about (angry at the thief, sorry for the smith), if anyone. */
  toward?: string;
  strength: Trace;
}

/**
 * Mood in PAD space (Mehrabian's pleasure, arousal, dominance; ALMA's layer between emotions and personality),
 * each -1..1, fading back to where this person's traits make it rest.
 */
export interface Mood {
  pleasure: Trace;
  arousal: Trace;
  dominance: Trace;
}

export interface MindState {
  id: string;
  traits: Traits;
  dispositions: Dispositions;
  /** The places that are theirs (home, work): danger there frightens them as if it named them. */
  haunts: string[];
  mood: Mood;
  emotions: Emotion[];
  /** The last id number handed out. */
  next: number;
  /** The time of the last event that changed this mind. */
  time: number;
  evidence: Evidence[];
  episodes: Episode[];
  relations: Relation[];
  /** Happening-claims already judged, so a story heard twice is not held against someone twice. */
  judged: string[];
  /** Happening-claims already felt, so a story heard twice does not frighten twice. */
  felt: string[];
}

/** What every operation on a mind needs: the world's seed and the game's predicates and knobs. */
export interface Context {
  seed: number;
  schema: Schema;
  config: MindConfig;
  /** For mistakes in retelling: what a word may turn into (troll -> ogre, wolf -> wolves). */
  confusables: Record<string, string[]>;
}

/** The fast lookups next to a mind's plain state (rebuilt from it, never saved). */
export class Mind {
  readonly byKey = new Map<string, Evidence[]>();
  readonly relationOf = new Map<string, Relation>();

  constructor(readonly state: MindState) {
    for (const ev of state.evidence) this.index(ev);
    for (const r of state.relations) this.relationOf.set(r.other, r);
  }

  get id(): string {
    return this.state.id;
  }

  nextId(prefix: string): string {
    this.state.next += 1;
    return `${this.state.id}:${prefix}${this.state.next}`;
  }

  index(ev: Evidence): void {
    let list = this.byKey.get(ev.key);
    if (!list) this.byKey.set(ev.key, (list = []));
    list.push(ev);
  }

  unindex(ev: Evidence): void {
    const list = this.byKey.get(ev.key);
    if (!list) return;
    const i = list.indexOf(ev);
    if (i >= 0) list.splice(i, 1);
    if (list.length === 0) this.byKey.delete(ev.key);
  }

  /** Every write goes through here: a mind's events come in time order. */
  stamp(t: number): void {
    if (t < this.state.time) throw new Error(`mind: ${this.state.id} at ${t}, but it already lived to ${this.state.time}`);
    this.state.time = t;
  }
}
