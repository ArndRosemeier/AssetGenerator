/**
 * Curves, needs and scoring: the parts the day is made of.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  type Situation, considerAll, consider, curveAt, curves, habit, habitsFor, inputs, leaningsFactor, needAt, ratesFor, retouch,
} from '../src/index';
import { Smithy, smithSpec } from './smithy';
import { Person } from '../src/index';

const close = (a: number, b: number, eps = 1e-9) => assert.ok(Math.abs(a - b) <= eps, `${a} vs ${b}`);

test('response curves: the usual shapes, clamped to 0..1, points round the clock', () => {
  close(curveAt(curves.rising, 0.3), 0.3);
  close(curveAt(curves.falling, 0.3), 0.7);
  close(curveAt({ kind: 'logistic', mid: 0.5, steepness: 10 }, 0.5), 0.5);
  close(curveAt({ kind: 'logistic', mid: 0.5, steepness: 10 }, 0.8), 1 / (1 + Math.exp(-3)), 1e-11);
  close(curveAt({ kind: 'bell', mid: 0.5, width: 0.2 }, 0.7), 0.5);
  close(curveAt({ kind: 'power', exponent: 2 }, 0.5), 0.25, 1e-11);
  assert.equal(curveAt({ kind: 'linear', slope: 3 }, 0.9), 1);
  assert.equal(curveAt({ kind: 'linear', slope: -3 }, 0.9), 0);
  assert.equal(curveAt(curves.yes, 0.6), 1);
  assert.equal(curveAt(curves.no, 0.6), 0);
  const day = { kind: 'points', points: [[6, 0], [18, 1]], wrap: 24 } as const;
  close(curveAt(day, 12), 0.5);
  close(curveAt(day, 0), 0.5, 1e-12); // from 18 (1) round midnight to 6 (0)
  close(curveAt(day, 21), 0.75);
  close(curveAt(day, 24 + 12), 0.5);
});

test('compensation (IAUS): more considerations are not punished for their number alone', () => {
  const s = {} as Situation;
  const half = consider('half', () => 0.5, curves.rising);
  close(considerAll([half], s), 0.5);
  // Each 0.5 lifted by (1 - 1/3) of what it lacks: 0.5 + 0.5 * 2/3 * 0.5.
  close(considerAll([half, half, half], s), (0.5 + 0.5 * (2 / 3) * 0.5) ** 3);
  assert.ok(considerAll([half, half, half], s) > 0.5 ** 3 * 2);
  // Any one that says no says no to the whole.
  assert.equal(considerAll([half, consider('no', () => 0, curves.rising), half], s), 0);
});

test('leanings scale a candidate: as given, by half, or the other way', () => {
  const l = (n: string) => ({ diligence: 1.6, caution: 2 })[n] ?? 1;
  close(leaningsFactor({ diligence: 1 }, l), 1.6);
  close(leaningsFactor({ diligence: 0.5 }, l), 1.3);
  close(leaningsFactor({ caution: -1 }, l), 0.5);
  close(leaningsFactor({ curiosity: 1 }, l), 1);
});

test('needs change in closed form: reading never changes them', () => {
  const rates = ratesFor({ hunger: { rise: 0.06 }, rest: { rise: 0.03 } }, { minutes: 30, relieves: { hunger: 0.6 }, costs: { rest: 0.06 } });
  close(rates.hunger, 0.001 - 0.02);
  const n = { value: 0.5, at: 0, rate: rates.hunger };
  const before = JSON.stringify(n);
  close(needAt(n, 15), 0.5 - 0.019 * 15);
  needAt(n, 1e6);
  assert.equal(JSON.stringify(n), before, 'read, not changed');
  assert.equal(needAt(n, 1e6), 0, 'held at 0');
  retouch(n, 20, 0.001);
  close(needAt(n, 20), 0.5 - 0.019 * 20);
  close(needAt(n, 80), 0.5 - 0.019 * 20 + 0.06);
});

test('a habit is a preference over the hours; days off count less; people are shifted out of step', () => {
  const h = habit({ hours: [[6, 0], [7, 1], [17, 1], [18, 0]], off: (d) => d % 7 === 6 });
  const at = (hour: number, day = 0) => curveAt(h.curve, h.input({ hour, day } as Situation));
  assert.equal(at(12), 1);
  assert.equal(at(3), 0);
  close(at(6.5), 0.5);
  close(at(12, 6), 0.1);
  const a = habitsFor({ work: { hours: [[7, 1], [17, 0]] } }, 1, 'brannoc');
  const b = habitsFor({ work: { hours: [[7, 1], [17, 0]] } }, 1, 'oswin');
  assert.notEqual(a.work.hours[0][0], b.work.hours[0][0]);
  assert.ok(Math.abs(a.work.hours[0][0] - 7) <= 0.5);
});

test('explainable: every candidate with each consideration, its curve and every multiplier', () => {
  const world = new Smithy(1);
  const p = new Person(smithSpec(), world, { seed: 1, start: 9 * 60 });
  const options = p.explain(9 * 60);
  const work = options.find((o) => o.key === 'work@smithy')!;
  assert.ok(work, 'the forge is weighed');
  assert.deepEqual(work.parts.map((x) => x.name), ['duty', 'walk', 'rain on him', 'not starving', 'not dropping', 'habit']);
  const product = work.parts.reduce((a, x) => a * x.compensated, 1);
  close(work.base, product);
  close(work.score, work.base * work.weight * work.leanings * work.lawful * work.inertia * work.variation);
  assert.ok(work.variation > 0.94 && work.variation < 1.06);
  assert.equal(options[0].key.startsWith('work@'), true, `at nine he would work: ${options.slice(0, 3).map((o) => `${o.key} ${o.score.toFixed(3)}`)}`);
  const sleep = options.find((o) => o.key === 'sleep@home')!;
  assert.ok(sleep.score < work.score / 3);
});

test('what is not theirs is not done unless they would trespass', () => {
  const world = new Smithy(1);
  const theft = { activity: 'eat', place: 'market', minutes: 10, relieves: { hunger: 0.8 }, lawful: false };
  world.opportunities = ((orig) => (id: string) => [...orig.call(world, id), theft])(world.opportunities);
  const honest = new Person(smithSpec(), world, { seed: 1, start: 12 * 60 });
  assert.equal(honest.explain().find((o) => o.key === 'eat@market')!.score, 0);
  const desperate = new Person(smithSpec({ trespass: 0.5 }), world, { seed: 1, start: 12 * 60 });
  const o = desperate.explain().find((x) => x.key === 'eat@market')!;
  assert.equal(o.lawful, 0.5);
  assert.ok(o.score > 0);
});

test('two people with the same habits do not act in lockstep', () => {
  const world = new Smithy(1);
  const starts = (id: string) => {
    const p = new Person(smithSpec({ id, habits: habitsFor(smithSpec().habits!, 5, id) }), world, { seed: 5 });
    p.advance(1440);
    return p.state.log.filter((e) => e.what === 'do').map((e) => Math.round(e.t));
  };
  const a = starts('brannoc');
  const b = starts('oswin');
  assert.ok(a.length > 5 && b.length > 5);
  assert.notDeepEqual(a, b);
});

test('reading a person changes nothing', () => {
  const p = new Person(smithSpec(), new Smithy(1), { seed: 1 });
  p.advance(600);
  const before = JSON.stringify(p.snapshot());
  for (let t = 600; t < 2000; t += 7) p.now(t), p.needs(t), p.explain(t), inputs;
  assert.equal(JSON.stringify(p.snapshot()), before);
});
