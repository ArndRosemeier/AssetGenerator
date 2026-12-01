/**
 * One body playing its motion database: it plays frame after frame, and every so often (or at once when its plans
 * change sharply, or its clip runs out) asks the search for a frame that fits the body's pose and its next second
 * better than going on would, jumps there and inertializes the jump away. Root motion comes from the data, so feet
 * and travel agree; the body is drawn towards where the game says it is (its simulation) without sliding.
 */

import { angleDiff, damp } from '@futuremagic/core';
import type { Database } from './database';
import { samplePose } from './database';
import { Inertializer, type MotionState } from './inertialize';
import type { PoseSearch } from './search';
import { type Pose, createPose } from './skeleton';

/** What a body wants, frame by frame. */
export interface MatchGoal {
  /**
   * Where the place on the ground will be after t seconds (t = 0 is now): out = [x, z, yaw] in the world. t = 0 is
   * also where the game holds the body to be; the drawn body is pulled towards it.
   */
  future(t: number, out: number[]): void;
  /** Only frames with all of these tag bits (`tagMask`). */
  require?: number;
  /** No frames with any of these tag bits. */
  exclude?: number;
  /**
   * Whether going on with what plays is favoured (`stay`; default true). A body that must still make a small step
   * onto a spot passes false: favoured, the stance it stands in would win over the step.
   */
  steady?: boolean;
}

export interface MatcherOptions {
  /** Seconds between searches while nothing changes (default 0.1). */
  searchInterval?: number;
  /** Inertialization half-life (s, default 0.1). */
  halflife?: number;
  /** Search at once when the wanted future moves this far from the last one searched for (normalized feature distance², default 0.5). */
  replan?: number;
  /**
   * Going on with what plays is favoured: another frame is jumped to only if it costs less than this share of going on
   * (default 0.8), or `stayMargin` less where that is less to ask (normalized feature distance², default 0.15: a body
   * well off what it should do takes any clearly better frame).
   */
  stay?: number;
  stayMargin?: number;
  /** Pull towards the game's place: half-life (s, default 0.2). */
  followHalflife?: number;
  /** ... no faster than this share of the body's own speed plus `followMin` m/s, so a body at rest does not glide (default 0.5). */
  followRatio?: number;
  followMin?: number;
  /** ... and never further than this from it (m, default 0.3) or this far off its facing (radians, default 0.5). */
  followMaxDistance?: number;
  followMaxAngle?: number;
}

export class MotionMatcher {
  readonly db: Database;
  readonly search: PoseSearch;
  /** The pose to draw, relative to the body's place (`x`, `z`, `yaw`): bone-local rotations and the root's position. */
  readonly pose: Pose;
  /** The drawn body's place on the ground. */
  x = 0; z = 0; yaw = 0;
  /** The frame playing and how far towards the next one (0..1). */
  frame = 0; phase = 0;
  /** Jumps made so far (for tests and debugging). */
  jumps = 0;

  private readonly options: Required<MatcherOptions>;
  private readonly inertia: Inertializer;
  private readonly playing: Pose;
  private readonly query: Float32Array;
  private readonly lastQuery: Float32Array;
  private readonly trajDims: number[] = [];
  private readonly times: { start: number; kind: 'trajectory' | 'facing'; times: readonly number[] }[] = [];
  private sinceSearch = Infinity;
  private atEnd = false;
  private pickFirst = true;
  private readonly tmp = [0, 0, 0];
  private readonly src: MotionState;
  private readonly dst: MotionState;

  constructor(db: Database, search: PoseSearch, options: MatcherOptions = {}) {
    this.db = db;
    this.search = search;
    this.options = {
      searchInterval: 0.1, halflife: 0.1, replan: 0.5, stay: 0.8, stayMargin: 0.15,
      followHalflife: 0.2, followRatio: 0.5, followMin: 0.05, followMaxDistance: 0.3, followMaxAngle: 0.5,
      ...options,
    };
    const nb = db.bones;
    this.inertia = new Inertializer(nb);
    this.pose = createPose(db.skeleton);
    this.playing = createPose(db.skeleton);
    this.query = new Float32Array(db.size);
    this.lastQuery = new Float32Array(db.size);
    let start = 0;
    for (const t of db.schema) {
      if (t.kind === 'trajectory' || t.kind === 'facing') {
        this.times.push({ start, kind: t.kind, times: t.times });
        for (let d = 0; d < t.times.length * 2; d++) this.trajDims.push(start + d);
        start += t.times.length * 2;
      } else start += 3;
    }
    const state = (): MotionState => ({
      rotations: new Float32Array(nb * 4), angular: new Float32Array(nb * 3),
      root: new Float32Array(3), rootVelocity: new Float32Array(3), travel: new Float32Array(3), turn: 0,
    });
    this.src = state();
    this.dst = state();
    samplePose(db, 0, 0, this.playing);
    this.inertia.apply(this.playing.rotations, this.playing.root, this.pose.rotations, this.pose.root);
  }

