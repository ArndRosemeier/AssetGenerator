/**
 * A person's aims carried out over time: what they do, where, why, and what interrupts them.
 *
 * Three layers, as in the games that make towns feel lived in (Gothic's day that any higher state pre-empts, The
 * Sims' needs and smart objects, Guerrilla's HTN plans):
 *
 *  - the day: activities at places the world offers (`World.opportunities`), chosen by utility over needs, habits,
 *    the walk, the weather, leanings and inertia (`utility.ts`, `day.ts`);
 *  - aims: bigger things (fetch ore from the next village, go after a taken daughter) chosen on the same terms and
 *    carried out as HTN plans over the person's beliefs, replanned when a step fails (`htn.ts`);
 *  - reactions: what happens to them (rain, a fight nearby, a greeting, news) pre-empts what they are doing by
 *    priority, with a response chosen by utility too (shelter, watch, flee, greet, think again); when it passes they
 *    take up what they were doing, or choose afresh if it no longer makes sense.
 *
 * Determinism is the contract (Adventron's follow test). A person changes only at events, each at its own time: an
 * arrival, the end of an activity, a reaction, a reaction passing, a decision. `advance(to)` processes the events up
 * to `to` in time order; reading (`now`, `explain`, `need`) never changes anything. So a person advanced every frame,
 * once an hour, or saved and restored on the way ends byte for byte the same. Everything outside comes from the game
 * (`World`), asked at event times only: walks (the body may be absent), opportunities, beliefs, weather, leanings.
 * Random draws are seeded by who, what and when, never by call order.
 */
import { type Habits, dayOf, habit, hourOf } from './day';
import { type Domain, type Step, type TaskCall, plan, stillHolds } from './htn';
import { type NeedSpec, type NeedState, needAt, ratesFor, retouch, setNeed } from './needs';
import {
  type Beliefs, type Concern, type Consideration, type Opportunity, type Scored, type Situation, type Value, type Weighing,
  byScore, considerAll, leaningsFactor, pick, urgencyOf, variation,
} from './utility';

/** Something a person may do on an ordinary day, wherever the world offers it. */
export interface ActivitySpec extends Weighing {
  id: string;
  considerations: readonly Consideration[];
  /** What it takes to interrupt it: reactions of a higher priority do. Default 0. */
  priority?: number;
  /** Inertia for it alone, overriding the person's. */
  inertia?: number;
}

/** A bigger aim, carried out as a plan. */
export interface AimSpec extends Weighing {
  id: string;
  /** The domain's task that carries it out. */
  task: TaskCall;
  considerations: readonly Consideration[];
  /**
   * The considerations while it is under way, in place of `considerations` (default the same). Setting out for ore
   * wants an early hour; coming back with it does not.
   */
  going?: readonly Consideration[];
  /** What achieving it relieves (`safety: 1` when she is home). */
  relieves?: Readonly<Record<string, number>>;
  /** Default 1: a greeting does not stop a man on his way to fetch ore; rain may, if its priority is higher. */
  priority?: number;
  /** Inertia while carrying it out: a plan once begun is kept unless something is clearly better. Default 0.6. */
  commitment?: number;
  /** Minutes before trying it again after it could not be planned or was given up. Default 240. */
  retry?: number;
  /** How many times it is replanned after failed steps before it is given up. Default 3. */
  replans?: number;
}

/**
 * A goal a kind of concern may give rise to: one way of coping with it (go after her, ask for help, stand by a
 * friend). Weighed like an aim, once for each concern of its kind the person has (`World.concerns`), with the concern
 * in the situation (`inputs.concern`), so the same trouble moves different natures to different goals and the same
 * nature differently as the trouble grows or eases. Formed and dropped as their beliefs change: nothing is scripted
 * per person. Its plan is `task` with the concern's args (and `concern`: its key).
 */
export interface GoalSpec extends Omit<AimSpec, 'task'> {
  /** The kind of concern it answers. */
  on: string;
  /** The domain's task that carries it out, called with the concern's args. */
  task: string;
}

/** One way to respond to a happening. Without `activity` and `reconsider` it is carrying on as before. */
export interface ResponseSpec extends Weighing {
  id: string;
  /** What to do: the world's opportunities for this activity, or with `here` on the spot. */
  activity?: string;
  /** Where the person stands, no walk (stop and watch, a nod and a word). */
  here?: boolean;
  /** How long; missing, while the happening lasts. */
  minutes?: number;
  /** Stop and choose afresh (news that changes things). */
  reconsider?: boolean;
  considerations: readonly Consideration[];
}

export interface ReactionSpec {
  kind: string;
  /** It interrupts what has a lower priority (an ordinary activity 0, an aim 1). */
  priority: number;
  responses: readonly ResponseSpec[];
}

/**
 * A happening as it reaches a person, at `t`, maybe somewhere: over at once (a greeting, news), lasting until `until`
 * (rain that will stop at four), or with `lasting` until the game calls `settle` (she is held until freed).
 */
export interface Reaction {
  id: string;
  kind: string;
  t: number;
  until?: number;
  lasting?: boolean;
  place?: string;
  data?: Readonly<Record<string, Value>>;
}

