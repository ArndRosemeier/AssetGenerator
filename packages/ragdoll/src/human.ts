/**
 * A person's physical body: fourteen capsules (pelvis, belly, chest, head, upper arms, forearms with the hands,
 * thighs, shins, feet) joined at the hips, spine, neck, shoulders, elbows, knees and ankles, each joint with a range a
 * body has (knees and elbows bend one way only) and a motor. Built from the skeleton's bind pose, by game-engine bone
 * names (Actors, Unreal's mannequin): `humanTemplate(bind)`; any skeleton with these bones will do.
 */
import { J_DAMP, JOINT, OFF, World } from './world';

/** How fast the joints' own friction stills a limb turning against its neighbour (1/s). */
export const JOINT_DAMPING = 12;
import { type Quat, type Vec3, add, arc, axisAngle, basis, conj, cross, dot, len, mul, normalize, rot, scale, sub } from './maths';

/** A bone's place and turn in the world (or in the bind pose's space). */
export interface BonePose { readonly p: Vec3; readonly q: Quat }
/** Bones by name. */
export type Pose = Readonly<Record<string, BonePose>>;

export type JointKind = 'spine' | 'neck' | 'shoulder' | 'elbow' | 'hip' | 'knee' | 'ankle';

interface SegmentDef {
  readonly name: string;
  /** The bone this body turns (and, for the pelvis, places). */
  readonly bone: string;
  /** Its capsule from bone `a` to bone `b` (`b` reached past by `past`, a share of a→b, or, as a number, straight up that far times stature). */
  readonly a: string;
  readonly b: string | number;
  readonly past?: number;
  /** A foot: the capsule runs heel to toe along the sole, its underside on the ground the bind pose stands on. */
  readonly sole?: boolean;
  /** Radius at a stature of 1.75 m. */
  readonly radius: number;
  /** Share of the whole body's mass. */
  readonly mass: number;
  readonly parent: number;
  /** Where it hangs from its parent: this bone's place. */
  readonly at?: string;
  readonly joint?: JointKind;
}

/** The segments, parents before children. */
export const SEGMENTS: readonly SegmentDef[] = [
  { name: 'pelvis', bone: 'pelvis', a: 'thigh_r', b: 'thigh_l', radius: 0.11, mass: 0.12, parent: -1 },
  { name: 'belly', bone: 'spine_01', a: 'spine_01', b: 'spine_03', radius: 0.11, mass: 0.14, parent: 0, at: 'spine_01', joint: 'spine' },
  { name: 'chest', bone: 'spine_03', a: 'spine_03', b: 'neck_01', radius: 0.13, mass: 0.17, parent: 1, at: 'spine_03', joint: 'spine' },
  { name: 'head', bone: 'head', a: 'head', b: 0.09, radius: 0.1, mass: 0.08, parent: 2, at: 'head', joint: 'neck' },
  { name: 'upperarm_l', bone: 'upperarm_l', a: 'upperarm_l', b: 'lowerarm_l', radius: 0.05, mass: 0.03, parent: 2, at: 'upperarm_l', joint: 'shoulder' },
  { name: 'lowerarm_l', bone: 'lowerarm_l', a: 'lowerarm_l', b: 'hand_l', past: 0.35, radius: 0.04, mass: 0.024, parent: 4, at: 'lowerarm_l', joint: 'elbow' },
  { name: 'upperarm_r', bone: 'upperarm_r', a: 'upperarm_r', b: 'lowerarm_r', radius: 0.05, mass: 0.03, parent: 2, at: 'upperarm_r', joint: 'shoulder' },
  { name: 'lowerarm_r', bone: 'lowerarm_r', a: 'lowerarm_r', b: 'hand_r', past: 0.35, radius: 0.04, mass: 0.024, parent: 6, at: 'lowerarm_r', joint: 'elbow' },
  { name: 'thigh_l', bone: 'thigh_l', a: 'thigh_l', b: 'calf_l', radius: 0.075, mass: 0.1, parent: 0, at: 'thigh_l', joint: 'hip' },
  { name: 'calf_l', bone: 'calf_l', a: 'calf_l', b: 'foot_l', radius: 0.055, mass: 0.047, parent: 8, at: 'calf_l', joint: 'knee' },
  { name: 'foot_l', bone: 'foot_l', a: 'foot_l', b: 'ball_l', sole: true, radius: 0.04, mass: 0.015, parent: 9, at: 'foot_l', joint: 'ankle' },
  { name: 'thigh_r', bone: 'thigh_r', a: 'thigh_r', b: 'calf_r', radius: 0.075, mass: 0.1, parent: 0, at: 'thigh_r', joint: 'hip' },
  { name: 'calf_r', bone: 'calf_r', a: 'calf_r', b: 'foot_r', radius: 0.055, mass: 0.047, parent: 11, at: 'calf_r', joint: 'knee' },
  { name: 'foot_r', bone: 'foot_r', a: 'foot_r', b: 'ball_r', sole: true, radius: 0.04, mass: 0.015, parent: 12, at: 'foot_r', joint: 'ankle' },
];

