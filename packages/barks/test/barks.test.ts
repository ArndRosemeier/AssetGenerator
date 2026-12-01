import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Barks, fillSlots, holds, matches, type Rule } from '../src/index';

type M = 'rain' | 'rainGrumble' | 'afraid' | 'idle';
const RULES: Rule<M>[] = [
  { id: 'idle', say: 'idle', when: [], weight: -1 },
  { id: 'rain', say: 'rain', when: [{ key: 'raining', is: true }, { key: 'outdoors', is: true }] },
  { id: 'rain-sour', say: 'rainGrumble', when: [{ key: 'raining', is: true }, { key: 'outdoors', is: true }, { key: 'pleasure', max: -0.2 }] },
  { id: 'foes', say: 'afraid', when: [{ key: 'foes', has: 'goblin' }], weight: 3, again: 30 },
];
const LINES: Record<M, string[]> = { rain: ['Wet again.', 'Here it comes.'], rainGrumble: ['Rotten weather.'], afraid: ['Goblins!'], idle: ['Hm.'] };

test('tests read facts: is, not, has, set and ranges', () => {
  const f = { a: 'x', n: 0.3, l: ['p', 'q'], b: false };
  assert.ok(holds({ key: 'a', is: ['x', 'y'] }, f));
  assert.ok(!holds({ key: 'a', not: 'x' }, f));
  assert.ok(holds({ key: 'missing', not: 'x' }, f));
  assert.ok(holds({ key: 'l', has: 'q' }, f));
  assert.ok(holds({ key: 'b', set: true }, f) && holds({ key: 'zz', set: false }, f));
  assert.ok(holds({ key: 'n', min: 0.3, max: 0.5 }, f) && !holds({ key: 'n', min: 0.31 }, f) && !holds({ key: 'a', min: 0 }, f));
});

test('the most specific matching rule wins', () => {
  assert.equal(matches(RULES, { raining: true, outdoors: true })[0].id, 'rain');
  assert.equal(matches(RULES, { raining: true, outdoors: true, pleasure: -0.5 })[0].id, 'rain-sour');
  assert.equal(matches(RULES, { raining: true, outdoors: true, foes: ['goblin', 'wolf'] })[0].id, 'foes');
  assert.equal(matches(RULES, { raining: true })[0].id, 'idle');
  const b = new Barks(RULES, { seed: 1 });
  assert.equal(b.say('ann', { raining: true, outdoors: true, pleasure: -0.5 }, 10, (m) => LINES[m])?.line, 'Rotten weather.');
});

test('a resting rule gives way to the next, and lines are not said again too soon', () => {
  const b = new Barks(RULES, { seed: 2, lineAgain: 60 });
  const f = { foes: ['goblin'], raining: true, outdoors: true };
  assert.equal(b.say('ann', f, 0, (m) => LINES[m])?.rule.id, 'foes');
  const second = b.say('ann', f, 5, (m) => LINES[m]);
  assert.equal(second?.rule.id, 'rain');
  const third = b.say('ann', f, 6, (m) => LINES[m]);
  assert.equal(third?.rule.id, 'rain');
  assert.notEqual(third?.line, second?.line, 'the other rain line, not the same twice');
  assert.equal(b.say('ann', f, 31, (m) => LINES[m])?.rule.id, 'foes', 'the rule rests 30 minutes');
  // Someone else has said nothing yet.
  assert.equal(b.say('bob', f, 6, (m) => LINES[m])?.rule.id, 'foes');
});

test('the same speaker, facts and time give the same line, whatever was asked before; saves keep what was said', () => {
  const run = (warm: boolean) => {
    const b = new Barks(RULES, { seed: 7 });
    if (warm) b.say('zed', { raining: true, outdoors: true }, 3, (m) => LINES[m]);
    return b.say('ann', { raining: true, outdoors: true }, 50, (m) => LINES[m])?.line;
  };
  assert.equal(run(false), run(true));
  const a = new Barks(RULES, { seed: 3, lineAgain: 100 });
  const f = { raining: true, outdoors: true };
  const first = a.say('ann', f, 0, (m) => LINES[m])!.line;
  const b = new Barks(RULES, { seed: 3, lineAgain: 100 }, a.snapshot(1));
  assert.notEqual(b.say('ann', f, 2, (m) => LINES[m])!.line, first);
  assert.deepEqual(a.snapshot(5000), {}, 'forgotten after a day');
});

test('chance lets the best rule keep quiet; slots fill', () => {
  const quiet = new Barks<M>([{ id: 'rare', say: 'idle', when: [], chance: 0 }], { seed: 1 });
  assert.equal(quiet.say('ann', {}, 0, (m) => LINES[m]), null);
  assert.equal(fillSlots('Morning, {them}. {x}', { them: 'Wenna' }), 'Morning, Wenna. {x}');
  assert.throws(() => new Barks([RULES[0], RULES[0]], { seed: 1 }));
});
