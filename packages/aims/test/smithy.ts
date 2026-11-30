/**
 * A small world for the tests: Brannoc the smith and his daughter Wenna, their house and smithy, the inn, the well,
 * the market, the next village, a mine and a goblin cave. The game's side of `@futuremagic/aims` written the way
 * Adventron would: places with walks between them, what each place offers, beliefs, weather and a plan domain.
 */
import { deriveSeed, hashToFloat } from '@futuremagic/core';
import {
  type ActivitySpec, type AimSpec, type Beliefs, type Domain, type DoStep, type Doing, type Habits, type Opportunity,
  type PersonSpec, type ReactionSpec, type World, People, Person, consider, curves, inputs,
} from '../src/index';

export const PLACES: Record<string, [number, number]> = {
  home: [0, 0], attic: [0, 3], smithy: [30, 0], yard: [42, 12], well: [100, -40], market: [150, 0], inn: [200, 50],
  village: [5400, 0], mine: [5200, 3600], cave: [-3200, 7600],
};

/** Minutes on foot at 80 m a minute (Math.sqrt is exact in every engine). */
export function walkMinutes(a: string, b: string): number {
  const [ax, az] = PLACES[a];
  const [bx, bz] = PLACES[b];
  const dx = ax - bx;
  const dz = az - bz;
  return Math.sqrt(dx * dx + dz * dz) / 80;
}

export const NEEDS = {
  hunger: { rise: 0.06, start: 0.2, urgency: curves.pressing },
  rest: { rise: 0.035, start: 0.2 },
  company: { rise: 0.03, start: 0.3 },
  duty: { rise: 0.045, start: 0.4 },
  safety: { rise: 0, start: 0 },
};

const near = consider('walk', inputs.walk(90), { kind: 'power', exponent: 2, scale: -1, offset: 1 });
/** Hard to keep at work starving or dropping. */
const fit = [
  consider('not starving', inputs.need('hunger'), { kind: 'logistic', mid: 0.85, steepness: 15, invert: true }),
  consider('not dropping', inputs.need('rest'), { kind: 'logistic', mid: 0.9, steepness: 15, invert: true }),
];
const dry = consider('rain on him', inputs.exposed('rain'), { kind: 'linear', slope: -0.9, offset: 1 });

export const ACTIVITIES: ActivitySpec[] = [
  { id: 'work', leans: { diligence: 1 }, considerations: [consider('duty', inputs.need('duty'), { kind: 'linear', slope: 0.7, offset: 0.3 }), near, dry, ...fit] },
  { id: 'chores', leans: { diligence: 1 }, considerations: [consider('duty', inputs.need('duty'), { kind: 'linear', slope: 0.7, offset: 0.2 }), near, dry, ...fit] },
  { id: 'eat', considerations: [consider('hunger', inputs.need('hunger'), { kind: 'logistic', mid: 0.4, steepness: 10 }), near] },
  { id: 'inn', leans: { sociability: 1 }, considerations: [consider('company', inputs.need('company'), { kind: 'linear', slope: 0.8, offset: 0.2 }), near] },
  { id: 'play', leans: { sociability: 1 }, considerations: [consider('company', inputs.need('company'), { kind: 'linear', slope: 0.8, offset: 0.2 }), near, dry] },
  { id: 'sleep', considerations: [consider('tired', inputs.need('rest'), { kind: 'linear', slope: 0.8, offset: 0.25 })] },
  { id: 'rest', weight: 0.5, considerations: [consider('tired', inputs.need('rest'), curves.rising), near] },
];

export const SMITH_HABITS: Habits = {
  sleep: { hours: [[0, 1], [4.5, 1], [5.5, 0.02], [21, 0.02], [22, 1]] },
  work: { hours: [[5.5, 0], [6.75, 1], [11.75, 1], [12.25, 0.1], [13, 1], [17.5, 1], [18.5, 0.05]], off: (d) => d % 7 === 6, offValue: 0.02 },
  eat: { hours: [[5, 0.05], [6, 0.9], [7, 0.9], [7.5, 0.15], [11.75, 0.15], [12, 1], [13, 1], [13.5, 0.15], [18.5, 0.15], [19, 1], [19.75, 1], [20.25, 0.05]] },
  inn: { hours: [[18.5, 0], [19.75, 1], [21.75, 1], [22.25, 0]] },
  rest: { hours: [[0, 0.6], [24, 0.6]] },
};

