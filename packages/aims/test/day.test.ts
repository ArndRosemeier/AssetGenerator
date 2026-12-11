/**
 * The plan's step 2e: the smith's day runs: work, meals, the inn, rest; and it bends to circumstances.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Person, hourOf } from '../src/index';
import { Smithy, household, smithSpec } from './smithy';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

/** What he is doing every ten minutes (activity@place, or walking). */
function day(p: { now(t: number): { activity: string; place: string; walking: boolean } }, advance: (t: number) => void, from: number, to: number) {
  const out: { t: number; what: string; walking: boolean }[] = [];
  for (let t = from; t < to; t += 10) {
    advance(t);
    const v = p.now(t);
    out.push({ t, what: `${v.activity}@${v.place}`, walking: v.walking });
  }
  return out;
}

const within = <T extends { t: number }>(xs: T[], h0: number, h1: number): T[] => xs.filter((x) => hourOf(x.t) >= h0 && hourOf(x.t) < h1);

test("the smith's day: sleep, breakfast, work, dinner, work, supper, the inn, bed", SLOW, () => {
  for (const seed of [1, 2, 3, 4, 5]) {
    const { people } = household(seed, { ore: 40 });
    const smith = people.get('brannoc');
    const d = day(smith, (t) => people.advance(t), 1440, 2880); // the second day, after a first to settle in
    const at = (h0: number, h1: number, what: string) => within(d, h0, h1).filter((x) => x.what === what).length * 10;
    assert.ok(at(0, 4.5, 'sleep@home') >= 4 * 60, `seed ${seed}: asleep in the small hours`);
    const work = d.filter((x) => x.what.startsWith('work@')).length * 10;
    assert.ok(work >= 7 * 60, `seed ${seed}: a working day (${work} min)`);
    assert.ok(at(9, 11.5, 'work@smithy') + at(9, 11.5, 'work@yard') >= 120, `seed ${seed}: at work in the morning`);
    const meals = (h0: number, h1: number) => within(d, h0, h1).some((x) => x.what.startsWith('eat@'));
    assert.ok(meals(4.5, 8), `seed ${seed}: breakfast`);
    assert.ok(meals(11.5, 14), `seed ${seed}: dinner`);
    assert.ok(meals(17, 21), `seed ${seed}: supper`);
    assert.ok(at(18.5, 23, 'inn@inn') >= 60, `seed ${seed}: an evening at the inn`);
    assert.ok(within(d, 23, 24).every((x) => x.what === 'sleep@home'), `seed ${seed}: in bed by eleven`);
    assert.ok(d.some((x) => x.walking), 'he walks between places');
  }
});

test('the day bends: starving at ten, he eats before noon; with no ore he cannot work', () => {
  const world = new Smithy(1, { ore: 40 });
  const p = new Person(smithSpec(), world, { seed: 1 });
  p.advance(1440 + 10 * 60);
  assert.equal(p.now().activity, 'work');
  p.set('hunger', 1, 1440 + 10 * 60);
  p.advance(1440 + 11.5 * 60);
  const ate = p.state.log.find((e) => e.t > 1440 + 600 && e.what === 'do' && e.activity === 'eat');
  assert.ok(ate && ate.t <= 1440 + 11.5 * 60, 'ate before noon');

  const idle = new Smithy(1);
  idle.state.ore = 0;
  idle.state.coin = 0;
  const q = new Person(smithSpec({ aims: [] }), idle, { seed: 1 });
  q.advance(1440 + 15 * 60);
  assert.ok(!q.state.log.some((e) => e.activity === 'work'));
});

test('his day of rest: on the seventh day he works half as much or less', () => {
  const { people } = household(3, { ore: 80 });
  const smith = people.get('brannoc');
  const d = day(smith, (t) => people.advance(t), 5 * 1440, 7 * 1440);
  const work = (from: number) => d.filter((x) => x.t >= from && x.t < from + 1440 && x.what.startsWith('work@')).length * 10;
  assert.ok(work(6 * 1440) <= work(5 * 1440) / 2, `${work(6 * 1440)} min against ${work(5 * 1440)}`);
});
