/**
 * The skeleton and its poses, in the shape Actors uses (`FittedSkeleton`, `Pose` in @actors/core) but without
 * depending on it: bone-local rotations per bone, every bone at its bind offset from its parent except the
 * root-motion bone (the hips), whose position the pose carries.
 */

import { type Arr, qMul, qRotate } from './quat';

export interface Skeleton {
  names: readonly string[];
  /** Parent of each bone, -1 for none; parents come before their children. */
  parents: Int32Array;
  /** Bind offset of each bone from its parent's head, in the parent's frame (3 per bone). */
  offsets: Float32Array;
  /** Bind rotation of each bone, parent-relative (4 per bone). The pose's rotations replace these. */
  rotations: Float32Array;
  /** The bone whose position the pose carries (the hips). Its ancestors keep their bind transforms. */
  root: number;
}

/** A pose: bone-local rotations (4 per bone, xyzw) and the root bone's local position (3). */
export interface Pose {
  rotations: Float32Array;
  root: Float32Array;
}

/**
 * A skeleton from bone names, parents and bind transforms. `offsets` and `rotations` are flat arrays or lists of
 * tuples (Actors' `localPositions` and `localRotations` fit as they are). `root` is a bone name or index.
 */
export function makeSkeleton(spec: {
  names: readonly string[];
  parents: ArrayLike<number>;
  offsets: ArrayLike<number> | readonly (readonly number[])[];
  rotations?: ArrayLike<number> | readonly (readonly number[])[];
  root: string | number;
}): Skeleton {
  const n = spec.names.length;
  const flat = (a: ArrayLike<number> | readonly (readonly number[])[], k: number): Float32Array => {
    const out = new Float32Array(n * k);
    for (let i = 0; i < n * k; i++) {
      const v = typeof (a as ArrayLike<unknown>)[0] === 'number' ? (a as ArrayLike<number>)[i] : (a as readonly (readonly number[])[])[Math.floor(i / k)][i % k];
      out[i] = v;
    }
    return out;
  };
  const parents = Int32Array.from(spec.parents);
  for (let i = 0; i < n; i++) if (parents[i] >= i) throw new Error(`skeleton: bone ${spec.names[i]} comes before its parent`);
  const root = typeof spec.root === 'number' ? spec.root : spec.names.indexOf(spec.root);
  if (root < 0 || root >= n) throw new Error(`skeleton: no root bone ${spec.root}`);
  let rotations: Float32Array;
  if (spec.rotations) rotations = flat(spec.rotations, 4);
  else { rotations = new Float32Array(n * 4); for (let i = 0; i < n; i++) rotations[i * 4 + 3] = 1; }
  return { names: spec.names, parents, offsets: flat(spec.offsets, 3), rotations, root };
}

export function createPose(skeleton: Skeleton): Pose {
  return { rotations: new Float32Array(skeleton.parents.length * 4), root: new Float32Array(3) };
}

/** The skeleton's bind pose. */
export function bindPose(skeleton: Skeleton, out = createPose(skeleton)): Pose {
  out.rotations.set(skeleton.rotations);
  const r = skeleton.root * 3;
  out.root[0] = skeleton.offsets[r]; out.root[1] = skeleton.offsets[r + 1]; out.root[2] = skeleton.offsets[r + 2];
  return out;
}

export function copyPose(src: Pose, out: Pose): Pose {
  out.rotations.set(src.rotations);
  out.root.set(src.root);
  return out;
}

/**
 * Forward kinematics: the model-space rotation (4 per bone) and head position (3 per bone) of every bone.
 * `rotations` and `root` are a pose's (any flat arrays, read at offsets `ro` and `po`).
 */
export function forward(
  skeleton: Skeleton, rotations: Arr, ro: number, root: Arr, po: number,
  outRot: Arr, outPos: Arr,
): void {
  const { parents, offsets } = skeleton, n = parents.length;
  for (let i = 0; i < n; i++) {
    const p = parents[i];
    const isRoot = i === skeleton.root;
    if (p < 0) {
      for (let k = 0; k < 4; k++) outRot[i * 4 + k] = rotations[ro + i * 4 + k];
      const src = isRoot ? root : offsets, so = isRoot ? po : i * 3;
      outPos[i * 3] = src[so]; outPos[i * 3 + 1] = src[so + 1]; outPos[i * 3 + 2] = src[so + 2];
      continue;
    }
    qMul(outRot, p * 4, rotations, ro + i * 4, outRot, i * 4);
    if (isRoot) qRotate(outRot, p * 4, root, po, outPos, i * 3);
    else qRotate(outRot, p * 4, offsets, i * 3, outPos, i * 3);
    outPos[i * 3] += outPos[p * 3]; outPos[i * 3 + 1] += outPos[p * 3 + 1]; outPos[i * 3 + 2] += outPos[p * 3 + 2];
  }
}

/** The bone index of each name (throws on a missing one). */
export function boneIndex(skeleton: Skeleton, name: string): number {
  const i = skeleton.names.indexOf(name);
  if (i < 0) throw new Error(`skeleton: no bone ${name}`);
  return i;
}

/** The opposite bone of each bone, by the usual left/right naming (`_l`/`_r`, `.L`/`.R`, `Left`/`Right`); itself if none. */
export function mirrorMap(skeleton: Skeleton): Int32Array {
  const swaps: [RegExp, string, string][] = [
    [/_l$/, '_l', '_r'], [/_r$/, '_r', '_l'], [/\.L$/, '.L', '.R'], [/\.R$/, '.R', '.L'],
    [/_L$/, '_L', '_R'], [/_R$/, '_R', '_L'], [/Left/, 'Left', 'Right'], [/Right/, 'Right', 'Left'],
  ];
  return Int32Array.from(skeleton.names, (name, i) => {
    for (const [re, a, b] of swaps) {
      if (!re.test(name)) continue;
      const other = name.endsWith(a) ? name.slice(0, -a.length) + b : name.replace(a, b);
      const j = skeleton.names.indexOf(other);
      if (j < 0) throw new Error(`skeleton: no ${other} opposite ${name}`);
      return j;
    }
    return i;
  });
}
