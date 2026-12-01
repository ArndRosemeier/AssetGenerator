/**
 * A person's physical body and the simple nervous system that runs it (plan: "joints with limits and motors that
 * pull towards the animated pose, and a simple nervous system that keeps balance when hit, staggers, catches itself,
 * and shields the head when falling").
 *
 * While nothing happens the body is the animation's (`weight` 0, nothing simulated). Struck (`hit`), it takes over
 * from the pose it was in: the motors pull every joint towards the animation, the planted feet hold, and the
 * balance reflex watches the capture point (Pratt et al. 2006: where the body would have to step to stop, from the
 * centre of mass and its velocity). While that lies within the feet it sways back; when it leaves them a foot is
 * swung there, a step at a time, until the body stands again; then it steps back to where the animation stands and
 * hands the body back. When it cannot be caught (the push too strong, too many steps, the trunk tipped too far) or
 * when told to (`fall`), it falls: the legs give, the chin tucks, and the hands come up to the sides of the head
 * until it lies still. Fallen dead, the body is limp. `rise` hands a fallen body back to the animation.
 *
 * Pure and deterministic: the same blows on the same poses give the same body.
 */
import { stepCpu } from './cpu';
import { type BonePose, type HumanTemplate, type JointKind, type JointT, type Pose, SEG, SPIN, STRENGTH, humanWorld } from './human';
import { type Quat, type Vec3, add, angleBetween, axisAngle, basis, conj, cross, dot, len, lerp3, mul, normalize, rot, scale, slerp, sub } from './maths';
import { OFF, P_ADAMP, P_INVM, P_LDAMP, PROPS, S_Q, S_V, STATE, World } from './world';

/** What the body is doing. */
export type Mode = 'still' | 'reel' | 'settle' | 'fall' | 'down' | 'rise';

/** The ground: a height under (x, z), or one height everywhere. */
export type Ground = number | ((x: number, z: number) => number);

const G = 9.81;
/** The reflex's strengths (compliances of its pins; damping of the hips' sway while reeling, 1/s). */
export const TUNE = { pelvisPos: 4e-4, pelvisTurn: 3e-3, footPos: 1e-5, swingPos: 2e-4, footTurn: 1e-3, sway: 1, fallSpin: 3, lieSpin: 8 };
const FEET = [SEG.foot_l, SEG.foot_r] as const;
/** The bodies above the legs (they move with the hips). */
const UPPER = ['pelvis', 'belly', 'chest', 'head', 'upperarm_l', 'lowerarm_l', 'upperarm_r', 'lowerarm_r'].map((n) => SEG[n]);
/** Steps the body may take to catch itself before it gives up and falls. */
const MAX_STEPS = 4;
/** How far (in legs) a body kept on its feet may be carried from where its animation stands. */
const TETHER = 0.7;
/** The trunk tipped further than this from upright cannot be caught (radians). */
const TIP_OVER = 0.95;
/** Handing the body back to the animation takes this long (s). */
const SETTLE = 0.3;
/** A fallen body is down when it has been this slow (m/s) for DOWN_AFTER s, and still (asleep) when slower than SLEEP for SLEEP_AFTER s. */
/** The fastest the body's centre is carried by a blow (m/s): no one is thrown faster than they can stumble. */
const MAX_SWAY_SPEED = 2.5;
const DOWN_SPEED = 0.35, DOWN_AFTER = 0.35, DOWN_BY = 2.5, SLEEP_SPEED = 0.06, SLEEP_AFTER = 0.8;

/** Motor compliance for a joint at this tone (0..1; 0 is off). */
export function motorCompliance(kind: JointKind, tone: number): number {
  return tone <= 0.001 ? OFF : 2e-4 / (STRENGTH[kind] * tone * tone);
}

interface Step {
  readonly foot: 0 | 1;
  readonly from: Vec3;
  readonly to: Vec3;
  readonly fromQ: Quat;
  readonly toQ: Quat;
  readonly dur: number;
  t: number;
  /** A step back towards the animation's stance, not one to catch a fall. */
  readonly back: boolean;
}

interface Leg { readonly thigh: number; readonly calf: number; readonly hip: JointT; readonly knee: JointT; readonly ankle: JointT; readonly l1: number; readonly l2: number }

export interface HitOptions {
  /** The body always catches itself, however hard the blow (a game whose rules say the struck one stays up). */
  readonly keepFeet?: boolean;
}

