import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Catalogue, Things, tagsMatch } from '../src/index';
import { KINDS, catalogue } from './inn';

test('a kind carries its own tags, its ancestors\' ids and theirs', () => {
  const c = catalogue();
  const chair = c.kind('chair');
  for (const t of ['chair', 'seat', 'furniture', 'wooden']) assert.ok(chair.tags.has(t), t);
  assert.deepEqual(chair.lineage, ['seat', 'furniture']);
  assert.ok(tagsMatch(chair.tags, { all: ['seat'], none: ['loose'] }));
  assert.ok(!tagsMatch(chair.tags, { any: ['loose', 'warm'] }));
});

test('offers are inherited, and a kind\'s own offer of an activity replaces the inherited one', () => {
  const c = catalogue();
  assert.equal(c.kind('chair').offers.length, 1);
  const bench = c.kind('bench');
  assert.equal(bench.offers.length, 1);
  assert.equal(bench.offers[0].spots!.length, 3);
});

test('solid by default on the floor, not on surfaces or walls', () => {
  const c = catalogue();
  assert.equal(c.kind('table').solid, true);
  assert.equal(c.kind('bench').solid, true);
  assert.equal(c.kind('mug').solid, false);
  assert.equal(c.kind('notice_board').solid, false);
  assert.equal(c.kind('mug').movable, true);
  assert.equal(c.kind('table').movable, false);
});

test('a catalogue refuses what cannot work', () => {
  assert.throws(() => new Catalogue([{ id: 'a', extends: 'b' }, { id: 'b', extends: 'a' }]), /extends itself/);
  assert.throws(() => new Catalogue([{ id: 'a', extends: 'nothing' }]), /unknown kind "nothing"/);
  assert.throws(() => new Catalogue([...KINDS, { id: 'x', size: { w: 1, d: 1, h: 1 }, place: { stand: { surface: 'altar' } }, words: { noun: 'x' } }]), /tag "altar"/);
  assert.throws(() => new Catalogue([{ id: 'x', size: { w: 1, d: 1, h: 1 }, place: { stand: 'floor' } }]), /no words/);
  assert.throws(() => new Catalogue([{ id: 'x', size: { w: 1, d: 1, h: 1 }, words: { noun: 'x' } }]), /no place/);
  assert.throws(() => new Catalogue([{ id: 'x', offers: [{ activity: 'a', leaves: { kind: 'ash' } }] }]), /unknown kind "ash"/);
  const w = new Things(catalogue());
  assert.throws(() => w.create('seat', { x: 0, y: 0, z: 0, yaw: 0 }), /abstract/);
});
