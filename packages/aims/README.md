# @futuremagic/aims

What a person in a game world sets out to do, and why: needs, goals scored by utility, plans for aims that take
more than one step, a day carried out at the places the world offers, and the reactions that interrupt it. Pure
TypeScript, seeded, no three.js and no DOM, so it runs in workers and tests. Built new for Adventron's people (its
plan, step 2e: "the smith's day runs: work, meals, the inn, rest; rain or a fight nearby interrupts and he resumes";
phase 4: when goblins take his daughter he asks around, takes his old axe and goes, or is talked out of it), to be
reused by any game. Nothing in it comes from an older game's NPC code, and nothing in it uses a language model.

## The idea

A person does not follow a timetable. Each time something ends or something happens, they weigh what they could do
now, the way the shipped games that make towns feel lived in do it: The Sims' needs and smart objects (the world
says what it offers, the person weighs it), Dave Mark's Infinite Axis Utility System (every candidate scored by
considerations on response curves, multiplied), Guerrilla's HTN planning for what takes several steps, and Gothic's
day that any higher state pre-empts and that is taken up again after.

| Part | What it does | After |
| --- | --- | --- |
| Curves (`curves.ts`) | Response curves as plain data: linear, power, logistic, bell, step, points (round the clock with `wrap: 24`), constant; `invert`; clamped to 0..1. No Math.pow or Math.exp: `@futuremagic/core`'s exact ones, so the same bits in every engine | Dave Mark's IAUS curves |
| Needs (`needs.ts`) | Hunger, rest, company, the duty of work, the safety of loved ones, any a game adds: urgency 0..1 kept as value at last touch plus a rate, read in closed form. Rates change only at events (sitting down to eat, getting up); a need with no `rise` is only set by the game (news that she is taken). Each need has an `urgency` curve for weighing relief | The Sims' motives |
| Utility (`utility.ts`) | Considerations (an input from the `Situation` through a curve) multiplied with IAUS compensation for their number; then the candidate's weight, `leans` on the person's leanings (`mind`'s), lawful or trespass, inertia for what they are doing, a seeded variation of a few per cent; a pick among the candidates within 10% of the best (The Sims' top few), seeded by who and when. Every `Scored` keeps each consideration's input, curve value and compensated value and every multiplier, for a debug view | IAUS (Mark & Lewis, GDC 2013 and 2015); Forbus & Wright on The Sims |
| The day (`day.ts`) | A person's habits as curves over the hours on activities (`habit`), not slots: the smith likes work from seven to noon and one to six, meals at six, twelve and seven, the inn after supper, bed at ten; days off; `habitsFor` shifts each person's hours by a seeded quarter hour so neighbours do not walk in step | Ultima's and Gothic's days, bent by utility |
| Plans (`htn.ts`) | A game's domain of compound tasks (methods tried in order, with preconditions) and primitive ones (an activity at a place for a while, expected effects), planned SHOP-style by total-order forward decomposition with backtracking over the person's BELIEFS; a subtask marked `later` is decomposed when the person gets to it (where she is held is learned by asking around) | SHOP (Nau et al.); Guerrilla's HTN (Killzone 2, Horizon Zero Dawn); Humphreys, *Exploring HTN Planners through Example* |
| A person (`person.ts`) | `Person`: activities at the world's opportunities, aims carried out as plans (checked against beliefs before each step, replanned when a step fails or no longer holds, given up after a few tries and not retried for a while), reactions by priority (rain, a fight, a greeting, news) with responses chosen by the same utility (shelter, watch, flee, greet, think again) that suspend what they were doing; when it passes they take it up again with what was left of it, or choose afresh if it no longer makes sense. `People` advances several in one time order | Gothic's interrupts; The Sims' interaction queue |

## Same person in every tier