export class Ragdoll {
  readonly world: World;
  mode: Mode = 'still';
  /** Each body's place and turn when last watched (watchStill), and whether they are known yet. */
  private readonly was: Float64Array;
  private watched = false;
  /** How much of the drawn body is the physics' (0: the animation's). */
  weight = 0;
  /** Steps taken to catch the last blow. */
  steps = 0;
  /** Simulated: false while still, rising, or fallen and settled. */
  get awake(): boolean { return this.mode === 'reel' || this.mode === 'settle' || this.mode === 'fall' || (this.mode === 'down' && !this.asleep); }

  private readonly k: number;
  private readonly legs: readonly [Leg, Leg];
  private sinceStep = 0;
  private lastFoot: 0 | 1 | null = null;
  /** Caught, and walking back into the animation's stance (its weight carried over the feet as they go). */
  private returning = false;
  /** How long it has stood caught (s). */
  private stillFor = 0;
  /** Since the last blow (s), and the part of its push the body as a whole has yet to feel (m/s). */
  private sinceHit = 9;
  private readonly pending: Vec3 = [0, 0, 0];
  /** The body's centre swayed from where the animation has it (on the ground), and how fast it sways. */
  private readonly sway: Vec3 = [0, 0, 0];
  private readonly swayV: Vec3 = [0, 0, 0];
  /** The joints' turns as the body came to lie. */
  private lay: Quat[] = [];
  private t = 0;
  private asleep = false;
  private slowFor = 0;
  private dead = false;
  private keepFeet = false;
  private step: Step | null = null;
  /** Where each foot stands (or will, when its step lands): the place of the foot body. */
  private readonly planted: [Vec3, Vec3] = [[0, 0, 0], [0, 0, 0]];
  private readonly plantedQ: [Quat, Quat] = [[0, 0, 0, 1], [0, 0, 0, 1]];
  /** The animation's bodies this frame and last (places and turns), and the frame's length. */
  private anim: { x: Vec3[]; q: Quat[] } | null = null;
  private last: { x: Vec3[]; q: Quat[] } | null = null;
  private lastDt = 1 / 60;
  private ground: Ground = 0;
  private riseFor = 1;

  constructor(readonly template: HumanTemplate) {
    this.world = humanWorld(template);
    this.was = new Float64Array(this.world.bodies * 7);
    this.k = template.stature / 1.75;
    const joint = (b: number) => template.joints.find((j) => j.b === b)!;
    this.legs = ([['thigh_l', 'calf_l', 'foot_l'], ['thigh_r', 'calf_r', 'foot_r']] as const).map(([th, ca, fo]) => {
      const hip = joint(SEG[th]), knee = joint(SEG[ca]), ankle = joint(SEG[fo]);
      return { thigh: SEG[th], calf: SEG[ca], hip, knee, ankle, l1: len(sub(hip.onB, knee.onA)), l2: len(sub(knee.onB, ankle.onA)) };
    }) as unknown as Ragdoll['legs'];
  }

  // --- what the game tells it ------------------------------------------------------------------------------------

  /** The animation's pose this frame (lead bones by name, in the world), and the frame's length. Call every frame the body is near. */
  pose(bones: Pose, dt: number): void {
    this.last = this.anim;
    this.lastDt = dt;
    const x: Vec3[] = [], q: Quat[] = [];
    for (const s of this.template.segments) {
      const b: BonePose | undefined = bones[s.def.bone];
      if (!b) throw new Error(`ragdoll: pose has no ${s.def.bone}`);
      q.push(mul(b.q, conj(s.off)));
      x.push(add(b.p, rot(b.q, s.centre)));
    }
    this.anim = { x, q };
  }

  /**
   * Struck on `segment` (index or name, SEGMENTS) by `impulse` (N·s, in the world) at `point` (default: the
   * segment's centre). From still, the body takes over from the animation's pose first.
   */
  hit(segment: number | string, impulse: readonly number[], point?: readonly number[], opts: HitOptions = {}): void {
    const i = typeof segment === 'string' ? SEG[segment] : segment;
    if (this.mode === 'still' || this.mode === 'settle' || this.mode === 'rise') this.wake('reel');
    if (this.mode === 'reel') { this.keepFeet = this.keepFeet || !!opts.keepFeet; this.t = 0; }
    this.asleep = false;
    if (this.mode === 'reel') { this.returning = false; this.sinceHit = 0; this.pending[0] += impulse[0] / this.template.mass; this.pending[2] += impulse[2] / this.template.mass; }
    const o = i * STATE;
    this.world.push(i, impulse, point ?? [this.world.state[o], this.world.state[o + 1], this.world.state[o + 2]]);
  }