export interface PersonSpec {
  id: string;
  /** Where they start. */
  home: string;
  needs: Readonly<Record<string, NeedSpec>>;
  activities: readonly ActivitySpec[];
  /** Their habits by activity id, added to that activity's considerations. */
  habits?: Habits;
  aims?: readonly AimSpec[];
  /** Goals formed from their concerns as they arise (`World.concerns`). */
  goals?: readonly GoalSpec[];
  reactions?: readonly ReactionSpec[];
  /** Bonus for going on with what they are doing: 0.3 means 30% more. Default 0.3. */
  inertia?: number;
  /**
   * Bonus for taking up again what a response broke off (a word on the way, a greeting): 1 means twice the weight. A
   * few words in the street do not change one's mind about where one was going. Default 1.
   */
  resumed?: number;
  /** Seeded variation of every score, either way. Default 0.05. */
  spread?: number;
  /** How close to the best a choice may be and still be picked (The Sims' top few). Default 0.1. */
  band?: number;
  /** Weight on doing what is not theirs (trespass). Default 0: never. */
  trespass?: number;
  /** Minutes to wait when nothing appeals. Default 15. */
  idle?: number;
  /** How many log entries are kept. Default 48. */
  memory?: number;
}

/** What a step of a plan is, as the game's `perform` sees it. */
export type DoStep = Extract<Step, { kind: 'do' }>;

/** The game's side. Every call is at an event's own time; answers must depend only on the game's state then. */
export interface World {
  /** Minutes to walk from one place to another. */
  walk(from: string, to: string, t: number): number;
  /** What the world offers this person now (from what they know of, e.g. `things`' `chances`). */
  opportunities(id: string, t: number): readonly Opportunity[];
  /**
   * What troubles them now, from what they believe (someone dear taken, a friend asking for help). Asked at event
   * times only, and only of people with `goals`.
   */
  concerns?(id: string, t: number): readonly Concern[];
  /** What they believe (a world-state for plans and considerations). */
  beliefs?(id: string, t: number): Beliefs;
  /** The weather where they are: `{ rain: 0.8 }`. */
  weather?(id: string, t: number): Readonly<Record<string, number>>;
  /** Their leanings (`mind`'s `expression(id, t).leanings`). Missing ones read 1. */
  leanings?(id: string, t: number): Readonly<Record<string, number>>;
  domain?: Domain;
  /** A plan's step has been done: did it work? The game changes its world (and their beliefs) here. Default true. */
  perform?(id: string, step: DoStep, t: number): boolean;
  /** They set off to do something: hold the spot (`things`' `begin`). False if it cannot be had; they choose again. */
  start?(id: string, doing: Doing, t: number): boolean;
  /** They finished it, or stopped (`things`' `finish`, or a release). */
  end?(id: string, doing: Doing, t: number, how: 'done' | 'stopped'): void;
  /**
   * Where someone walking `doing`'s way stands at `t`, as a place of the world's own (a spot on the road), so that a
   * walk cut short (a stranger speaks to them) stops where they are. Missing (or undefined): whichever end is nearer.
   */
  stopAt?(id: string, doing: Doing, t: number): string | undefined;
}

/** What a person is doing: walking to `place` until `arrive`, then doing `activity` until `end`. Plain data. */
export interface Doing {
  key: string;
  source: 'day' | 'aim' | 'response' | 'idle';
  activity: string;
  place: string;
  from: string;
  began: number;
  arrive: number;
  arrived: boolean;
  end: number;
  /** One go's length, which sets how fast it relieves needs. */
  minutes: number;
  priority: number;
  outdoors: boolean;
  opportunity: Opportunity;
  aim?: string;
  /** The plan step it carries out. */
  step?: number;
  /** The happening it responds to. */
  reaction?: string;
  /** Lasts while the happening does. */
  lasting?: boolean;
}

export interface Held {
  doing: Doing;
  /** Minutes of the activity left when it was interrupted. */
  remaining: number;
}

export interface PlanState {
  aim: string;
  /** For a goal formed from a concern: the goal's id (the aim is `goal:concern`) and the task it was planned from. */
  goal?: string;
  task?: TaskCall;
  steps: Step[];
  index: number;
  methods: string[];
  replans: number;
  began: number;
}

export interface Live {
  id: string;
  kind: string;
  t: number;
  /** When it is over; null: over at once; `OPEN_END`: when settled. */
  until: number | null;
  priority: number;
  place?: string;
  data?: Readonly<Record<string, Value>>;
}

interface Queued {
  t: number;
  seq: number;
  what: 'notice' | 'settle' | 'set' | 'reconsider';
  reaction?: Reaction;
  id?: string;
  value?: number;
}

export interface LogEntry {
  t: number;
  what: 'do' | 'resume' | 'respond' | 'notice' | 'plan' | 'replan' | 'achieved' | 'failed' | 'gave up' | 'dropped' | 'cannot';
  activity?: string;
  place?: string;
  aim?: string;
  reaction?: string;
}

