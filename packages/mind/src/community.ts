/**
 * The people of a world and what they know, next to the ground truth they learn it from.
 *
 * The game owns the world. It tells the community what happened (`record`), who perceived it (`witness`: its own
 * senses decide who saw or heard what) and who met and talked (`meet`); the community keeps each person's evidence,
 * memories and relations and answers what they believe. A mind never reads the world: whatever a person knows came
 * through `witness` or from someone who did, and `audit` proves it.
 *
 * Everything is seeded and in closed form in time: the same events give the same minds, however often they are
 * looked at, advanced or saved and restored in between (the follow test).
 */
import type { Atom, AtomQuery, Schema } from './atoms';
import { entitiesOf, validateAtom } from './atoms';
import { type AffectView, type EmotionKind, affectAt, emote, forgetEmotions, newMood } from './affect';
import { DEFAULT_CONFIG, type Dispositions, type MindConfig } from './config';
import { type Expression, expressionOf } from './expression';
import { type Traits, dispositionsFrom, traitsOf } from './traits';
import { converse, tell, type Telling } from './gossip';
import { type Belief, alive, beliefs, forgetEvidence, learn } from './knowledge';
import { type Cue, type Recollection, forgetEpisodes, recall, remember } from './memory';
import { type Acquaintance, type AxisName, type RelationView, acquaint, impress, met, viewRelation } from './relations';
import { type Context, type Evidence, Mind, type MindState } from './state';
import { traceAt } from './fade';
import { type CarriedWord, type CarryOptions, packCarried, takeCarried } from './carry';

/** Something that happened, in the ground truth. */
export interface Happening {
  id: string;
  time: number;
  /** What became so, or was shown to be so. */
  atoms: Atom[];
  /** For memory: what kind of event (a fight, a sale, a wedding) and who was in it in which role. */
  kind?: string;
  roles?: Record<string, string>;
  place?: string;
  /** How much it matters, 0..1; otherwise the most salient of its predicates. */
  salience?: number;
  /**
   * It can still be come upon long after (a notice on a board, a grave): the chronicle keeps it past
   * `chronicleKeep`, so a later `witness` finds it. Others older than that go once nobody holds anything of them.
   */
  lasting?: boolean;
}

/** How one person perceived a happening. The game's senses decide; the community records. */
export interface Perception {
  sense?: 'sight' | 'hearing';
  /** Which of the happening's atoms they took in (indices); all if missing. A sound in the dark: fewer. */
  atoms?: number[];
  /** How clearly, 0..1 (distance, light, noise). Default 1. */
  clarity?: number;
  /** When they perceived it (they may come upon the aftermath later). Default the happening's time. */
  time?: number;
}

export interface Meeting {
  a: string;
  b: string;
  time: number;
  /** How long they talked. 0: they only met (greeted, passed). */
  minutes: number;
  place?: string;
  /** Who stood near enough to overhear. */
  bystanders?: string[];
}

export interface Person {
  id: string;
  /** Who they are underneath (ordinary where not given); `rollTraits` makes seeded ones. */
  traits?: Partial<Traits>;
  /** By hand, over what the traits give. */
  dispositions?: Partial<Dispositions>;
  /** Their places (home, work): danger there frightens them as if it named them. */
  haunts?: string[];
  acquaintances?: Acquaintance[];
}

export interface CommunityOptions {
  seed: number;
  schema: Schema;
  config?: Partial<MindConfig>;
  confusables?: Record<string, string[]>;
}

export interface ChronicleState {
  happenings: { happening: Happening; perceived: { holder: string; time: number; sense: 'sight' | 'hearing' }[] }[];
  meetings: { a: string; b: string; bystanders: string[]; time: number }[];
  /** People who came from another community with what they believed there (`arrive`), and when. */
  arrivals?: { holder: string; from: string; time: number }[];
  /**
   * The log is whole from this time on (`chronicleKeep`): older meetings, and older happenings nobody holds anything
   * of, were let go. None: whole from the start.
   */
  since?: number;
}

/** An emotion the game appraised itself (a blow in a fight, a fine meal, a soaking): traits and mood still scale it. */
export interface Stirring {
  kind: EmotionKind;
  /** 0..1 before traits and mood. */
  intensity: number;
  toward?: string;
}

export interface CommunitySnapshot {
  version: 2;
  time: number;
  minds: MindState[];
  chronicle: ChronicleState;
}

/** The ground truth's log: what happened, who perceived it, who met whom. Kept for perception and the audit. */
export class Chronicle {
  readonly byId = new Map<string, ChronicleState['happenings'][number]>();
  constructor(readonly state: ChronicleState = { happenings: [], meetings: [] }) {
    for (const h of state.happenings) this.byId.set(h.happening.id, h);
  }
}

