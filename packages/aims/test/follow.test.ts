/**
 * The follow test (Adventron's step 2g depends on it): the smith and his daughter advanced every frame, once an hour,
 * or saved and restored every 97 minutes end byte for byte the same, over six days of work, meals, the inn, rain, a
 * brawl at the market, greetings, ore fetched from the next village (and dug at the mine when it has none), and
 * the day goblins take her and he goes after her.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { hashString } from '@futuremagic/core';
import { type Smithy, happenings, household } from './smithy';
import type { People } from '../src/index';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const SEED = 20261130;
const DAYS = 6;
const END = DAYS * 1440;
const PINNED = 1485307401;

function state(world: Smithy, people: People): string {
  return JSON.stringify({ world: world.snapshot(), people: people.snapshot() });
}

function everyFrame(): string {
  // A frame is a twentieth of a game minute; everyone is looked at every frame.
  const { world, people } = household(SEED);
  const events = happenings(SEED, DAYS);
  let i = 0;
  for (let f = 0; f <= END * 20; f++) {
    const t = f / 20;
    while (i < events.length && events[i].t <= t) people.advance(events[i].t), events[i++].run(world, people);
    people.advance(t);
    for (const p of people.members) p.now(t), p.need('hunger', t);
    if (f % 2400 === 0) for (const p of people.members) p.explain(t);
  }
  return state(world, people);
}

function hourly(): string {
  const { world, people } = household(SEED);
  const events = happenings(SEED, DAYS);
  let i = 0;
  for (let t = 0; t <= END; t += 60) {
    while (i < events.length && events[i].t <= t) people.advance(events[i].t), events[i++].run(world, people);
    people.advance(t);
  }
  return state(world, people);
}

function moved(): string {
  // Saved and restored (a worker hand-over, a save game) every 97 minutes, as JSON: mid-walk, mid-meal, mid-rain.
  let { world, people } = household(SEED);
  let next = 97;
  for (const e of happenings(SEED, DAYS)) {
    while (e.t >= next) {
      people.advance(next);
      const saved = JSON.parse(state(world, people));
      ({ world, people } = household(SEED, {}, saved));
      next += 97;
    }
    people.advance(e.t);
    e.run(world, people);
  }
  people.advance(END);
  return state(world, people);
}

test('the follow test: every frame, once an hour, saved and restored: the same household', SLOW, () => {
  const far = moved();
  assert.equal(hourly(), far, 'advanced once an hour');
  assert.equal(everyFrame(), far, 'advanced and looked at every frame');
  const s = JSON.parse(far);
  assert.equal(s.world.taken, false, 'she was brought home');
  assert.equal(hashString(far), PINNED, 'pinned: a change to the model changes this on purpose');
});
