# @futuremagic/mind

What a person in a game world knows, remembers and feels about others. Pure TypeScript, seeded, no three.js and no
DOM, so it runs in workers and tests. Built new for Adventron's people (its plan, phase 2: "beliefs, not truth",
memory and relationships; phase 3: word spreading), to be reused by any game. Nothing in it comes from an older game's
NPC code, and nothing in it uses a language model.

## The idea

The game owns the one ground truth. A person never reads it. They know only what they **saw or heard** themselves, or
were **told** by someone who met them, each piece with its source and time. What they believe is worked out from that
evidence when asked, and can be late, partial or wrong. That is what keeps a guard from knowing what he never saw.

| Part | What it does | After |
| --- | --- | --- |
| Beliefs (`knowledge.ts`) | Evidence with source, chain and time; told things weighed by trust in the teller; independent witnesses add up, a story heard twice from the same eyes does not; newer news beats older for things that change; close rivals make a conflict; seeing for oneself settles hearsay and moves trust in the teller | Talk of the Town; Conversations' evidence and testimony |
| Memory (`memory.ts`) | Episodes of what a person lived through, fading on a seeded clock (salient ones slower, rehearsal slows fading further); small repeats merge into a habit; recall by kind, people and place; a bounded store that lets the faintest go | Generative Agents' memory stream, without the model |
| Relations (`relations.ts`) | Liking, trust and respect (a quick part that cools and a lasting part), familiarity that grows with meetings and fades, ties with a floor; deeds judged by balance theory (harm to me counts double, to a friend much, to an enemy turns round), hearsay counts less | Prom Week's multi-axis relations, Heider's balance |
| Gossip (`gossip.ts`) | When people meet and talk, each may pass on fresh, salient news about people they know; nothing private, nothing back to its teller, a friend's faults kept quiet by the discreet; told things arrive less sure, and details change now and then (a troll becomes an ogre), more over many hops; bystanders overhear | Talk of the Town, Gossamer |
| Audit (`audit.ts`) | Proves every piece of evidence goes back to a happening its witness perceived, through a chain of meetings in time order | The plan's "nothing known that was not perceived" |
| Bridge (`bridge.ts`) | Beliefs out as Conversations facts (`knownBy`, source), testimony back in only from the speaker's own evidence | solarpolis-dialogue's party sessions |

## Same mind in every tier

Everything that changes with time alone (fading, cooling, forgetting) is stored as a value at its last touch plus a
half-life and read in closed form; `halving` (2^-x) uses only additions and multiplications, so it gives the same bits
in every engine. Reading never changes a mind. Every random draw is seeded by who, what and when, not by call order.
So a person looked at every minute, one left alone and one saved and restored along the way end **identical**: the
follow test (`test/follow.test.ts`) runs six days of a small town all three ways and compares the snapshots byte for
byte, and pins the result.

## Use

```ts
import { Community, audit } from '@futuremagic/mind';

const town = new Community({
  seed: 1234,
  schema: {
    located_at: { roles: { subject: 'entity', place: 'entity' }, keyRoles: ['subject'], staleness: 120 },
    stole_from: {
      roles: { thief: 'entity', victim: 'entity', thing: 'string' }, keyRoles: ['thief', 'victim', 'thing'],
      salience: 0.7, staleness: Infinity, patient: 'victim', judgement: { judged: 'thief', liking: -0.5, trust: -0.6 },
    },
  },
  confusables: { goblins: ['kobolds'] },
});
town.addPerson({ id: 'smith', dispositions: { talkativeness: 0.3 } });
town.addPerson({ id: 'innkeeper', dispositions: { talkativeness: 0.9, inquisitiveness: 0.9 } });

// The game's own senses decide who perceived what; times are game minutes.
town.record({ id: 'h1', time: 480, atoms: [{ predicate: 'located_at', args: { subject: 'goblins', place: 'old_mill' } }] });
town.witness('smith', 'h1', { clarity: 0.8 });
const said = town.meet({ a: 'smith', b: 'innkeeper', time: 540, minutes: 10, place: 'inn' }); // what was passed on

town.belief('innkeeper', { predicate: 'located_at', args: { subject: 'goblins' } }, 600);
// -> { atom, confidence, conflict, firstHand: false, evidence: [{ source: { kind: 'told', speaker: 'smith' }, ... }] }
town.relation('innkeeper', 'smith', 600); // { liking, trust, respect, familiarity, ties, meetings }
town.recall('smith', { place: 'old_mill' }, 600);
audit(town).problems; // [] when nobody knows what they could not
const saved = town.snapshot(600); // plain data; new Community(options, saved) restores it
```

Atoms have Conversations' shape (`{ predicate, args, polarity }`) and predicates its `roles` and `keyRoles`, so a
game hands beliefs to a conversation with `conversationFacts` and takes what was said back with `fromConversation`.

## Not here yet

Personality as a whole and mood (only the six dispositions it reads: credulity, talkativeness, inquisitiveness,
discretion, retention, precision), needs, goals and plans, inference from rules, lies told on purpose. Each comes in
its own step of Adventron's plan, on top of this.