  /** Falls where it stands: fainting or knocked down (shielding the head), or dead (limp). */
  fall(dead = false): void {
    if (this.mode === 'still' || this.mode === 'settle' || this.mode === 'rise') this.wake('fall');
    this.dead = this.dead || dead;
    if (this.mode !== 'fall' && this.mode !== 'down') this.enter('fall');
  }

  /** Hands a fallen body back to the animation over `secs` (the game plays getting up meanwhile). */
  rise(secs = 1): void {
    if (this.mode !== 'down' && this.mode !== 'fall') return;
    this.riseFor = Math.max(0.05, secs);
    this.dead = false;
    this.enter('rise');
  }

  /**
   * How far the body has been driven from where the animation stands (on the ground, m), handed over to the game:
   * a game that can move the person there (the hero) calls this once the body has caught itself (`caught`), moves
   * them by it, and the body no longer walks back. One that cannot (a foe the rules hold in place) leaves it, and the
   * body steps back into its stance.
   */
  takeDrift(): Vec3 {
    const d: Vec3 = [this.sway[0], 0, this.sway[2]];
    this.sway[0] = 0; this.sway[2] = 0;
    return d;
  }

  /** Caught: standing again after a blow, moving no more (though perhaps not where the animation stands). */
  get caught(): boolean {
    return this.mode === 'reel' && !this.step && this.stillFor > 0;
  }

  /**
   * Hands a reeling body back to the animation over a moment, wherever it has got to (the person walks on or turns
   * away: the animation goes elsewhere and the feet must go with it). Nothing for a fallen one.
   */
  settle(): void {
    if (this.mode === 'reel') this.enter('settle');
  }

  /** Lets go at once: the animation's again (a body taken away, a scene cut). */
  release(): void {
    this.enter('still');
    this.weight = 0;
    this.dead = false;
  }

  // --- each frame -------------------------------------------------------------------------------------------------

  /** Steps the body by dt over `ground` (after `pose`). */
  update(dt: number, ground: Ground = this.ground): void {
    this.ground = ground;
    if (dt <= 0) return;
    this.t += dt;
    const a = this.anim;
    switch (this.mode) {
      case 'still': this.weight = 0; return;
      case 'rise':
        this.weight = Math.max(0, this.weight - dt / this.riseFor);
        if (this.weight === 0) this.enter('still');
        return;
      case 'reel': this.reel(dt); break;
      case 'settle':
        this.weight = Math.max(0, this.weight - dt / SETTLE);
        if (a) this.driveTo(a.q, 1);
        if (a) { this.pinFeetTo(a.x, a.q); this.pinPelvis(a.x[SEG.pelvis], a.q[SEG.pelvis]); }
        if (this.weight === 0) { this.enter('still'); return; }
        break;
      case 'fall': this.falling(); break;
      case 'down': this.lying(); break;
    }
    if (this.asleep) return;
    this.groundAll();
    stepCpu(this.world, Math.min(dt, 1 / 20));
    this.watchStill(dt);
  }

  /** The drawn pose of segment i's bone (where the physics has it). */
  bone(i: number): BonePose {
    const s = this.template.segments[i], o = i * STATE, st = this.world.state;
    const q: Quat = [st[o + S_Q], st[o + S_Q + 1], st[o + S_Q + 2], st[o + S_Q + 3]];
    const bq = mul(q, s.off);
    return { p: sub([st[o], st[o + 1], st[o + 2]], rot(bq, s.centre)), q: bq };
  }

  /** The centre of mass and its velocity. */
  centre(): { x: Vec3; v: Vec3 } {
    const w = this.world, st = w.state;
    let m = 0;
    let x: Vec3 = [0, 0, 0], v: Vec3 = [0, 0, 0];
    for (let i = 0; i < w.bodies; i++) {
      const mi = 1 / w.props[i * PROPS + P_INVM], o = i * STATE;
      m += mi;
      x = add(x, scale([st[o], st[o + 1], st[o + 2]], mi));
      v = add(v, scale([st[o + S_V], st[o + S_V + 1], st[o + S_V + 2]], mi));
    }
    return { x: scale(x, 1 / m), v: scale(v, 1 / m) };
  }