export const SEG: Record<string, number> = Object.fromEntries(SEGMENTS.map((s, i) => [s.name, i]));
/** Every bone the body reads or turns. */
export const BONES: readonly string[] = [...new Set(SEGMENTS.flatMap((s) => [s.bone, s.a, ...(typeof s.b === 'string' ? [s.b] : []), ...(s.at ? [s.at] : [])]).concat(['neck_01']))];

/**
 * Each joint's ranges, radians, about its frame (x: along the child, z: the bending axis, y: the third): twist, swing
 * about y, swing about z. For the knee and elbow z is the hinge and positive bends it; for the spine, neck and hip z is
 * the body's left (positive leans forward at the spine and neck, swings the thigh back at the hip).
 */
/** A joint's turn split as the solver limits it: the twist about x, then the swing's y and z (radians). */
export function swingTwist(q: Quat): [number, number, number] {
  const tw = 2 * Math.atan2(q[0], q[3]);
  const sw = mul(q, [-Math.sin(tw / 2), 0, 0, Math.cos(tw / 2)]);
  const s = sw[3] < 0 ? -1 : 1;
  return [Math.atan2(Math.sin(tw), Math.cos(tw)), 2 * Math.asin(Math.max(-1, Math.min(1, s * sw[1]))), 2 * Math.asin(Math.max(-1, Math.min(1, s * sw[2])))];
}

const RANGES: Record<JointKind, { twist: [number, number]; y: [number, number]; z: [number, number] }> = {
  spine: { twist: [-0.35, 0.35], y: [-0.3, 0.3], z: [-0.35, 0.6] },
  neck: { twist: [-0.9, 0.9], y: [-0.5, 0.5], z: [-0.6, 0.8] },
  shoulder: { twist: [-1.2, 1.2], y: [-1.7, 1.7], z: [-1.7, 1.7] },
  elbow: { twist: [-1.3, 1.3], y: [-0.05, 0.05], z: [-0.05, 2.6] },
  hip: { twist: [-0.6, 0.6], y: [-0.6, 0.6], z: [-2.0, 0.4] },
  knee: { twist: [-0.15, 0.15], y: [-0.05, 0.05], z: [-0.03, 2.4] },
  ankle: { twist: [-0.3, 0.3], y: [-0.3, 0.3], z: [-0.6, 0.6] },
};

/** How strong each joint's motor is against the others (the legs and back carry the body). */
export const STRENGTH: Record<JointKind, number> = { spine: 1, neck: 0.7, shoulder: 0.5, elbow: 0.4, hip: 1, knee: 1, ankle: 0.7 };

export interface Segment {
  readonly def: SegmentDef;
  /** The body's turn from its bone's: body = bone · off⁻¹. */
  readonly off: Quat;
  /** The capsule's centre in its bone's frame. */
  readonly centre: Vec3;
  readonly radius: number;
  readonly half: number;
  readonly mass: number;
}

export interface JointT {
  readonly kind: JointKind;
  readonly a: number;
  readonly b: number;
  readonly onA: Vec3;
  readonly onB: Vec3;
  readonly frameA: Quat;
  readonly frameB: Quat;
}

export interface HumanTemplate {
  readonly segments: readonly Segment[];
  readonly joints: readonly JointT[];
  /** Standing height (m) and mass (kg). */
  readonly stature: number;
  readonly mass: number;
  /** Hip to ankle, m. */
  readonly leg: number;
  /**
   * The guard: each arm's shoulder and elbow motor targets (left, right) that bring the hand up to the side of the
   * head, a little before the face, the elbow down and out: what a falling person does to shield the head.
   */
  readonly guard: readonly [readonly [Quat, Quat], readonly [Quat, Quat]];
}