  /** Puts the body somewhere, playing `frame` (default: the best for standing still there, found at the first update). */
  place(x: number, z: number, yaw: number, frame = -1): void {
    this.x = x; this.z = z; this.yaw = yaw;
    this.inertia.reset();
    this.frame = Math.max(0, frame); this.phase = 0;
    this.atEnd = false;
    this.sinceSearch = Infinity;
    this.pickFirst = frame < 0;
    samplePose(this.db, this.frame, 0, this.playing);
    this.inertia.apply(this.playing.rotations, this.playing.root, this.pose.rotations, this.pose.root);
  }
  /** Steps the body by dt seconds towards what `goal` wants. */
  update(dt: number, goal: MatchGoal): void {
    const o = this.options;
    this.buildQuery(goal);
    this.sinceSearch += dt;
    let replan = this.sinceSearch >= o.searchInterval || this.atEnd || this.pickFirst;
    if (!replan) {
      let d = 0;
      for (const i of this.trajDims) { const e = this.query[i] - this.lastQuery[i]; d += e * e; }
      replan = d > o.replan;
    }
    if (replan) {
      const first = this.pickFirst;
      // Going on is favoured (as Unreal's pose search does, its ContinuingPoseCostBias): a frame elsewhere must be
      // better by a clear margin, not by the noise of a stride's own sway, or a steady walk jumps between near twins (its
      // mirror image half a stride on) every few tenths of a second and every jump is smeared by an inertialization.
      // (Going on is measured where play is, `phase` of the way to the next frame, as the query's pose is: against the
      // frame alone, going on would cost a frame's change of pose, which in a quick foot is more than a jump elsewhere.)
      const cur = first || this.atEnd ? Infinity : this.goingOn();
      const bound = cur === Infinity || goal.steady === false ? cur : cur - Math.min(cur * (1 - o.stay), o.stayMargin);
      const found = this.search.find({ features: this.query, current: first ? -1 : this.frame, bound, require: goal.require, exclude: goal.exclude });
      if (found.frame >= 0) this.jump(found.frame, !first);
      this.lastQuery.set(this.query);
      this.sinceSearch = 0;
      this.pickFirst = false;
    }
    this.advance(dt);
    this.follow(dt, goal);
  }

  /** Whether foot k is planted in the frame playing. */
  planted(k: number): boolean {
    return this.db.contacts[this.frame * this.db.feet.length + k] === 1;
  }

  /** The body's speed over the ground (m/s), from the data and any transition still fading. */
  speed(): number {
    const t = this.db.travel, f = this.frame * 3, off = this.inertia.travelOffset;
    return Math.hypot(t[f] + off[0], t[f + 2] + off[2]);
  }

  /** What going on with what plays costs: the query against the features where play is (between two frames). */
  private goingOn(): number {
    const db = this.db, size = db.size, a = this.frame * size, nb = db.next[this.frame], b = (nb < 0 ? this.frame : nb) * size, u = this.phase;
    let c = 0;
    for (let d = 0; d < size; d++) { const e = this.query[d] - (db.features[a + d] * (1 - u) + db.features[b + d] * u); c += e * e; }
    return c;
  }

  /** The features of the pose playing, and the wanted future relative to the drawn body. */
  private buildQuery(goal: MatchGoal): void {
    const db = this.db, size = db.size, q = this.query;
    const a = this.frame * size, nb = db.next[this.frame], b = (nb < 0 ? this.frame : nb) * size, u = this.phase;
    // Pose terms from the data playing (raw features already normalized), interpolated.
    for (let d = 0; d < size; d++) q[d] = db.features[a + d] * (1 - u) + db.features[b + d] * u;
    const c = Math.cos(this.yaw), s = Math.sin(this.yaw), out = this.tmp;
    for (const term of this.times) {
      term.times.forEach((t, k) => {
        goal.future(t, out);
        const i = term.start + k * 2;
        let x: number, z: number;
        if (term.kind === 'trajectory') {
          const dx = out[0] - this.x, dz = out[1] - this.z;
          x = c * dx - s * dz; z = s * dx + c * dz;
        } else {
          const d = angleDiff(this.yaw, out[2]);
          x = Math.sin(d); z = Math.cos(d);
        }
        q[i] = (x - db.offset[i]) / db.scale[i];
        q[i + 1] = (z - db.offset[i + 1]) / db.scale[i + 1];
      });
    }
  }