A person changes only at events, each at its own time: an arrival, the end of an activity, a happening, a happening
over, a decision. `advance(to)` processes the events up to `to` in time order (ties: the person's own events first,
then the game's in the order given); decisions are taken at those times, never at call times. Needs are read in
closed form, random draws are seeded by who, what and when, and everything the person asks the game (walks,
opportunities, beliefs, weather, leanings) is asked at event times only, so the body can be absent. Reading (`now`,
`needs`, `explain`) changes nothing. So a person advanced every frame, once an hour, or saved and restored on the way
ends **byte for byte the same**: the follow test (`test/follow.test.ts`) runs six days of the smith and his
daughter (work, meals, the inn, rain, a brawl at the market, greetings, ore from the next village and the mine, and
the day goblins take her and he goes after her) advanced every twentieth of a minute and looked at each time, once
an hour, and saved to JSON and restored every 97 minutes, and pins the hash. People who share anything in the world
(a chair, the ore in the smithy) are advanced together with `People`, so who got there first never depends on how
often the game calls.

## Use

```ts
import { People, Person, consider, curves, inputs, type World } from '@futuremagic/aims';

const near = consider('walk', inputs.walk(90), { kind: 'power', exponent: 2, scale: -1, offset: 1 });
const brannoc = {
  id: 'brannoc', home: 'home',
  needs: { hunger: { rise: 0.06 }, rest: { rise: 0.035 }, company: { rise: 0.03 }, duty: { rise: 0.045 }, safety: {} },
  activities: [
    { id: 'work', leans: { diligence: 1 }, considerations: [consider('duty', inputs.need('duty'), { kind: 'linear', slope: 0.7, offset: 0.3 }), near,
      consider('rain on him', inputs.exposed('rain'), { kind: 'linear', slope: -0.9, offset: 1 })] },
    { id: 'eat', considerations: [consider('hunger', inputs.need('hunger'), { kind: 'logistic', mid: 0.4, steepness: 10 }), near] },
    { id: 'inn', leans: { sociability: 1 }, considerations: [consider('company', inputs.need('company'), curves.rising), near] },
    { id: 'sleep', considerations: [consider('tired', inputs.need('rest'), { kind: 'linear', slope: 0.8, offset: 0.25 })] },
  ],
  habits: {
    work: { hours: [[5.5, 0], [6.75, 1], [11.75, 1], [12.25, 0.1], [13, 1], [17.5, 1], [18.5, 0.05]], off: (day) => day % 7 === 6 },
    eat: { hours: [[5, 0.05], [6, 0.9], [7, 0.9], [7.5, 0.15], [11.75, 0.15], [12, 1], [13, 1], [13.5, 0.15], [18.5, 0.15], [19, 1], [20.25, 0.05]] },
    inn: { hours: [[18.5, 0], [19.75, 1], [21.75, 1], [22.25, 0]] },
    sleep: { hours: [[0, 1], [4.5, 1], [5.5, 0.02], [21, 0.02], [22, 1]] },
  },
  aims: [{ id: 'rescue', task: 'rescue', priority: 3, weight: 3, leans: { boldness: 1 }, relieves: { safety: 1 },
    considerations: [consider('she is held', inputs.belief('taken'), curves.yes), consider('not safe', inputs.need('safety'), curves.rising),
      consider('nobody else is going', inputs.belief('helper_going'), curves.no)] }],
  reactions: [
    { kind: 'rain', priority: 2, responses: [
      { id: 'shelter', activity: 'shelter', considerations: [consider('out in it', inputs.outdoorsNow(), curves.yes), consider('walk', inputs.walk(30), curves.falling)] },
      { id: 'keep', considerations: [consider('out in it', inputs.outdoorsNow(), { kind: 'step', at: 0.5, low: 1, high: 0.3 })] }] },
    { kind: 'fight', priority: 5, responses: [
      { id: 'watch', activity: 'watch', here: true, minutes: 20, leans: { curiosity: 1, boldness: 1, caution: -1 }, considerations: [consider('close', inputs.reaction('near'), curves.rising)] },
      { id: 'flee', activity: 'flee', minutes: 40, leans: { caution: 1.5 }, considerations: [consider('close', inputs.reaction('near'), curves.rising)] }] },
  ],
};

const world: World = {
  walk: (from, to) => minutesOnFoot(from, to),                    // the game's paths; no body needed
  opportunities: (id, t) => whatTheyKnowIsOffered(id, t),        // e.g. things' chances, below
  beliefs: (id, t) => ({ taken: knows(id, 'taken', t), held_at: whereBelieved(id, t), has_axe: false }),
  weather: (id, t) => ({ rain: rainAt(t) }),
  leanings: (id, t) => ({ ...town.expression(id, t).leanings }), // @futuremagic/mind
  domain: RESCUE_DOMAIN,
  perform: (id, step, t) => doIt(id, step, t),                    // a plan's step is done: did it work?
};

const people = new People([new Person(brannoc, world, { seed: 1234 })]);
people.advance(9 * 60);                                         // game minutes
people.get('brannoc').now();             // { activity: 'work', place: 'yard', walking: false, until: 563.2, source: 'day', needs: {...} }
people.get('brannoc').notice({ id: 'r1', kind: 'rain', t: 540, until: 600 });  // under a roof, back out at ten
people.get('brannoc').explain();         // every candidate with its considerations and multipliers, best first
const saved = JSON.stringify(people.snapshot());               // new Person(spec, world, { seed, state }) restores
```

### Things' offers and mind's leanings

`aims` depends on neither; the game wires them in a few lines (`test/together.test.ts` runs exactly this):

```ts
import { begin, chances, finish, spotIndex } from '@futuremagic/things';

opportunities: (id, t) => chances(things, userOf(id, t), { t, among: knownThings(id) }).map((c) => ({
  activity: c.activity, place: `${c.thing}:${c.offer}:${c.spot}`, minutes: c.minutes, lawful: c.lawful,
  relieves: things.kindOf(things.get(c.thing)).offers[c.offer].satisfies,
  thing: c.thing, data: { offer: c.offer, spot: c.spot, x: c.x, z: c.z },
})),
start: (id, d, t) => !d.opportunity.thing || begin(things, userOf(id, t), chanceOf(d, t), t),  // holds the spot
end: (id, d, t, how) => how === 'done'
  ? finish(things, userOf(id, t), chanceOf(d, t), t, seed)                                     // the forge lit, a mug left
  : things.release(d.opportunity.thing!, spotIndex(Number(d.opportunity.data!.offer), Number(d.opportunity.data!.spot)), id),
leanings: (id, t) => ({ ...town.expression(id, t).leanings }),
```

`relieves` is the offer's `satisfies`, so `inputs.relief()` weighs it against the person's needs as The Sims does;
`lawful: false` (trespass) counts only for a person with `trespass` above 0. `mind`'s leanings (caution,
sociability, diligence, curiosity, kindness, boldness) are what `leans` names: `{ diligence: 1 }` multiplies by the
person's diligence, `{ caution: -1 }` divides by it.

