import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Community } from '../src/index';
import { SCHEMA } from './town';

const DAY = 1440;
function two(config = {}): Community {
  const c = new Community({ seed: 3, schema: SCHEMA, config });
  c.addPerson({ id: 'ann' });
  c.addPerson({ id: 'bob' });
  return c;
}
const help = (id: string, time: number, helper = 'bob') => ({
  id,
  time,
  atoms: [{ predicate: 'helped', args: { helper, helped: 'ann' } }],
  kind: 'bread',
  roles: { seller: helper, buyer: 'ann' },
  place: 'bakery',
  salience: 0.1,
});

test('small things that repeat become one habit', () => {
  const c = two();
  for (let d = 0; d < 5; d++) {
    c.record(help(`b${d}`, d * DAY + 480));
    c.witness('ann', `b${d}`);
  }
  const r = c.recall('ann', { kind: 'bread' }, 5 * DAY);
  assert.equal(r.length, 1);
  assert.equal(r[0].episode.count, 5);
  assert.equal(r[0].episode.lastTime, 4 * DAY + 480);
});

test('recall fits the cue; the vivid and the recent come first', () => {
  const c = two();
  c.record({ id: 'fight', time: 0, atoms: [], kind: 'fight', roles: { attacker: 'bob', defender: 'ann' }, place: 'ford', salience: 1 });
  c.record({ id: 'chat', time: 10, atoms: [], kind: 'chat', roles: { a: 'bob', b: 'ann' }, place: 'inn', salience: 0.4 });
  c.witness('ann', 'fight');
  c.witness('ann', 'chat');
  const aboutBob = c.recall('ann', { entities: ['bob'] }, 3 * DAY);
  assert.deepEqual(aboutBob.map((r) => r.episode.kind), ['fight', 'chat']);
  assert.deepEqual(c.recall('ann', { place: 'inn' }, 3 * DAY).map((r) => r.episode.kind), ['chat']);
  assert.equal(c.recall('ann', { kind: 'wedding' }, 3 * DAY).length, 0);
  // Two months later the chat is gone and the fight is not.
  const later = c.recall('ann', { entities: ['bob'] }, 60 * DAY);
  assert.deepEqual(later.map((r) => r.episode.kind), ['fight']);
});

test('a full memory lets the faintest go', () => {
  const c = two({ episodeCapacity: 4 });
  for (let i = 0; i < 6; i++) {
    c.record({ id: `e${i}`, time: i * 60, atoms: [], kind: `k${i}`, roles: { x: 'bob' }, salience: i === 0 ? 1 : 0.5 });
    c.witness('ann', `e${i}`);
  }
  const kinds = c.recall('ann', {}, 400, 10).map((r) => r.episode.kind).sort();
  assert.equal(kinds.length, 4);
  assert.ok(kinds.includes('k0'), 'the vivid first one is kept');
  assert.ok(kinds.includes('k5'), 'the newest is kept');
});

test('memories fade on a seeded clock: the same person forgets the same way every run, people differ', () => {
  const lives = (seed: number) => {
    const c = new Community({ seed, schema: SCHEMA });
    for (const id of ['ann', 'bob']) c.addPerson({ id });
    c.record({ id: 'g', time: 0, atoms: [{ predicate: 'located_at', args: { subject: 'goblins', place: 'ford' } }] });
    c.witness('ann', 'g');
    c.witness('bob', 'g');
    return [c.evidence('ann', 0)[0].strength.halfLife, c.evidence('bob', 0)[0].strength.halfLife];
  };
  assert.deepEqual(lives(11), lives(11));
  const [a, b] = lives(11);
  assert.notEqual(a, b);
});
