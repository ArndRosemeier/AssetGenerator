/**
 * The motion database: every clip's frames at one rate, each pose stored relative to the body's place on the ground
 * (the "simulation bone": the hips projected to the floor, facing where the hips face, both smoothed), with the
 * velocities inertialization needs, foot contacts and the normalized search features. Flat typed arrays throughout,
 * so it can be sent to a worker or uploaded to the GPU as it is.
 */

import { type FeatureSchema, layout, normalize } from './features';
import { type MotionClip, frameCount, mirrorClip, resampleClip } from './clip';
import { qAbs, qInvMul, qInvRotate, qMulInv, qNlerp, qRotate, qToScaledAxis, qYaw, yawOf } from './quat';
import { type Pose, type Skeleton, boneIndex, forward, mirrorMap } from './skeleton';

export interface DatabaseOptions {
  /** The features the search compares. */
  schema: FeatureSchema;
  /** Frame rate everything is resampled to (default 60). */
  fps?: number;
  /** Ankle bones whose contacts with the ground are found (for foot locking), usually [left, right]. */
  feet?: readonly string[];
  /** Toe bones beside `feet` (same order): a foot rolling onto its toes still counts as on the ground there. */
  toes?: readonly string[];
  /** A foot is on the ground below this height above its bind height (m, default 0.045) and this speed (m/s, default 0.35). */
  contact?: { height?: number; speed?: number };
  /** Smoothing of the place on the ground (Gaussian sigma, s): its position (default 0.085) and facing (default 0.17). */
  smoothing?: { position?: number; facing?: number };
  /** Add each clip's mirror image (default true): a left pivot teaches a right one. Pass a bone map for odd naming. */
  mirror?: boolean | Int32Array;
}

export interface ClipRange {
  name: string;
  start: number;
  /** One past the last frame. */
  end: number;
  loop: boolean;
  tags: readonly string[];
  mirrored: boolean;
}

export interface Database {
  skeleton: Skeleton;
  fps: number;
  schema: FeatureSchema;
  /** Numbers per feature vector. */
  size: number;
  frames: number;
  bones: number;
  /** Bone-local rotations relative to the place on the ground, frames × bones × 4. */
  rotations: Float32Array;
  /** The root bone's local position relative to the place on the ground, frames × 3. */
  roots: Float32Array;
  /** Bone-local angular velocities (rad/s, scaled axis, parent frame), frames × bones × 3. */
  angular: Float32Array;
  /** The root bone's local velocity, frames × 3. */
  rootVelocity: Float32Array;
  /** The place on the ground's velocity in its own frame (x, y, z; y is 0), frames × 3. */
  travel: Float32Array;
  /** Its turning rate (rad/s, positive turns +z towards +x), per frame. */
  turn: Float32Array;
  /** Ankle bone indices (`feet`). */
  feet: Int32Array;
  /** 1 where a foot is planted, frames × feet. */
  contacts: Uint8Array;
  /** Normalized features, frames × size. */
  features: Float32Array;
  offset: Float32Array;
  scale: Float32Array;
  clips: ClipRange[];
  /** The clip each frame belongs to. */
  clipOf: Int32Array;
  /** The frame after each frame (-1 at the end of a clip that does not loop). */
  next: Int32Array;
  /** Tag names, bit i for tag i. */
  tags: string[];
  tagBits: Uint32Array;
}

const UP_Z = [0, 0, 1];

/** Smooths a series (stride k, component c) with a Gaussian, the ends reflected through themselves so trends carry on. */
function smooth(src: Float64Array, n: number, k: number, c: number, sigma: number, out: Float64Array): void {
  if (sigma <= 0 || n < 3) { for (let f = 0; f < n; f++) out[f * k + c] = src[f * k + c]; return; }
  const r = Math.ceil(3 * sigma);
  const w: number[] = [];
  let ws = 0;
  for (let i = -r; i <= r; i++) { const v = Math.exp(-(i * i) / (2 * sigma * sigma)); w.push(v); ws += v; }
  const at = (f: number): number => {
    if (f < 0) return 2 * src[c] - src[Math.min(n - 1, -f) * k + c];
    if (f >= n) return 2 * src[(n - 1) * k + c] - src[Math.max(0, 2 * (n - 1) - f) * k + c];
    return src[f * k + c];
  };
  for (let f = 0; f < n; f++) {
    let s = 0;
    for (let i = -r; i <= r; i++) s += w[i + r] * at(f + i);
    out[f * k + c] = s / ws;
  }
}

