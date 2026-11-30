import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Community } from '../src/index';
import { SCHEMA } from './town';

const DAY = 1440;
function town(): Community {
  const c = new Community({ seed: 5, schema: SCHEMA });
  for (const id of ['smith', 'daughter', 'thief', 'rival', 'carter', 'player']) c.addPerson({ id });
  c.acquaint('smith', { other: 'daughter', ties: ['child'], liking: 0.8, familiarity: 1 }, 0);
  c.acquaint('smith', { other: 'rival', liking: -0.6 }, 0);
  return c;
}
const theft = (id: string, victim: string, time = 0) => ({
  id,
  time,
  atoms: [{ predicate: 'stole_from', args: { thief: 'thief', victim, thing: 'purse' } }],
});

test('a wrong done to oneself counts most, to a loved one much, to a disliked one turns round', () => {
  const liking = (victim: string) => {
    const c = town();
    c.record(theft('t', victim));
    c.witness('smith', 't');
    return c.relation('smith', 'thief', 0)!.liking;
  };
  const self = liking('smith');
  const child = liking('daughter');
  const stranger = liking('carter');
  const rival = liking('rival');
  assert.ok(self < child && child < stranger && stranger < 0, `${self} ${child} ${stranger}`);
  assert.ok(rival > 0, `robbing his rival makes the smith warm to the thief a little: ${rival}`);
});

test('hearsay counts less than seeing, and one deed is held against someone once', () => {
  const c = town();
  c.record(theft('t', 'carter'));
  c.witness('carter', 't');
  c.meet({ a: 'carter', b: 'player', time: 10, minutes: 0 });
  c.tell('carter', 'player', c.evidence('carter', 10)[0].id, 10);
  const heard = c.relation('player', 'thief', 10)!.liking;
  c.witness('rival', 't');
  const seen = c.relation('rival', 'thief', 0)!.liking;
  assert.ok(heard < 0 && heard > seen, `heard ${heard}, seen ${seen}`);
  c.meet({ a: 'rival', b: 'player', time: 20, minutes: 0 });
  c.tell('rival', 'player', c.evidence('rival', 20)[0].id, 20);
  const r = c.relation('player', 'thief', 20)!;
  assert.ok(Math.abs(r.liking - c.relation('player', 'thief', 20)!.liking) < 1e-12);
  // The same theft told by a second person does not double the grudge (the heat cooled a little, nothing more).
  assert.ok(r.liking >= heard - 1e-9, `${heard} -> ${r.liking}`);
});

test('anger cools, the lasting part stays', () => {
  const c = town();
  c.record(theft('t', 'smith'));
  c.witness('smith', 't');
  const hot = c.relation('smith', 'thief', 0)!.liking;
  const cool = c.relation('smith', 'thief', 10 * DAY)!.liking;
  assert.ok(cool > hot && cool < 0, `${hot} -> ${cool}`);
});

test('meeting makes people familiar; ties keep a floor', () => {
  const c = town();
  for (let d = 0; d < 10; d++) c.meet({ a: 'smith', b: 'carter', time: d * DAY, minutes: 0 });
  const f = c.relation('smith', 'carter', 10 * DAY)!;
  assert.equal(f.meetings, 10);
  assert.ok(f.familiarity > 0.5, `${f.familiarity}`);
  assert.ok(c.relation('smith', 'carter', 400 * DAY)!.familiarity < 0.05);
  assert.ok(c.relation('smith', 'daughter', 400 * DAY)!.familiarity > 0.99, 'a daughter is never a stranger');
});

test('the player is a person like any other', () => {
  const c = town();
  c.record({ id: 'h', time: 0, atoms: [{ predicate: 'helped', args: { helper: 'player', helped: 'smith' } }] });
  c.witness('smith', 'h');
  const r = c.relation('smith', 'player', 0)!;
  assert.ok(r.liking > 0 && r.trust > 0 && r.respect > 0);
});
