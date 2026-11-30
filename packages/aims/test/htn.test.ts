/**
 * Plans: an HTN domain over the person's beliefs, decomposed SHOP-style, carried out step by step and replanned
 * when a step fails. The two aims of the plan's smith: ore from the next village, and his daughter back.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { type Domain, Person, plan } from '../src/index';
import { DOMAIN, Smithy, household, smithSpec } from './smithy';

const H = (day: number, hour: number) => day * 1440 + hour * 60;
const steps = (p: ReturnType<typeof plan>) => p?.steps.map((s) => (s.kind === 'do' ? `${s.task}@${s.place}` : `later:${s.task}`));

test('fetch ore: buy it in the next village if he has the coin, else dig it at the mine', () => {
  const rich = plan(DOMAIN, 'fetch_ore', { coin: 12, ore: 1, carried: 0 });
  assert.deepEqual(steps(rich), ['buy_ore@village', 'unload@smithy']);
  assert.deepEqual(rich!.methods, ['fetch_ore/buy it in the village']);
  assert.deepEqual(steps(plan(DOMAIN, 'fetch_ore', { coin: 2, ore: 1 })), ['dig_ore@mine', 'unload@smithy']);
  assert.deepEqual(steps(plan(DOMAIN, 'fetch_ore', { coin: 12, ore: 1, village_has_ore: false })), ['dig_ore@mine', 'unload@smithy'], 'he knows the village has none');
});

test('the planner backtracks: a method whose later subtask cannot be planned gives way to the next', () => {
  const d: Domain = {
    tasks: {
      supper: { kind: 'compound', methods: [
        { name: 'cook', subtasks: ['buy_meat', 'cook'] },
        { name: 'eat out', subtasks: ['eat_at_inn'] },
      ] },
      buy_meat: { kind: 'primitive', activity: 'buy', place: 'market', minutes: 10, effects: () => ({ meat: true }) },
      cook: { kind: 'primitive', activity: 'cook', place: 'home', minutes: 40, pre: (b) => !!b.meat && !!b.fire },
      eat_at_inn: { kind: 'primitive', activity: 'eat', place: 'inn', minutes: 30 },
    },
  };
  assert.deepEqual(steps(plan(d, 'supper', { fire: true })), ['buy_meat@market', 'cook@home']);
  assert.deepEqual(steps(plan(d, 'supper', { fire: false })), ['eat_at_inn@inn']);
  assert.equal(plan({ tasks: { loop: { kind: 'compound', methods: [{ name: 'again', subtasks: ['loop'] }] } } }, 'loop', {}), null, 'bounded');
});

test('the rescue: ask around first, then the old axe, then where she is believed held', () => {
  const unknown = plan(DOMAIN, 'rescue', { has_axe: false });
  assert.deepEqual(steps(unknown), ['ask_around@inn', 'later:rescue'], 'the rest waits for what he learns');
  assert.deepEqual(steps(plan(DOMAIN, 'rescue', { held_at: 'cave', has_axe: false })), ['fetch_axe@attic', 'free_her@cave']);
  assert.deepEqual(steps(plan(DOMAIN, 'rescue', { held_at: 'old_mill', has_axe: true })), ['free_her@old_mill'], 'where he believes, not where she is');
});

test('a step fails and he replans: the village has no ore that day, so he walks on to the mine', () => {
  const world = new Smithy(1, { ore: 1 });
  world.state.dry = [1];
  const p = new Person(smithSpec({ memory: 400 }), world, { seed: 1, start: H(1, 5.5) });
  p.advance(H(1, 20));
  const what = p.state.log.filter((e) => e.aim === 'fetch_ore').map((e) => `${e.what}${e.activity ? ` ${e.activity}@${e.place}` : ''}`);
  assert.deepEqual(what, ['plan', 'do buy@village', 'failed buy@village', 'replan', 'do dig@mine', 'do unload@smithy', 'achieved']);
  assert.ok(world.state.ore > 1, 'ore in the smithy');
});

test('his daughter is taken: he asks around at the inn, takes the old axe and goes; she comes home', () => {
  const { world, people } = household(7, { ore: 40 });
  const smith = people.get('brannoc');
  const wenna = people.get('wenna');
  (smith.spec as { memory?: number }).memory = 400;
  const t = H(1, 14);
  people.advance(t);
  world.state.taken = true;
  wenna.notice({ id: 'taken', kind: 'captive', t, lasting: true });
  people.advance(t + 30);
  world.state.heard = true;
  smith.set('safety', 1, t + 30);
  smith.notice({ id: 'word', kind: 'news', t: t + 30 });
  people.advance(t + 31);
  assert.equal(smith.now().aim, 'rescue');
  assert.equal(smith.now().activity, 'ask');
  assert.equal(smith.now().place, 'inn');
  people.advance(H(1, 23));
  const what = smith.state.log.filter((e) => e.aim === 'rescue').map((e) => `${e.what}${e.activity ? ` ${e.activity}@${e.place}` : ''}`);
  assert.deepEqual(what, ['plan', 'do ask@inn', 'do fetch@attic', 'do fight@cave', 'achieved']);
  assert.equal(world.state.taken, false);
  assert.ok(smith.need('safety') < 0.01, 'at ease again');
  assert.ok(wenna.state.log.some((e) => e.what === 'do' && e.t > t + 60), 'she goes on with her day');
});

test('talked out of it: on the way, persuaded to leave it, he drops the plan and goes home', () => {
  const world = new Smithy(1, { ore: 40 });
  const p = new Person(smithSpec({ memory: 400 }), world, { seed: 1 });
  const t = H(1, 10);
  p.advance(t);
  world.state.taken = true;
  world.state.heard = true;
  world.state.heldAtKnown = true;
  p.set('safety', 1, t);
  p.notice({ id: 'word', kind: 'news', t });
  p.advance(t + 3);
  assert.equal(p.now().aim, 'rescue');
  assert.equal(p.now().activity, 'fetch', 'he knows where; the axe first');
  p.advance(t + 30);
  assert.equal(p.now().activity, 'fight');
  assert.ok(p.now().walking, 'on his way to the cave');
  // The player catches him up and talks him out of it.
  world.state.persuaded = true;
  p.reconsider(t + 30);
  p.advance(t + 31);
  assert.equal(p.now().aim, undefined);
  assert.ok(p.state.log.some((e) => e.what === 'dropped' && e.aim === 'rescue'));
  assert.equal(p.state.plan, null);
});

test('someone else is going: he does not take it up himself', () => {
  const world = new Smithy(1, { ore: 40 });
  world.state.taken = world.state.heard = world.state.helper = true;
  const p = new Person(smithSpec(), world, { seed: 1, start: H(1, 9) });
  p.set('safety', 1, H(1, 9));
  p.advance(H(1, 18));
  assert.ok(!p.state.log.some((e) => e.aim === 'rescue'));
});
