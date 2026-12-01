# @futuremagic/barks

What a person says on their own: a word about the rain, a mutter as a stranger passes, a cry when foes are near.
Picked by rules from what they believe, feel and do, after Valve's dynamic dialogue (Elan Ruskin, "AI-driven Dynamic
Dialog through Fuzzy Pattern Matching", GDC 2012). Pure TypeScript, seeded, no three.js and no DOM, so it runs in
workers and tests. Built new for Adventron's people (its plan, phase 3, step 3d), to be reused by any game. Nothing in
it uses a language model, and it holds no words: the game gives every line.

## The idea

The game sums up the moment for a speaker as **flat facts**: `{ cue: 'tick', raining: true, outdoors: true,
pleasure: -0.4, foes: ['goblin'], nearKnown: false, ... }`. A **rule** is a list of tests on those facts and the
**moment** it answers (`rain`, `afraid`, `greetStranger`). Every rule whose tests all hold matches; the one with the
most tests (plus its weight) wins, so a rule for one mood, one trade or one person beats a general one without anyone
ordering them by hand. The game then gives that speaker's lines for the moment (their own first, then shared ones),
and one is picked that they have not said lately.

| Part | What it does |
| --- | --- |
| `holds`, `matches` | Tests: `is` (one of), `not`, `min`/`max`, `has` (a list holds it), `set` (present or not); matches most specific first |
| `Barks.say` | The best rule that is not resting (`again` minutes after it fired), with a line to give; `chance` lets a rule keep quiet now and then |
| `Barks.pick`, `mark` | A line of a list not said by this speaker within `lineAgain` minutes (the longest unsaid when all were), for talk too |
| `snapshot` | What everyone said lately, for a save; forgotten after `forget` minutes |
| `fillSlots` | `{them}`, `{who}` and the like filled; a missing one is left for tests to find |

Every draw is seeded by speaker, time and what it is for, never by call order: the same rules, facts, speaker and
time give the same line in every engine, whatever was asked before.

## Use

```ts
import { Barks, type Rule } from '@futuremagic/barks';

const rules: Rule<'rain' | 'afraid'>[] = [
  { id: 'rain', say: 'rain', when: [{ key: 'raining', is: true }, { key: 'outdoors', is: true }], again: 45, chance: 0.6 },
  { id: 'foes', say: 'afraid', when: [{ key: 'foes', has: 'goblin' }], weight: 5, again: 10 },
];
const barks = new Barks(rules, { seed: 7 });
const said = barks.say('wenna', facts, gameMinute, (moment) => linesOf('wenna', moment));
```

Tests: `node --import tsx --test packages/barks/test/*.test.ts`.