  /** Where body i is now. */
  at(i: number): Vec3 { const o = i * STATE, s = this.world.state; return [s[o], s[o + 1], s[o + 2]]; }
  turn(i: number): Quat { const o = i * STATE + S_Q, s = this.world.state; return [s[o], s[o + 1], s[o + 2], s[o + 3]]; }

  // --- the states ---------------------------------------------------------------------------------------------------

  private enter(m: Mode): void {
    this.mode = m;
    for (let i = 0; i < this.world.bodies; i++) {
      this.world.props[i * PROPS + P_LDAMP] = m === 'reel' || m === 'settle' ? TUNE.sway : 0.2;
      // Lying, limbs come to rest (a capsule would otherwise roll and spin on the ground for ever).
      this.world.props[i * PROPS + P_ADAMP] = m === 'down' ? TUNE.lieSpin : m === 'fall' ? TUNE.fallSpin : SPIN;
    }
    this.t = 0;
    this.slowFor = 0;
    this.watched = false;
    if (m === 'still') { this.step = null; this.keepFeet = false; this.asleep = false; }
    if (m === 'fall') { this.step = null; this.asleep = false; for (let i = 0; i < this.world.bodies; i++) this.world.pin(i, null, null, OFF, OFF); }
    if (m === 'rise') this.asleep = true;
    if (m === 'down') this.lay = this.template.joints.map((j) => mul(conj(mul(this.turn(j.a), j.frameA)), mul(this.turn(j.b), j.frameB)));
  }

  /** Takes over from the animation's pose (moving as it moved). */
  private wake(m: Mode): void {
    const a = this.anim;
    if (!a) throw new Error('ragdoll: no pose yet (call pose() first)');
    if (this.mode === 'still' || this.mode === 'rise') {
      const l = this.last, dt = this.lastDt;
      for (let i = 0; i < this.world.bodies; i++) {
        const v = l ? scale(sub(a.x[i], l.x[i]), 1 / dt) : [0, 0, 0];
        let w: Vec3 = [0, 0, 0];
        if (l) {
          let d = mul(a.q[i], conj(l.q[i]));
          if (d[3] < 0) d = [-d[0], -d[1], -d[2], -d[3]];
          w = scale([d[0], d[1], d[2]], 2 / dt);
        }
        // The body as drawn now: a rising one from where it lay.
        if (this.mode === 'still') this.world.place(i, a.x[i], a.q[i], v, w);
      }
      for (const f of [0, 1] as const) { this.planted[f] = a.x[FEET[f]]; this.plantedQ[f] = a.q[FEET[f]]; }
    }
    this.weight = 1;
    this.steps = 0;
    this.step = null;
    this.sway.fill(0); this.swayV.fill(0); this.pending.fill(0);
    this.lastFoot = null;
    this.returning = false;
    this.stillFor = 0;
    this.enter(m);
  }

  /** Where a foot that has stepped stands: where it came down (near enough the step's mark), so planting it does not
   *  yank it across to the mark. */
  private landed(f: 0 | 1, to: Vec3): Vec3 {
    const at = this.at(FEET[f]);
    return [at[0], to[1], at[2]];
  }

