/**
 * Where a body means to go: its place on the ground moved by critically damped springs towards a wanted velocity and
 * facing (Holden's controller), so it speeds up, slows down and turns the way people do, and the same springs
 * predict the next second for the search. A game with its own movement (an NPC walked along a path by the world
 * simulation) can skip this and hand the matcher its own future instead.
 */

import { angleDiff } from '@futuremagic/core';
import type { MatchGoal } from './matcher';
import { springTo, velocitySpring } from './spring';

export interface Mover {
  x: number; z: number;
  vx: number; vz: number;
  ax: number; az: number;
  /** Facing (radians; 0 along +z, positive towards +x) and its rate. */
  yaw: number; turn: number;
}

export interface MoveGoal {
  /** Wanted ground velocity (world, m/s). */
  vx: number; vz: number;
  /** Wanted facing; usually the direction of travel, or towards what the body watches while it steps aside. */
  yaw: number;
}

export interface MoverOptions {
  /** How quickly the velocity follows the wish (s, default 0.27). */
  moveHalflife?: number;
  /** How quickly the facing follows (s, default 0.27). */
  turnHalflife?: number;
}

export function createMover(x = 0, z = 0, yaw = 0): Mover {
  return { x, z, vx: 0, vz: 0, ax: 0, az: 0, yaw, turn: 0 };
}

/** Steps a mover towards its goal by dt, in place. */
export function stepMover(m: Mover, goal: MoveGoal, dt: number, options: MoverOptions = {}): void {
  const mh = options.moveHalflife ?? 0.27, th = options.turnHalflife ?? 0.27;
  [m.x, m.vx, m.ax] = velocitySpring(m.x, m.vx, m.ax, goal.vx, mh, dt);
  [m.z, m.vz, m.az] = velocitySpring(m.z, m.vz, m.az, goal.vz, mh, dt);
  [m.yaw, m.turn] = springTo(m.yaw, m.turn, m.yaw + angleDiff(m.yaw, goal.yaw), th, dt);
}

/** Where the mover will be after t seconds if the goal holds: out = [x, z, yaw]. Closed form, any t. */
export function predictMover(m: Mover, goal: MoveGoal, t: number, out: number[], options: MoverOptions = {}): number[] {
  const mh = options.moveHalflife ?? 0.27, th = options.turnHalflife ?? 0.27;
  out[0] = velocitySpring(m.x, m.vx, m.ax, goal.vx, mh, t)[0];
  out[1] = velocitySpring(m.z, m.vz, m.az, goal.vz, mh, t)[0];
  out[2] = springTo(m.yaw, m.turn, m.yaw + angleDiff(m.yaw, goal.yaw), th, t)[0];
  return out;
}

/**
 * A goal that walks to a spot and stops on it: towards it at `speed`, braking (about `brake` m/s², default 0.72) so the
 * springs come to rest there, within a centimetre, instead of overshooting. Facing: `yaw` if given, else the way it goes.
 */
export function arriveGoal(m: Mover, tx: number, tz: number, speed: number, yaw?: number, brake = 0.72): MoveGoal {
  const dx = tx - m.x, dz = tz - m.z, d = Math.hypot(dx, dz);
  if (d < 1e-6) return { vx: 0, vz: 0, yaw: yaw ?? m.yaw };
  // The velocity lags its goal (by about a fifth of a second with the default springs): brake for where the body will be.
  const closing = (m.vx * dx + m.vz * dz) / d;
  const ahead = d - closing * 0.2;
  const v = Math.sign(ahead) * Math.min(speed, Math.sqrt(2 * brake * Math.abs(ahead)));
  return { vx: (dx / d) * v, vz: (dz / d) * v, yaw: yaw ?? (d > 0.05 ? Math.atan2(dx, dz) : m.yaw) };
}

/** The matcher's goal for a body moved by a mover: its springs predict the future, its place is where the body is held. */
export function moverGoal(m: Mover, goal: MoveGoal, options: MoverOptions = {}, extra: Pick<MatchGoal, 'require' | 'exclude'> = {}): MatchGoal {
  return { ...extra, future: (t, out) => { predictMover(m, goal, t, out, options); } };
}
