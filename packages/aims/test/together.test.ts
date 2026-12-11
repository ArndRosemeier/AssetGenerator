/**
 * How a game wires aims to its other packages, without aims depending on them: `@futuremagic/things` offers become
 * opportunities (and `begin` / `finish` hold and free the spots), `@futuremagic/mind`'s leanings weight the choices.
 * This is the reference wiring the README shows.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Community } from '@futuremagic/mind';
import { type Chance, type Things, type User, begin, chances, dress, finish, spotIndex, spotPose } from '@futuremagic/things';
import { SMITHY, TAPROOM, world as innWorld } from '../../things/test/inn';
import { type ActivitySpec, type Doing, type Opportunity, People, Person, type World, consider, curves, inputs } from '../src/index';

// Over 100 ms: the slow suite (AG_SLOW=1 npm test). Arnd: a fast test finishes in 100 ms or less.
const SLOW = { skip: process.env.AG_SLOW !== '1' && 'slow suite: AG_SLOW=1 npm test' };

const SEED = 9;

/** A spot of an offer of a thing is a place: `thing:offer:spot`; the door of a room too (`door:smithy`). */
function where(things: Things, place: string): [number, number] {
  const [a, b, c] = place.split(':');
  if (a === 'door') {
    const d = things.area(b).doors[0];
    return [d.x, d.z];
  }
  const thing = things.get(a);
  const kind = things.kindOf(thing);
  const p = spotPose(thing, kind, kind.offers[Number(b)], Number(c));
  return [p.x, p.z];
}

/** The world as the game would write it, over a `Things` store and a mind `Community`. */
function wire(things: Things, town: Community, who: Record<string, Omit<User, 'x' | 'z' | 'id'>>, people: () => People): World {
  const user = (id: string, t: number): User => {
    const v = people().get(id).now(t);
    const [x, z] = where(things, v.walking ? v.from : v.place);
    return { id, ...who[id], x, z, needs: people().get(id).needs(t) };
  };
  const chanceOf = (d: Doing, t: number): Chance => {
    const o = d.opportunity.data!;
    return { thing: d.opportunity.thing!, activity: d.activity, offer: Number(o.offer), spot: Number(o.spot), x: Number(o.x), z: Number(o.z), minutes: d.end - t } as Chance;
  };
  return {
    walk: (a, b) => {
      const [ax, az] = where(things, a);
      const [bx, bz] = where(things, b);
      return Math.sqrt((ax - bx) ** 2 + (az - bz) ** 2) / 70; // 70 m a minute indoors
    },
    opportunities: (id, t) =>
      chances(things, user(id, t), { t }).map((c): Opportunity => {
        const offer = things.kindOf(things.get(c.thing)).offers[c.offer];
        return {
          activity: c.activity, place: `${c.thing}:${c.offer}:${c.spot}`, minutes: c.minutes, relieves: offer.satisfies, lawful: c.lawful,
          thing: c.thing, data: { offer: c.offer, spot: c.spot, x: c.x, z: c.z },
        };
      }),
    leanings: (id, t) => ({ ...town.expression(id, t).leanings }),
    start: (id, d, t) => !d.opportunity.thing || begin(things, user(id, t), chanceOf(d, t), t),
    end: (id, d, t, how) => {
      if (!d.opportunity.thing) return;
      if (how === 'done') finish(things, user(id, t), chanceOf(d, t), t, SEED);
      else things.release(d.opportunity.thing, spotIndex(Number(d.opportunity.data!.offer), Number(d.opportunity.data!.spot)), id);
    },
  };
}

