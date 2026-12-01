/**
 * Goals formed from concerns: a trouble the person believes in (someone dear taken) gives rise to goals that cope
 * with it in different ways (go after them, ask for help), weighed by the person's nature; when the trouble is over
 * or they are talked out of it the goal is dropped; and it all ends the same however often they are advanced.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  type Beliefs, type Concern, type Domain, type DoStep, type GoalSpec, People, Person, consider, curves, inputs,
} from '../src/index';
import { DOMAIN, Smithy, smithSpec } from './smithy';

const H = (day: number, hour: number) => day * 1440 + hour * 60;

/** Two ways to cope with someone dear taken: go after them yourself, or ask for help first. */
const GOALS: GoalSpec[] = [
  {
    id: 'go_after', on: 'taken', task: 'go_after', priority: 3, weight: 3, leans: { boldness: 1.5, caution: -1.5 },
    considerations: [
      consider('how dear', inputs.concern(), curves.rising),
      consider('not talked out of it', inputs.concern('persuaded'), curves.no),
      consider('nobody else gone', inputs.concern('helped'), { kind: 'linear', slope: -0.8, offset: 1 }),
    ],
  },
  {
    id: 'seek_help', on: 'taken', task: 'seek_help', priority: 3, weight: 3, leans: { caution: 1.5, sociability: 0.5 },
    considerations: [
      consider('how dear', inputs.concern(), curves.rising),
      consider('not asked yet', inputs.concern('asked'), curves.no),
      consider('not talked out of it', inputs.concern('persuaded'), curves.no),
    ],
  },
];

const GOAL_DOMAIN: Domain = {
  tasks: {
    ...DOMAIN.tasks,
    go_after: {
      kind: 'compound', methods: [
        { name: 'find out where first', pre: (b, a) => !b[`held_at:${a.who}`], subtasks: (_b, a) => ['ask_around_for', { task: 'go_after', args: a, later: true }] },
        { name: 'go', subtasks: (_b, a) => [{ task: 'free', args: a }] },
      ],
    },
    ask_around_for: { kind: 'primitive', activity: 'ask', place: 'inn', minutes: 30 },
    free: { kind: 'primitive', activity: 'fight', place: (b, a) => String(b[`held_at:${a.who}`]), minutes: 30, outdoors: true, pre: (b, a) => !!b[`held_at:${a.who}`] },
    seek_help: { kind: 'compound', methods: [{ name: 'ask at the inn', subtasks: (_b, a) => [{ task: 'plead', args: a }] }] },
    plead: { kind: 'primitive', activity: 'plead', place: 'inn', minutes: 20 },
  },
};

interface Trouble { taken: boolean; heard: number | null; asked: boolean; persuaded: boolean; where: boolean }

class Troubled extends Smithy {
  trouble: Trouble = { taken: false, heard: null, asked: false, persuaded: false, where: false };
  override readonly domain = GOAL_DOMAIN;
  concerns(id: string, t: number): Concern[] {
    const tr = this.trouble;
    if (id !== 'brannoc' || !tr.taken || tr.heard === null || tr.heard > t) return [];
    return [{ kind: 'taken', key: 'wenna', args: { who: 'wenna' }, stake: 1, data: { asked: tr.asked, persuaded: tr.persuaded, helped: false } }];
  }
  override beliefs(id: string): Beliefs {
    return { ...super.beliefs(id), 'held_at:wenna': this.trouble.where ? 'cave' : null };
  }
  override perform(id: string, step: DoStep, t: number): boolean {
    if (step.task === 'ask_around_for') return (this.trouble.where = true), true;
    if (step.task === 'plead') return (this.trouble.asked = true), true;
    if (step.task === 'free') return (this.trouble.taken = false), true;
    return super.perform(id, step, t);
  }
}

function brannoc(leanings: Record<string, number>, seed = 1) {
  const world = new Troubled(seed, { ore: 40, leanings: { brannoc: leanings } });
  const p = new Person(smithSpec({ goals: GOALS, memory: 400 }), world, { seed });
  return { world, p };
}