/**
 * A person's body from their skeleton's bind pose (bone places and turns in one space, metres; up +y, the person
 * facing +z, their left +x, as Actors' people stand). `mass` defaults to 70 kg at 1.75 m, by volume.
 */
export function humanTemplate(bind: Pose, mass?: number): HumanTemplate {
  const P = (n: string): Vec3 => {
    const b = bind[n];
    if (!b) throw new Error(`ragdoll: the skeleton has no bone ${n}`);
    return b.p;
  };
  const lowest = Math.min(P('ball_l')[1], P('ball_r')[1], P('foot_l')[1], P('foot_r')[1]);
  const stature = (P('head')[1] - lowest) * 1.1;
  const k = stature / 1.75;
  const total = mass ?? 70 * k * k * k;
  const share = SEGMENTS.reduce((s, d) => s + d.mass, 0);
  const left = normalize(sub(P('thigh_l'), P('thigh_r')));
  const up: Vec3 = [0, 1, 0];
  const fwd = normalize(cross(left, up));
  const ends = (d: SegmentDef): [Vec3, Vec3] => {
    const a = P(d.a);
    if (d.sole) {
      const toe = P(d.b as string), y = lowest - 0.02 * k + d.radius * k;
      const heel = sub(a, scale(fwd, 0.05 * k)), tip = add(toe, scale(fwd, 0.05 * k));
      return [[heel[0], y, heel[2]], [tip[0], y, tip[2]]];
    }
    if (typeof d.b === 'number') return [a, add(a, [0, d.b * stature, 0])];
    const b = P(d.b);
    return [a, d.past ? add(b, scale(sub(b, a), d.past)) : b];
  };
  const bodyQ: Quat[] = [];
  const segments: Segment[] = SEGMENTS.map((d) => {
    const [a, b] = ends(d);
    const axis = normalize(sub(b, a));
    // The capsule's y along it; its z forward where it can be (else up), its x then to the side.
    let z = sub(fwd, scale(axis, dot(fwd, axis)));
    if (len(z) < 0.3) z = sub(up, scale(axis, dot(up, axis)));
    z = normalize(z);
    const q = basis(cross(axis, z), axis, z);
    bodyQ.push(q);
    const radius = d.radius * k;
    const half = Math.max(0.01, len(sub(b, a)) / 2 - (d.name === 'pelvis' ? 0 : radius * 0.5));
    const bone = bind[d.bone];
    const mid = scale(add(a, b), 0.5);
    return { def: d, off: mul(conj(q), bone.q), centre: rot(conj(bone.q), sub(mid, bone.p)), radius, half, mass: (total * d.mass) / share };
  });
  const centreOf = (i: number): Vec3 => { const [a, b] = ends(SEGMENTS[i]); return scale(add(a, b), 0.5); };
  const dirOf = (i: number): Vec3 => { const [a, b] = ends(SEGMENTS[i]); return normalize(sub(b, a)); };
  const joints: JointT[] = [];
  SEGMENTS.forEach((d, b) => {
    if (d.parent < 0 || !d.joint) return;
    const a = d.parent, at = P(d.at!);
    const x = dirOf(b);
    let z: Vec3;
    if (d.joint === 'elbow' || d.joint === 'knee') {
      // The hinge: across the bend if bent, else across the limb and the body's forward.
      const up2 = dirOf(a), bend = cross(up2, x);
      z = len(bend) > 0.15 ? bend : d.joint === 'knee' ? cross(fwd, up2) : cross(up2, fwd);
    } else if (d.joint === 'shoulder') z = fwd;
    else z = left;
    z = sub(z, scale(x, dot(z, x)));
    if (len(z) < 1e-3) z = sub(up, scale(x, dot(up, x)));
    z = normalize(z);
    const J = basis(x, cross(z, x), z);
    joints.push({
      kind: d.joint, a, b,
      onA: rot(conj(bodyQ[a]), sub(at, centreOf(a))),
      onB: rot(conj(bodyQ[b]), sub(at, centreOf(b))),
      frameA: mul(conj(bodyQ[a]), J),
      frameB: mul(conj(bodyQ[b]), J),
    });
  });
  // Bent in the bind pose: a hinge's range counts from straight.
  const leg = len(sub(P('thigh_l'), P('calf_l'))) + len(sub(P('calf_l'), P('foot_l')));
  const guard = ([0, 1] as const).map((side) => {
    const ua = side === 0 ? SEG.upperarm_l : SEG.upperarm_r, fa = ua + 1;
    const js = joints.findIndex((j) => j.b === ua), je = joints.findIndex((j) => j.b === fa);
    const sh = P(SEGMENTS[ua].at!), el = P(SEGMENTS[fa].at!), [, handEnd] = ends(SEGMENTS[fa]);
    const sideX = side === 0 ? 1 : -1;
    const target = add(P('head'), [sideX * 0.11 * k, -0.02 * k, 0.09 * k]);
    // The elbow's bend for that reach (law of cosines), about its hinge.
    const l1 = len(sub(el, sh)), l2 = len(sub(handEnd, el));
    const reach = Math.min(l1 + l2 - 1e-3, Math.max(Math.abs(l1 - l2) + 1e-3, len(sub(target, sh))));
    const inner = Math.acos(Math.max(-1, Math.min(1, (l1 * l1 + l2 * l2 - reach * reach) / (2 * l1 * l2))));
    const bend = Math.min(2.4, Math.PI - inner);
    const hinge = rot(mul(bodyQ[ua], joints[je].frameA), [0, 0, 1]);
    const H = axisAngle(hinge, bend);
    const bentHand = add(el, rot(H, sub(handEnd, el)));
    // The whole arm turned at the shoulder so the hand reaches the target, then about that line so the elbow hangs down and out.
    const R1 = arc(sub(bentHand, sh), sub(target, sh));
    const line = normalize(sub(target, sh));
    const elbow1 = rot(R1, sub(el, sh));
    const pole = normalize([sideX * 0.6, -1, 0.3]);
    const off = (v: Vec3) => normalize(sub(v, scale(line, dot(v, line))));
    const e = off(elbow1), p = off(pole);
    // Of the turns about that line, the one nearest the elbow's pole that the shoulder can take (a skeleton bound
    // with its arms out would otherwise roll the arm half round to get there, past what a shoulder turns).
    const toPole = Math.atan2(dot(cross(e, p), line), dot(e, p)), lim = RANGES.shoulder;
    const shoulderAt = (roll: number): Quat => {
      const qu = mul(mul(axisAngle(line, roll), R1), bodyQ[ua]);
      return mul(conj(mul(bodyQ[SEG.chest], joints[js].frameA)), mul(qu, joints[js].frameB));
    };
    let roll = toPole, worst = Infinity;
    for (let n = 0; n < 72; n++) {
      const r = toPole + (n * Math.PI) / 36, [tw, sy, sz] = swingTwist(shoulderAt(r));
      const off = Math.abs(Math.atan2(Math.sin(r - toPole), Math.cos(r - toPole)));
      const over = Math.max(0, Math.abs(tw) - lim.twist[1] * 0.8) + Math.max(0, Math.abs(sy) - lim.y[1] * 0.8) + Math.max(0, Math.abs(sz) - lim.z[1] * 0.8);
      const cost = over * 10 + off;
      if (cost < worst) { worst = cost; roll = r; }
    }
    const R = mul(axisAngle(line, roll), R1);
    const qu = mul(R, bodyQ[ua]), qf = mul(R, mul(H, bodyQ[fa]));
    const shoulder = shoulderAt(roll);
    const elbowQ = mul(conj(mul(qu, joints[je].frameA)), mul(qf, joints[je].frameB));
    return [shoulder, elbowQ] as [Quat, Quat];
  }) as unknown as [[Quat, Quat], [Quat, Quat]];
  return { segments, joints, stature, mass: total, leg, guard };
}

/** How fast a body's turning dies away by itself (1/s), standing. */
export const SPIN = 2;

/** A world holding one person's body (bodies in segment order, joints in template order), at rest in the bind pose. */
export function humanWorld(t: HumanTemplate): World {
  const w = new World(t.segments.length, t.joints.length);
  for (const s of t.segments) w.addBody({ mass: s.mass, radius: s.radius, half: s.half, damping: 0.2, spinDamping: SPIN });
  for (const j of t.joints) {
    const r = RANGES[j.kind];
    w.addJoint({ a: j.a, b: j.b, onA: j.onA, onB: j.onB, frameA: j.frameA, frameB: j.frameB, twist: r.twist, swingY: r.y, swingZ: r.z });
    w.motor(w.joints - 1, null, OFF);
    w.joint[(w.joints - 1) * JOINT + J_DAMP] = JOINT_DAMPING;
  }
  return w;
}

export { axisAngle };