/** Everything that changes, as plain data: `JSON.stringify` it to save, `new Person(spec, world, { state })` to restore. */
export interface PersonState {
  id: string;
  /** Time advanced to. */
  time: number;
  /** Where they are (where the last walk ended). */
  place: string;
  needs: Record<string, NeedState>;
  doing: Doing | null;
  /** What was interrupted, the latest last. */
  held: Held[];
  plan: PlanState | null;
  /** Happenings going on. */
  live: Live[];
  queue: Queued[];
  seq: number;
  /** Decisions taken (seeds each pick). */
  decisions: number;
  /** Aims not to be tried before these times. */
  cooldown: Record<string, number>;
  /** The key of what they last set out to do, for inertia. */
  last: string | null;
  decideAt: number | null;
  log: LogEntry[];
}

/** A decision, for a debug view: every candidate with its breakdown, and the one taken. */
export interface Decision {
  id: string;
  t: number;
  why: 'start' | 'done' | 'resume' | 'reconsider' | 'response';
  options: Scored[];
  chosen: Scored | null;
}

export interface PersonOptions {
  seed: number;
  /** When they start (game minutes). Default 0. */
  start?: number;
  /** A saved state to go on from. */
  state?: PersonState;
  /** Every decision as it is taken, with its scores (for a debug view). Never changes the person. */
  onDecision?: (d: Decision) => void;
}

/** What a person is doing at time t, for the body, the camera and talk. */
export interface View {
  t: number;
  activity: string;
  place: string;
  from: string;
  walking: boolean;
  /** How far along the walk, 0..1. */
  progress: number;
  /** When the activity ends (`OPEN_END` while a happening lasts until settled). */
  until: number;
  source: Doing['source'] | null;
  aim?: string;
  step?: { index: number; of: number; task: string };
  reaction?: string;
  needs: Record<string, number>;
}

const EPS = 1e-9;

/** The end of what lasts until the game settles it: a time that never comes (and, unlike Infinity, survives JSON). */
export const OPEN_END = 1e15;

export class Person {
  readonly spec: PersonSpec;
  readonly world: World;
  readonly seed: number;
  state: PersonState;
  private readonly activities = new Map<string, { spec: ActivitySpec; considerations: readonly Consideration[] }>();
  private readonly onDecision?: (d: Decision) => void;

  constructor(spec: PersonSpec, world: World, opts: PersonOptions) {
    this.spec = spec;
    this.world = world;
    this.seed = opts.seed;
    this.onDecision = opts.onDecision;
    for (const a of spec.activities) {
      const h = spec.habits?.[a.id];
      this.activities.set(a.id, { spec: a, considerations: h ? [...a.considerations, habit(h)] : a.considerations });
    }
    if (opts.state) {
      this.state = opts.state;
      return;
    }
    const t0 = opts.start ?? 0;
    const rates = ratesFor(spec.needs);
    const needs: Record<string, NeedState> = {};
    for (const id of Object.keys(spec.needs).sort()) needs[id] = { value: spec.needs[id].start ?? 0.3, at: t0, rate: rates[id] };
    this.state = {
      id: spec.id, time: t0, place: spec.home, needs, doing: null, held: [], plan: null, live: [], queue: [], seq: 0,
      decisions: 0, cooldown: {}, last: null, decideAt: t0, log: [],
    };
  }

  get id(): string {
    return this.spec.id;
  }

  // ---- reading (never changes the person) -------------------------------------------------------------------------

  /** A need's urgency at t. */
  need(id: string, t = this.state.time): number {
    const n = this.state.needs[id];
    return n ? needAt(n, t) : 0;
  }

  needs(t = this.state.time): Record<string, number> {
    const out: Record<string, number> = {};
    for (const k of Object.keys(this.state.needs)) out[k] = needAt(this.state.needs[k], t);
    return out;
  }

  /** What they are doing at t (call after `advance(t)`; between events it is exact). */
  now(t = this.state.time): View {
    const d = this.state.doing;
    const p = this.state.plan;
    if (!d) return { t, activity: 'idle', place: this.state.place, from: this.state.place, walking: false, progress: 1, until: t, source: null, needs: this.needs(t) };
    const walking = t < d.arrive;
    const progress = d.arrive > d.began ? Math.min(1, Math.max(0, (t - d.began) / (d.arrive - d.began))) : 1;
    const step = d.aim && p && p.aim === d.aim && d.step !== undefined ? { index: d.step, of: p.steps.length, task: p.steps[d.step]?.task ?? '' } : undefined;
    return { t, activity: d.activity, place: d.place, from: d.from, walking, progress, until: d.end, source: d.source, aim: d.aim, step, reaction: d.reaction, needs: this.needs(t) };
  }

  /** What a decision at t would weigh, best first, with every score's breakdown. Pure. */
  explain(t = this.state.time): Scored[] {
    return this.weigh(t, this.state.last, null, new Set());
  }

  /** The time of the next event and whether it comes from inside (0) or from the game (1), or null. */
  nextEvent(): { t: number; cls: 0 | 1 } | null {
    const s = this.state;
    let t = Infinity;
    const d = s.doing;
    if (d && (!d.arrived || d.end < OPEN_END)) t = Math.min(t, d.arrived ? d.end : d.arrive);
    for (const r of s.live) if (r.until !== null && r.until < OPEN_END) t = Math.min(t, r.until);
    if (s.decideAt !== null) t = Math.min(t, s.decideAt);
    const q = s.queue[0];
    if (q && q.t < t) return { t: q.t, cls: 1 };
    if (t < Infinity) return { t, cls: 0 };
    return q ? { t: q.t, cls: 1 } : null;
  }