  private reel(dt: number): void {
    const a = this.anim!;
    this.weight = 1;
    this.sinceStep += dt;
    const st = this.step;
    let swing: Vec3 | null = null, swingQ: Quat | null = null;
    if (st) {
      st.t += dt;
      const u = Math.min(1, st.t / st.dur), e = u * u * (3 - 2 * u);
      swing = lerp3(st.from, st.to, e);
      swing[1] += 0.1 * this.k * Math.sin(Math.PI * u);
      swingQ = slerp(st.fromQ, st.toQ, e);
      if (u >= 1) { this.lastFoot = st.foot; this.sinceStep = 0; this.planted[st.foot] = st.back ? st.to : this.landed(st.foot, st.to); this.plantedQ[st.foot] = st.toQ; this.step = null; if (!st.back) this.steps++; }
    }
    // The balance, as an inverted pendulum over the feet (the body's centre `sway` from where the animation has it):
    // standing on both feet with its capture point between them it is brought back over them, critically damped;
    // otherwise it falls away from its support until a step puts a foot under it.
    const animMid = scale(add(a.x[FEET[0]], a.x[FEET[1]]), 0.5);
    const p = this.support(animMid);
    const o = this.sway, ov = this.swayV, w = this.omega();
    // A blow reaches the whole body a moment after the part it struck (which bends away first).
    this.sinceHit += dt;
    const give = Math.min(1, dt / 0.12);
    for (const c of [0, 2] as const) { ov[c] += this.pending[c] * give; this.pending[c] *= 1 - give; }
    const cp: Vec3 = [o[0] + ov[0] / w, 0, o[2] + ov[2] / w];
    // One the game keeps on their feet never strays far from where the animation has them (blow upon blow would
    // otherwise carry them off, the clips standing still): that far, the animation takes them back.
    if (this.keepFeet && Math.hypot(o[0], o[2]) > TETHER * this.template.leg) { this.enter('settle'); return; }
    // Stepping back into its stance it shifts its weight as it goes (held over the feet, the moving one where it has got to).
    // (One the game keeps on their feet who has stepped as often as a body can catches itself at the last: it is
    // held over its feet, so the pendulum never runs away with it.)
    const spent = this.keepFeet && this.steps >= MAX_STEPS;
    const held = spent || this.returning || (this.step ? this.step.back : this.outside(add(cp, animMid))[0] <= 0);
    for (const c of [0, 2] as const) {
      const acc = held ? -w * w * (o[c] - p.mid[c]) - 2 * w * ov[c] : w * w * (o[c] - p.under[c]);
      ov[c] = Math.max(-MAX_SWAY_SPEED, Math.min(MAX_SWAY_SPEED, ov[c] + acc * dt));
      o[c] += ov[c] * dt;
    }
    // The pose it reaches for: the animation's carried by the sway, each leg reaching for where its foot stands or is
    // stepping to.
    const shift: Vec3 = [o[0], -0.03 * this.k * Math.min(1, this.t / 0.3), o[2]];
    const x = a.x.slice(), q = a.q.slice();
    for (const i of UPPER) x[i] = add(a.x[i], shift);
    for (const f of [0, 1] as const) {
      const fx = st && st.foot === f && swing ? swing : this.planted[f], fq = st && st.foot === f && swingQ ? swingQ : this.plantedQ[f];
      x[FEET[f]] = fx; q[FEET[f]] = fq;
      this.reachLeg(f, x, q);
    }
    // Just struck, the back, neck and arms give before the muscles take hold again.
    const firm = 0.2 + 0.8 * Math.min(1, this.sinceHit / 0.45) ** 2;
    this.driveTo(q, 1, firm);
    this.pinPelvis(x[SEG.pelvis], q[SEG.pelvis]);
    for (const f of [0, 1] as const) {
      const stepping = !!st && st.foot === f;
      this.world.pin(FEET[f], x[FEET[f]], q[FEET[f]], stepping ? TUNE.swingPos : TUNE.footPos, TUNE.footTurn);
    }
    // Thrown too far to catch: the trunk tipped over, the hips sunk, or too many steps.
    const chestUp = rot(this.turn(SEG.chest), [0, 1, 0]);
    const tipped = Math.acos(Math.max(-1, Math.min(1, chestUp[1])));
    const pel = this.at(SEG.pelvis);
    const pelvisLow = pel[1] - this.groundY(pel[0], pel[2]) < 0.45 * this.template.leg;
    if (!this.keepFeet && (tipped > TIP_OVER || pelvisLow || this.steps > MAX_STEPS)) { this.enter('fall'); return; }
    if (this.step) return;
    const cpW = add(cp, animMid);
    const [d, dir] = this.outside(cpW);
    const reach = 0.95 * this.template.leg;
    if (d > (this.returning ? 0.15 : 0.02) * this.k) {
      this.returning = false;
      // Off balance: a foot to where the capture point will be when it lands, the foot on that side (else the one
      // further from it).
      const left = normalize(rot(a.q[SEG.pelvis], [0, 1, 0]));
      const side = dot(dir, left);
      // A foot that has just come down is not lifted again at once: the other one follows it (a shuffle sideways).
      let foot: 0 | 1 = Math.abs(side) > 0.55 ? (side > 0 ? 0 : 1) : this.further(cpW);
      if (foot === this.lastFoot && this.sinceStep < 0.4) foot = foot === 0 ? 1 : 0;
      const stance = this.planted[foot === 0 ? 1 : 0];
      const dur = this.stepTime(Math.hypot(cpW[0] - this.planted[foot][0], cpW[2] - this.planted[foot][2]), false);
      const grow = Math.exp(w * dur);
      let to: Vec3 = [stance[0] + (cpW[0] - stance[0]) * grow, 0, stance[2] + (cpW[2] - stance[2]) * grow];
      if (!this.keepFeet && Math.hypot(to[0] - stance[0], to[2] - stance[2]) > 1.5 * reach) { this.enter('fall'); return; }
      // Never across the other foot: at least a hand's width to its own side.
      const sideSign = foot === 0 ? 1 : -1;
      const across = dot(sub(to, stance), left) * sideSign;
      if (across < 0.12 * this.k) to = add(to, scale(left, sideSign * (0.12 * this.k - across)));
      this.startStep(foot, this.within(stance, to, reach), false);
      return;
    }
    // Caught: once still, step back to where the animation stands, then hand the body back.
    const still = this.returning ? this.sinceStep > 0.15 : Math.hypot(ov[0], ov[2]) < 0.08 && this.sinceStep > 0.2;
    this.stillFor = still ? this.stillFor + dt : 0;
    // A moment standing where it was caught (the game may take the drift then) before it steps back.
    // (Once stepping back, the next step follows as soon as the last is down and the body over it.)
    if (this.stillFor < (this.returning ? 0.05 : 0.2)) return;
    this.steps = 0;
    let worst: 0 | 1 | null = null, far = 0.08 * this.k;
    for (const f of [0, 1] as const) {
      const e = Math.hypot(a.x[FEET[f]][0] - this.planted[f][0], a.x[FEET[f]][2] - this.planted[f][2]);
      if (e > far) { far = e; worst = f; }
    }
    if (worst !== null) {
      this.returning = true;
      // (As far from the other foot as the animation stands: a wide or staggered stance is the animation's own.)
      const other = worst === 0 ? 1 : 0, wide = Math.hypot(a.x[FEET[0]][0] - a.x[FEET[1]][0], a.x[FEET[0]][2] - a.x[FEET[1]][2]);
      const to = this.within(this.planted[other], a.x[FEET[worst]], Math.max(reach * 0.6, wide + 0.02 * this.k));
      this.startStep(worst, this.within(this.planted[worst], to, 0.55 * this.k), true);
      return;
    }
    // Back in its stance and over its feet: the animation takes it from here.
    if (Math.hypot(o[0] - p.mid[0], o[2] - p.mid[2]) < 0.03 * this.k) this.enter('settle');
  }

