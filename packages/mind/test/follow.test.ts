/**
 * The follow test and the audit: a person watched every minute ends the same as one left alone, as one moved
 * between tiers (saved and restored) along the way; and nobody knows anything that did not reach them through
 * their own senses or a chain of meetings.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { hashString } from '@futuremagic/core';
import { Community, audit, keyOf, valueOf } from '../src/index';
import { TOWN, VILLAGE, expand, makeTown, play, schedule } from './town';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const SEED = 20261130;
const DAYS = 6;
const END = DAYS * 1440;
// (Changed 2026-12-01 on purpose: the chronicle lets go of meetings older than chronicleKeep.)
const PINNED = 1990289418;

function runNear(config = {}): Community {
  // Near tier: every few minutes everyone's beliefs, memories and relations are read, and forgetting is tidied.
  const c = makeTown(SEED, { config });
  const events = expand(schedule(SEED, DAYS));
  let i = 0;
  for (let t = 0; t <= END; t++) {
    while (i < events.length && events[i].t <= t) events[i++].run(c);
    if (t % 15 === 0) for (const id of [...TOWN, ...VILLAGE]) c.beliefs(id, undefined, t), c.recall(id, { entities: ['smith'] }, t), c.relations(id, t), c.affect(id, t), c.expression(id, t);
    if (t % 240 === 0) c.advance(t);
  }
  return c;
}

function runFar(config = {}): Community {
  // Far tier: events only, nobody looks.
  const c = makeTown(SEED, { config });
  for (const e of expand(schedule(SEED, DAYS))) e.run(c);
  return c;
}

function runMoved(config = {}): Community {
  // Moved between tiers: saved and restored (a worker hand-over, a save game) every six hours.
  let c = makeTown(SEED, { config });
  let next = 360;
  for (const e of expand(schedule(SEED, DAYS))) {
    while (e.t >= next) {
      c.advance(next);
      c = new Community({ seed: SEED, schema: c.ctx.schema, config: c.ctx.config, confusables: c.ctx.confusables }, JSON.parse(JSON.stringify(c.snapshot(next))));
      next += 360;
    }
    e.run(c);
  }
  return c;
}

test('the follow test: watched, unwatched and moved between tiers, the town ends the same', SLOW, () => {
  const far = JSON.stringify(runFar().snapshot(END));
  assert.equal(JSON.stringify(runNear().snapshot(END)), far, 'watched every few minutes');
  assert.equal(JSON.stringify(runMoved().snapshot(END)), far, 'saved and restored every six hours');
  // Pinned: the same seed gives the same town on every machine. A change to the model changes this on purpose.
  assert.equal(hashString(far), PINNED);
});

test('the follow test holds when memories are full and forgetting is fast', SLOW, () => {
  const tight = { evidenceCapacity: 10, episodeCapacity: 5, evidenceHalfLife: 600, episodeHalfLife: 900 };
  const farTown = runFar(tight);
  const far = JSON.stringify(farTown.snapshot(END));
  assert.equal(JSON.stringify(runNear(tight).snapshot(END)), far, 'watched every few minutes');
  assert.equal(JSON.stringify(runMoved(tight).snapshot(END)), far, 'saved and restored every six hours');
  assert.ok([...farTown.minds.values()].some((m) => m.state.next > 12), 'someone took in more than they could hold');
});

test('nothing known that was not perceived: the audit holds over six days of town life', () => {
  const c = runFar();
  const r = audit(c);
  assert.deepEqual(r.problems, []);
  assert.ok(r.firstHand > 20 && r.told > 20, `first hand ${r.firstHand}, told ${r.told}`);
});

test('the audit catches a mind that knows what it could not', () => {
  const c = runFar();
  const priest = c.minds.get('priest')!;
  const seenBySomeone = c.chronicle.state.happenings.find((h) => h.perceived.length > 0 && !h.perceived.some((p) => p.holder === 'priest'))!;
  const atom = seenBySomeone.happening.atoms[0];
  // A psychic belief: held as seen, never perceived.
  const fake = JSON.parse(JSON.stringify(priest.state.evidence[0] ?? c.minds.get('smith')!.state.evidence[0]));
  Object.assign(fake, { id: 'priest:fake', holder: 'priest', atom, key: keyOf(c.ctx.schema, atom), value: valueOf(c.ctx.schema, atom), certainty: 'confirmed', source: { kind: 'saw' }, via: ['priest'], origin: { happening: seenBySomeone.happening.id, witness: 'priest' } });
  priest.state.evidence.push(fake);
  // Told by someone they never met.
  const forged = { ...fake, id: 'priest:forged', certainty: 'reported', source: { kind: 'told', speaker: 'shepherd' }, origin: { happening: seenBySomeone.happening.id, witness: seenBySomeone.perceived[0].holder }, via: [seenBySomeone.perceived[0].holder, 'shepherd', 'priest'] };
  priest.state.evidence.push(forged);
  const problems = audit(c).problems.join('\n');
  assert.match(problems, /priest:fake.*never perceived/);
  assert.match(problems, /priest:forged.*never met/);
});

test('news reaches the far village late, and sometimes wrong (the plan\'s check for word spreading)', SLOW, () => {
  let townLate = 0;
  let villageLate = 0;
  let villageKnew = 0;
  let townWrong = 0;
  let villageWrong = 0;
  let townKnew = 0;
  const seeds = 60;
  for (let s = 0; s < seeds; s++) {
    const seed = 1000 + s;
    const c = makeTown(seed);
    c.record({ id: 'troll', time: 300, atoms: [{ predicate: 'seen_at', args: { creature: 'troll', place: 'pass', count: 2 } }] });
    c.witness('guard', 'troll', { time: 300 });
    const first = new Map<string, number>();
    for (const step of schedule(seed, 4)) {
      if (step.t < 300 || step.what !== 'meet') continue;
      play(c, step);
      for (const id of [step.a, step.b, ...step.bystanders]) {
        if (first.has(id)) continue;
        const b = c.belief(id, { predicate: 'seen_at', args: { place: 'pass' } }, step.t);
        if (b?.evidence.some((e) => e.origin.happening === 'troll')) first.set(id, step.t);
      }
    }
    for (const [id, t] of first) {
      const said = c.evidence(id, t).find((e) => e.origin.happening === 'troll')!.atom.args;
      const wrong = said.creature !== 'troll' || said.count !== 2 ? 1 : 0;
      if (VILLAGE.includes(id)) (villageLate += t - 300), villageKnew++, (villageWrong += wrong);
      else if (id !== 'guard') (townLate += t - 300), townKnew++, (townWrong += wrong);
    }
    assert.deepEqual(audit(c).problems, []);
  }
  assert.ok(villageKnew > 0 && townKnew > villageKnew, `town ${townKnew}, village ${villageKnew}`);
  assert.ok(villageLate / villageKnew > 2 * (townLate / townKnew), `town ${townLate / townKnew} min, village ${villageLate / villageKnew} min`);
  assert.ok(villageWrong > 0 && villageWrong < villageKnew / 2, `wrong: town ${townWrong}/${townKnew}, village ${villageWrong}/${villageKnew}`);
});

test('the chronicle keeps only its last days of meetings, and happenings someone still holds or that last', () => {
  const c = runFar();
  const keep = c.ctx.config.chronicleKeep, s = c.snapshot(END);
  assert.equal(s.chronicle.since, END - keep);
  assert.ok(s.chronicle.meetings.length > 0 && s.chronicle.meetings.every((m) => m.time >= END - keep));
  const held = new Set(s.minds.flatMap((m) => [...m.evidence.map((e) => e.origin.happening), ...m.episodes.map((e) => e.happening)]));
  assert.ok(s.chronicle.happenings.every((h) => h.happening.time >= END - keep || held.has(h.happening.id)));
  // Trimmed live (advance), the same as trimmed in the snapshot.
  c.advance(END);
  assert.equal(JSON.stringify(c.snapshot(END)), JSON.stringify(s));
  // A shared snapshot reads the same as a copied one.
  assert.equal(JSON.stringify(c.snapshot(END, { share: true })), JSON.stringify(s));
});

test('a lasting happening (a notice on a board) can still be come upon long after', () => {
  const c = makeTown(SEED);
  const [a, b] = TOWN;
  c.record({ id: 'board', time: 10, atoms: [{ predicate: 'located_at', args: { subject: a, place: 'mill' } }], lasting: true });
  c.record({ id: 'passing', time: 10, atoms: [{ predicate: 'located_at', args: { subject: b, place: 'mill' } }] });
  const later = 10 + 2 * c.ctx.config.chronicleKeep;
  c.advance(later);
  assert.ok(c.chronicle.byId.has('board') && !c.chronicle.byId.has('passing'));
  c.witness(b, 'board', { time: later });
  assert.deepEqual(audit(c).problems, []);
});