  // ---- the game's events ------------------------------------------------------------------------------------------

  /** A happening reaches them at `r.t` (now or later). */
  notice(r: Reaction): void {
    this.enqueue({ t: r.t, what: 'notice', reaction: { ...r } });
  }

  /** A happening is over at t (rain stops). */
  settle(id: string, t: number): void {
    this.enqueue({ t, what: 'settle', id });
  }

  /** Set a need at t (news that a daughter is taken: `safety` to 1). */
  set(need: string, value: number, t: number): void {
    this.enqueue({ t, what: 'set', id: need, value });
  }

  /** Stop and choose afresh at t (they have been told something that changes things, or talked out of it). */
  reconsider(t: number): void {
    this.enqueue({ t, what: 'reconsider' });
  }

  private enqueue(q: Omit<Queued, 'seq'>): void {
    if (q.t < this.state.time - EPS) throw new Error(`aims: ${this.id} is at ${this.state.time}, cannot take an event at ${q.t}`);
    const e = { ...q, seq: this.state.seq++ } as Queued;
    const qs = this.state.queue;
    let i = qs.length;
    while (i > 0 && qs[i - 1].t > e.t) i--;
    qs.splice(i, 0, e);
  }

  // ---- time -------------------------------------------------------------------------------------------------------

  /** Process every event up to `to`, in time order. */
  advance(to: number): void {
    for (let e = this.nextEvent(); e && e.t <= to; e = this.nextEvent()) this.step();
    if (to > this.state.time) this.state.time = to;
  }

  /** Process the next event (whatever its time). */
  step(): void {
    const e = this.nextEvent();
    if (!e) return;
    const s = this.state;
    const t = e.t;
    if (t > s.time) s.time = t;
    if (e.cls === 1) return this.external(s.queue.shift()!, t);
    const d = s.doing;
    if (d && !d.arrived && d.arrive === t) return this.arrive(t);
    const over = s.live.find((r) => r.until === t);
    if (over) return this.over(over, t);
    if (d && d.arrived && d.end === t) return this.complete(t);
    if (s.decideAt === t) {
      s.decideAt = null;
      this.decide(t, s.log.length === 0 ? 'start' : 'done', null);
    }
  }

  snapshot(): PersonState {
    return JSON.parse(JSON.stringify(this.state));
  }

  // ---- what happens at events ------------------------------------------------------------------------------------

  private arrive(t: number): void {
    const d = this.state.doing!;
    d.arrived = true;
    this.state.place = d.place;
    this.rates(t, d);
  }

  private complete(t: number): void {
    const s = this.state;
    const d = s.doing!;
    this.stop(t, 'done');
    if (d.aim && s.plan && s.plan.aim === d.aim && d.step === s.plan.index) {
      const step = s.plan.steps[s.plan.index] as DoStep;
      const ok = this.world.perform ? this.world.perform(this.id, step, t) : true;
      if (ok) {
        s.plan.index++;
        if (s.plan.index >= s.plan.steps.length) this.achieved(t);
      } else {
        this.note({ t, what: 'failed', aim: d.aim, activity: d.activity, place: d.place });
        this.replan(t);
      }
    }
    if (d.source === 'response') this.forget(d.reaction!, true), this.resume(t);
    else this.decide(t, 'done', null);
  }

  private external(q: Queued, t: number): void {
    const s = this.state;
    if (q.what === 'set') {
      const n = s.needs[q.id!];
      if (n) setNeed(n, t, q.value!);
      return;
    }
    if (q.what === 'settle') {
      const r = s.live.find((x) => x.id === q.id);
      if (r) this.over(r, t);
      return;
    }
    if (q.what === 'reconsider') {
      if (s.doing) this.stop(t, 'stopped');
      s.held = s.held.filter((h) => h.doing.source === 'response' && s.live.some((r) => r.id === h.doing.reaction));
      s.decideAt = null;
      this.decide(t, 'reconsider', null);
      return;
    }
    this.react(q.reaction!, t);
  }