  /** The pendulum's frequency (1/s): from how high the hips stand. */
  private omega(): number {
    const a = this.anim!, pel = a.x[SEG.pelvis];
    return Math.sqrt(G / Math.max(0.4, 1.1 * (pel[1] - this.groundY(pel[0], pel[2]))));
  }

  /** Where the body stands, from where the animation has its feet: the middle of the feet, and the foot it is on. */
  private support(animMid: Vec3): { mid: Vec3; under: Vec3 } {
    const st = this.step;
    const on = st ? this.planted[st.foot === 0 ? 1 : 0] : scale(add(this.planted[0], this.planted[1]), 0.5);
    const feet = [this.planted[0], this.planted[1]];
    if (st) feet[st.foot] = lerp3(st.from, st.to, Math.min(1, st.t / st.dur));
    const mid = scale(add(feet[0], feet[1]), 0.5);
    return { mid: sub(mid, animMid), under: sub(on, animMid) };
  }

  private stepTime(dist: number, back: boolean): number {
    return (back ? 0.35 : 0.16) + (back ? 0.25 : 0.1) * dist / this.template.leg;
  }

  private falling(): void {
    // Legs give, the back curls, the chin tucks; a living one's hands come up to the sides of the head.
    this.driveFall(this.dead ? (this.t < 0.15 ? 0.3 : 0.08) : Math.min(1, 0.25 + this.t / 0.25), !this.dead);
    // (Down once it has come to rest, or after a while whatever still rolls: lying, every limb comes to rest.)
    if (this.t > 0.6 && (this.slowFor > DOWN_AFTER || this.t > DOWN_BY)) this.enter('down');
  }

  private lying(): void {
    // Down: the joints held softly as they lie (the guard let go after a moment), so the body settles and stays.
    const tone = this.dead ? 0.05 : 0.3;
    this.template.joints.forEach((j, n) => this.world.motor(n, this.lay[n], motorCompliance(j.kind, tone)));
  }

  // --- the parts ----------------------------------------------------------------------------------------------------

