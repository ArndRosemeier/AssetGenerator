/**
 * The plan's 30-second test for traits: a trait stays only if it visibly changes something within about 30 seconds.
 * Two people alike in all but one trait meet the same moment (a greeting, a troll seen at the pass) and must look,
 * sound or choose differently half a minute later.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Community, type Expression, type TraitName, TRAITS, dispositionsFrom, ORDINARY, ORDINARY_TRAITS, rollTraits } from '../src/index';
import { SCHEMA } from './town';

/** Every number a body, voice or choice reads, flat. */
function channels(x: Expression): Record<string, number> {
  const out: Record<string, number> = {};
  for (const [group, values] of Object.entries(x)) for (const [k, v] of Object.entries(values)) out[`${group}.${k}`] = v as number;
  return out;
}

function seenAfter(trait: TraitName, value: number, what: 'calm' | 'troll'): Expression {
  const c = new Community({ seed: 3, schema: SCHEMA });
  c.addPerson({ id: 'p', traits: { [trait]: value } });
  c.addPerson({ id: 'guard' });
  if (what === 'troll') {
    c.record({ id: 'h', time: 600, atoms: [{ predicate: 'seen_at', args: { creature: 'troll', place: 'pass', count: 1 } }] });
    c.witness('p', 'h');
  }
  return c.expression('p', 600.5); // thirty seconds later
}

for (const trait of TRAITS) {
  for (const what of ['calm', 'troll'] as const) {
    test(`${trait} shows within 30 seconds (${what === 'calm' ? 'at rest' : 'a troll seen'})`, () => {
      const lo = channels(seenAfter(trait, 0.2, what));
      const hi = channels(seenAfter(trait, 0.8, what));
      const moved = Object.keys(lo).filter((k) => Math.abs(hi[k] - lo[k]) >= 0.15);
      assert.ok(moved.length >= 2, `${trait}: only ${moved.join(', ') || 'nothing'} changed`);
    });
  }
}

test('every channel is moved by some trait or feeling, so nothing in the expression is dead', () => {
  const base = channels(seenAfter('openness', 0.5, 'calm'));
  const moved = new Set<string>();
  for (const trait of TRAITS)
    for (const v of [0.05, 0.95])
      for (const what of ['calm', 'troll'] as const) {
        const x = channels(seenAfter(trait, v, what));
        for (const k of Object.keys(x)) if (Math.abs(x[k] - base[k]) >= 0.1) moved.add(k);
      }
  assert.deepEqual(Object.keys(base).filter((k) => !moved.has(k)), []);
});

test('ordinary traits give ordinary dispositions, and hand-set dispositions win', () => {
  assert.deepEqual(dispositionsFrom(ORDINARY_TRAITS), ORDINARY);
  const c = new Community({ seed: 1, schema: SCHEMA });
  c.addPerson({ id: 'gossip', traits: { extraversion: 0.9 }, dispositions: { credulity: 0.1 } });
  const d = c.minds.get('gossip')!.state.dispositions;
  assert.ok(d.talkativeness > 0.8, `the outgoing pass news on: ${d.talkativeness}`);
  assert.equal(d.credulity, 0.1);
});

test('rolled traits are seeded, mostly near ordinary, and a few stand out', () => {
  assert.deepEqual(rollTraits(9, 'smith'), rollTraits(9, 'smith'));
  assert.notDeepEqual(rollTraits(9, 'smith'), rollTraits(9, 'baker'));
  const values: number[] = [];
  for (let i = 0; i < 400; i++) for (const k of TRAITS) values.push(rollTraits(9, `p${i}`)[k]);
  const near = values.filter((v) => Math.abs(v - 0.5) < 0.17).length / values.length;
  const far = values.filter((v) => Math.abs(v - 0.5) > 0.3).length / values.length;
  assert.ok(near > 0.6 && near < 0.85, `near ordinary ${near}`);
  assert.ok(far > 0.01 && far < 0.12, `standing out ${far}`);
  const leaning = rollTraits(9, 'bully', { agreeableness: 0.15 });
  assert.ok(leaning.agreeableness < 0.5, `a lean holds: ${leaning.agreeableness}`);
});