  private react(r: Reaction, t: number): void {
    const s = this.state;
    const spec = this.spec.reactions?.find((x) => x.kind === r.kind);
    if (!spec) return;
    const until = r.until ?? (r.lasting ? OPEN_END : null);
    s.live.push({ id: r.id, kind: r.kind, t, until, priority: spec.priority, place: r.place, data: r.data });
    const current = s.doing ? s.doing.priority : -1;
    if (spec.priority <= current) {
      this.note({ t, what: 'notice', reaction: r.id });
      this.forget(r.id, true);
      return;
    }
    // Where they stand: a walk cut short ends at whichever end is nearer.
    const here = this.standing(t);
    const ctx = this.context(t);
    const doingNow = s.doing ? { activity: s.doing.activity, place: s.doing.place, outdoors: s.doing.outdoors, aim: s.doing.aim } : null;
    const happening = { kind: r.kind, place: r.place, data: r.data };
    const options: Scored[] = [];
    const opps = spec.responses.some((x) => x.activity && !x.here) ? this.world.opportunities(this.id, t) : [];
    for (const resp of spec.responses) {
      const add = (opp: Opportunity | null, walk: number) => {
        const sit = this.situation(t, ctx, opp, walk, doingNow, happening);
        const parts: Scored['parts'] = [];
        const base = considerAll(resp.considerations, sit, parts);
        const key = `response:${r.kind}:${resp.id}${opp && !resp.here ? `@${opp.place}` : ''}`;
        const weight = resp.weight ?? 1;
        const leanings = leaningsFactor(resp.leans, sit.leaning);
        const lawful = opp && opp.lawful === false ? (this.spec.trespass ?? 0) : 1;
        const vary = variation(this.seed, this.id, t, key, this.spec.spread ?? 0.05);
        options.push({
          key, kind: 'response', activity: resp.activity ?? (resp.reconsider ? 'reconsider' : 'keep'), place: opp?.place ?? here, response: resp.id,
          opportunity: opp, walk, parts, base, weight, leanings, lawful, inertia: 1, variation: vary, score: base * weight * leanings * lawful * vary,
        });
      };
      if (!resp.activity || resp.reconsider) add(null, 0);
      else if (resp.here) add({ activity: resp.activity, place: here, minutes: resp.minutes ?? 5 }, 0);
      else for (const o of opps) if (o.activity === resp.activity) add(o, this.world.walk(here, o.place, t));
    }
    options.sort(byScore);
    const chosen = pick(options, this.spec.band ?? 0.1, this.seed, this.id, t, s.decisions++);
    this.onDecision?.({ id: this.id, t, why: 'response', options, chosen });
    const resp = chosen && spec.responses.find((x) => x.id === chosen.response)!;
    if (!chosen || !resp || (!resp.activity && !resp.reconsider)) {
      this.note({ t, what: 'notice', reaction: r.id });
      this.forget(r.id, true);
      return;
    }
    if (resp.reconsider) {
      this.note({ t, what: 'respond', reaction: r.id, activity: 'reconsider' });
      this.forget(r.id, true);
      if (s.doing) this.stop(t, 'stopped');
      s.held = [];
      this.decide(t, 'reconsider', null);
      return;
    }
    // Hold what they were doing and respond.
    if (s.doing) {
      const d = s.doing;
      const remaining = d.arrived ? d.end - t : d.end - d.arrive;
      this.stop(t, 'stopped', here);
      s.held.push({ doing: d, remaining });
    }
    const live = s.live.find((x) => x.id === r.id)!;
    const lasting = resp.minutes === undefined && until !== null;
    const opp = chosen.opportunity!;
    if (!lasting && resp.minutes === undefined) opp.minutes = 5;
    this.begin(t, {
      key: chosen.key, source: 'response', activity: opp.activity, place: opp.place, minutes: opp.minutes, priority: spec.priority,
      outdoors: !!opp.outdoors, opportunity: opp, reaction: r.id, lasting,
    }, chosen.walk, lasting ? live.until : null);
    this.note({ t, what: 'respond', reaction: r.id, activity: opp.activity, place: opp.place });
  }

  /** A happening is over: what was done because of it ends, and they go back to what they were doing. */
  private over(r: Live, t: number): void {
    const s = this.state;
    s.live = s.live.filter((x) => x.id !== r.id);
    const d = s.doing;
    if (d && d.reaction === r.id && d.lasting) {
      this.stop(t, 'done');
      this.resume(t);
    }
  }

  /** Forget a happening (only one that was over at once, with `momentary`). */
  private forget(id: string, momentary: boolean): void {
    this.state.live = this.state.live.filter((x) => x.id !== id || (momentary && x.until !== null));
  }

  /** After a response: take up what was held, or choose afresh if it no longer makes sense. */
  private resume(t: number): void {
    const s = this.state;
    while (s.held.length > 0) {
      const h = s.held.pop()!;
      const d = h.doing;
      if (d.source === 'response') {
        const live = s.live.find((x) => x.id === d.reaction);
        // What answered a happening that was over at once is not taken up again (a greeting cut short by a brawl).
        if (!live || live.until === null) {
          this.forget(d.reaction!, true);
          continue;
        }
        if (!d.lasting && !(h.remaining > EPS)) continue;
        this.begin(t, { ...d }, this.world.walk(s.place, d.place, t), d.lasting ? live.until : null, h.remaining);
        this.note({ t, what: 'resume', activity: d.activity, place: d.place, reaction: d.reaction });
        return;
      }
      this.decide(t, 'resume', h);
      return;
    }
    this.decide(t, 'done', null);
  }

  // ---- deciding ---------------------------------------------------------------------------------------------------

  private context(t: number) {
    return {
      beliefs: this.world.beliefs?.(this.id, t) ?? {},
      weather: this.world.weather?.(this.id, t) ?? {},
      leanings: this.world.leanings?.(this.id, t) ?? {},
    };
  }

