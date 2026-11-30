/** A small made-up town for the tests: its predicates, its people, and a seeded run of days. */
import { Rng, deriveSeed } from '@futuremagic/core';
import { Community, type CommunityOptions, type Happening, type Schema, rollTraits } from '../src/index';

export const SCHEMA: Schema = {
  located_at: { roles: { subject: 'entity', place: 'entity' }, keyRoles: ['subject'], salience: 0.4, staleness: 120 },
  seen_at: {
    roles: { creature: 'string', place: 'entity', count: 'number' },
    keyRoles: ['place'],
    salience: 0.6,
    staleness: 720,
    appraisal: { threat: (a) => ({ troll: 0.9, ogre: 0.9, goblin: 0.5, wolf: 0.4, kobold: 0.3, dog: 0.1, wolves: 0.5 })[String(a.creature)] ?? 0.3 },
  },
  captive_of: { roles: { captive: 'entity', captor: 'entity' }, keyRoles: ['captive'], salience: 1, staleness: Infinity, patient: 'captive', appraisal: { valence: -1 } },
  stole_from: {
    roles: { thief: 'entity', victim: 'entity', thing: 'string' },
    keyRoles: ['thief', 'victim', 'thing'],
    salience: 0.7,
    staleness: Infinity,
    patient: 'victim',
    judgement: { judged: 'thief', liking: -0.5, trust: -0.6 },
    appraisal: { valence: -0.4 },
  },
  helped: {
    roles: { helper: 'entity', helped: 'entity' },
    keyRoles: ['helper', 'helped'],
    salience: 0.5,
    staleness: Infinity,
    patient: 'helped',
    judgement: { judged: 'helper', liking: 0.4, trust: 0.2, respect: 0.2 },
    appraisal: { valence: 0.4 },
  },
  owes: { roles: { debtor: 'entity', creditor: 'entity', coins: 'number' }, keyRoles: ['debtor', 'creditor'], private: true, staleness: Infinity },
};

export const CONFUSABLES = { troll: ['ogre'], ogre: ['troll'], wolf: ['wolves', 'dog'], goblin: ['kobold'] };

export const TOWN = ['smith', 'daughter', 'innkeeper', 'baker', 'miller', 'carter', 'guard', 'priest'];
export const VILLAGE = ['headman', 'shepherd', 'widow'];
export const PLACES = ['forge', 'inn', 'mill', 'ford', 'old_mill', 'pass', 'village'];
const HAUNTS: Record<string, string[]> = { smith: ['forge'], daughter: ['forge'], innkeeper: ['inn'], miller: ['mill'], guard: ['pass'], headman: ['village'], shepherd: ['village'], widow: ['village'] };

export function makeTown(seed: number, opts: Partial<CommunityOptions> = {}): Community {
  const c = new Community({ seed, schema: SCHEMA, confusables: CONFUSABLES, ...opts });
  const rng = new Rng(deriveSeed(seed, 'cast'));
  for (const id of [...TOWN, ...VILLAGE]) {
    const d = () => rng.range(0.2, 0.8);
    c.addPerson({ id, traits: rollTraits(seed, id), haunts: HAUNTS[id], dispositions: { credulity: d(), talkativeness: d(), discretion: d(), retention: d(), precision: d() } });
  }
  c.acquaint('smith', { other: 'daughter', ties: ['child'], liking: 0.8, trust: 0.7, familiarity: 1 }, 0);
  c.acquaint('daughter', { other: 'smith', ties: ['parent'], liking: 0.7, trust: 0.8, familiarity: 1 }, 0);
  c.acquaint('innkeeper', { other: 'carter', ties: ['friend'], liking: 0.5, trust: 0.4, familiarity: 0.6 }, 0);
  return c;
}

/** One event of a seeded run: a happening with its witnesses, or a meeting. */
export type Step =
  | { t: number; what: 'happen'; h: Happening; witnesses: { id: string; clarity: number; late: number }[] }
  | { t: number; what: 'meet'; a: string; b: string; minutes: number; place: string; bystanders: string[] };