  /**
   * The motors of a falling body: knees and hips giving, the back curled, the chin tucked, at `tone`; the arms in
   * the guard (`guard`), else loose.
   */
  private driveFall(tone: number, guard: boolean): void {
    const w = this.world, g = this.template.guard;
    const z = (angle: number) => axisAngle([0, 0, 1], angle);
    this.template.joints.forEach((j, n) => {
      let target: Quat, t: number;
      const arm: 0 | 1 | null = j.b === SEG.upperarm_l || j.b === SEG.lowerarm_l ? 0 : j.b === SEG.upperarm_r || j.b === SEG.lowerarm_r ? 1 : null;
      if (arm !== null) {
        const elbow = j.kind === 'elbow';
        target = guard ? g[arm][elbow ? 1 : 0] : z(elbow ? 0.4 : 0);
        t = guard ? tone : tone * 0.15;
      } else {
        // The knees go first (they buckle), the hips follow, the back curls a little and the chin tucks.
        const T: Record<JointKind, [number, number]> = { knee: [1.1, 0.35], hip: [-0.6, 0.15], ankle: [0, 0.05], spine: [0.15, 0.25], neck: [this.dead ? 0 : 0.6, 0.8], shoulder: [0, 0], elbow: [0, 0] };
        target = z(T[j.kind][0]);
        t = tone * T[j.kind][1];
      }
      w.motor(n, target, motorCompliance(j.kind, t));
    });
  }

  /** Every joint's motor towards the turns `q` (bodies' turns in the world), at `tone` (the back, neck and arms at `upper`). */
  private driveTo(q: readonly Quat[], tone: number, upper = tone): void {
    const w = this.world;
    this.template.joints.forEach((j, n) => {
      const t = j.kind === 'spine' || j.kind === 'neck' || j.kind === 'shoulder' || j.kind === 'elbow' ? upper : tone;
      w.motor(n, mul(conj(mul(q[j.a], j.frameA)), mul(q[j.b], j.frameB)), motorCompliance(j.kind, t));
    });
  }

  /**
   * Leg `f` of pose (x, q) bent to reach its foot from its hip (two bones; the knee forward, as the hips face): the
   * thigh's and shin's places and turns written into the pose.
   */
  private reachLeg(f: 0 | 1, x: Vec3[], q: Quat[]): void {
    const L = this.legs[f];
    const hip = add(x[SEG.pelvis], rot(q[SEG.pelvis], L.hip.onA));
    const ankle = add(x[FEET[f]], rot(q[FEET[f]], L.ankle.onB));
    const fwd = rot(q[SEG.pelvis], [0, 0, 1]);
    let d = sub(ankle, hip);
    const dl = Math.max(1e-6, len(d));
    const reach = Math.min(L.l1 + L.l2 - 1e-4, Math.max(Math.abs(L.l1 - L.l2) + 1e-4, dl));
    d = scale(d, 1 / dl);
    // The knee: along the reach, out towards the front by the bend.
    const along = (L.l1 * L.l1 - L.l2 * L.l2 + reach * reach) / (2 * reach);
    const out = Math.sqrt(Math.max(0, L.l1 * L.l1 - along * along));
    const pole = normalize(sub(fwd, scale(d, dot(fwd, d))));
    const knee = add(add(hip, scale(d, along)), scale(pole, out));
    const ankleAt = add(hip, scale(d, reach));
    const seg = (i: number, from: Vec3, to: Vec3, onTop: Vec3) => {
      const y = normalize(sub(to, from));
      const z = normalize(sub(fwd, scale(y, dot(fwd, y))));
      // Bodies' own axes: y along the limb, z forward, x the third (as the template set them in the bind pose).
      q[i] = basis(cross(y, z), y, z);
      x[i] = sub(from, rot(q[i], onTop));
    };
    seg(L.thigh, hip, knee, L.hip.onB);
    seg(L.calf, knee, ankleAt, L.knee.onB);
  }

  private pinPelvis(at: Vec3, q: Quat): void {
    this.world.pin(SEG.pelvis, at, q, TUNE.pelvisPos, TUNE.pelvisTurn);
  }

  private pinFeetTo(x: Vec3[], q: Quat[]): void {
    for (const f of [0, 1] as const) this.world.pin(FEET[f], x[FEET[f]], q[FEET[f]], 1e-6, 1e-4);
  }

  private startStep(foot: 0 | 1, to: Vec3, back: boolean): void {
    const from = this.planted[foot];
    const t = [to[0], this.groundY(to[0], to[2]) + (this.planted[foot][1] - this.groundY(this.planted[foot][0], this.planted[foot][2])), to[2]] as Vec3;
    const dist = Math.hypot(t[0] - from[0], t[2] - from[2]);
    // The foot turned as the animation turns it (its heading), level as it was planted.
    const toQ = this.anim ? this.anim.q[FEET[foot]] : this.plantedQ[foot];
    this.step = { foot, from: this.planted[foot], fromQ: this.plantedQ[foot], toQ, to: t, dur: this.stepTime(dist, back), t: 0, back };
  }