const BOLD = { boldness: 2, caution: 0.5, sociability: 1 };
const CAUTIOUS = { boldness: 0.5, caution: 2.2, sociability: 1.3 };

function hears(world: Troubled, p: Person, t: number) {
  world.trouble.taken = true;
  world.trouble.heard = t;
  p.notice({ id: 'word', kind: 'news', t, data: { about: 'wenna' } });
}

test('no trouble, no goal: concerns form goals only while they are believed', () => {
  const { p } = brannoc(BOLD);
  p.advance(H(1, 12));
  assert.ok(!p.state.log.some((e) => e.what === 'plan'));
});

test('the same trouble: the bold go after her, the cautious go to ask for help', () => {
  for (const seed of [1, 2, 3, 4, 5]) {
    for (const [lean, aim] of [[BOLD, 'go_after:wenna'], [CAUTIOUS, 'seek_help:wenna']] as const) {
      const { world, p } = brannoc(lean, seed);
      const t = H(1, 10);
      p.advance(t);
      hears(world, p, t);
      p.advance(t + 1);
      assert.equal(p.state.plan?.aim, aim, `seed ${seed}`);
      assert.equal(p.now().aim, aim);
    }
  }
});

test('the bold find out where she is held, go there and free her; the goal ends with the trouble', () => {
  const { world, p } = brannoc(BOLD);
  const t = H(1, 10);
  p.advance(t);
  hears(world, p, t);
  p.advance(t + 1);
  assert.equal(p.now().activity, 'ask');
  p.advance(t + 600);
  const log = p.state.log.filter((e) => e.t >= t && e.aim === 'go_after:wenna').map((e) => `${e.what}:${e.activity ?? ''}`);
  assert.deepEqual(log.slice(0, 4), ['plan:', 'do:ask', 'do:fight', 'achieved:']);
  assert.equal(world.trouble.taken, false);
  assert.equal(p.state.plan, null);
});

test('having asked for help, the cautious leave the going to others and take up their day', () => {
  const { world, p } = brannoc(CAUTIOUS);
  const t = H(1, 10);
  p.advance(t);
  hears(world, p, t);
  p.advance(t + 600);
  const aims = p.state.log.filter((e) => e.what === 'achieved').map((e) => e.aim);
  assert.deepEqual(aims, ['seek_help:wenna']);
  assert.equal(world.trouble.asked, true);
  assert.ok(p.state.log.some((e) => e.t > t && e.what === 'do' && e.activity === 'work'));
});

test('talked out of it: the goal is dropped at the next decision and the day goes on', () => {
  const { world, p } = brannoc(BOLD);
  const t = H(1, 10);
  p.advance(t);
  hears(world, p, t);
  p.advance(t + 5);
  assert.equal(p.state.plan?.aim, 'go_after:wenna');
  world.trouble.persuaded = true;
  p.reconsider(t + 6);
  p.advance(t + 7);
  assert.equal(p.state.plan, null);
  assert.ok(p.state.log.some((e) => e.what === 'dropped' && e.aim === 'go_after:wenna'));
  assert.notEqual(p.now().source, 'aim');
});

test('a goal under way ends the same advanced every minute, once, or saved and restored', () => {
  const run = (stride: number, save: boolean) => {
    const world = new Troubled(7, { ore: 40, leanings: { brannoc: CAUTIOUS } });
    let p = new Person(smithSpec({ goals: GOALS, memory: 400 }), world, { seed: 7 });
    let people = new People([p]);
    const t0 = H(1, 9.5), end = H(2, 12);
    people.advance(t0);
    hears(world, p, t0);
    for (let t = t0; t < end; t += stride) {
      people.advance(Math.min(end, t + stride));
      if (save) {
        p = new Person(p.spec, world, { seed: 7, state: JSON.parse(JSON.stringify(p.snapshot())) });
        people = new People([p]);
      }
    }
    people.advance(end);
    return JSON.stringify(p.snapshot());
  };
  const once = run(10000, false);
  assert.equal(run(1, false), once);
  assert.equal(run(97, true), once);
});