/**
 * A seeded run of `days`: things happen around town and out on the land (creatures seen, goblins moving, a theft,
 * help given), some townspeople see them, and people meet through the day, in town mostly, sometimes the carter
 * goes out to the village. Pure: a schedule from the seed, like the days and plans that will make it later.
 */
export function schedule(seed: number, days: number): Step[] {
  const rng = new Rng(deriveSeed(seed, 'days'));
  const steps: Step[] = [];
  const all = [...TOWN, ...VILLAGE];
  let n = 0;
  for (let day = 0; day < days; day++) {
    for (let hour = 6; hour < 22; hour++) {
      const t = day * 1440 + hour * 60 + rng.int(0, 50);
      if (rng.chance(0.25)) {
        const place = rng.pick(PLACES);
        const kind = rng.int(0, 3);
        let h: Happening;
        const id = `h${n++}`;
        if (kind === 0) h = { id, time: t, atoms: [{ predicate: 'seen_at', args: { creature: rng.pick(['troll', 'wolf', 'goblin', 'ogre']), place, count: rng.int(1, 6) } }], kind: 'sighting', place };
        else if (kind === 1) h = { id, time: t, atoms: [{ predicate: 'located_at', args: { subject: 'goblins', place } }], kind: 'goblins', place };
        else if (kind === 2) {
          const [thief, victim] = rng.sample(all, 2);
          h = { id, time: t, atoms: [{ predicate: 'stole_from', args: { thief, victim, thing: rng.pick(['purse', 'hen', 'ring']) } }], kind: 'theft', roles: { thief, victim }, place };
        } else {
          const [helper, helped] = rng.sample(all, 2);
          h = { id, time: t, atoms: [{ predicate: 'helped', args: { helper, helped } }], kind: 'help', roles: { helper, helped }, place };
        }
        const pool = place === 'village' ? VILLAGE : TOWN;
        const witnesses = rng.sample(pool, rng.int(1, 2)).map((id) => ({ id, clarity: rng.range(0.6, 1), late: rng.chance(0.2) ? rng.int(1, 30) : 0 }));
        steps.push({ t, what: 'happen', h, witnesses });
      }
      for (let k = rng.int(0, 2); k > 0; k--) {
        const out = rng.chance(0.08);
        const [a, b] = out ? ['carter', rng.pick(VILLAGE)] : rng.sample(TOWN, 2);
        const by = rng.chance(0.3) ? rng.sample((out ? VILLAGE : TOWN).filter((x) => x !== a && x !== b), 1) : [];
        steps.push({ t: t + 5 + k, what: 'meet', a, b, minutes: rng.int(0, 12), place: out ? 'village' : 'inn', bystanders: by });
      }
    }
  }
  return steps.sort((x, y) => x.t - y.t);
}

/** Play one step into a community. Witnesses who come late perceive it then (the scheduler puts them in order). */
export function play(c: Community, s: Step): void {
  if (s.what === 'happen') {
    c.record(s.h);
    for (const w of s.witnesses) if (w.late === 0) c.witness(w.id, s.h.id, { clarity: w.clarity });
  } else c.meet({ a: s.a, b: s.b, time: s.t, minutes: s.minutes, place: s.place, bystanders: s.bystanders });
}

/** Late witnesses as their own events, so every mind gets its events in time order. */
export function expand(steps: Step[]): ({ t: number; run: (c: Community) => void })[] {
  const out: { t: number; run: (c: Community) => void; o: number }[] = [];
  let o = 0;
  for (const s of steps) {
    out.push({ t: s.t, run: (c) => play(c, s), o: o++ });
    if (s.what === 'happen') for (const w of s.witnesses) if (w.late > 0) out.push({ t: s.t + w.late, run: (c) => c.witness(w.id, s.h.id, { clarity: w.clarity, time: s.t + w.late }), o: o++ });
  }
  return out.sort((a, b) => a.t - b.t || a.o - b.o);
}
