/**
 * Nothing known that was not perceived: every piece of evidence any person holds must go back to a happening in
 * the ground truth, seen or heard there by its witness, and reach its holder through a chain of people who met
 * (or overheard) one after the other, in time. What was seen must be what happened; what was told may have changed
 * in its details on the way (counted, not a fault), never in what it is about.
 */
import { keyOf, valueOf } from './atoms';
import type { Community } from './community';

export interface AuditReport {
  /** Empty when every belief is earned. */
  problems: string[];
  checked: number;
  firstHand: number;
  told: number;
  /** Told claims whose details differ from what happened. */
  changed: number;
}

export function audit(c: Community): AuditReport {
  const schema = c.ctx.schema;
  const meetings = new Map<string, number[]>();
  const pair = (from: string, to: string, t: number) => {
    const k = `${from}>${to}`;
    let l = meetings.get(k);
    if (!l) meetings.set(k, (l = []));
    l.push(t);
  };
  for (const m of c.chronicle.state.meetings) {
    pair(m.a, m.b, m.time);
    pair(m.b, m.a, m.time);
    for (const y of m.bystanders) pair(m.a, y, m.time), pair(m.b, y, m.time);
  }
  /** The first time `from` could have told `to`, at or after `after`. */
  const firstMeeting = (from: string, to: string, after: number): number => {
    let best = Infinity;
    for (const t of meetings.get(`${from}>${to}`) ?? []) if (t >= after && t < best) best = t;
    return best;
  };

  /** When each person came here from another community, carrying what they believed there (`arrive`). */
  const arrived = new Map<string, number[]>();
  for (const a of c.chronicle.state.arrivals ?? []) {
    let l = arrived.get(a.holder);
    if (!l) arrived.set(a.holder, (l = []));
    l.push(a.time);
  }
  const since = c.chronicle.state.since ?? -Infinity;
  const report: AuditReport = { problems: [], checked: 0, firstHand: 0, told: 0, changed: 0 };
  const fail = (s: string) => report.problems.push(s);
  for (const mind of c.minds.values()) {
    for (const ev of mind.state.evidence) {
      report.checked++;
      const at = `${ev.holder} holds ${ev.key}=${ev.value} (${ev.id})`;
      const entry = c.chronicle.byId.get(ev.origin.happening);
      if (!entry) {
        fail(`${at}: from "${ev.origin.happening}", which never happened`);
        continue;
      }
      const h = entry.happening;
      if (ev.via[0] !== ev.origin.witness || ev.via[ev.via.length - 1] !== ev.holder) {
        fail(`${at}: its chain ${ev.via.join(' > ')} does not run from the witness to the holder`);
        continue;
      }
      const seenAt = entry.perceived.filter((p) => p.holder === ev.origin.witness).reduce((m, p) => Math.min(m, p.time), Infinity);
      if (seenAt === Infinity) {
        fail(`${at}: ${ev.origin.witness} never perceived "${h.id}"`);
        continue;
      }
      const sameKey = h.atoms.filter((a) => keyOf(schema, a) === ev.key);
      if (sameKey.length === 0) {
        fail(`${at}: "${h.id}" says nothing about ${ev.key}`);
        continue;
      }
      const exact = sameKey.some((a) => valueOf(schema, a) === ev.value);
      if (ev.certainty === 'confirmed') {
        report.firstHand++;
        if (ev.via.length !== 1 || ev.source.kind === 'told') fail(`${at}: held as seen, but it was passed on`);
        if (seenAt > ev.learnedAt) fail(`${at}: known at ${ev.learnedAt}, perceived only at ${seenAt}`);
        if (!exact) fail(`${at}: seen, but "${h.id}" did not happen that way`);
        continue;
      }
      report.told++;
      if (!exact) report.changed++;
      if (ev.source.speaker !== ev.via[ev.via.length - 2]) fail(`${at}: told by ${ev.source.speaker}, but the chain says ${ev.via[ev.via.length - 2]}`);
      // The chain must hold by meetings here, in time; or, where one of it came here from elsewhere carrying it
      // (`arrive`), from their arrival on: the part before was vouched for where they came from.
      const broken = (from: number, t0: number): string | null => {
        let t = t0;
        for (let i = from; i + 1 < ev.via.length; i++) {
          const met = firstMeeting(ev.via[i], ev.via[i + 1], t);
          // (Before the chronicle's kept past, the meeting may have been let go: taken on trust there.)
          if (t < since && (met === Infinity || met > ev.learnedAt)) continue;
          t = met;
          if (t === Infinity || t > ev.learnedAt) return `${at}: ${ev.via[i]} never met ${ev.via[i + 1]} to tell them, after learning it, by ${ev.learnedAt}`;
        }
        return null;
      };
      const whole = broken(0, seenAt);
      if (whole === null) continue;
      let carried = false;
      for (let i = ev.via.length - 1; i >= 0 && !carried; i--) {
        for (const came of arrived.get(ev.via[i]) ?? []) {
          if (came >= seenAt && came <= ev.learnedAt && broken(i, came) === null) { carried = true; break; }
        }
      }
      if (!carried) fail(whole);
    }
  }
  return report;
}