export const DAUGHTER_HABITS: Habits = {
  sleep: { hours: [[0, 1], [6.5, 1], [7.5, 0.02], [20.5, 0.02], [21, 1]] },
  chores: { hours: [[7, 0], [8, 1], [11.5, 1], [12, 0.1], [16, 0.1], [16.5, 0.8], [17.5, 0.8], [18, 0]] },
  eat: { hours: [[6, 0.05], [7.25, 0.9], [8, 0.9], [8.5, 0.15], [11.75, 0.15], [12, 1], [13, 1], [13.5, 0.15], [18.5, 0.15], [19, 1], [19.75, 1], [20.25, 0.05]] },
  play: { hours: [[13, 0], [13.5, 1], [16, 1], [16.5, 0.2], [19.75, 0.2], [20.25, 0]] },
  rest: { hours: [[0, 0.6], [24, 0.6]] },
};

export const AIMS: AimSpec[] = [
  {
    id: 'fetch_ore', task: 'fetch_ore', leans: { diligence: 1 }, weight: 1.5, going: fit,
    considerations: [
      consider('ore running low', inputs.belief('ore', (v) => (typeof v === 'number' ? v / 10 : 1)), { kind: 'logistic', mid: 0.25, steepness: 25, invert: true }),
      consider('early in the day', inputs.hour(), { kind: 'points', points: [[5, 0], [6, 1], [10, 1], [11, 0]], wrap: 24 }),
    ],
  },
  {
    id: 'rescue', task: 'rescue', priority: 3, weight: 3, leans: { boldness: 1 }, relieves: { safety: 1 },
    considerations: [
      consider('she is held', inputs.belief('taken'), curves.yes),
      consider('she is not safe', inputs.need('safety'), curves.rising),
      consider('nobody else is going', inputs.belief('helper_going'), curves.no),
      consider('not talked out of it', inputs.belief('persuaded'), curves.no),
    ],
  },
];

export const REACTIONS: ReactionSpec[] = [
  {
    kind: 'rain', priority: 2,
    responses: [
      { id: 'shelter', activity: 'shelter', considerations: [consider('out in it', inputs.outdoorsNow(), curves.yes), consider('walk', inputs.walk(30), curves.falling)] },
      // Out in it, he keeps on only when the nearest roof is far (shelter scores low then).
      { id: 'keep', considerations: [consider('out in it', inputs.outdoorsNow(), { kind: 'step', at: 0.5, low: 1, high: 0.3 })] },
    ],
  },
  {
    kind: 'fight', priority: 5,
    responses: [
      { id: 'watch', activity: 'watch', here: true, minutes: 20, leans: { curiosity: 1, boldness: 1, caution: -1 }, considerations: [consider('close by', inputs.reaction('near'), curves.rising)] },
      { id: 'flee', activity: 'flee', minutes: 40, leans: { caution: 1.5 }, considerations: [consider('close by', inputs.reaction('near'), curves.rising), near] },
      { id: 'keep', weight: 0.5, considerations: [consider('close by', inputs.reaction('near'), curves.falling)] },
    ],
  },
  {
    kind: 'greeting', priority: 1,
    responses: [
      { id: 'greet', activity: 'greet', here: true, minutes: 3, leans: { sociability: 1 }, considerations: [] },
      { id: 'keep', weight: 0.8, leans: { sociability: -1 }, considerations: [] },
    ],
  },
  { kind: 'news', priority: 4, responses: [{ id: 'think', reconsider: true, considerations: [] }] },
  { kind: 'captive', priority: 9, responses: [{ id: 'held', activity: 'held', considerations: [] }] },
];

export const DOMAIN: Domain = {
  tasks: {
    fetch_ore: {
      kind: 'compound',
      methods: [
        { name: 'buy it in the village', pre: (b) => Number(b.coin) >= 5 && b.village_has_ore !== false, subtasks: ['buy_ore', 'unload'] },
        { name: 'dig it at the mine', subtasks: ['dig_ore', 'unload'] },
      ],
    },
    buy_ore: { kind: 'primitive', activity: 'buy', place: 'village', minutes: 20, pre: (b) => Number(b.coin) >= 5, effects: (b) => ({ carried: 12, coin: Number(b.coin) - 5 }) },
    dig_ore: { kind: 'primitive', activity: 'dig', place: 'mine', minutes: 120, outdoors: true, effects: () => ({ carried: 8 }) },
    unload: { kind: 'primitive', activity: 'unload', place: 'smithy', minutes: 10, pre: (b) => Number(b.carried) > 0, effects: (b) => ({ ore: Number(b.ore) + Number(b.carried), carried: 0 }) },
    rescue: {
      kind: 'compound',
      methods: [
        { name: 'find out where she is first', pre: (b) => !b.held_at, subtasks: ['ask_around', { task: 'rescue', later: true }] },
        { name: 'take the old axe and go', pre: (b) => !b.has_axe, subtasks: ['fetch_axe', 'free_her'] },
        { name: 'go', subtasks: ['free_her'] },
      ],
    },
    ask_around: { kind: 'primitive', activity: 'ask', place: 'inn', minutes: 30, pre: (b) => !b.held_at, effects: () => ({ asked: true }) },
    fetch_axe: { kind: 'primitive', activity: 'fetch', place: (b) => String(b.axe_at ?? 'attic'), minutes: 5, effects: () => ({ has_axe: true }) },
    free_her: { kind: 'primitive', activity: 'fight', place: (b) => String(b.held_at), minutes: 30, outdoors: true, pre: (b) => !!b.held_at && !!b.has_axe },
  },
};

