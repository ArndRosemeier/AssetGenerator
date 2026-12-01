/**
 * Things held in the hand, as data: what a thing is drawn as (`model`), which hand holds it and how it sits there
 * (`grip`); and where things lie at a work place when nobody has them in hand (a `RestLayout`: the smith's hammer and
 * tongs on the anvil's face), so a body reaches down to take them up there and lays them down there again. Pure.
 */

export interface Point { readonly x: number; readonly y: number; readonly z: number }
export type Hand = 'right' | 'left';
export type Vec3 = readonly [number, number, number];

/** A thing that can be held. */
export interface HeldThing {
  readonly id: string;
  /** What it is drawn as (the game's model id). */
  readonly model: string;
  /** The hand it is held in. */
  readonly hand: Hand;
  /** How it sits in that hand, on top of the hand's own grip frame: moved (m) and turned (radians about x, y, z). */
  readonly grip?: { readonly at?: Vec3; readonly turn?: Vec3 };
  /** The hand closes round it this far (0..1; default 1: a haft, a handle). */
  readonly close?: number;
}

/** One tool lying down: its grip (world; where the hand closes round it) and its own axes laid in the world. */
export interface ToolRest {
  /** The grip: the tool's own origin, where it sits in the hand. */
  readonly grip: Point;
  /** Where the hand's wrist is as it takes the tool (world): over the grip. */
  readonly hand: Point;
  /** The tool's own x, y (along the haft) and z axes in the world (unit vectors). */
  readonly x: Vec3;
  readonly y: Vec3;
  readonly z: Vec3;
}

/** A way in the frame of someone facing their work. */
export type Axis = 'up' | 'down' | 'right' | 'left' | 'ahead' | 'back';

/** Where a thing lies at a work place, in the frame of the one standing at it: `at` [right, ahead, up] of the work's
 * middle (m); its own x and y axes laid along `x` and `y` (z follows: x × y). */
export interface RestPlace {
  readonly thing: string;
  readonly at: Vec3;
  readonly x: Axis;
  readonly y: Axis;
}

/** What lies at a kind of work place, by the hand that takes it up. */
export interface RestLayout {
  readonly right?: RestPlace;
  readonly left?: RestPlace;
}

/** How far over the grip the wrist is as the hand closes round a thing lying down (m). */
export const WRIST_OVER_GRIP = 0.06;

/** Things lying at a work place, by hand. */
export interface Rests { readonly right: ToolRest | null; readonly left: ToolRest | null }

/**
 * Where the things of `layout` lie at a work place: `spot` where one stands before it, `work` the middle of its top.
 */
export function restsAt(layout: RestLayout, spot: { readonly x: number; readonly z: number }, work: Point): Rests {
  const fl = Math.hypot(work.x - spot.x, work.z - spot.z) || 1;
  const fx = (work.x - spot.x) / fl, fz = (work.z - spot.z) / fl;
  // The right of one facing the work.
  const rx = -fz, rz = fx;
  const axis = (a: Axis): Vec3 => {
    switch (a) {
      case 'up': return [0, 1, 0];
      case 'down': return [0, -1, 0];
      case 'right': return [rx, 0, rz];
      case 'left': return [-rx, 0, -rz];
      case 'ahead': return [fx, 0, fz];
      default: return [-fx, 0, -fz];
    }
  };
  const one = (p: RestPlace | undefined): ToolRest | null => {
    if (!p) return null;
    const [right, ahead, up] = p.at;
    const grip = { x: work.x + rx * right + fx * ahead, y: work.y + up, z: work.z + rz * right + fz * ahead };
    const x = axis(p.x), y = axis(p.y);
    const z: Vec3 = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]];
    return { grip, hand: { x: grip.x - fx * 0.02, y: grip.y + WRIST_OVER_GRIP, z: grip.z - fz * 0.02 }, x, y, z };
  };
  return { right: one(layout.right), left: one(layout.left) };
}
