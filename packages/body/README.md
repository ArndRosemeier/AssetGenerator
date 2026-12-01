# @futuremagic/body

What a game person's body is and does, as data. Pure TypeScript, seeded, no three.js and no DOM, so it runs in
workers and tests. Built for Adventron's people (phase 3: every townsperson drawn, any thing in hand, acts shared),
to be reused by any game. The motion itself (motion matching, foot locking) is `@futuremagic/motion`; this package is
what a game tells it and its renderer.

| Part | What it does |
| --- | --- |
| Looks (`look.ts`) | `PersonLook`: body, hair, beard, eyes and worn garments in a character pack's ids. `whoFromTags` reads sex, age (`young`, `adult`, `old`, `elder`), trade and build (`stout`, `thin`, `strong`) from a setting's tags, drawing what they leave open from the seed. `generateLook` draws a look for that person out of the game's `Wardrobe` (outfits by trade and sex in the colours they come in, how the work builds the body, a height about the sex's, hair greying with age, a man's beard), so nobody is left undrawn and the same seed always looks the same. |
| Acts (`acts.ts`) | An `ActLibrary` of activities by posture: clips going in, looping and coming out, what the hands hold, a clip the arms play over the rest now and then, a captured form played when the game has its clips. `resolveAct` plays an activity without an entry as the one it is `like`, else the fallback (idle). `libraryClips` and `heldThings` list what a library needs. |
| Things in hand (`held.ts`) | `HeldThing`: a model, a hand, an offset in the grip, how far the hand closes. `RestLayout`: where things lie at a kind of work place in the frame of the one facing it (a smith's hammer and tongs on the anvil), and `restsAt` places them in the world, with where the wrist goes to take each up. |

```ts
import { generateLook, resolveAct, restsAt, whoFromTags } from '@futuremagic/body';
const look = generateLook(seed, whoFromTags(['baker', 'woman', 'old'], seed, TRADES), WARDROBE);
const { def } = resolveAct(ACTS, 'knead', 'stand', { like: { knead: 'bench' } });
```