export interface WorldState {
  ore: number;
  coin: number;
  carried: number;
  villageKnownOut: boolean;
  taken: boolean;
  /** Brannoc has heard she is taken. */
  heard: boolean;
  heldAtKnown: boolean;
  hasAxe: boolean;
  persuaded: boolean;
  helper: boolean;
  rain: { from: number; to: number }[];
  /** Days the village has no ore to sell. */
  dry: number[];
}

export interface Options {
  /** Is the forge there (false: only the yard, outdoors)? */
  forge?: boolean;
  leanings?: Record<string, Record<string, number>>;
  /** Is the yard there (false: only the forge, indoors)? */
  yard?: boolean;
  /** Ore in the smithy at the start. Default 10. */
  ore?: number;
}

/** The game's side: ground truth, what each person believes of it, what each place offers. */
export class Smithy implements World {
  state: WorldState;
  people!: People;
  readonly domain = DOMAIN;
  constructor(readonly seed: number, readonly opts: Options = {}, state?: WorldState) {
    this.state = state ?? {
      ore: opts.ore ?? 10, coin: 12, carried: 0, villageKnownOut: false, taken: false, heard: false, heldAtKnown: false, hasAxe: false, persuaded: false, helper: false,
      rain: [], dry: [1, 4],
    };
  }

  walk(from: string, to: string): number {
    return walkMinutes(from, to);
  }

  weather(_id: string, t: number): Record<string, number> {
    return { rain: this.state.rain.some((r) => r.from <= t && t < r.to) ? 1 : 0 };
  }

  leanings(id: string): Record<string, number> {
    return this.opts.leanings?.[id] ?? {};
  }

  beliefs(id: string): Beliefs {
    const s = this.state;
    if (id !== 'brannoc') return {};
    return {
      ore: s.ore, coin: s.coin, carried: s.carried, village_has_ore: s.villageKnownOut ? false : null,
      taken: s.taken && s.heard, held_at: s.heldAtKnown ? 'cave' : null, has_axe: s.hasAxe, axe_at: 'attic', persuaded: s.persuaded, helper_going: s.helper,
    };
  }

  opportunities(id: string): Opportunity[] {
    const s = this.state;
    const out: Opportunity[] = [];
    const meal = { relieves: { hunger: 0.6, company: 0.08 } };
    out.push({ activity: 'eat', place: 'home', minutes: 30, thing: 'table', ...meal });
    if (id === 'brannoc') out.push({ activity: 'eat', place: 'inn', minutes: 40, thing: 'stew', relieves: { hunger: 0.55, company: 0.15 } });
    out.push({ activity: 'sleep', place: 'home', minutes: 60, thing: `bed_${id}`, relieves: { rest: 0.15 } });
    out.push({ activity: 'rest', place: 'home', minutes: 30, thing: 'bench', relieves: { rest: 0.05 } });
    out.push({ activity: 'shelter', place: 'smithy', minutes: 30 }, { activity: 'shelter', place: 'home', minutes: 30 });
    out.push({ activity: 'flee', place: 'home', minutes: 40 });
    if (id === 'brannoc') {
      out.push({ activity: 'inn', place: 'inn', minutes: 60, thing: 'bench_by_hearth', relieves: { company: 0.3, rest: 0.03 } });
      if (s.ore > 0) {
        if (this.opts.forge !== false) out.push({ activity: 'work', place: 'smithy', minutes: 60, thing: 'forge', relieves: { duty: 0.11 }, costs: { rest: 0.02, hunger: 0.03 } });
        if (this.opts.yard !== false) out.push({ activity: 'work', place: 'yard', minutes: 60, thing: 'anvil', outdoors: true, relieves: { duty: 0.11 }, costs: { rest: 0.02, hunger: 0.03 } });
      }
    } else {
      out.push({ activity: 'chores', place: 'well', minutes: 30, outdoors: true, relieves: { duty: 0.2 } });
      out.push({ activity: 'chores', place: 'home', minutes: 30, relieves: { duty: 0.15 } });
      out.push({ activity: 'play', place: 'market', minutes: 45, outdoors: true, relieves: { company: 0.3 } });
      if (s.taken) out.push({ activity: 'held', place: 'cave', minutes: 60 });
    }
    return out;
  }

