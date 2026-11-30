/**
 * Tags and tag queries.
 *
 * A kind's tags are its own, those of every kind it extends, and the ids of those kinds: a `mug` that extends
 * `vessel` carries `mug`, `vessel` and whatever both declare. A query names tags a thing must have (`all`), at least
 * one of (`any`) and none of (`none`). A bare string is one tag, an array is all of them.
 */

export type TagQuery =
  | string
  | readonly string[]
  | { readonly all?: readonly string[]; readonly any?: readonly string[]; readonly none?: readonly string[] };

export function tagsMatch(tags: ReadonlySet<string>, q: TagQuery): boolean {
  if (typeof q === 'string') return tags.has(q);
  if (isList(q)) return q.every((t) => tags.has(t));
  if (q.all && !q.all.every((t) => tags.has(t))) return false;
  if (q.any && q.any.length > 0 && !q.any.some((t) => tags.has(t))) return false;
  if (q.none && q.none.some((t) => tags.has(t))) return false;
  return true;
}

/** Every tag a query names, for validation. */
export function tagsNamed(q: TagQuery): string[] {
  if (typeof q === 'string') return [q];
  if (isList(q)) return [...q];
  return [...(q.all ?? []), ...(q.any ?? []), ...(q.none ?? [])];
}

function isList(q: TagQuery): q is readonly string[] {
  return Array.isArray(q);
}