  /**
   * Every aim they could take up at t: their standing aims, and a goal for each concern of theirs that one of their
   * goals answers (`goal:key`), with its task and concern.
   */
  private aimsAt(t: number): { id: string; spec: AimSpec | GoalSpec; goal?: string; task: TaskCall; concern: Concern | null }[] {
    const out: { id: string; spec: AimSpec | GoalSpec; goal?: string; task: TaskCall; concern: Concern | null }[] = [];
    for (const a of this.spec.aims ?? []) out.push({ id: a.id, spec: a, task: a.task, concern: null });
    const goals = this.spec.goals ?? [];
    if (goals.length === 0 || !this.world.concerns) return out;
    const concerns = [...this.world.concerns(this.id, t)].sort((a, b) => (a.kind < b.kind ? -1 : a.kind > b.kind ? 1 : a.key < b.key ? -1 : a.key > b.key ? 1 : 0));
    for (const c of concerns) {
      for (const g of goals) {
        if (g.on !== c.kind) continue;
        out.push({ id: `${g.id}:${c.key}`, spec: g, goal: g.id, task: { task: g.task, args: { ...(c.args ?? {}), concern: c.key } }, concern: c });
      }
    }
    return out;
  }

  /** The spec of the aim or goal a plan carries out. */
  private specOf(p: PlanState): AimSpec | GoalSpec | undefined {
    return p.goal !== undefined ? this.spec.goals?.find((g) => g.id === p.goal) : this.spec.aims?.find((a) => a.id === p.aim);
  }

  private situation(
    t: number, ctx: ReturnType<Person['context']>, opportunity: Opportunity | null, walk: number,
    doing: Situation['doing'], reaction: Situation['reaction'], concern: Concern | null = null,
  ): Situation {
    const needs = this.state.needs;
    const specs = this.spec.needs;
    return {
      id: this.id, t, hour: hourOf(t), day: dayOf(t),
      need: (id) => (needs[id] ? needAt(needs[id], t) : 0),
      urgency: (id) => (needs[id] ? urgencyOf(specs[id], needAt(needs[id], t)) : 0),
      belief: (k) => ctx.beliefs[k],
      weather: (k) => ctx.weather[k] ?? 0,
      leaning: (k) => ctx.leanings[k] ?? 1,
      opportunity, walk, doing, reaction, concern,
    };
  }

  /** Every day activity and aim, scored. Pure. */
  private weigh(t: number, lastKey: string | null, held: Held | null, exclude: Set<string>): Scored[] {
    const s = this.state;
    const ctx = this.context(t);
    const here = this.standing(t);
    const prev = held?.doing ?? s.doing;
    const doingNow = prev ? { activity: prev.activity, place: prev.place, outdoors: prev.outdoors, aim: prev.aim } : null;
    const out: Scored[] = [];
    const inertiaOf = (key: string, own?: number) => {
      if (key !== lastKey) return 1;
      const going = own ?? this.spec.inertia ?? 0.3;
      return 1 + (held ? Math.max(going, this.spec.resumed ?? 1) : going);
    };
    const opps = [...this.world.opportunities(this.id, t)];
    if (held && held.doing.source === 'day' && !opps.some((o) => `${o.activity}@${o.place}` === held.doing.key)) opps.push(held.doing.opportunity);
    const seen = new Set<string>();
    for (const opp of opps) {
      const a = this.activities.get(opp.activity);
      if (!a) continue;
      const key = `${opp.activity}@${opp.place}`;
      if (exclude.has(key) || seen.has(key)) continue;
      seen.add(key);
      const walk = opp.place === here ? 0 : this.world.walk(here, opp.place, t);
      const sit = this.situation(t, ctx, opp, walk, doingNow, null);
      const parts: Scored['parts'] = [];
      const base = considerAll(a.considerations, sit, parts);
      const weight = a.spec.weight ?? 1;
      const leanings = leaningsFactor(a.spec.leans, sit.leaning);
      const lawful = opp.lawful === false ? (this.spec.trespass ?? 0) : 1;
      const inertia = inertiaOf(key, a.spec.inertia);
      const vary = variation(this.seed, this.id, t, key, this.spec.spread ?? 0.05);
      out.push({ key, kind: 'activity', activity: opp.activity, place: opp.place, opportunity: opp, walk, parts, base, weight, leanings, lawful, inertia, variation: vary, score: base * weight * leanings * lawful * inertia * vary });
    }
    for (const { id, spec: aim, concern } of this.aimsAt(t)) {
      const key = `aim:${id}`;
      if (exclude.has(key) || (s.cooldown[id] ?? -Infinity) > t) continue;
      const going = s.plan?.aim === id ? s.plan : null;
      const step = going?.steps[going.index];
      const place = step && step.kind === 'do' ? step.place : here;
      const walk = place === here ? 0 : this.world.walk(here, place, t);
      const sit = this.situation(t, ctx, null, walk, doingNow, null, concern);
      const parts: Scored['parts'] = [];
      const base = considerAll(going ? (aim.going ?? aim.considerations) : aim.considerations, sit, parts);
      const weight = aim.weight ?? 1;
      const leanings = leaningsFactor(aim.leans, sit.leaning);
      const inertia = going ? 1 + (aim.commitment ?? 0.6) : 1;
      const vary = variation(this.seed, this.id, t, key, this.spec.spread ?? 0.05);
      out.push({ key, kind: 'aim', activity: step && step.kind === 'do' ? step.activity : id, place, aim: id, opportunity: null, walk, parts, base, weight, leanings, lawful: 1, inertia, variation: vary, score: base * weight * leanings * inertia * vary });
    }
    return out.sort(byScore);
  }

