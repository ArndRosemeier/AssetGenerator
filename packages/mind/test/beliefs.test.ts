import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Community } from '../src/index';
import { SCHEMA } from './town';

const H = 60;
function four(): Community {
  const c = new Community({ seed: 7, schema: SCHEMA });
  for (const id of ['ann', 'bob', 'cat', 'dan']) c.addPerson({ id });
  return c;
}
const goblinsAt = (place: string) => ({ predicate: 'located_at', args: { subject: 'goblins', place } });

test('a person knows only what they saw or were told', () => {
  const c = four();
  c.record({ id: 'g1', time: 10, atoms: [goblinsAt('old_mill')] });
  assert.equal(c.belief('ann', { predicate: 'located_at' }, 20), null, 'nobody knows before perceiving');
  c.witness('ann', 'g1');
  const b = c.belief('ann', { predicate: 'located_at', args: { subject: 'goblins' } }, 20)!;
  assert.equal(b.atom.args.place, 'old_mill');
  assert.equal(b.firstHand, true);
  assert.equal(b.evidence[0].source.kind, 'saw');
  assert.equal(c.belief('bob', { predicate: 'located_at' }, 20), null);
});

test('told things are testimony: the source is kept and the teller weighed', () => {
  const c = four();
  c.record({ id: 'g1', time: 10, atoms: [goblinsAt('old_mill')] });
  const [seen] = c.witness('ann', 'g1');
  c.meet({ a: 'ann', b: 'bob', time: 30, minutes: 0 });
  const told = c.tell('ann', 'bob', seen.id, 30)!;
  assert.ok(told);
  const b = c.belief('bob', { predicate: 'located_at' }, 31)!;
  assert.equal(b.firstHand, false);
  assert.equal(b.evidence[0].source.speaker, 'ann');
  assert.deepEqual(b.evidence[0].via, ['ann', 'bob']);
  assert.ok(b.confidence < c.belief('ann', { predicate: 'located_at' }, 31)!.confidence);
  // Trust in the teller moves the belief.
  const before = b.confidence;
  c.acquaint('bob', { other: 'ann', trust: 0.9 }, 32);
  assert.ok(c.belief('bob', { predicate: 'located_at' }, 32)!.confidence > before);
});

test('independent witnesses add up; the same story heard twice does not', () => {
  const c = four();
  c.record({ id: 'g1', time: 10, atoms: [goblinsAt('old_mill')] });
  const [a] = c.witness('ann', 'g1');
  const [b] = c.witness('bob', 'g1');
  c.meet({ a: 'ann', b: 'cat', time: 20, minutes: 0 });
  c.tell('ann', 'cat', a.id, 20);
  const once = c.belief('cat', { predicate: 'located_at' }, 21)!.confidence;
  c.meet({ a: 'ann', b: 'dan', time: 22, minutes: 0 });
  c.tell('ann', 'dan', a.id, 22);
  c.meet({ a: 'dan', b: 'cat', time: 25, minutes: 0 });
  c.tell('dan', 'cat', c.evidence('dan', 25)[0].id, 25);
  const sameEyes = c.belief('cat', { predicate: 'located_at' }, 26)!.confidence;
  assert.ok(Math.abs(sameEyes - once) < 0.02, `same witness behind both: ${once} -> ${sameEyes}`);
  c.meet({ a: 'bob', b: 'cat', time: 27, minutes: 0 });
  c.tell('bob', 'cat', b.id, 27);
  const two = c.belief('cat', { predicate: 'located_at' }, 28)!.confidence;
  assert.ok(two > sameEyes + 0.1, `a second pair of eyes: ${sameEyes} -> ${two}`);
});