  private fill(st: MotionState, frame: number, u: number, pose: Pose): void {
    const db = this.db, nb = db.bones;
    st.rotations.set(pose.rotations);
    st.root.set(pose.root);
    const b = db.next[frame] < 0 ? frame : db.next[frame];
    for (let i = 0; i < nb * 3; i++) st.angular[i] = db.angular[frame * nb * 3 + i] * (1 - u) + db.angular[b * nb * 3 + i] * u;
    for (let k = 0; k < 3; k++) {
      st.rootVelocity[k] = db.rootVelocity[frame * 3 + k] * (1 - u) + db.rootVelocity[b * 3 + k] * u;
      st.travel[k] = db.travel[frame * 3 + k] * (1 - u) + db.travel[b * 3 + k] * u;
    }
    st.turn = db.turn[frame] * (1 - u) + db.turn[b] * u;
  }

  private jump(frame: number, smooth: boolean): void {
    if (smooth) {
      this.fill(this.src, this.frame, this.phase, this.playing);
      samplePose(this.db, frame, 0, this.playing);
      this.fill(this.dst, frame, 0, this.playing);
      this.inertia.transition(this.src, this.dst);
      this.jumps++;
    } else {
      this.inertia.reset();
      samplePose(this.db, frame, 0, this.playing);
    }
    this.frame = frame; this.phase = 0; this.atEnd = false;
  }

  /** Plays on by dt: frames, root motion, the fading offsets. */
  private advance(dt: number): void {
    const db = this.db;
    // Root motion over the step, from the travel and turn where the step starts (plus fading offsets).
    const fr = this.frame, nb = db.next[fr], b = nb < 0 ? fr : nb, u = this.phase;
    const off = this.inertia.travelOffset;
    const tx = db.travel[fr * 3] * (1 - u) + db.travel[b * 3] * u + off[0];
    const tz = db.travel[fr * 3 + 2] * (1 - u) + db.travel[b * 3 + 2] * u + off[2];
    const turn = db.turn[fr] * (1 - u) + db.turn[b] * u + off[3];
    const mid = this.yaw + 0.5 * turn * dt, c = Math.cos(mid), s = Math.sin(mid);
    this.x += (c * tx + s * tz) * dt;
    this.z += (-s * tx + c * tz) * dt;
    this.yaw += turn * dt;

    this.phase += dt * db.fps;
    while (this.phase >= 1) {
      const n = db.next[this.frame];
      if (n < 0) { this.phase = 0; this.atEnd = true; break; }
      this.frame = n; this.phase -= 1;
    }
    this.inertia.update(this.options.halflife, dt);
    samplePose(db, this.frame, this.phase, this.playing);
    this.inertia.apply(this.playing.rotations, this.playing.root, this.pose.rotations, this.pose.root);
  }

  /** Pulls the drawn body towards the game's place, no faster than it moves itself, and keeps it close. */
  private follow(dt: number, goal: MatchGoal): void {
    const o = this.options, at = this.tmp;
    goal.future(0, at);
    let dx = at[0] - this.x, dz = at[1] - this.z;
    let dyaw = angleDiff(this.yaw, at[2]);
    const share = damp(Math.LN2 / o.followHalflife, dt);
    const cap = (this.speed() * o.followRatio + o.followMin) * dt;
    let mx = dx * share, mz = dz * share;
    const m = Math.hypot(mx, mz);
    if (m > cap) { mx *= cap / m; mz *= cap / m; }
    this.x += mx; this.z += mz;
    const turnCap = (Math.abs(this.db.turn[this.frame]) * o.followRatio + 0.2) * dt;
    this.yaw += Math.max(-turnCap, Math.min(turnCap, dyaw * share));
    // Never too far off.
    dx = at[0] - this.x; dz = at[1] - this.z;
    const d = Math.hypot(dx, dz);
    if (d > o.followMaxDistance) { const k = 1 - o.followMaxDistance / d; this.x += dx * k; this.z += dz * k; }
    dyaw = angleDiff(this.yaw, at[2]);
    if (Math.abs(dyaw) > o.followMaxAngle) this.yaw += dyaw - Math.sign(dyaw) * o.followMaxAngle;
  }
}
