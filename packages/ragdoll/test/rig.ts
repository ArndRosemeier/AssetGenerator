// A standing person's skeleton (Actors' bone names), 1.75 m, facing +z, their left +x, every bone unturned.
import type { Pose } from '../src/index';

const P: Record<string, [number, number, number]> = {
  pelvis: [0, 0.95, 0], spine_01: [0, 1.0, 0], spine_02: [0, 1.12, 0], spine_03: [0, 1.25, 0], neck_01: [0, 1.45, 0], head: [0, 1.55, 0.01],
  clavicle_l: [0.03, 1.42, 0], upperarm_l: [0.18, 1.42, 0], lowerarm_l: [0.22, 1.13, -0.01], hand_l: [0.24, 0.88, 0.02],
  thigh_l: [0.09, 0.92, 0], calf_l: [0.09, 0.5, 0.01], foot_l: [0.09, 0.08, -0.02], ball_l: [0.09, 0.02, 0.12],
};
for (const [n, p] of Object.entries({ ...P })) if (n.endsWith('_l')) P[n.slice(0, -2) + '_r'] = [-p[0], p[1], p[2]];

/** The bind pose, moved by (dx, dz) and turned `yaw` about up. */
export function standing(dx = 0, dz = 0, yaw = 0): Pose {
  const c = Math.cos(yaw), s = Math.sin(yaw), q: [number, number, number, number] = [0, Math.sin(yaw / 2), 0, Math.cos(yaw / 2)];
  return Object.fromEntries(Object.entries(P).map(([n, p]) => [n, { p: [p[0] * c + p[2] * s + dx, p[1], -p[0] * s + p[2] * c + dz] as [number, number, number], q }]));
}
