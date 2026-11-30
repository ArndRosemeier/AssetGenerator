/**
 * To and from Conversations (solarpolis-dialogue), without depending on it: its party sessions are short-lived
 * and start from facts with recipients; this package is where a person's knowledge lives between talks.
 *
 *  - `conversationFacts`: a person's current beliefs as Conversations facts (`knownBy` the holder), one per key,
 *    with the source Conversations shows ("I saw it myself", or the teller).
 *  - `fromConversation`: testimony heard in a conversation comes back as a telling. The speaker must hold it as
 *    evidence, so talk can never make knowledge out of nothing.
 */
import type { Atom, AtomQuery } from './atoms';
import { keyOf, valueOf } from './atoms';
import type { Community } from './community';
import type { Telling } from './gossip';

/** The shape of a Conversations `Fact`. */
export interface ConversationFact {
  id: string;
  atom: Atom;
  validFrom: number;
  validTo: null;
  knownBy: string[];
  sourceKind: 'observation' | 'testimony';
  sourceLabel?: string;
  origin: { kind: 'mind'; evidence: string; confidence: number; conflict: boolean };
}

export function conversationFacts(c: Community, holder: string, t: number, q?: AtomQuery): ConversationFact[] {
  return c.beliefs(holder, q, t).map((b) => {
    const ev = b.evidence[0];
    const f: ConversationFact = {
      id: `${ev.id}@${t}`,
      atom: b.atom,
      validFrom: b.aboutTime,
      validTo: null,
      knownBy: [holder],
      sourceKind: ev.certainty === 'confirmed' ? 'observation' : 'testimony',
      origin: { kind: 'mind', evidence: ev.id, confidence: b.confidence, conflict: b.conflict },
    };
    if (ev.source.speaker) f.sourceLabel = ev.source.speaker;
    return f;
  });
}

/** What Conversations reports a listener heard: the atom and who said it. */
export interface HeardTestimony {
  holder: string;
  atom: Atom;
  source: { speaker?: string };
}

/** Pass testimony heard in a conversation into the listener's mind, from the speaker's own evidence, or null. */
export function fromConversation(c: Community, heard: HeardTestimony, t: number, bystanders: string[] = []): Telling | null {
  const speaker = heard.source.speaker;
  if (!speaker || !c.has(speaker) || speaker === heard.holder) return null;
  const key = keyOf(c.ctx.schema, heard.atom);
  const value = valueOf(c.ctx.schema, heard.atom);
  const ev = c.evidence(speaker, t).filter((e) => e.key === key && e.value === value).sort((a, b) => b.confidence - a.confidence || (a.id < b.id ? -1 : 1))[0];
  return ev ? c.tell(speaker, heard.holder, ev.id, t, bystanders) : null;
}
