/**
 * Cost: sixty people (thirty smiths and thirty of their children, each with their own shifted habits) through a
 * whole day with rain, every decision scored in full. The README quotes the time this prints.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { People, Person, type World, habitsFor } from '../src/index';
import { Smithy, daughterSpec, smithSpec } from './smithy';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

test('sixty people, one day: milliseconds', SLOW, () => {
  const run = () => {
    const base = new Smithy(1, { ore: 1e6 });
    base.state.rain.push({ from: 600, to: 700 });
    const as = (id: string) => (id.startsWith('smith') ? 'brannoc' : 'wenna');
    const world: World = {
      walk: (a, b) => base.walk(a, b),
      opportunities: (id) => base.opportunities(as(id)),
      beliefs: (id) => base.beliefs(as(id)),
      weather: (id, t) => base.weather(id, t),
      domain: base.domain,
    };
    let decisions = 0;
    const onDecision = () => void decisions++;
    const people = new People();
    for (let i = 0; i < 30; i++) {
      for (const [id, spec] of [[`smith${i}`, smithSpec()], [`child${i}`, daughterSpec()]] as const) {
        const p = new Person({ ...spec, id, habits: habitsFor(spec.habits!, 1, id) }, world, { seed: 1, onDecision });
        p.notice({ id: 'rain', kind: 'rain', t: 600, until: 700 });
        people.add(p);
      }
    }
    const t0 = performance.now();
    people.advance(1440);
    return { ms: performance.now() - t0, decisions };
  };
  run(); // warm up
  const { ms, decisions } = run();
  console.log(`aims: 60 people, one day: ${decisions} decisions in ${ms.toFixed(1)} ms (${((ms / decisions) * 1000).toFixed(1)} µs each)`);
  assert.ok(decisions > 60 * 15, `${decisions} decisions`);
  assert.ok(ms < 1000, `${ms} ms`);
});