const ACTS: ActivitySpec[] = [
  { id: 'light the forge', considerations: [consider('work to do', inputs.need('work'), curves.rising)], weight: 2 },
  { id: 'smith', leans: { diligence: 1 }, considerations: [consider('work to do', inputs.need('work'), { kind: 'linear', slope: 0.8, offset: 0.2 }), consider('walk', inputs.walk(5), curves.falling)] },
  { id: 'mend', leans: { diligence: 1 }, weight: 0.5, considerations: [consider('work to do', inputs.need('work'), curves.rising)] },
  { id: 'sit', considerations: [consider('tired', inputs.need('rest'), curves.pressing), consider('walk', inputs.walk(5), curves.falling)] },
  { id: 'order a drink', leans: { sociability: 0.5 }, considerations: [consider('thirsty', inputs.need('thirst'), curves.pressing), consider('walk', inputs.walk(5), curves.falling)] },
];
const NEEDS = { work: { rise: 0.08, start: 0.6 }, rest: { rise: 0.1, start: 0.3 }, thirst: { rise: 0.12, start: 0.3 } };

function setup(traits: Record<string, Record<string, number>> = {}) {
  const things = innWorld();
  dress(things, 'taproom', TAPROOM, { seed: SEED });
  dress(things, 'smithy', SMITHY, { seed: SEED });
  const town = new Community({ seed: SEED, schema: {} });
  for (const id of ['brannoc', 'ann', 'bo']) town.addPerson({ id, traits: traits[id] ?? {} });
  const who = { brannoc: { tags: ['smith', 'adult'], groups: ['household:brannoc'] }, ann: { tags: ['adult'] }, bo: { tags: ['adult'] } };
  let people!: People;
  const world = wire(things, town, who, () => people);
  const homes = { brannoc: 'door:smithy', ann: 'door:taproom', bo: 'door:taproom' };
  people = new People(Object.entries(homes).map(([id, home]) => new Person({ id, home, needs: NEEDS, activities: ACTS, memory: 200 }, world, { seed: SEED })));
  return { things, town, people };
}

test("things' offers as opportunities: the smith lights the forge, then smiths at it", SLOW, () => {
  const { things, people } = setup();
  const forge = things.find({ area: 'smithy', tags: 'forge' })[0];
  const atForge = (t: number) => people.get('brannoc').explain(t).filter((o) => o.place.startsWith(`${forge.id}:`)).map((o) => o.activity);
  assert.equal(forge.state.lit, 0);
  assert.deepEqual(atForge(0), ['light the forge']);
  people.advance(240);
  const log = people.get('brannoc').state.log.filter((e) => e.what === 'do');
  assert.equal(log[0].activity, 'light the forge');
  assert.ok(log.slice(1).some((e) => e.activity === 'smith'), log.map((e) => `${e.activity}@${e.place}`).join(', '));
  assert.equal(things.get(forge.id).state.lit, 1, 'finish set the forge lit');
  assert.deepEqual(atForge(240), ['smith'], 'and now it offers smithing');
  for (const id of ['ann', 'bo']) assert.ok(!people.get(id).state.log.some((e) => e.activity === 'smith' || e.activity === 'light the forge'), 'only a smith');
});

test('one user per spot: begin and finish hold and free them, so nobody shares a chair', SLOW, () => {
  const { things, people } = setup();
  for (let t = 0; t < 600; t += 1) {
    people.advance(t);
    const seated = people.members.map((p) => p.now(t)).filter((v) => !v.walking && v.source === 'day').map((v) => v.place);
    assert.equal(new Set(seated).size, seated.length, `t ${t}: ${seated}`);
  }
  assert.ok(people.get('ann').state.log.some((e) => e.activity === 'sit'));
  assert.ok(people.get('ann').state.log.some((e) => e.activity === 'order a drink'));
  assert.ok(things.find({ tags: 'mug' }).length > 0);
});

test("mind's leanings weight the choice: a careful smith's work counts more than a careless one's", SLOW, () => {
  const { people: careful } = setup({ brannoc: { conscientiousness: 0.95 } });
  const { people: careless } = setup({ brannoc: { conscientiousness: 0.05 } });
  careful.advance(60);
  careless.advance(60);
  const smith = (p: People) => p.get('brannoc').explain(60).find((o) => o.activity === 'smith')!;
  assert.ok(smith(careful).leanings > 1.5 && smith(careless).leanings < 0.6, `${smith(careful).leanings} / ${smith(careless).leanings}`);
});
