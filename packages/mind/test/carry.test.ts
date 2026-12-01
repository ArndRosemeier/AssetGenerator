import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Community, audit } from '../src/index';
import { CONFUSABLES, SCHEMA } from './town';

/** Two settlements, each its own community; the carter belongs to both. */
function two(seed = 1) {
  const town = new Community({ seed, schema: SCHEMA, confusables: CONFUSABLES });
  const village = new Community({ seed: seed + 100, schema: SCHEMA, confusables: CONFUSABLES });
  for (const id of ['smith', 'innkeeper', 'carter']) town.addPerson({ id, dispositions: { talkativeness: 0.9 } });
  for (const id of ['headman', 'widow']) village.addPerson({ id, dispositions: { talkativeness: 0.9 } });
  village.addPerson({ id: 'carter', dispositions: { talkativeness: 0.9 } });
  return { town, village };
}

test('word goes to another settlement only with someone who goes there, and arrives when they do', () => {
  const { town, village } = two();
  town.record({ id: 'k', time: 0, atoms: [{ predicate: 'captive_of', args: { captive: 'smith', captor: 'goblins' } }] });
  town.witness('innkeeper', 'k');
  town.meet({ a: 'innkeeper', b: 'carter', time: 60, minutes: 30 });
  assert.ok(town.belief('carter', { predicate: 'captive_of' }, 70), 'the carter heard it at the inn');
  // He sets out next morning and comes to the village a day later.
  const w = town.carried('carter', 600, { from: 'town' });
  assert.ok(w.pieces.some((p) => p.atom.predicate === 'captive_of'));
  assert.equal(village.belief('headman', { predicate: 'captive_of' }, 2000), null, 'nobody there knows before he comes');
  village.arrive(JSON.parse(JSON.stringify(w)), 2040);
  village.meet({ a: 'carter', b: 'headman', time: 2100, minutes: 40 });
  const b = village.belief('headman', { predicate: 'captive_of' }, 2200)!;
  assert.ok(b, 'the headman has it from the carter');
  assert.deepEqual(b.evidence[0].via, ['innkeeper', 'carter', 'headman']);
  assert.ok(b.confidence < town.belief('carter', { predicate: 'captive_of' }, 2200)!.confidence, 'less sure than at home');
  assert.deepEqual(audit(village).problems, []);
  assert.deepEqual(audit(town).problems, []);
});

test('a witness who travels keeps it as seen; carrying it home again changes nothing', () => {
  const { town, village } = two();
  village.record({ id: 's', time: 0, atoms: [{ predicate: 'seen_at', args: { creature: 'troll', place: 'pass', count: 3 } }] });
  village.witness('carter', 's');
  const back = village.carried('carter', 100, { from: 'village' });
  town.arrive(back, 400);
  const ev = town.evidence('carter', 400).find((e) => e.atom.predicate === 'seen_at')!;
  assert.equal(ev.certainty, 'confirmed');
  assert.equal(town.evidence('carter', 400).length, 1);
  town.arrive(back, 500);
  assert.equal(town.evidence('carter', 500).length, 1, 'not taken in twice');
  assert.deepEqual(audit(town).problems, []);
});

test('nothing private goes along; arrivals are saved and still vouch for what came with them', () => {
  const { town, village } = two();
  town.record({ id: 'd', time: 0, atoms: [{ predicate: 'owes', args: { debtor: 'carter', creditor: 'smith', coins: 5 } }] });
  town.witness('carter', 'd');
  assert.equal(town.carried('carter', 10, { from: 'town' }).pieces.length, 0);
  town.record({ id: 'w', time: 0, atoms: [{ predicate: 'located_at', args: { subject: 'smith', place: 'forge' } }] });
  town.witness('carter', 'w');
  assert.equal(town.carried('carter', 10, { from: 'town', keep: (a) => a.predicate !== 'located_at' }).pieces.length, 0, 'only what is worth taking');
  town.record({ id: 'g', time: 0, atoms: [{ predicate: 'located_at', args: { subject: 'goblins', place: 'ford' } }] });
  town.witness('smith', 'g');
  town.meet({ a: 'smith', b: 'carter', time: 20, minutes: 60 });
  const w = town.carried('carter', 30, { from: 'town' });
  village.arrive(w, 300);
  // Someone who never came holds it as told by the carter: no meeting, no arrival.
  village.meet({ a: 'carter', b: 'widow', time: 310, minutes: 0 });
  assert.ok(audit(village).problems.length === 0);
  const snap = village.snapshot(400);
  assert.deepEqual(snap.chronicle.arrivals, [{ holder: 'carter', from: 'town', time: 300 }]);
  const again = new Community({ seed: 101, schema: SCHEMA, confusables: CONFUSABLES }, snap);
  assert.deepEqual(audit(again).problems, []);
});

test('what a traveller told at home before ever leaving is still traced by the meetings there', () => {
  const { town, village } = two();
  village.record({ id: 'v', time: 0, atoms: [{ predicate: 'located_at', args: { subject: 'goblins', place: 'ford' } }] });
  village.witness('headman', 'v');
  village.meet({ a: 'headman', b: 'carter', time: 10, minutes: 60 });
  village.meet({ a: 'carter', b: 'widow', time: 20, minutes: 60 });
  // Off to town and back, then the widow is asked again: her belief came before he ever went.
  village.arrive(town.carried('carter', 30, { from: 'town' }), 40);
  assert.ok(village.belief('widow', { predicate: 'located_at' }, 50));
  assert.deepEqual(audit(village).problems, []);
});