### Plans

```ts
const RESCUE_DOMAIN: Domain = { tasks: {
  rescue: { kind: 'compound', methods: [
    { name: 'find out where she is first', pre: (b) => !b.held_at, subtasks: ['ask_around', { task: 'rescue', later: true }] },
    { name: 'take the old axe and go', pre: (b) => !b.has_axe, subtasks: ['fetch_axe', 'free_her'] },
    { name: 'go', subtasks: ['free_her'] },
  ] },
  ask_around: { kind: 'primitive', activity: 'ask', place: 'inn', minutes: 30 },
  fetch_axe: { kind: 'primitive', activity: 'fetch', place: 'attic', minutes: 5, effects: () => ({ has_axe: true }) },
  free_her: { kind: 'primitive', activity: 'fight', place: (b) => String(b.held_at), minutes: 30, pre: (b) => !!b.held_at && !!b.has_axe },
} };
```

He goes where he *believes* she is held. The game's `perform` says whether a step worked (the village had no ore
that day: he replans and walks on to the mine). Talked out of it, the game's beliefs change (`persuaded`) and it
calls `reconsider(t)`: the aim no longer scores, the plan is dropped and he goes back to his day. An aim's `going`
considerations replace its own while it is under way (setting out for ore wants an early hour, coming back with it
does not); `commitment` keeps a plan once begun unless something is clearly better.

### Goals from concerns

Standing aims suit what every day may bring (ore running low). Troubles do not come on a schedule: someone dear is
taken, a friend asks for help. The game reports what troubles a person now, from what they believe, as **concerns**
(`World.concerns(id, t)`: a kind, a key, args for a plan, a `stake` of how much it matters to them, and data such as
`asked` or `persuaded`). A person's `goals` are ways of coping with a kind of concern (`on: 'taken'`): go after her,
ask for help, stand by a friend. Each concern of that kind gives each such goal a candidate, `goal:key`, weighed with
the others and with the day, the concern in the situation (`inputs.concern()` its stake, `inputs.concern('asked')`
its data), and carried out as a plan of `task` with the concern's args (and `concern`, its key).

This is appraisal and coping (Lazarus & Folkman: problem-focused coping, acting oneself or seeking help, against
letting it be) and goals as felt discrepancies (Carver & Scheier), chosen by utility over the person's nature: the
same news sends a bold man after her and a cautious one to the inn to ask for help, and once he has asked, his day
goes on while he waits. A goal lives only while its concern does: freed, the concern is gone and the plan is
dropped at the next decision; talked out of it, the game says `persuaded` and calls `reconsider(t)`. Nothing is
written for one person or one story; `test/goals.test.ts` checks both natures, the plan, being talked out of it,
and the follow test (every minute, once, saved and restored: the same bytes).

### Reactions

`notice({ id, kind, t, until?, lasting?, place?, data? })`: over at once (a greeting, news), over at `until` (rain
till four), or with `lasting` until `settle(id, t)` (she is held until freed). A reaction interrupts only what has a
lower `priority` (an ordinary activity 0, an aim 1 by default); otherwise it is only noticed (in the log). Its
responses are scored like anything else, so traits decide: the bold stop and watch a brawl, the cautious flee.
Responses to what lasts are taken up again after a higher one passes (back under the roof while it still rains);
those to what was over at once are not.

## Cost

Sixty people (thirty smiths and thirty children, each with their own shifted habits) through a whole day with rain:
about 1,850 decisions, every candidate scored in full, in **about 35–75 ms** (20–40 µs a decision) under Node 22 in
the cloud container (`test/bench.test.ts` prints it). Between decisions a person costs nothing: there is no tick.

## Not here yet

Several people in one goal together (a party), several people in one activity together (a talk, a shared meal as one interaction rather than two at one table),
aims that a person passes to another (asking someone to go for them), plans that run steps side by side, learning
from what worked (a utility that shifts with experience), and need curves that differ by person beyond habits and
leanings. Each comes when Adventron's plan needs it.