const clone = <T>(x: T): T => JSON.parse(JSON.stringify(x)) as T;

export class Community {
  readonly ctx: Context;
  readonly minds = new Map<string, Mind>();
  readonly chronicle: Chronicle;

  constructor(opts: CommunityOptions, saved?: CommunitySnapshot) {
    this.ctx = {
      seed: opts.seed >>> 0,
      schema: opts.schema,
      config: { ...DEFAULT_CONFIG, ...opts.config },
      confusables: opts.confusables ?? {},
    };
    for (const atomSpec of Object.values(opts.schema)) {
      for (const r of atomSpec.keyRoles) if (!(r in atomSpec.roles)) throw new Error(`mind: key role "${r}" is not a role`);
    }
    if (saved) {
      const v = saved.version as number;
      if (v !== 1 && v !== 2) throw new Error(`mind: snapshot version ${v}`);
      for (const s of clone(saved.minds)) {
        if (v === 1) {
          // Before traits and feelings: an ordinary person, at rest.
          s.traits = traitsOf();
          s.haunts = [];
          s.mood = newMood(this.ctx, s.traits, s.time);
          s.emotions = [];
          s.felt = [];
        }
        this.minds.set(s.id, new Mind(s));
      }
    }
    this.chronicle = new Chronicle(saved ? clone(saved.chronicle) : undefined);
  }

  private mind(id: string): Mind {
    const m = this.minds.get(id);
    if (!m) throw new Error(`mind: nobody called "${id}"`);
    return m;
  }

  has(id: string): boolean {
    return this.minds.has(id);
  }

  addPerson(p: Person, t = 0): void {
    if (this.minds.has(p.id)) throw new Error(`mind: "${p.id}" is already here`);
    const traits = traitsOf(p.traits);
    const m = new Mind({
      id: p.id,
      traits,
      dispositions: { ...dispositionsFrom(traits), ...p.dispositions },
      haunts: (p.haunts ?? []).slice(),
      mood: newMood(this.ctx, traits, t),
      emotions: [],
      next: 0,
      time: t,
      evidence: [],
      episodes: [],
      relations: [],
      judged: [],
      felt: [],
    });
    this.minds.set(p.id, m);
    for (const a of p.acquaintances ?? []) acquaint(this.ctx, m, a, t);
  }

  acquaint(holder: string, a: Acquaintance, t: number): void {
    const m = this.mind(holder);
    m.stamp(t);
    acquaint(this.ctx, m, a, t);
  }

  /** A happening in the ground truth. Nobody knows of it until they perceive it or are told. */
  record(h: Happening): void {
    if (this.chronicle.byId.has(h.id)) throw new Error(`mind: happening "${h.id}" recorded twice`);
    for (const a of h.atoms) validateAtom(this.ctx.schema, a);
    const entry = { happening: clone(h), perceived: [] };
    this.chronicle.state.happenings.push(entry);
    this.chronicle.byId.set(h.id, entry);
  }

  /** `holder` perceived the happening: they hold its atoms as first-hand evidence and remember the experience. */
  witness(holder: string, happeningId: string, p: Perception = {}): Evidence[] {
    const entry = this.chronicle.byId.get(happeningId);
    if (!entry) throw new Error(`mind: no happening "${happeningId}"`);
    const h = entry.happening;
    const m = this.mind(holder);
    const t = p.time ?? h.time;
    if (t < h.time) throw new Error(`mind: ${holder} perceived "${h.id}" before it happened`);
    const sense = p.sense ?? 'sight';
    const clarity = Math.max(0, Math.min(1, p.clarity ?? 1));
    entry.perceived.push({ holder, time: t, sense });
    const involved = (a: Atom) => entitiesOf(this.ctx.schema, a).includes(holder) || Object.values(h.roles ?? {}).includes(holder);
    const out: Evidence[] = [];
    const picked = p.atoms ?? h.atoms.map((_, i) => i);
    let most = 0;
    for (const i of picked) {
      const atom = h.atoms[i];
      if (!atom) throw new Error(`mind: "${h.id}" has no atom ${i}`);
      const base = h.salience ?? this.ctx.schema[atom.predicate]?.salience ?? 0.3;
      const salience = Math.min(1, base * (involved(atom) ? 1.5 : 1));
      most = Math.max(most, salience);
      out.push(
        learn(
          this.ctx,
          m,
          {
            atom,
            certainty: 'confirmed',
            source: { kind: sense === 'sight' ? 'saw' : 'heard' },
            origin: { happening: h.id, witness: holder },
            via: [holder],
            aboutTime: h.time,
            confidence: clarity * (sense === 'sight' ? 1 : 0.8),
            salience,
          },
          t,
        ),
      );
    }
    if (h.kind) {
      const inIt = Object.values(h.roles ?? {}).includes(holder);
      const base = h.salience ?? (most || 0.3);
      const x = { happening: h.id, kind: h.kind, roles: h.roles ?? {}, time: h.time, salience: Math.min(1, base * (inIt ? 1.5 : 1)), clarity };
      remember(this.ctx, m, h.place !== undefined ? { ...x, place: h.place } : x, t);
    }
    return out;
  }

