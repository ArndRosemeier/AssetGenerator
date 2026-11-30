/**
 * Plans for aims that take more than one step, as a hierarchical task network (HTN), after the total-order forward
 * decomposition of SHOP (Nau et al.) and the planners Guerrilla has shipped since Killzone 2.
 *
 * The game supplies a domain: compound tasks, each with methods tried in order (the first whose preconditions hold
 * and whose subtasks can all be planned wins; otherwise the planner backtracks to the next), and primitive tasks,
 * each one activity at one place for a while. Preconditions read the person's BELIEFS (a world-state the game fills
 * from what they know), never the ground truth, and planning applies each primitive's expected effects to a copy of
 * them, so "fetch the old axe" makes "has_axe" true for the steps after it.
 *
 * Some steps cannot be planned until an earlier one has happened: where she is held is learned by asking around.
 * A subtask marked `later` stays a compound in the plan and is decomposed when the person gets to it, with the
 * beliefs they hold then (planning interleaved with acting, as in game HTNs). Plans are plain data.
 */
import type { Beliefs, Value } from './utility';

export type Args = Readonly<Record<string, Value>>;

/** A call of a task in a method's subtasks: its name, or the name with arguments; `later` defers its decomposition. */
export type TaskCall = string | { task: string; args?: Args; later?: boolean };

export interface Primitive {
  kind: 'primitive';
  /** The activity it is (the body shows it: `walk`, `talk`, `buy`, `fight`). */
  activity: string;
  /** Where: a place, or worked out from the beliefs at planning time (`b => String(b.held_at)`). */
  place: string | ((b: Beliefs, args: Args) => string);
  /** How long, game minutes, after walking there. */
  minutes: number | ((b: Beliefs, args: Args) => number);
  /** Must hold when it is planned and again when it is begun. */
  pre?: (b: Beliefs, args: Args) => boolean;
  /** What the person expects it to change. The game's `World.perform` says what really happened. */
  effects?: (b: Beliefs, args: Args) => Beliefs;
  /** Under the sky (rain matters). */
  outdoors?: boolean;
}

export interface Method {
  name: string;
  pre?: (b: Beliefs, args: Args) => boolean;
  subtasks: readonly TaskCall[] | ((b: Beliefs, args: Args) => readonly TaskCall[]);
}

export interface Compound {
  kind: 'compound';
  methods: readonly Method[];
}

export interface Domain {
  tasks: Readonly<Record<string, Primitive | Compound>>;
}

/** One step of a plan: a primitive, placed and timed, or a compound left for later. */
export type Step =
  | { kind: 'do'; task: string; args: Args; activity: string; place: string; minutes: number; outdoors: boolean }
  | { kind: 'later'; task: string; args: Args };

export interface Planned {
  steps: Step[];
  /** The methods chosen, `task/method` in the order used, so a debug view can say why. */
  methods: string[];
}

export interface PlanOptions {
  /** How deep compounds may nest. Default 24. */
  depth?: number;
  /** How many decompositions to try before giving up (backtracking is bounded). Default 2000. */
  budget?: number;
}

function callOf(c: TaskCall): { task: string; args: Args; later: boolean } {
  return typeof c === 'string' ? { task: c, args: {}, later: false } : { task: c.task, args: c.args ?? {}, later: !!c.later };
}

/** Plan `task` from these beliefs: the steps, or null if no method leads anywhere. Pure. */
export function plan(domain: Domain, task: TaskCall, beliefs: Beliefs, opts: PlanOptions = {}): Planned | null {
  const maxDepth = opts.depth ?? 24;
  let budget = opts.budget ?? 2000;
  const seek = (tasks: readonly { task: string; args: Args; later: boolean; depth: number }[], b: Beliefs): Planned | null => {
    if (tasks.length === 0) return { steps: [], methods: [] };
    if (--budget < 0) return null;
    const [head, ...rest] = tasks;
    const def = domain.tasks[head.task];
    if (!def) throw new Error(`aims: no task "${head.task}" in the domain`);
    if (head.later && def.kind === 'compound') {
      // Decomposed when the person gets to it; the tasks after it are planned without its effects.
      const r = seek(rest, b);
      return r && { steps: [{ kind: 'later', task: head.task, args: head.args }, ...r.steps], methods: r.methods };
    }
    if (def.kind === 'primitive') {
      if (def.pre && !def.pre(b, head.args)) return null;
      const step: Step = {
        kind: 'do', task: head.task, args: head.args, activity: def.activity,
        place: typeof def.place === 'function' ? def.place(b, head.args) : def.place,
        minutes: typeof def.minutes === 'function' ? def.minutes(b, head.args) : def.minutes,
        outdoors: !!def.outdoors,
      };
      const after = def.effects ? { ...b, ...def.effects(b, head.args) } : b;
      const r = seek(rest, after);
      return r && { steps: [step, ...r.steps], methods: r.methods };
    }
    if (head.depth >= maxDepth) return null;
    for (const m of def.methods) {
      if (m.pre && !m.pre(b, head.args)) continue;
      const subs = (typeof m.subtasks === 'function' ? m.subtasks(b, head.args) : m.subtasks).map((c) => ({ ...callOf(c), depth: head.depth + 1 }));
      const r = seek([...subs, ...rest], b);
      if (r) return { steps: r.steps, methods: [`${head.task}/${m.name}`, ...r.methods] };
    }
    return null;
  };
  return seek([{ ...callOf(task), later: false, depth: 0 }], beliefs);
}

/** Does a planned step still make sense with these beliefs (its primitive's precondition)? */
export function stillHolds(domain: Domain, step: Step, b: Beliefs): boolean {
  const def = domain.tasks[step.task];
  return !def || def.kind !== 'primitive' || !def.pre || def.pre(b, step.args);
}