test('newer news beats older about things that change; close rivals make a conflict', () => {
  const c = four();
  c.record({ id: 'g1', time: 0, atoms: [goblinsAt('old_mill')] });
  c.record({ id: 'g2', time: 5 * H, atoms: [goblinsAt('ford')] });
  c.witness('ann', 'g1');
  c.witness('bob', 'g2');
  c.meet({ a: 'ann', b: 'cat', time: 6 * H, minutes: 0 });
  c.tell('ann', 'cat', c.evidence('ann', 6 * H)[0].id, 6 * H);
  c.meet({ a: 'bob', b: 'cat', time: 6 * H, minutes: 0 });
  c.tell('bob', 'cat', c.evidence('bob', 6 * H)[0].id, 6 * H);
  const b = c.belief('cat', { predicate: 'located_at' }, 6 * H)!;
  assert.equal(b.atom.args.place, 'ford', 'goblins move; the later sighting wins');
  assert.equal(b.rivals[0].atom.args.place, 'old_mill');

  // Two claims about the same time, equally sure: torn.
  const d = four();
  d.record({ id: 'x', time: 0, atoms: [goblinsAt('old_mill')] });
  d.record({ id: 'y', time: 0, atoms: [goblinsAt('ford')] });
  d.witness('ann', 'x');
  d.witness('bob', 'y');
  for (const [s, e] of [['ann', 'x'], ['bob', 'y']] as const) {
    d.meet({ a: s, b: 'cat', time: 10, minutes: 0 });
    d.tell(s, 'cat', d.evidence(s, 10).find((v) => v.origin.happening === e)!.id, 10);
  }
  assert.equal(d.belief('cat', { predicate: 'located_at' }, 10)!.conflict, true);
});

test('seeing for oneself settles hearsay: a teller proved wrong is trusted less', () => {
  const c = four();
  c.record({ id: 'g1', time: 0, atoms: [goblinsAt('old_mill')] });
  c.record({ id: 'g2', time: 0, atoms: [goblinsAt('ford')] });
  c.witness('ann', 'g1');
  c.witness('bob', 'g2');
  c.meet({ a: 'ann', b: 'cat', time: 10, minutes: 0 });
  c.tell('ann', 'cat', c.evidence('ann', 10)[0].id, 10);
  c.meet({ a: 'bob', b: 'cat', time: 10, minutes: 0 });
  c.tell('bob', 'cat', c.evidence('bob', 10)[0].id, 10);
  c.witness('cat', 'g2', { time: 30 });
  const ann = c.relation('cat', 'ann', 30)!;
  const bob = c.relation('cat', 'bob', 30)!;
  assert.ok(ann.trust < 0, `ann told cat wrong: ${ann.trust}`);
  assert.ok(bob.trust > 0, `bob told cat right: ${bob.trust}`);
  assert.equal(c.belief('cat', { predicate: 'located_at' }, 30)!.atom.args.place, 'ford');
});

test('memories fade: confidence falls, then it is forgotten; salient things last longer', () => {
  const c = four();
  c.record({ id: 'g1', time: 0, atoms: [goblinsAt('old_mill')] });
  c.record({ id: 'k', time: 0, atoms: [{ predicate: 'captive_of', args: { captive: 'dan', captor: 'goblins' } }] });
  c.witness('ann', 'g1');
  c.witness('ann', 'k');
  const day = 1440;
  const at = (t: number, p: string) => c.belief('ann', { predicate: p }, t)?.confidence ?? 0;
  assert.ok(at(day, 'located_at') < at(0, 'located_at'));
  assert.equal(at(60 * day, 'located_at'), 0, 'where the goblins were two months ago is gone');
  assert.ok(at(20 * day, 'captive_of') > 0, 'a captive taken is remembered');
});

test('asking is pure: a mind asked every minute is the mind never asked', () => {
  const run = (ask: boolean) => {
    const c = four();
    c.record({ id: 'g1', time: 0, atoms: [goblinsAt('old_mill')] });
    c.witness('ann', 'g1');
    for (let t = 0; t < 600; t++) if (ask) c.beliefs('ann', undefined, t), c.recall('ann', {}, t), c.relations('ann', t);
    return JSON.stringify(c.snapshot(600));
  };
  assert.equal(run(true), run(false));
});

test('a mind takes its events in time order', () => {
  const c = four();
  c.record({ id: 'g1', time: 100, atoms: [goblinsAt('old_mill')] });
  c.witness('ann', 'g1');
  c.record({ id: 'g0', time: 50, atoms: [goblinsAt('ford')] });
  assert.throws(() => c.witness('ann', 'g0'), /already lived/);
  assert.throws(() => c.witness('bob', 'g1', { time: 10 }), /before it happened/);
});
