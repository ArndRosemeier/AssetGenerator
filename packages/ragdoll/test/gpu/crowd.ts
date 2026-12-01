// Twelve or more people set going differently, for the GPU check and its CPU twin.
import { World, STATE, humanTemplate, humanWorld, motorCompliance, axisAngle, mul, conj } from '../../src/index';
import { standing } from '../rig';

export /** `n` people in one world, each set going differently. */
function crowd(n: number): World {
  const t = humanTemplate(standing());
  const one = humanWorld(t);
  const w = new World(n * one.bodies, n * one.joints);
  for (let p = 0; p < n; p++) {
    const ox = (p % 8) * 2, oz = Math.floor(p / 8) * 2, base = w.bodies;
    for (let i = 0; i < one.bodies; i++) {
      const s = t.segments[i];
      const b = w.addBody({ mass: s.mass, radius: s.radius, half: s.half, damping: 0.2, spinDamping: 2 });
      const o = i * STATE, st = one.state;
      // The standing pose (each body as the bind pose has it), moved over.
      const bone = standing(ox, oz)[s.def.bone];
      const q = mul(bone.q, conj(s.off));
      const c = [bone.p[0] + s.centre[0], bone.p[1] + s.centre[1], bone.p[2] + s.centre[2]];
      w.place(b, c, q);
      w.groundAt(b, [0, 0, 0], p % 3 === 2 ? [0.17, 0.985, 0] : [0, 1, 0]);
      void o; void st;
    }
    t.joints.forEach((j) => {
      const id = w.addJoint({ a: base + j.a, b: base + j.b, onA: j.onA, onB: j.onB, frameA: j.frameA, frameB: j.frameB, twist: [-0.6, 0.6], swingY: [-0.6, 0.6], swingZ: [-0.03, 2.4] });
      // Motors: towards standing (some), bent knees (others), off (the rest).
      if (p % 3 === 0) w.motor(id, [0, 0, 0, 1], motorCompliance(j.kind, 1));
      else if (p % 3 === 1) w.motor(id, axisAngle([0, 0, 1], j.kind === 'knee' ? 0.8 : 0.1), motorCompliance(j.kind, 0.4));
    });
    if (p % 3 === 0) w.pin(base, null, null, -1, -1);
    // Struck: a push on the chest of each.
    w.push(base + 2, [((p % 5) - 2) * 10, 0, 30 - p * 3], [ox, 1.3, oz]);
  }
  return w;
}

