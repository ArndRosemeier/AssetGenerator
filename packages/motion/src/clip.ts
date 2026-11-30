/**
 * Clips as the runtime takes them: per frame a pose (bone-local rotations and the root bone's position) at a fixed
 * rate, with the root motion kept (an in-place loop says nothing about where a body goes). Any source fits: Actors'
 * clips sampled through its `Retargeter` on the fitted skeleton give exactly these poses (README).
 */

import { qAbs, qInvMul, qInvRotate, qMul, qMulInv, qNlerp } from './quat';
import { type Pose, type Skeleton, forward, mirrorMap } from './skeleton';

export interface MotionClip {
  name: string;
  fps: number;
  /** Bone-local rotations, frames × bones × 4 (xyzw). */
  rotations: Float32Array;
  /** The root bone's local position per frame, frames × 3. */
  roots: Float32Array;
  /** The last frame runs on into the first (a gait loop). */
  loop?: boolean;
  /** Labels the search can require or leave out (`tired`, `carrying`, `start`...). */
  tags?: readonly string[];
}

export function frameCount(clip: MotionClip): number {
  return clip.roots.length / 3;
}

/** A clip from a list of poses. */
export function clipFromPoses(name: string, fps: number, poses: readonly Pose[], extra: { loop?: boolean; tags?: readonly string[] } = {}): MotionClip {
  if (poses.length === 0) throw new Error(`clip ${name}: no frames`);
  const nb4 = poses[0].rotations.length;
  const rotations = new Float32Array(poses.length * nb4), roots = new Float32Array(poses.length * 3);
  poses.forEach((p, f) => { rotations.set(p.rotations, f * nb4); roots.set(p.root, f * 3); });
  return { name, fps, rotations, roots, ...extra };
}

/** The clip at another frame rate (normalized lerp between neighbouring frames). */
export function resampleClip(clip: MotionClip, fps: number): MotionClip {
  const n = frameCount(clip);
  if (fps === clip.fps || n < 2) return { ...clip, fps };
  const nb4 = clip.rotations.length / n;
  // A loop's last frame runs on into its first: it lasts one frame longer, and the step over the seam is sampled too
  // (rotations towards the first frame, the root carried on along its last step, since a loop may travel).
  const loop = !!clip.loop;
  const duration = (loop ? n : n - 1) / clip.fps;
  const m = Math.max(2, Math.round(duration * fps) + (loop ? 0 : 1));
  const rotations = new Float32Array(m * nb4), roots = new Float32Array(m * 3);
  for (let f = 0; f < m; f++) {
    const t = Math.min(loop ? n - 1e-9 : n - 1, (f / fps) * clip.fps);
    const a = Math.min(loop ? n - 1 : n - 2, Math.floor(t)), u = t - a;
    const b = a + 1 < n ? a + 1 : 0;
    for (let k = 0; k < nb4; k += 4) qNlerp(clip.rotations, a * nb4 + k, clip.rotations, b * nb4 + k, u, rotations, f * nb4 + k);
    for (let k = 0; k < 3; k++) {
      const ra = clip.roots[a * 3 + k];
      const rb = b > a ? clip.roots[b * 3 + k] : 2 * ra - clip.roots[(a - 1) * 3 + k];
      roots[f * 3 + k] = ra * (1 - u) + rb * u;
    }
  }
  return { ...clip, fps, rotations, roots };
}

/**
 * The clip played by its mirror image across the x = 0 plane: left and right swap, a left pivot becomes a right one.
 * Each bone's change from its bind rotation (in model space) is reflected and handed to its opposite bone, so it
 * works whatever the bones' rolls, as long as the bind pose itself is symmetric. Doubles the database for free.
 */
export function mirrorClip(skeleton: Skeleton, clip: MotionClip, opposite: Int32Array = mirrorMap(skeleton), name = `${clip.name} (mirrored)`): MotionClip {
  const nb = skeleton.parents.length, n = frameCount(clip);
  const bindRot = new Float64Array(nb * 4), bindPos = new Float64Array(nb * 3);
  const rootPos = new Float64Array(3);
  rootPos.set(skeleton.offsets.subarray(skeleton.root * 3, skeleton.root * 3 + 3));
  forward(skeleton, skeleton.rotations, 0, rootPos, 0, bindRot, bindPos);
  const wr = new Float64Array(nb * 4), wp = new Float64Array(nb * 3);
  const mr = new Float64Array(nb * 4), d = new Float64Array(4), v = new Float64Array(3);
  const rotations = new Float32Array(clip.rotations.length), roots = new Float32Array(clip.roots.length);
  const { parents } = skeleton;
  for (let f = 0; f < n; f++) {
    forward(skeleton, clip.rotations, f * nb * 4, clip.roots, f * 3, wr, wp);
    for (let i = 0; i < nb; i++) {
      const j = opposite[i];
      // Model-space change of bone i, reflected (x, y, z, w) -> (x, -y, -z, w), put onto j's bind rotation.
      qMulInv(wr, i * 4, bindRot, i * 4, d, 0);
      d[1] = -d[1]; d[2] = -d[2];
      qMul(d, 0, bindRot, j * 4, mr, j * 4);
    }
    for (let i = 0; i < nb; i++) {
      const o = f * nb * 4 + i * 4, p = parents[i];
      if (p < 0) for (let k = 0; k < 4; k++) rotations[o + k] = mr[i * 4 + k];
      else qInvMul(mr, p * 4, mr, i * 4, rotations, o);
      qAbs(rotations, o);
    }
    // The root's model position, reflected, back into its parent's frame (ancestors keep their bind transforms).
    const r = skeleton.root, p = parents[r];
    v[0] = -wp[r * 3]; v[1] = wp[r * 3 + 1]; v[2] = wp[r * 3 + 2];
    if (p >= 0) {
      v[0] -= bindPos[p * 3]; v[1] -= bindPos[p * 3 + 1]; v[2] -= bindPos[p * 3 + 2];
      qInvRotate(bindRot, p * 4, v, 0, v, 0);
    }
    roots[f * 3] = v[0]; roots[f * 3 + 1] = v[1]; roots[f * 3 + 2] = v[2];
  }
  return { ...clip, name, rotations, roots };
}