  /** How far the point lies outside the feet (the stretch between them, a foot wide), and which way from them. */
  private outside(cp: Vec3): [number, Vec3] {
    const a = this.planted[0], b = this.planted[1];
    const ab: Vec3 = [b[0] - a[0], 0, b[2] - a[2]], ap: Vec3 = [cp[0] - a[0], 0, cp[2] - a[2]];
    const l2 = ab[0] * ab[0] + ab[2] * ab[2];
    const u = l2 > 1e-9 ? Math.max(0, Math.min(1, (ap[0] * ab[0] + ap[2] * ab[2]) / l2)) : 0;
    const near: Vec3 = [a[0] + ab[0] * u, 0, a[2] + ab[2] * u];
    const d: Vec3 = [cp[0] - near[0], 0, cp[2] - near[2]];
    const l = Math.hypot(d[0], d[2]);
    return [l - 0.09 * this.k, l > 1e-9 ? [d[0] / l, 0, d[2] / l] : [0, 0, 1]];
  }

  private further(p: Vec3): 0 | 1 {
    const d = (f: 0 | 1) => Math.hypot(p[0] - this.planted[f][0], p[2] - this.planted[f][2]);
    return d(0) >= d(1) ? 0 : 1;
  }

  /** `to` brought within `r` of `from` (on the ground). */
  private within(from: Vec3, to: Vec3, r: number): Vec3 {
    const d: Vec3 = [to[0] - from[0], 0, to[2] - from[2]];
    const l = Math.hypot(d[0], d[2]);
    return l <= r ? [to[0], to[1], to[2]] : [from[0] + (d[0] * r) / l, to[1], from[2] + (d[2] * r) / l];
  }

  private groundY(x: number, z: number): number {
    const g = this.ground;
    return typeof g === 'number' ? g : g(x, z);
  }

  /** Each body's ground: the plane of the land under it. */
  private groundAll(): void {
    const g = this.ground, w = this.world;
    for (let i = 0; i < w.bodies; i++) {
      const p = this.at(i);
      if (typeof g === 'number') { w.groundAt(i, [p[0], g, p[2]]); continue; }
      const e = 0.2, y = g(p[0], p[2]);
      const n = normalize([g(p[0] - e, p[2]) - g(p[0] + e, p[2]), 2 * e, g(p[0], p[2] - e) - g(p[0], p[2] + e)]);
      w.groundAt(i, [p[0], y, p[2]], n);
    }
  }

  private watchStill(dt: number): void {
    // How fast it moves over the frame (not the solver's velocities: a limb pressed against its limits and the ground
    // trembles within a frame and is still across it).
    const w = this.world, s = w.state, was = this.was;
    let fastest = 0;
    for (let i = 0; i < w.bodies; i++) {
      const o = i * STATE, p = i * 7;
      const moved = Math.hypot(s[o] - was[p], s[o + 1] - was[p + 1], s[o + 2] - was[p + 2]);
      const d = Math.abs(s[o + S_Q] * was[p + 3] + s[o + S_Q + 1] * was[p + 4] + s[o + S_Q + 2] * was[p + 5] + s[o + S_Q + 3] * was[p + 6]);
      fastest = Math.max(fastest, (moved + 0.1 * 2 * Math.acos(Math.min(1, d))) / dt);
      for (let k = 0; k < 3; k++) was[p + k] = s[o + k];
      for (let k = 0; k < 4; k++) was[p + 3 + k] = s[o + S_Q + k];
    }
    const lim = this.mode === 'down' ? SLEEP_SPEED : DOWN_SPEED;
    this.slowFor = fastest < lim && this.watched ? this.slowFor + dt : 0;
    this.watched = true;
    if (this.mode === 'down' && this.slowFor > SLEEP_AFTER) this.asleep = true;
  }
}


/** How far apart two poses' bodies are turned, at most (radians): for tests and checks. */
export function poseGap(a: readonly Quat[], b: readonly Quat[]): number {
  let m = 0;
  for (let i = 0; i < a.length; i++) m = Math.max(m, angleBetween(a[i], b[i]));
  return m;
}