  private decide(t: number, why: Decision['why'], held: Held | null): void {
    const s = this.state;
    const exclude = new Set<string>();
    const lastKey = held ? held.doing.key : s.last;
    for (let tries = 0; tries < 8; tries++) {
      const options = this.weigh(t, lastKey, held, exclude);
      const chosen = pick(options, this.spec.band ?? 0.1, this.seed, this.id, t, s.decisions++);
      this.onDecision?.({ id: this.id, t, why, options, chosen });
      // A plan whose aim no longer appeals at all is dropped (he has been talked out of it).
      if (s.plan && chosen?.aim !== s.plan.aim) {
        const mine = options.find((o) => o.aim === s.plan!.aim);
        if (!mine || mine.score <= 0) this.note({ t, what: 'dropped', aim: s.plan.aim }), (s.plan = null);
      }
      if (!chosen) break;
      if (chosen.kind === 'aim') {
        const it = this.aimsAt(t).find((a) => a.id === chosen.aim)!;
        const aim = { ...it.spec, id: it.id };
        if (!s.plan || s.plan.aim !== aim.id) {
          if (s.plan) this.note({ t, what: 'dropped', aim: s.plan.aim });
          const p = this.world.domain ? plan(this.world.domain, it.task, this.context(t).beliefs) : null;
          if (!p) {
            this.note({ t, what: 'cannot', aim: aim.id });
            s.cooldown[aim.id] = t + (aim.retry ?? 240);
            s.plan = null;
            exclude.add(chosen.key);
            continue;
          }
          s.plan = { aim: aim.id, steps: p.steps, index: 0, methods: p.methods, replans: 0, began: t, ...(it.goal !== undefined ? { goal: it.goal, task: it.task } : {}) };
          this.note({ t, what: 'plan', aim: aim.id });
        }
        const step = this.readyStep(t);
        if (!step) {
          exclude.add(chosen.key);
          continue;
        }
        const resumed = held && held.doing.aim === aim.id && held.doing.step === s.plan!.index;
        const opp: Opportunity = { activity: step.activity, place: step.place, minutes: step.minutes, outdoors: step.outdoors };
        const ok = this.begin(t, {
          key: chosen.key, source: 'aim', activity: step.activity, place: step.place, minutes: step.minutes, priority: aim.priority ?? 1,
          outdoors: step.outdoors, opportunity: opp, aim: aim.id, step: s.plan!.index,
        }, step.place === this.standing(t) ? 0 : this.world.walk(this.standing(t), step.place, t), null, resumed ? held!.remaining : undefined);
        if (!ok) {
          exclude.add(chosen.key);
          continue;
        }
        this.note({ t, what: resumed ? 'resume' : 'do', activity: step.activity, place: step.place, aim: aim.id });
        return;
      }
      const opp = chosen.opportunity!;
      const a = this.activities.get(opp.activity)!;
      const resumed = held && held.doing.key === chosen.key;
      const ok = this.begin(t, {
        key: chosen.key, source: 'day', activity: opp.activity, place: opp.place, minutes: opp.minutes, priority: a.spec.priority ?? 0,
        outdoors: !!opp.outdoors, opportunity: opp,
      }, chosen.walk, null, resumed ? held!.remaining : undefined);
      if (!ok) {
        exclude.add(chosen.key);
        continue;
      }
      this.note({ t, what: resumed ? 'resume' : 'do', activity: opp.activity, place: opp.place });
      return;
    }
    // Nothing appeals: wait where they are, and think again.
    const here = this.standing(t);
    const idle = this.spec.idle ?? 15;
    this.begin(t, {
      key: `idle@${here}`, source: 'idle', activity: 'idle', place: here, minutes: idle, priority: 0, outdoors: false,
      opportunity: { activity: 'idle', place: here, minutes: idle },
    }, 0, null);
  }

  /** The plan's next step, decomposed and checked against what they believe now; replanned if it no longer holds. */
  private readyStep(t: number): DoStep | null {
    const s = this.state;
    const domain = this.world.domain!;
    for (let guard = 0; guard < 16 && s.plan; guard++) {
      const p = s.plan;
      const step = p.steps[p.index];
      if (!step) {
        this.achieved(t);
        return null;
      }
      const beliefs = this.context(t).beliefs;
      if (step.kind === 'later') {
        const sub = plan(domain, { task: step.task, args: step.args }, beliefs);
        if (sub) {
          p.steps.splice(p.index, 1, ...sub.steps);
          p.methods.push(...sub.methods);
          continue;
        }
      } else if (stillHolds(domain, step, beliefs)) return step;
      if (!this.replan(t)) return null;
    }
    return null;
  }

