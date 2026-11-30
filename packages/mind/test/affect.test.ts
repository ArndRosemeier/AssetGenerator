/**
 * Feelings: what a person learns stirs emotions by OCC-lite appraisal, traits scale them, and the mood they leave
 * fades back to where the traits make it rest.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Community, feelingOf } from '../src/index';
import { SCHEMA } from './town';

function town(traits: Record<string, Record<string, number>> = {}): Community {
  const c = new Community({ seed: 7, schema: SCHEMA });
  for (const id of ['smith', 'daughter', 'thief', 'rival', 'carter', 'guard', 'player']) c.addPerson({ id, traits: traits[id], haunts: id === 'smith' ? ['forge'] : [] });
  c.acquaint('smith', { other: 'daughter', ties: ['child'], liking: 0.8, familiarity: 1 }, 0);
  c.acquaint('smith', { other: 'rival', liking: -0.7 }, 0);
  return c;
}

const troll = (place = 'pass', creature = 'troll') => ({ id: `troll@${place}`, time: 600, atoms: [{ predicate: 'seen_at', args: { creature, place, count: 1 } }] });

test('a troll seen frightens; an anxious person more, and for longer; it shows, then fades', () => {
  const fearOf = (neuroticism: number, t: number) => {
    const c = town({ smith: { neuroticism } });
    c.record(troll());
    c.witness('smith', 'troll@pass');
    return { fear: feelingOf(c.affect('smith', t), 'fear'), x: c.expression('smith', t) };
  };
  const calm = fearOf(0.2, 601);
  const anxious = fearOf(0.8, 601);
  assert.ok(anxious.fear > calm.fear * 1.5, `${anxious.fear} vs ${calm.fear}`);
  assert.ok(anxious.x.leanings.caution > calm.x.leanings.caution + 0.3, 'the anxious one flees sooner');
  assert.ok(anxious.x.bearing.fidget > calm.x.bearing.fidget, 'and fidgets');
  const later = (n: number) => fearOf(n, 640).fear / fearOf(n, 601).fear;
  assert.ok(later(0.8) > later(0.2), 'and stays afraid longer');
  assert.equal(fearOf(0.5, 1440).fear, 0, 'by the next day it is over');
});

test('danger at one\'s own place or near one\'s child frightens more than danger far off; a wolf less than a troll', () => {
  const fear = (place: string, creature = 'troll') => {
    const c = town();
    c.record(troll(place, creature));
    c.witness('smith', `troll@${place}`);
    return feelingOf(c.affect('smith', 600), 'fear');
  };
  assert.ok(fear('forge') > 2 * fear('pass'), `${fear('forge')} vs ${fear('pass')}`);
  assert.ok(fear('pass', 'wolf') < fear('pass'), 'a wolf is less');
});

test('robbed: anger at the thief and distress; a loved one robbed: pity and anger; a rival robbed: the unkind gloat', () => {
  const after = (victim: string, traits = {}) => {
    const c = town({ smith: traits });
    c.record({ id: 't', time: 0, atoms: [{ predicate: 'stole_from', args: { thief: 'thief', victim, thing: 'purse' } }] });
    c.witness('smith', 't');
    return c.affect('smith', 1);
  };
  const self = after('smith');
  assert.ok(feelingOf(self, 'anger', 'thief') > 0.3 && feelingOf(self, 'distress') > 0.1);
  const child = after('daughter');
  assert.ok(feelingOf(child, 'pity', 'daughter') > 0.1 && feelingOf(child, 'anger', 'thief') > 0.1);
  assert.ok(feelingOf(child, 'anger', 'thief') < feelingOf(self, 'anger', 'thief'));
  assert.ok(feelingOf(after('rival', { agreeableness: 0.15 }), 'gloating', 'rival') > 0.1, 'the unkind gloat');
  assert.ok(feelingOf(after('rival', { agreeableness: 0.85 }), 'gloating', 'rival') < feelingOf(after('rival', { agreeableness: 0.15 }), 'gloating', 'rival') / 3, 'the warm hardly');
  assert.equal(feelingOf(after('carter'), 'pity'), 0, 'a stranger robbed brings reproach, not pity');
  assert.ok(feelingOf(after('carter'), 'reproach', 'thief') > 0);
});

test('a child taken: grief that shows in face and step; freed: relief', () => {
  const c = town();
  c.record({ id: 'taken', time: 100, atoms: [{ predicate: 'captive_of', args: { captive: 'daughter', captor: 'thief' } }] });
  c.witness('smith', 'taken');
  const grief = c.expression('smith', 101);
  const before = c.expression('player', 101);
  assert.ok(feelingOf(c.affect('smith', 101), 'pity', 'daughter') > 0.4);
  assert.ok(grief.bearing.smile < before.bearing.smile - 0.3 && grief.bearing.upright < before.bearing.upright, 'grim and stooped');
  c.record({ id: 'freed', time: 2000, atoms: [{ predicate: 'captive_of', args: { captive: 'daughter', captor: 'thief' }, polarity: false }] });
  c.witness('smith', 'freed');
  assert.ok(feelingOf(c.affect('smith', 2000), 'relief', 'daughter') > 0.3);
});

test('hearsay stirs less than seeing, and a story heard twice is felt once', () => {
  const c = town();
  c.record(troll('forge'));
  c.witness('guard', 'troll@forge');
  c.meet({ a: 'guard', b: 'smith', time: 610, minutes: 0 });
  const ev = c.evidence('guard', 610)[0];
  c.tell('guard', 'smith', ev.id, 610);
  const heard = feelingOf(c.affect('smith', 610), 'fear');
  const guard = feelingOf(c.affect('guard', 600), 'fear');
  assert.ok(heard > 0 && heard < guard, `${heard} vs ${guard}`);
  c.meet({ a: 'guard', b: 'carter', time: 611, minutes: 0 });
  c.tell('guard', 'carter', ev.id, 611);
  c.meet({ a: 'carter', b: 'smith', time: 612, minutes: 0 });
  c.tell('carter', 'smith', c.evidence('carter', 612)[0].id, 612);
  assert.ok(feelingOf(c.affect('smith', 612), 'fear') <= heard, 'the same troll, again, does not frighten twice');
});

test('mood rests where traits put it and returns there; reading feelings never changes them', () => {
  const c = town({ smith: { agreeableness: 0.9, extraversion: 0.8, neuroticism: 0.2 }, thief: { agreeableness: 0.1, neuroticism: 0.9, extraversion: 0.2 } });
  const smith = c.affect('smith', 0);
  const thief = c.affect('thief', 0);
  assert.ok(smith.mood.pleasure > 0.2 && thief.mood.pleasure < -0.2, `${smith.mood.pleasure} ${thief.mood.pleasure}`);
  assert.equal(smith.label, 'relaxed', 'warm and steady: relaxed, as Mehrabian has it');
  c.feel('smith', { kind: 'distress', intensity: 1 }, 100);
  assert.ok(c.affect('smith', 100).mood.pleasure < smith.mood.pleasure - 0.08);
  const before = JSON.stringify(c.snapshot(3000));
  for (let t = 100; t < 3000; t += 7) c.affect('smith', t), c.expression('smith', t);
  assert.equal(JSON.stringify(c.snapshot(3000)), before);
  assert.ok(Math.abs(c.affect('smith', 5 * 1440).mood.pleasure - smith.mood.pleasure) < 0.01, 'back at rest days later');
});

test('a bad mood makes bad news worse, and the game can stir feelings itself', () => {
  const fear = (low: boolean) => {
    const c = town();
    if (low) c.feel('smith', { kind: 'distress', intensity: 1 }, 590);
    c.record(troll());
    c.witness('smith', 'troll@pass');
    return feelingOf(c.affect('smith', 600), 'fear');
  };
  assert.ok(fear(true) > fear(false));
  const c = town();
  c.feel('smith', { kind: 'gratitude', intensity: 0.6, toward: 'player' }, 10);
  assert.ok(feelingOf(c.affect('smith', 11), 'gratitude', 'player') > 0.3);
  assert.ok(c.expression('smith', 11).leanings.kindness > c.expression('carter', 11).leanings.kindness);
});

test('an older save without feelings restores as ordinary people at rest', () => {
  const c = town();
  const old = JSON.parse(JSON.stringify(c.snapshot(0)));
  old.version = 1;
  for (const m of old.minds) for (const k of ['traits', 'haunts', 'mood', 'emotions', 'felt']) delete m[k];
  const back = new Community({ seed: 7, schema: SCHEMA }, old);
  assert.equal(back.affect('smith', 0).label, 'neutral');
  assert.equal(back.snapshot(0).version, 2);
});
