import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Community, audit, conversationFacts, fromConversation } from '../src/index';
import { SCHEMA } from './town';

function setup(): Community {
  const c = new Community({ seed: 9, schema: SCHEMA });
  for (const id of ['ann', 'bob', 'cat']) c.addPerson({ id });
  c.record({ id: 'g', time: 0, atoms: [{ predicate: 'located_at', args: { subject: 'goblins', place: 'ford' } }] });
  c.witness('ann', 'g');
  return c;
}

test('beliefs go to Conversations as facts known by their holder, with their source', () => {
  const c = setup();
  c.meet({ a: 'ann', b: 'bob', time: 5, minutes: 0 });
  c.tell('ann', 'bob', c.evidence('ann', 5)[0].id, 5);
  const [seen] = conversationFacts(c, 'ann', 10);
  assert.equal(seen.sourceKind, 'observation');
  assert.deepEqual(seen.knownBy, ['ann']);
  assert.equal(seen.validTo, null);
  const [told] = conversationFacts(c, 'bob', 10);
  assert.equal(told.sourceKind, 'testimony');
  assert.equal(told.sourceLabel, 'ann');
  assert.deepEqual(conversationFacts(c, 'cat', 10), []);
});

test('testimony from a conversation comes back only if its speaker holds it', () => {
  const c = setup();
  c.meet({ a: 'ann', b: 'cat', time: 20, minutes: 0 });
  const atom = { predicate: 'located_at', args: { subject: 'goblins', place: 'ford' } };
  assert.ok(fromConversation(c, { holder: 'cat', atom, source: { speaker: 'ann' } }, 20));
  assert.equal(c.belief('cat', { predicate: 'located_at' }, 20)!.evidence[0].source.speaker, 'ann');
  // Bob holds nothing about the goblins: what he "said" makes no knowledge.
  const made = fromConversation(c, { holder: 'cat', atom: { ...atom, args: { subject: 'goblins', place: 'mill' } }, source: { speaker: 'bob' } }, 21);
  assert.equal(made, null);
  assert.deepEqual(audit(c).problems, []);
});