/** Fills runs shorter than `min` frames with their surroundings (no flicker in contacts). */
function debounce(flags: Uint8Array, start: number, end: number, stride: number, c: number, min: number): void {
  for (const value of [0, 1]) {
    let f = start;
    while (f < end) {
      if (flags[f * stride + c] !== value) { f++; continue; }
      let g = f;
      while (g < end && flags[g * stride + c] === value) g++;
      if (g - f < min && f > start && g < end) for (let h = f; h < g; h++) flags[h * stride + c] = 1 - value;
      f = g;
    }
  }
}

export function buildDatabase(skeleton: Skeleton, input: readonly MotionClip[], options: DatabaseOptions): Database {
  const fps = options.fps ?? 60, dt = 1 / fps;
  const schema = options.schema;
  const nb = skeleton.parents.length, { parents } = skeleton, root = skeleton.root;
  const contactHeight = options.contact?.height ?? 0.045, contactSpeed = options.contact?.speed ?? 0.35;
  const sigmaPos = (options.smoothing?.position ?? 0.085) * fps, sigmaFace = (options.smoothing?.facing ?? 0.17) * fps;

  // Clips at the database's rate, with their mirror images.
  const clips: { clip: MotionClip; mirrored: boolean }[] = [];
  const opposite = options.mirror === false ? null : options.mirror instanceof Int32Array ? options.mirror : mirrorMap(skeleton);
  for (const c of input) {
    if (c.rotations.length !== frameCount(c) * nb * 4) throw new Error(`clip ${c.name}: ${c.rotations.length / 4 / frameCount(c)} bones, skeleton has ${nb}`);
    const r = resampleClip(c, fps);
    if (frameCount(r) < 2) throw new Error(`clip ${c.name}: fewer than two frames`);
    clips.push({ clip: r, mirrored: false });
    if (opposite) clips.push({ clip: mirrorClip(skeleton, r, opposite), mirrored: true });
  }
  const frames = clips.reduce((s, c) => s + frameCount(c.clip), 0);

  // Bind pose in model space: the facing reference and the ancestors' fixed transforms.
  const bindRot = new Float64Array(nb * 4), bindPos = new Float64Array(nb * 3);
  forward(skeleton, skeleton.rotations, 0, skeleton.offsets, root * 3, bindRot, bindPos);
  const ancestors = new Set<number>();
  for (let p = parents[root]; p >= 0; p = parents[p]) ancestors.add(p);

  const feet = Int32Array.from(options.feet ?? [], (b) => boneIndex(skeleton, b));
  const toes = Int32Array.from(options.toes ?? [], (b) => boneIndex(skeleton, b));
  if (toes.length && toes.length !== feet.length) throw new Error('database: toes must pair with feet');
  const nf = feet.length;

  const { starts, size } = layout(schema);
  const termBones = schema.map((t) => (t.kind === 'position' || t.kind === 'velocity' ? boneIndex(skeleton, t.bone) : -1));

  const db: Database = {
    skeleton, fps, schema, size, frames, bones: nb,
    rotations: new Float32Array(frames * nb * 4), roots: new Float32Array(frames * 3),
    angular: new Float32Array(frames * nb * 3), rootVelocity: new Float32Array(frames * 3),
    travel: new Float32Array(frames * 3), turn: new Float32Array(frames),
    feet, contacts: new Uint8Array(frames * nf),
    features: new Float32Array(frames * size), offset: new Float32Array(size), scale: new Float32Array(size),
    clips: [], clipOf: new Int32Array(frames), next: new Int32Array(frames),
    tags: [], tagBits: new Uint32Array(frames),
  };
  for (const { clip } of clips) for (const t of clip.tags ?? []) if (!db.tags.includes(t)) db.tags.push(t);
  if (db.tags.length > 32) throw new Error('database: at most 32 tags');

  const q = new Float64Array(4), v = new Float64Array(3), yq = new Float64Array(4);
  let base = 0;
  for (const { clip, mirrored } of clips) {
    const n = frameCount(clip);
    const wr = new Float64Array(n * nb * 4), wp = new Float64Array(n * nb * 3);
    for (let f = 0; f < n; f++) forward(skeleton, clip.rotations, f * nb * 4, clip.roots, f * 3, wr.subarray(f * nb * 4), wp.subarray(f * nb * 3));

    // The place on the ground: hips over the floor, facing where the hips face (their turn from bind applied to +z).
    const rawPos = new Float64Array(n * 3), rawDir = new Float64Array(n * 3);
    for (let f = 0; f < n; f++) {
      rawPos[f * 3] = wp[(f * nb + root) * 3]; rawPos[f * 3 + 2] = wp[(f * nb + root) * 3 + 2];
      qMulInv(wr, (f * nb + root) * 4, bindRot, root * 4, q, 0);
      qRotate(q, 0, UP_Z, 0, v, 0);
      const l = Math.hypot(v[0], v[2]);
      if (l > 1e-4) { rawDir[f * 3] = v[0] / l; rawDir[f * 3 + 2] = v[2] / l; }
      else if (f > 0) { rawDir[f * 3] = rawDir[f * 3 - 3]; rawDir[f * 3 + 2] = rawDir[f * 3 - 1]; }
      else rawDir[2] = 1;
    }
    const simPos = new Float64Array(n * 3), simDir = new Float64Array(n * 3);
    smooth(rawPos, n, 3, 0, sigmaPos, simPos); smooth(rawPos, n, 3, 2, sigmaPos, simPos);
    smooth(rawDir, n, 3, 0, sigmaFace, simDir); smooth(rawDir, n, 3, 2, sigmaFace, simDir);
    const yaw = new Float64Array(n);
    for (let f = 0; f < n; f++) {
      let a = yawOf(simDir[f * 3], simDir[f * 3 + 2]);
      if (f > 0) { while (a - yaw[f - 1] > Math.PI) a -= 2 * Math.PI; while (a - yaw[f - 1] < -Math.PI) a += 2 * Math.PI; }
      yaw[f] = a;
    }

    // Poses relative to the place on the ground.
    for (let f = 0; f < n; f++) {
      const g = base + f, ro = g * nb * 4;
      db.rotations.set(clip.rotations.subarray(f * nb * 4, (f + 1) * nb * 4), ro);
      for (const a of ancestors) for (let k = 0; k < 4; k++) db.rotations[ro + a * 4 + k] = skeleton.rotations[a * 4 + k];
      qYaw(yaw[f], yq, 0);
      // Root's model rotation and position, taken into the place's frame, then into its parent's bind frame.
      const p = parents[root];
      qInvMul(yq, 0, wr, (f * nb + root) * 4, q, 0);
      v[0] = wp[(f * nb + root) * 3] - simPos[f * 3]; v[1] = wp[(f * nb + root) * 3 + 1]; v[2] = wp[(f * nb + root) * 3 + 2] - simPos[f * 3 + 2];
      qInvRotate(yq, 0, v, 0, v, 0);
      if (p >= 0) {
        qInvMul(bindRot, p * 4, q, 0, q, 0);
        v[0] -= bindPos[p * 3]; v[1] -= bindPos[p * 3 + 1]; v[2] -= bindPos[p * 3 + 2];
        qInvRotate(bindRot, p * 4, v, 0, v, 0);
      }
      qAbs(q, 0);
      for (let k = 0; k < 4; k++) db.rotations[ro + root * 4 + k] = q[k];
      db.roots[g * 3] = v[0]; db.roots[g * 3 + 1] = v[1]; db.roots[g * 3 + 2] = v[2];
    }

    // Velocities: central differences, wrapping round a loop for the place-relative pose.
    const prevOf = (f: number) => (f > 0 ? f - 1 : clip.loop ? n - 1 : 0);
    const nextOf = (f: number) => (f < n - 1 ? f + 1 : clip.loop ? 0 : n - 1);
    for (let f = 0; f < n; f++) {
      const g = base + f, a = base + prevOf(f), b = base + nextOf(f);
      const span = Math.max(1, (nextOf(f) !== f ? 1 : 0) + (prevOf(f) !== f ? 1 : 0)) * dt;
      for (let i = 0; i < nb; i++) {
        qMulInv(db.rotations, (b * nb + i) * 4, db.rotations, (a * nb + i) * 4, q, 0);
        qToScaledAxis(q, 0, db.angular, (g * nb + i) * 3);
        for (let k = 0; k < 3; k++) db.angular[(g * nb + i) * 3 + k] /= span;
      }
      for (let k = 0; k < 3; k++) db.rootVelocity[g * 3 + k] = (db.roots[b * 3 + k] - db.roots[a * 3 + k]) / span;
      // The place's own travel and turn (no wrap: the world positions jump at a loop's seam).
      const a2 = Math.max(0, f - 1), b2 = Math.min(n - 1, f + 1), s2 = (b2 - a2) * dt;
      v[0] = (simPos[b2 * 3] - simPos[a2 * 3]) / s2; v[1] = 0; v[2] = (simPos[b2 * 3 + 2] - simPos[a2 * 3 + 2]) / s2;
      qYaw(yaw[f], yq, 0);
      qInvRotate(yq, 0, v, 0, db.travel, g * 3);
      db.travel[g * 3 + 1] = 0;
      db.turn[g] = (yaw[b2] - yaw[a2]) / s2;
    }

    // Where the place is at a frame past the clip's end: a loop carries on from its start, moved along.
    let wrapYaw = 0, wrapX = 0, wrapZ = 0;
    if (clip.loop) {
      // The place one frame after the last, by the last frame's travel; the loop's start is put there.
      const g = base + n - 1;
      const endYaw = yaw[n - 1] + db.turn[g] * dt;
      qYaw(yaw[n - 1], yq, 0);
      qRotate(yq, 0, [db.travel[g * 3] * dt, 0, db.travel[g * 3 + 2] * dt], 0, v, 0);
      const ex = simPos[(n - 1) * 3] + v[0], ez = simPos[(n - 1) * 3 + 2] + v[2];
      wrapYaw = endYaw - yaw[0];
      const c = Math.cos(wrapYaw), s = Math.sin(wrapYaw);
      wrapX = ex - (c * simPos[0] + s * simPos[2]);
      wrapZ = ez - (-s * simPos[0] + c * simPos[2]);
    }
    const placeAt = (f: number, out: number[]): void => {
      let laps = 0;
      if (clip.loop) while (f > n - 1) { f -= n; laps++; }
      else f = Math.min(f, n - 1);
      let x = simPos[f * 3], z = simPos[f * 3 + 2], a = yaw[f];
      for (let l = 0; l < laps; l++) {
        const c = Math.cos(wrapYaw), s = Math.sin(wrapYaw);
        const nx = c * x + s * z + wrapX, nz = -s * x + c * z + wrapZ;
        x = nx; z = nz; a += wrapYaw;
      }
      out[0] = x; out[1] = z; out[2] = a;
    };

    // Raw features.
    const here = [0, 0, 0], there = [0, 0, 0];
    for (let f = 0; f < n; f++) {
      const g = base + f, fo = g * size;
      placeAt(f, here);
      const c = Math.cos(here[2]), s = Math.sin(here[2]);
      // World xz into the place's frame: rotate by -yaw.
      const toLocal = (x: number, z: number): [number, number] => [c * x - s * z, s * x + c * z];
      schema.forEach((t, ti) => {
        const o = fo + starts[ti];
        if (t.kind === 'position' || t.kind === 'velocity') {
          const bi = termBones[ti];
          let x: number, y: number, z: number;
          if (t.kind === 'position') {
            x = wp[(f * nb + bi) * 3] - here[0]; y = wp[(f * nb + bi) * 3 + 1]; z = wp[(f * nb + bi) * 3 + 2] - here[1];
          } else {
            const a = Math.max(0, f - 1), b = Math.min(n - 1, f + 1), sp = (b - a) * dt;
            x = (wp[(b * nb + bi) * 3] - wp[(a * nb + bi) * 3]) / sp;
            y = (wp[(b * nb + bi) * 3 + 1] - wp[(a * nb + bi) * 3 + 1]) / sp;
            z = (wp[(b * nb + bi) * 3 + 2] - wp[(a * nb + bi) * 3 + 2]) / sp;
          }
          const [lx, lz] = toLocal(x, z);
          db.features[o] = lx; db.features[o + 1] = y; db.features[o + 2] = lz;
        } else {
          t.times.forEach((time, k) => {
            placeAt(f + Math.round(time * fps), there);
            if (t.kind === 'trajectory') {
              const [lx, lz] = toLocal(there[0] - here[0], there[1] - here[1]);
              db.features[o + k * 2] = lx; db.features[o + k * 2 + 1] = lz;
            } else {
              const d = there[2] - here[2];
              db.features[o + k * 2] = Math.sin(d); db.features[o + k * 2 + 1] = Math.cos(d);
            }
          });
        }
      });
    }

    // Foot contacts: low and slow, flicker removed.
    for (let k = 0; k < nf; k++) {
      const checks = toes.length ? [feet[k], toes[k]] : [feet[k]];
      for (let f = 0; f < n; f++) {
        const a = Math.max(0, f - 1), b = Math.min(n - 1, f + 1), sp = (b - a) * dt;
        let planted = false;
        for (const bi of checks) {
          const h = wp[(f * nb + bi) * 3 + 1] - bindPos[bi * 3 + 1];
          const vx = (wp[(b * nb + bi) * 3] - wp[(a * nb + bi) * 3]) / sp, vz = (wp[(b * nb + bi) * 3 + 2] - wp[(a * nb + bi) * 3 + 2]) / sp;
          if (h < contactHeight && Math.hypot(vx, vz) < contactSpeed) planted = true;
        }
        db.contacts[(base + f) * nf + k] = planted ? 1 : 0;
      }
      debounce(db.contacts, base, base + n, nf, k, 3);
    }

    const bits = (clip.tags ?? []).reduce((m, t) => m | (1 << db.tags.indexOf(t)), 0) >>> 0;
    for (let f = 0; f < n; f++) {
      db.clipOf[base + f] = db.clips.length;
      db.next[base + f] = f < n - 1 ? base + f + 1 : clip.loop ? base : -1;
      db.tagBits[base + f] = bits;
    }
    db.clips.push({ name: clip.name, start: base, end: base + n, loop: !!clip.loop, tags: clip.tags ?? [], mirrored });
    base += n;
  }

  const { offset, scale } = normalize(schema, db.features, frames);
  db.offset = offset; db.scale = scale;
  return db;
}

/** The pose between `frame` and the frame after it (u in [0, 1)), relative to the place on the ground. */
export function samplePose(db: Database, frame: number, u: number, out: Pose): Pose {
  const nb = db.bones, b = db.next[frame] < 0 ? frame : db.next[frame];
  for (let i = 0; i < nb; i++) qNlerp(db.rotations, (frame * nb + i) * 4, db.rotations, (b * nb + i) * 4, u, out.rotations, i * 4);
  for (let k = 0; k < 3; k++) out.root[k] = db.roots[frame * 3 + k] * (1 - u) + db.roots[b * 3 + k] * u;
  return out;
}
