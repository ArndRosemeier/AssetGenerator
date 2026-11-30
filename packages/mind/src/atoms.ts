/**
 * What can be known: atoms over a game's own predicates.
 *
 * An atom is one claim about the world, `located_at {subject: goblins, place: old_mill}`, in the same shape as
 * Conversations' atoms (solarpolis-dialogue), so beliefs pass to its talk without translation. A predicate names
 * its roles and which of them make the key: two claims with the same key are about the same thing and compete
 * (where the goblins are), claims with different keys stand side by side.
 */

export type ArgValue = string | number;

export interface Atom {
  predicate: string;
  args: Record<string, ArgValue>;
  /** false: the claim is that this does not hold. Missing means true. */
  polarity?: boolean;
}

/**
 * How people judge whoever does this (Heider's balance: harm done to someone I like makes me like the doer less,
 * harm done to someone I dislike less so, or the other way round). Deltas are on the -1..1 axes of a relation.
 */
export interface Judgement {
  /** The role whose holder is judged (the doer). */
  judged: string;
  liking?: number;
  trust?: number;
  respect?: number;
}

export interface PredicateSpec {
  roles: Record<string, 'entity' | 'string' | 'number'>;
  keyRoles: string[];
  /** How much it matters to people, 0..1 (a death 1, a sale 0.1). A happening can say more. Default 0.3. */
  salience?: number;
  /** Minutes after which an old claim is likely out of date (where someone is: an hour; whose child: never). */
  staleness?: number;
  /** Not passed on in talk (a secret, a private matter). */
  private?: boolean;
  /** The role of the one it happens to, for judgements (the victim, the one helped). */
  patient?: string;
  judgement?: Judgement;
  /** How learning of it feels (`affect.ts`): good or bad for whom it happens to, danger to those it names. */
  appraisal?: Appraisal;
}

/** A number, or one worked out from the claim's args (a troll is worse news than a wolf). */
export type ByArgs = number | ((args: Record<string, ArgValue>) => number);

/**
 * How it feels to learn a claim, after OCC's appraisal of events: `valence` -1..1 is how good or bad it is for its
 * `patient` (or for everyone, if the predicate has none): a captive taken -1, a wedding 0.6. `threat` 0..1 is the
 * danger to whoever it names or comes near (a troll at the pass 0.9, a fox 0.1). Praise and blame come from the
 * predicate's `judgement`.
 */
export interface Appraisal {
  valence?: ByArgs;
  threat?: ByArgs;
}

export function byArgs(v: ByArgs | undefined, atom: Atom): number {
  if (v === undefined) return 0;
  return typeof v === 'number' ? v : v(atom.args);
}

export type Schema = Record<string, PredicateSpec>;

function specOf(schema: Schema, atom: Atom): PredicateSpec {
  const spec = schema[atom.predicate];
  if (!spec) throw new Error(`mind: unknown predicate "${atom.predicate}"`);
  return spec;
}

/** Throws unless the atom fits its predicate: every role present with the right type, nothing else. */
export function validateAtom(schema: Schema, atom: Atom): void {
  const spec = specOf(schema, atom);
  for (const [role, type] of Object.entries(spec.roles)) {
    const v = atom.args[role];
    if (v === undefined) throw new Error(`mind: ${atom.predicate} lacks role "${role}"`);
    if ((type === 'number') !== (typeof v === 'number')) throw new Error(`mind: ${atom.predicate}.${role} must be a ${type}`);
  }
  for (const role of Object.keys(atom.args)) {
    if (!(role in spec.roles)) throw new Error(`mind: ${atom.predicate} has no role "${role}"`);
  }
}

/** The key: what the claim is about. `located_at(subject=goblins)`. */
export function keyOf(schema: Schema, atom: Atom): string {
  const spec = specOf(schema, atom);
  return `${atom.predicate}(${spec.keyRoles.map((r) => `${r}=${atom.args[r]}`).join(',')})`;
}

/** The value: what the claim says about its key, polarity included. Two claims agree when key and value match. */
export function valueOf(schema: Schema, atom: Atom): string {
  const spec = specOf(schema, atom);
  const rest = Object.keys(spec.roles)
    .filter((r) => !spec.keyRoles.includes(r))
    .sort()
    .map((r) => `${r}=${atom.args[r]}`);
  return `${atom.polarity === false ? '!' : ''}${rest.join(',')}`;
}

/** The entities the claim names (people, places, things), in role order. */
export function entitiesOf(schema: Schema, atom: Atom): string[] {
  const spec = specOf(schema, atom);
  const out: string[] = [];
  for (const [role, type] of Object.entries(spec.roles)) if (type === 'entity') out.push(String(atom.args[role]));
  return out;
}

export function cloneAtom(atom: Atom): Atom {
  const out: Atom = { predicate: atom.predicate, args: { ...atom.args } };
  if (atom.polarity === false) out.polarity = false;
  return out;
}

/** A pattern for asking: a predicate and any args it must have. */
export interface AtomQuery {
  predicate?: string;
  args?: Record<string, ArgValue>;
  polarity?: boolean;
}

export function matches(atom: Atom, q: AtomQuery | undefined): boolean {
  if (!q) return true;
  if (q.predicate !== undefined && q.predicate !== atom.predicate) return false;
  if (q.polarity !== undefined && q.polarity !== (atom.polarity !== false)) return false;
  if (q.args) for (const [r, v] of Object.entries(q.args)) if (atom.args[r] !== v) return false;
  return true;
}