  /** Two people met (and talked for `minutes`). Returns what was passed on, for the game to show. */
  meet(mt: Meeting): Telling[] {
    if (mt.a === mt.b) throw new Error('mind: one cannot meet oneself');
    const a = this.mind(mt.a);
    const b = this.mind(mt.b);
    a.stamp(mt.time);
    b.stamp(mt.time);
    const near = (mt.bystanders ?? []).filter((id) => id !== mt.a && id !== mt.b).map((id) => this.mind(id));
    for (const m of near) m.stamp(mt.time);
    this.chronicle.state.meetings.push({ a: mt.a, b: mt.b, bystanders: near.map((m) => m.id), time: mt.time });
    met(this.ctx, a, b.id, mt.time);
    met(this.ctx, b, a.id, mt.time);
    if (mt.minutes <= 0) return [];
    return converse(this.ctx, a, b, mt.time, mt.minutes, mt.place, near);
  }

  /**
   * `speaker` tells `listener` one thing they hold (talk run by the game or by Conversations). They must have met
   * at that time (`meet` with minutes 0 records it); the audit checks.
   */
  tell(speaker: string, listener: string, evidenceId: string, t: number, bystanders: string[] = []): Telling | null {
    const s = this.mind(speaker);
    const ev = s.state.evidence.find((e) => e.id === evidenceId);
    if (!ev) return null;
    return tell(this.ctx, s, this.mind(listener), ev, t, bystanders.map((id) => this.mind(id)));
  }

  /**
   * What `holder` takes with them as they leave for another community at t (src/carry.ts): their beliefs worth
   * speaking of, with the happenings they come from. Plain data; `arrive` there gives it to their mind.
   */
  carried(holder: string, t: number, opts: CarryOptions): CarriedWord {
    return packCarried(this.ctx, this.mind(holder), t, (id) => this.chronicle.byId.get(id), opts);
  }

  /**
   * `w.holder`, one of this community too, comes here at t with what they carried (`carried` in the community they
   * left). The happenings it goes back to join this chronicle as the ground truth logged them, and the arrival is
   * logged, so the audit traces every belief they bring. Returns the evidence they took in.
   */
  arrive(w: CarriedWord, t: number): Evidence[] {
    if (t < w.time) throw new Error(`mind: ${w.holder} arrived at ${t}, before leaving at ${w.time}`);
    const m = this.mind(w.holder);
    m.stamp(t);
    for (const p of w.pieces) {
      let entry = this.chronicle.byId.get(p.happening.id);
      if (!entry) {
        for (const a of p.happening.atoms) validateAtom(this.ctx.schema, a);
        entry = { happening: clone(p.happening), perceived: [] };
        this.chronicle.state.happenings.push(entry);
        this.chronicle.byId.set(p.happening.id, entry);
      }
      const witness = p.origin.witness;
      if (!entry.perceived.some((x) => x.holder === witness && x.time <= p.seen.time)) entry.perceived.push({ holder: witness, time: p.seen.time, sense: p.seen.sense });
    }
    (this.chronicle.state.arrivals ??= []).push({ holder: w.holder, from: w.from, time: t });
    return takeCarried(this.ctx, m, w, t);
  }

  /** An impression the game appraised itself (a gift, an insult, a fair price): deltas on liking, trust, respect. */
  impress(holder: string, other: string, deltas: Partial<Record<AxisName, number>>, t: number): void {
    const m = this.mind(holder);
    m.stamp(t);
    impress(this.ctx, m, other, deltas, t);
  }

  /** Something the game appraised itself stirs a feeling in `holder`. Returns how strongly it was felt. */
  feel(holder: string, s: Stirring, t: number): number {
    return emote(this.ctx, this.mind(holder), s.kind, s.intensity, t, s.toward);
  }

  traits(holder: string): Traits {
    return { ...this.mind(holder).state.traits };
  }

