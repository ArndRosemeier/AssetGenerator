# @futuremagic/things

Things with tags. One description per kind of object drives **where it may stand** (rooms dress themselves by
rules), **what people can do with it** (the forge offers smithing to a smith, the bench a rest to anyone) and **the
words people use for it** in talk. Pure TypeScript, seeded, no three.js and no DOM, so it runs in workers and tests.
Built new for Adventron (its plan, step 2b: tagged things; 3a: the inn dressed in lived-in layers), to be reused by
any game. Only a game's own kinds, words and rooms live in the game.

## The idea

Every object in the ground truth is a real thing with a kind, a place, an owner and a state, held once in a
`Things` store. People's beliefs point at these things (by id); people act on them through their offers; talk names
them with their kinds' words. Nothing is a prop that only the renderer knows about: a mug left on a table is in the
store until someone clears it.

| Part | What it does | After |
| --- | --- | --- |
| Kinds (`kinds.ts`) | A `Catalogue` of kinds that extend others (a chair is a seat is furniture): tags, size, surfaces things can stand on, placement rules, offers, words, starting state. Checked once: every tag a rule names exists, every placed kind has a size, a place and words | Rockstar's tag-driven world building (as read from its patents), The Sims' object definitions |
| Store (`things.ts`) | Areas (rooms, yards; outline, floor, height, doors, tags, owner) and things in them: find by tag, area, owner, what they stand on, nearness; what stands on a thing moves with it and falls when it goes; one user per spot (reservations); a snapshot that restores byte for byte | |
| Dressing (`dress.ts`) | A list of kinds and counts (or counts per thing: chairs per table, mugs per table) laid in layer order: the build and furniture, then fittings, then what use leaves. Each kind's rules: which areas it may be in, floor / against a wall / hung / on a surface / round another thing, near or away from tags (doors carry `door`), facing, corners, free floor for its use. Nothing may block a doorway or cut the room apart: every door reaches every other and every used thing can be walked up to (a flood fill over the floor a body fits on) | Rockstar's placement patents; Merrell et al., *Interactive furniture layout using interior design guidelines* (2011), for clearances and walkways |
| Offers (`offers.ts`) | What a thing offers whom (`by` the user's tags), when (its state), where the user stands, sits or kneels, what it relieves; weighed by the user's needs and the walk; lawful only for the owner, their groups, or when open to all, else trespass; `begin` holds a spot, `finish` sets the state and may leave something behind, placed by its own rules (a drink at the bar leaves a mug on the nearest table) | The Sims' smart objects and advertisements |
| Words (`words.ts`) | `describe` names a thing so a listener can pick it out and no more: the noun, then only words that rule out something else, in a fixed order (state, lasting look, size among its like, owner, what it stands on, what it is by, the room); `resolve` turns what someone said back into the things it can mean, best first. Every description in a dressed room resolves back to its thing | Dale and Reiter, *Computational interpretations of the Gricean maxims in the generation of referring expressions* (1995), the incremental algorithm |
| Beliefs (`beliefs.ts`) | `THING_PREDICATES` in the shape of `@futuremagic/mind`'s schema; `sightOf` (what someone takes in on seeing a thing) and `absence` (looking where it was): loose things go out of date in hours, fixtures never | `@futuremagic/mind` |

## Use

```ts
import { Catalogue, Things, dress, chances, begin, finish, describe, resolve, sightOf, THING_PREDICATES } from '@futuremagic/things';

const kinds = new Catalogue([
  { id: 'seat', offers: [{ activity: 'sit', satisfies: { rest: 0.5 }, open: true, spots: [{ x: 0, z: 0, posture: 'sit' }] }] },
  { id: 'table', size: { w: 1.2, d: 0.8, h: 0.75 }, surfaces: [{ height: 0.75 }], place: { stand: 'floor', front: 0 }, words: { noun: 'table' } },
  { id: 'chair', extends: 'seat', size: { w: 0.45, d: 0.45, h: 0.9 }, place: { stand: { around: 'table' } }, words: { noun: 'chair', also: ['stool'] } },
  { id: 'mug', movable: true, size: { w: 0.09, d: 0.09, h: 0.12 }, place: { layer: 3, stand: { surface: 'table' } }, words: { noun: 'mug', states: { full: { 1: 'full', 0: 'empty' } } }, state: { full: 0 } },
]);
const world = new Things(kinds);
world.addArea({ id: 'taproom', outline: [[0, 0], [10, 0], [10, 8], [0, 8]], floor: 0, height: 3,
  doors: [{ id: 'front', x: 5, z: 0, width: 1.2, yaw: 0 }], tags: ['inn'], noun: 'taproom', owner: 'innkeeper' });

dress(world, 'taproom', [{ kind: 'table', count: 4 }, { kind: 'chair', count: [2, 4], per: 'table' }, { kind: 'mug', count: [0, 3], per: 'table' }], { seed: 1234 });

const ann = { id: 'ann', x: 5, z: 1, needs: { rest: 0.8 } };
const [best] = chances(world, ann, { t: 600 });          // the nearest free chair, as a pose to walk to
begin(world, ann, best, 600);                            // the spot is hers for 20 minutes
finish(world, ann, best, 620, 1234);                     // state set, spot freed, maybe something left behind

describe(world, 'mug#21').text;                          // "the full mug" / "the mug on the table by the hearth"
resolve(world, 'the stool by the table');                // [{ thing: 'chair#7', score: 3 }, ...]
sightOf(world, 'mug#21');                                // atoms for @futuremagic/mind: thing_in, thing_on, thing_state...
```

Coordinates: x and z on the floor, y up, yaw 0 faces +z; a thing's front is the way it faces, its spots are in its
own frame. Times are the game's minutes.

## Not here yet

Things carried by people (inventories), things that wear or get dirty over time, locks and keys, and kinds read
from JSON files. Each comes when a game needs it.
