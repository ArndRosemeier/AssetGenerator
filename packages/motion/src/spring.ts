/**
 * Critically damped springs in closed form (exact for any time step), after Daniel Holden's "Spring-It-On"
 * (theorangeduck.com, 2021). A half-life is the time a spring takes to close half its distance to the goal.
 */

const LN2 = Math.LN2;

/** The damping of a spring that closes half its gap in `halflife` seconds. */
export function halflifeToDamping(halflife: number): number {
  return (4 * LN2) / Math.max(halflife, 1e-5);
}

/**
 * A value decaying to zero with its velocity, critically damped: the offset an inertialized transition fades out.
 * Steps x[i], v[i] (one component) by dt in place.
 */
export function decaySpring(x: Float32Array | Float64Array, v: Float32Array | Float64Array, i: number, halflife: number, dt: number): void {
  const y = halflifeToDamping(halflife) / 2;
  const j1 = v[i] + x[i] * y;
  const e = Math.exp(-y * dt);
  x[i] = e * (x[i] + j1 * dt);
  v[i] = e * (v[i] - j1 * y * dt);
}

/** A critically damped spring towards a goal: returns [x, v] after dt (scalar). */
export function springTo(x: number, v: number, goal: number, halflife: number, dt: number): [number, number] {
  const y = halflifeToDamping(halflife) / 2;
  const j0 = x - goal, j1 = v + j0 * y, e = Math.exp(-y * dt);
  return [e * (j0 + j1 * dt) + goal, e * (v - j1 * y * dt)];
}

/**
 * A position whose velocity springs towards a goal velocity (Holden's `spring_character_update`): smooth starts and
 * stops with no overshoot. Returns position, velocity and acceleration after dt (scalar, one axis).
 */
export function velocitySpring(x: number, v: number, a: number, goalV: number, halflife: number, dt: number): [number, number, number] {
  const y = halflifeToDamping(halflife) / 2;
  const j0 = v - goalV, j1 = a + j0 * y, e = Math.exp(-y * dt);
  const y2 = y * y;
  return [
    e * (-j1 / y2 + (-j0 - j1 * dt) / y) + j1 / y2 + j0 / y + goalV * dt + x,
    e * (j0 + j1 * dt) + goalV,
    e * (a - j1 * y * dt),
  ];
}
