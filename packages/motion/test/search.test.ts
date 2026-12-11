import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Rng } from '@futuremagic/core';
import { cpuSearch, fullScan, tagMask, type SearchQuery } from '../src/index';
import { testDatabase } from './rig';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

function queries(count: number, seed: number): SearchQuery[] {
  const db = testDatabase(), rng = new Rng(seed), out: SearchQuery[] = [];
  const still = tagMask(db, ['still']), run = tagMask(db, ['run']);
  for (let i = 0; i < count; i++) {
    // Near a real frame (as queries are in play) or anywhere.
    const f = rng.int(0, db.frames - 1), features = new Float32Array(db.size);
    for (let d = 0; d < db.size; d++) features[d] = rng.float() < 0.7 ? db.features[f * db.size + d] + rng.range(-0.3, 0.3) : rng.range(-3, 3);
    const kind = rng.int(0, 4);
    out.push({
      features,
      current: rng.float() < 0.7 ? rng.int(0, db.frames - 1) : -1,
      require: kind === 1 ? still : 0,
      exclude: kind === 2 ? run : 0,
      bound: kind === 3 ? rng.range(0, 5) : undefined,
    });
  }
  return out;
}

test('the pruned CPU search returns exactly what a full scan returns', SLOW, () => {
  const db = testDatabase(), search = cpuSearch(db);
  for (const q of queries(400, 3)) {
    const a = search.find(q), b = fullScan(db, q);
    assert.equal(a.frame, b.frame);
    assert.equal(a.cost, b.cost);
  }
});

test('the batch call gives the same results (the contract a GPU backend keeps)', SLOW, async () => {
  const db = testDatabase(), search = cpuSearch(db), qs = queries(64, 5);
  const many = await search.findMany(qs);
  qs.forEach((q, i) => assert.deepEqual(many[i], search.find(q)));
  assert.equal(search.backend, 'cpu');
});

test('a frame searched for by its own features is found, unless it is too near the one playing', SLOW, () => {
  const db = testDatabase(), search = cpuSearch(db);
  const walk = db.clips.find((c) => c.name === 'walk')!;
  const f = walk.start + 40, features = db.features.slice(f * db.size, (f + 1) * db.size);
  assert.equal(search.find({ features, current: -1 }).frame, f);
  const r = search.find({ features, current: f + 3 });
  assert.notEqual(db.clipOf[r.frame] === db.clipOf[f] && Math.abs(r.frame - f - 3) <= 12, true, 'never a frame next to the playing one');
});

test('tags: required and excluded frames are honoured, ends of clips are never jumped to', SLOW, () => {
  const db = testDatabase(), search = cpuSearch(db);
  const still = tagMask(db, ['still']), run = tagMask(db, ['run']);
  for (const q of queries(200, 9)) {
    const r = search.find({ ...q, require: still, bound: undefined });
    assert.ok(r.frame >= 0 && (db.tagBits[r.frame] & still) === still);
    const s = search.find({ ...q, exclude: run, bound: undefined });
    assert.equal(db.tagBits[s.frame] & run, 0);
    const c = db.clips[db.clipOf[s.frame]];
    if (!c.loop) assert.ok(s.frame < c.end - 20, `${c.name}: frame ${s.frame - c.start} of ${c.end - c.start}`);
  }
});