  /** Mood and feelings at t. Pure. */
  affect(holder: string, t: number): AffectView {
    return affectAt(this.ctx, this.mind(holder), t);
  }

  /** How it shows at t: bearing, voice and the leanings that weight choices. Pure. */
  expression(holder: string, t: number): Expression {
    const m = this.mind(holder);
    return expressionOf(m.state.traits, affectAt(this.ctx, m, t));
  }

  beliefs(holder: string, q: AtomQuery | undefined, t: number): Belief[] {
    return beliefs(this.ctx, this.mind(holder), q, t);
  }

  /** The strongest belief matching the query, or null: they have no idea. */
  belief(holder: string, q: AtomQuery, t: number): Belief | null {
    let best: Belief | null = null;
    for (const b of this.beliefs(holder, q, t)) if (!best || b.confidence > best.confidence) best = b;
    return best;
  }

  /** The evidence a person still remembers at t. */
  evidence(holder: string, t: number): readonly Evidence[] {
    return this.mind(holder).state.evidence.filter((e) => alive(this.ctx, e, t));
  }

  recall(holder: string, cue: Cue, t: number, n?: number): Recollection[] {
    return recall(this.ctx, this.mind(holder), cue, t, n);
  }

  relation(holder: string, other: string, t: number): RelationView | null {
    const r = this.mind(holder).relationOf.get(other);
    return r ? viewRelation(r, t) : null;
  }

  relations(holder: string, t: number): RelationView[] {
    return this.mind(holder).state.relations.map((r) => viewRelation(r, t));
  }

  /**
   * Let go of what everyone has forgotten by t, and of the chronicle's past beyond `chronicleKeep`. Nothing anyone
   * can read changes; it only frees memory.
   */
  advance(t: number): void {
    for (const m of this.minds.values()) {
      forgetEvidence(this.ctx, m, t);
      forgetEpisodes(this.ctx, m, t);
      forgetEmotions(this.ctx, m, t);
    }
    const kept = this.keptChronicle(t, [...this.minds.values()].map((m) => m.state));
    if (kept === this.chronicle.state) return;
    this.chronicle.state.happenings = kept.happenings;
    this.chronicle.state.meetings = kept.meetings;
    if (kept.arrivals) this.chronicle.state.arrivals = kept.arrivals;
    this.chronicle.state.since = kept.since;
    this.chronicle.byId.clear();
    for (const h of kept.happenings) this.chronicle.byId.set(h.happening.id, h);
  }

  /**
   * The chronicle as kept at t (the same however often it was trimmed before): meetings of the last
   * `chronicleKeep` minutes, and happenings of then or that someone still holds evidence or a memory of. The
   * state itself when nothing goes.
   */
  private keptChronicle(t: number, minds: readonly MindState[]): ChronicleState {
    const c = this.chronicle.state, from = t - this.ctx.config.chronicleKeep;
    if (from <= 0 || !(from > (c.since ?? -Infinity))) return c;
    const held = new Set<string>();
    for (const m of minds) {
      for (const e of m.evidence) held.add(e.origin.happening);
      for (const e of m.episodes) held.add(e.happening);
    }
    return {
      happenings: c.happenings.filter((h) => h.happening.time >= from || h.happening.lasting || held.has(h.happening.id)),
      meetings: c.meetings.filter((m) => m.time >= from),
      ...(c.arrivals ? { arrivals: c.arrivals.filter((a) => a.time >= from) } : {}),
      since: from,
    };
  }

  /**
   * Everything, as plain data, as it reads at t: what is forgotten by then is left out, so two communities that
   * lived the same events give the same snapshot however they were stepped. `share`: the snapshot shares its
   * records with the living minds (no copy, much quicker for a large town), so it must be used up (written, packed)
   * before the community moves on.
   */
  snapshot(t: number, opts: { share?: boolean } = {}): CommunitySnapshot {
    const f = this.ctx.config.forgetBelow;
    const minds = [...this.minds.values()].map((m) => {
      const s = opts.share ? { ...m.state } : clone(m.state);
      s.evidence = s.evidence.filter((e) => traceAt(e.strength, t) >= f);
      s.episodes = s.episodes.filter((e) => traceAt(e.strength, t) >= f);
      s.emotions = s.emotions.filter((e) => traceAt(e.strength, t) >= this.ctx.config.emotionBelow);
      return s;
    });
    const chronicle = this.keptChronicle(t, minds);
    return { version: 2, time: t, minds, chronicle: opts.share ? { ...chronicle } : clone(chronicle) };
  }
}