  private achieved(t: number): void {
    const s = this.state;
    const aim = this.specOf(s.plan!);
    this.note({ t, what: 'achieved', aim: s.plan!.aim });
    s.plan = null;
    const relieves = aim?.relieves ?? {};
    for (const k of Object.keys(relieves).sort()) {
      const n = s.needs[k];
      if (n) setNeed(n, t, needAt(n, t) - relieves[k]);
    }
  }

  /** Plan the aim again from what they believe now; give it up after too many tries. */
  private replan(t: number): boolean {
    const s = this.state;
    const p = s.plan;
    if (!p) return false;
    const aim = this.specOf(p);
    const task = p.task ?? (aim && 'task' in aim ? (aim as AimSpec).task : undefined);
    const fresh = aim && task !== undefined && ++p.replans <= (aim.replans ?? 3) && this.world.domain ? plan(this.world.domain, task, this.context(t).beliefs) : null;
    if (!fresh) {
      this.note({ t, what: 'gave up', aim: p.aim });
      s.cooldown[p.aim] = t + (aim?.retry ?? 240);
      s.plan = null;
      return false;
    }
    p.steps = fresh.steps;
    p.index = 0;
    p.methods = fresh.methods;
    this.note({ t, what: 'replan', aim: p.aim });
    return true;
  }

  // ---- doing ------------------------------------------------------------------------------------------------------

  /** Set off: walk `walk` minutes, then do it for `remaining` (default its minutes) or until `until`. */
  private begin(
    t: number, d: Omit<Doing, 'from' | 'began' | 'arrive' | 'arrived' | 'end'> & Partial<Doing>, walk: number, until: number | null, remaining?: number,
  ): boolean {
    const s = this.state;
    const from = this.standing(t);
    const arrive = t + Math.max(0, walk);
    const doing: Doing = {
      ...d, from, began: t, arrive, arrived: false,
      end: until !== null ? Math.max(until, arrive) : arrive + Math.max(1, remaining ?? d.minutes),
    };
    if (this.world.start && !this.world.start(this.id, doing, t)) return false;
    s.doing = doing;
    if (d.source !== 'response' && d.source !== 'idle') s.last = d.key;
    if (arrive === t) {
      doing.arrived = true;
      s.place = doing.place;
      this.rates(t, doing);
    } else this.rates(t, null);
    return true;
  }

  /** Stop what they are doing at t (done or interrupted); they stand where they are, or at `at`. */
  private stop(t: number, how: 'done' | 'stopped', at?: string): void {
    const s = this.state;
    const d = s.doing;
    if (!d) return;
    s.place = at ?? (d.arrived ? d.place : this.standing(t));
    s.doing = null;
    this.rates(t, null);
    this.world.end?.(this.id, d, t, how);
  }

  /** Where they stand at t: the place they are at, or the nearer end of the walk they are on. */
  private standing(t: number): string {
    const d = this.state.doing;
    if (!d || d.arrived) return d ? d.place : this.state.place;
    const on = t < d.arrive ? this.world.stopAt?.(this.id, d, t) : undefined;
    if (on !== undefined) return on;
    const span = d.arrive - d.began;
    return span > 0 && (t - d.began) / span >= 0.5 ? d.place : d.from;
  }

  private rates(t: number, d: Doing | null): void {
    const r = ratesFor(this.spec.needs, d ? { minutes: d.minutes, relieves: d.opportunity.relieves, costs: d.opportunity.costs } : undefined);
    for (const k of Object.keys(this.state.needs)) retouch(this.state.needs[k], t, r[k] ?? 0);
  }

  private note(e: LogEntry): void {
    const log = this.state.log;
    log.push(e);
    const max = this.spec.memory ?? 48;
    if (log.length > max) log.splice(0, log.length - max);
  }
}

/**
 * Several people advanced together, their events in one time order (ties: inside events first, then in the order
 * people were added). Use it whenever people share anything the world holds (a seat, a bench, the ore in the
 * smithy), so who got there first never depends on how often the game calls.
 */
export class People {
  readonly members: Person[] = [];
  private readonly index = new Map<string, Person>();

  constructor(members: readonly Person[] = []) {
    for (const p of members) this.add(p);
  }

  add(p: Person): void {
    if (this.index.has(p.id)) throw new Error(`aims: ${p.id} is already here`);
    this.members.push(p);
    this.index.set(p.id, p);
  }

  get(id: string): Person {
    const p = this.index.get(id);
    if (!p) throw new Error(`aims: no person "${id}"`);
    return p;
  }

  has(id: string): boolean {
    return this.index.has(id);
  }

  advance(to: number): void {
    for (;;) {
      let best: Person | null = null;
      let bt = Infinity;
      let bc = 2;
      for (const p of this.members) {
        const e = p.nextEvent();
        if (!e || e.t > to) continue;
        if (e.t < bt || (e.t === bt && e.cls < bc)) (best = p), (bt = e.t), (bc = e.cls);
      }
      if (!best) break;
      best.step();
    }
    for (const p of this.members) if (to > p.state.time) p.state.time = to;
  }

  snapshot(): Record<string, PersonState> {
    const out: Record<string, PersonState> = {};
    for (const p of this.members) out[p.id] = p.snapshot();
    return out;
  }
}