  perform(id: string, step: DoStep, t: number): boolean {
    const s = this.state;
    switch (step.task) {
      case 'buy_ore':
        if (s.dry.includes(Math.floor(t / 1440))) return (s.villageKnownOut = true), false;
        s.carried = 12;
        s.coin -= 5;
        return true;
      case 'dig_ore':
        s.carried = 8;
        return true;
      case 'unload':
        s.ore += s.carried;
        s.carried = 0;
        return true;
      case 'ask_around':
        if (s.taken) s.heldAtKnown = true;
        return true;
      case 'fetch_axe':
        s.hasAxe = true;
        return true;
      case 'free_her':
        if (!s.taken) return true;
        s.taken = false;
        if (this.people?.has('wenna')) this.people.get('wenna').settle('taken', t);
        return true;
    }
    return true;
  }

  end(_id: string, d: Doing, _t: number, how: 'done' | 'stopped'): void {
    if (how === 'done' && d.activity === 'work') {
      this.state.ore = Math.max(0, this.state.ore - 0.5);
      this.state.coin += 1;
    }
  }

  snapshot(): WorldState {
    return JSON.parse(JSON.stringify(this.state));
  }
}

export function smithSpec(over: Partial<PersonSpec> = {}): PersonSpec {
  return { id: 'brannoc', home: 'home', needs: NEEDS, activities: ACTIVITIES, habits: SMITH_HABITS, aims: AIMS, reactions: REACTIONS, ...over };
}

export function daughterSpec(over: Partial<PersonSpec> = {}): PersonSpec {
  return { id: 'wenna', home: 'home', needs: NEEDS, activities: ACTIVITIES, habits: DAUGHTER_HABITS, reactions: REACTIONS, ...over };
}

/** The household: the smith and his daughter in one world. */
export function household(seed: number, opts: Options = {}, saved?: { world: WorldState; people: Record<string, unknown> }): { world: Smithy; people: People } {
  const world = new Smithy(seed, opts, saved?.world);
  const people = new People([
    new Person(smithSpec(), world, { seed, state: saved?.people.brannoc as never }),
    new Person(daughterSpec(), world, { seed, state: saved?.people.wenna as never }),
  ]);
  world.people = people;
  return { world, people };
}

/** What happens to them over some days: rain, a fight at the market, greetings, and on day 3 the goblins come. */
export interface Happening {
  t: number;
  run: (w: Smithy, p: People) => void;
}

export function happenings(seed: number, days: number): Happening[] {
  const out: Happening[] = [];
  for (let d = 0; d < days; d++) {
    const h = (k: string) => hashToFloat(deriveSeed(seed, 'happen', d, k));
    if (h('rain') < 0.6) {
      const from = d * 1440 + Math.floor(480 + h('rain at') * 480);
      const to = from + Math.floor(40 + h('rain for') * 110);
      out.push({ t: from, run: (w, p) => {
        w.state.rain.push({ from, to });
        for (const id of ['brannoc', 'wenna']) p.get(id).notice({ id: `rain${d}`, kind: 'rain', t: from, until: to });
      } });
    }
    const g = d * 1440 + Math.floor(420 + h('greet') * 600);
    out.push({ t: g, run: (_w, p) => p.get('brannoc').notice({ id: `greet${d}`, kind: 'greeting', t: g, data: { who: 'neighbour' } }) });
  }
  const fight = 2 * 1440 + 15 * 60;
  out.push({ t: fight, run: (_w, p) => {
    for (const id of ['brannoc', 'wenna']) p.get(id).notice({ id: 'brawl', kind: 'fight', t: fight, until: fight + 25, place: 'market', data: { near: 0.7 } });
  } });
  const taken = 3 * 1440 + 14 * 60;
  if (days > 3) {
    out.push({ t: taken, run: (w, p) => {
      w.state.taken = true;
      p.get('wenna').notice({ id: 'taken', kind: 'captive', t: taken, lasting: true });
    } });
    // Word reaches him half an hour later.
    out.push({ t: taken + 30, run: (w, p) => {
      w.state.heard = true;
      p.get('brannoc').set('safety', 1, taken + 30);
      p.get('brannoc').notice({ id: 'word', kind: 'news', t: taken + 30, data: { about: 'wenna' } });
    } });
  }
  return out.sort((a, b) => a.t - b.t);
}
