import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Community, audit } from '../src/index';
import { CONFUSABLES, SCHEMA } from './town';

function line(n: number, seed = 1, talk = 0.9): Community {
  const c = new Community({ seed, schema: SCHEMA, confusables: CONFUSABLES });
  for (let i = 0; i < n; i++) c.addPerson({ id: `p${i}`, dispositions: { talkativeness: talk } });
  return c;
}

test('word travels along who meets whom, and only that way', () => {
  const c = line(5);
  c.record({ id: 'k', time: 0, atoms: [{ predicate: 'captive_of', args: { captive: 'p4', captor: 'goblins' } }] });
  c.witness('p0', 'k');
  // p0 meets p1, p1 meets p2, p2 meets p3; p4 meets nobody.
  for (let i = 0; i < 3; i++) c.meet({ a: `p${i}`, b: `p${i + 1}`, time: 60 * (i + 1), minutes: 30 });
  const knows = (id: string) => c.belief(id, { predicate: 'captive_of' }, 300) !== null;
  assert.deepEqual(['p0', 'p1', 'p2', 'p3', 'p4'].map(knows), [true, true, true, true, false]);
  const far = c.belief('p3', { predicate: 'captive_of' }, 300)!;
  assert.deepEqual(far.evidence[0].via, ['p0', 'p1', 'p2', 'p3']);
  assert.ok(far.confidence < c.belief('p1', { predicate: 'captive_of' }, 300)!.confidence, 'less sure with every hop');
  assert.deepEqual(audit(c).problems, []);
});

test('private things are not passed on; nothing is told back to its teller', () => {
  const c = line(2);
  c.record({ id: 'd', time: 0, atoms: [{ predicate: 'owes', args: { debtor: 'p0', creditor: 'p1', coins: 5 } }] });
  c.record({ id: 'g', time: 0, atoms: [{ predicate: 'located_at', args: { subject: 'goblins', place: 'ford' } }] });
  c.witness('p0', 'd');
  c.witness('p0', 'g');
  const said = c.meet({ a: 'p0', b: 'p1', time: 10, minutes: 60 });
  assert.ok(said.length >= 1);
  assert.ok(said.every((s) => s.atom.predicate !== 'owes'));
  assert.ok(said.every((s) => s.speaker === 'p0'), 'p1 has nothing to tell p0 that did not come from p0');
});

test('details change in the retelling, now and then, and more over many hops', () => {
  let changedNear = 0;
  let changedFar = 0;
  const trials = 150;
  for (let seed = 0; seed < trials; seed++) {
    const c = line(6, seed, 1);
    c.record({ id: 's', time: 0, atoms: [{ predicate: 'seen_at', args: { creature: 'troll', place: 'pass', count: 3 } }] });
    c.witness('p0', 's');
    for (let i = 0; i < 5; i++) {
      const ev = c.evidence(`p${i}`, i * 10)[0];
      c.meet({ a: `p${i}`, b: `p${i + 1}`, time: i * 10 + 10, minutes: 0 });
      c.tell(`p${i}`, `p${i + 1}`, ev.id, i * 10 + 10);
    }
    const said = (id: string) => c.evidence(id, 100)[0].atom.args;
    const differs = (a: Record<string, unknown>) => a.creature !== 'troll' || a.count !== 3;
    if (differs(said('p1'))) changedNear++;
    if (differs(said('p5'))) changedFar++;
    const r = audit(c);
    assert.deepEqual(r.problems, []);
  }
  assert.ok(changedNear > 0 && changedNear < trials * 0.25, `one hop: ${changedNear}/${trials}`);
  assert.ok(changedFar > changedNear * 2, `five hops: ${changedFar}/${trials}`);
});

test('a discreet friend keeps quiet about a friend; a gossip does not', () => {
  const tells = (discretion: number) => {
    let n = 0;
    for (let seed = 0; seed < 40; seed++) {
      const c = new Community({ seed, schema: SCHEMA });
      c.addPerson({ id: 'teller', dispositions: { discretion, talkativeness: 1 } });
      c.addPerson({ id: 'friend' });
      c.addPerson({ id: 'hearer' });
      c.acquaint('teller', { other: 'friend', liking: 0.9 }, 0);
      c.record({ id: 't', time: 0, atoms: [{ predicate: 'stole_from', args: { thief: 'friend', victim: 'hearer', thing: 'hen' } }] });
      c.record({ id: 'g', time: 0, atoms: [{ predicate: 'located_at', args: { subject: 'goblins', place: 'ford' } }] });
      c.witness('teller', 't');
      c.witness('teller', 'g');
      const said = c.meet({ a: 'teller', b: 'hearer', time: 10, minutes: 9 });
      if (said.some((s) => s.atom.predicate === 'stole_from')) n++;
    }
    return n;
  };
  const discreet = tells(1);
  const gossip = tells(0);
  assert.ok(gossip >= 2 * discreet && gossip >= discreet + 10, `discreet ${discreet}, gossip ${gossip}`);
});

test('bystanders overhear, less surely', () => {
  const c = line(3);
  c.record({ id: 'g', time: 0, atoms: [{ predicate: 'located_at', args: { subject: 'goblins', place: 'ford' } }] });
  c.witness('p0', 'g');
  c.meet({ a: 'p0', b: 'p1', time: 10, minutes: 0, bystanders: ['p2'] });
  const told = c.tell('p0', 'p1', c.evidence('p0', 10)[0].id, 10, ['p2'])!;
  assert.deepEqual(told.overheard, ['p2']);
  const listener = c.belief('p1', { predicate: 'located_at' }, 10)!;
  const bystander = c.belief('p2', { predicate: 'located_at' }, 10)!;
  assert.ok(bystander.confidence < listener.confidence);
  assert.deepEqual(audit(c).problems, []);
});
