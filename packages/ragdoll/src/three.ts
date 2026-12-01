/**
 * A three.js skinned person and their physical body: `BodyOnSkeleton` builds the body from the skeleton's bind pose
 * (Unreal mannequin bone names, as Actors' people have), reads the animated pose each frame and writes the body's
 * back into the bones, blended by how much of the body is the physics' (`Ragdoll.weight`).
 *
 * The physics runs in `frame`'s space (the object whose local space is the game's world, e.g. the scene's root under a
 * floating origin), less an anchor near the person, so its floats stay exact far from zero.
 *
 * Each frame, after the clips have posed the bones and the person is placed: `pose(dt)`, then `update(dt, ground)`,
 * then `write()`. The clips must pose every bone the body turns afresh each frame (as a mixer does), or the body's
 * pose of the last frame is read back as the animation's; where they may not (a mixer that skips frames far off),
 * call `unwrite()` before the clips play: the bones go back to the clips' pose of the last frame.
 */
import { Matrix4, Quaternion, Vector3, type Bone, type Object3D, type SkinnedMesh } from 'three';
import { BONES, SEGMENTS, humanTemplate, type Pose } from './human';
import { type Ground, Ragdoll } from './reflex';
import { type Quat, type Vec3, slerp } from './maths';

const M = new Matrix4(), M2 = new Matrix4(), P = new Vector3(), Q = new Quaternion(), S = new Vector3(), Q2 = new Quaternion();

export class BodyOnSkeleton {
  readonly body: Ragdoll;
  private readonly bones = new Map<string, Bone>();
  private readonly anchor: Vec3 = [0, 0, 0];
  /** The animated pose as read (each segment's bone, in the frame's space less the anchor). */
  private readonly anim: { p: Vec3; q: Quat }[] = SEGMENTS.map(() => ({ p: [0, 0, 0], q: [0, 0, 0, 1] }));
  /** The bones as the clips had them before `write` (their local turns, and the hips' place): `unwrite` puts them back. */
  private readonly kept = SEGMENTS.map(() => new Quaternion());
  private readonly keptHips = new Vector3();
  private written = false;

  /** `mesh`: the person's skinned mesh (its skeleton's bind pose makes the body); `frame`: the world's space. */
  constructor(mesh: SkinnedMesh, private readonly frame: Object3D, mass?: number) {
    const sk = mesh.skeleton;
    for (const b of sk.bones) this.bones.set(b.name, b);
    mesh.updateWorldMatrix(true, false);
    frame.updateWorldMatrix(true, false);
    // The bind pose in the frame's space: its turns are frame⁻¹ · mesh · bindMatrix⁻¹ · boneInverse⁻¹; its places are
    // laid out from there by the bones' own offsets as they are now (a body reshaped since it was bound, a person grown
    // or made smaller, keeps its bind turns but not its bind lengths, and the body must be the size it is drawn).
    const toFrame = new Matrix4().copy(frame.matrixWorld).invert().multiply(mesh.matrixWorld).multiply(mesh.bindMatrixInverse);
    const toFrameNow = new Matrix4().copy(frame.matrixWorld).invert();
    const turn = new Map<Bone, Quaternion>(), at = new Map<Bone, Vector3>();
    const place = (b: Bone): void => {
      if (at.has(b)) return;
      const i = sk.bones.indexOf(b);
      M.copy(sk.boneInverses[i]).invert().premultiply(toFrame).decompose(P, Q, S);
      turn.set(b, Q.clone());
      const parent = b.parent as Bone | null;
      if (!parent || sk.bones.indexOf(parent) < 0) { at.set(b, P.clone()); return; }
      place(parent);
      // The offset from the parent, in the parent's bind turn, at the parent's scale in the frame now.
      parent.updateWorldMatrix(true, false);
      M2.multiplyMatrices(toFrameNow, parent.matrixWorld).decompose(P, Q2, S);
      at.set(b, b.position.clone().multiply(S).applyQuaternion(turn.get(parent)!).add(at.get(parent)!));
    };
    const bind: Record<string, { p: Vec3; q: Quat }> = {};
    for (const name of BONES) {
      const b = this.bones.get(name);
      if (!b || sk.bones.indexOf(b) < 0) throw new Error(`ragdoll: the skeleton has no bone ${name}`);
      place(b);
      const p = at.get(b)!, q = turn.get(b)!;
      bind[name] = { p: [p.x, p.y, p.z], q: [q.x, q.y, q.z, q.w] };
    }
    this.body = new Ragdoll(humanTemplate(bind, mass));
  }

  /** Reads the animated pose (bones as the clips left them; the person placed). */
  pose(dt: number): void {
    this.frame.updateWorldMatrix(true, false);
    M2.copy(this.frame.matrixWorld).invert();
    const out: Record<string, { p: Vec3; q: Quat }> = {};
    // Every bone's world matrix afresh (a bone between two the body reads, the spine's middle or a collarbone, still
    // holds last frame's, which is the body's own pose: read back, the body would chase itself).
    const hips = this.bones.get(SEGMENTS[0].bone)!;
    (hips.parent ?? hips).updateWorldMatrix(true, true);
    for (const s of SEGMENTS) {
      const b = this.bones.get(s.bone)!;
      M.multiplyMatrices(M2, b.matrixWorld).decompose(P, Q, S);
      // Still: the anchor follows the person (the hips), so the numbers stay small wherever they are.
      if (s.name === 'pelvis' && this.body.mode === 'still') { this.anchor[0] = P.x; this.anchor[1] = 0; this.anchor[2] = P.z; }
      out[s.bone] = { p: [P.x - this.anchor[0], P.y - this.anchor[1], P.z - this.anchor[2]], q: [Q.x, Q.y, Q.z, Q.w] };
    }
    SEGMENTS.forEach((s, i) => { const o = out[s.bone]; this.anim[i].p = o.p; this.anim[i].q = o.q; });
    this.body.pose(out as Pose, dt);
  }

  /** Steps the body over the ground (a height in the frame's space, or a function of x and z there). */
  update(dt: number, ground: Ground): void {
    const a = this.anchor;
    this.body.update(dt, typeof ground === 'number' ? ground - a[1] : (x, z) => ground(x + a[0], z + a[2]) - a[1]);
  }

  /** Where the physics has the hips, in the frame's space. */
  hipsAt(out: Vector3): Vector3 {
    const p = this.body.at(0);
    return out.set(p[0] + this.anchor[0], p[1] + this.anchor[1], p[2] + this.anchor[2]);
  }

  /** Writes the body into the bones, blended with the animation by its weight. Nothing while it is the animation's. */
  write(): void {
    const w = this.body.weight;
    if (w <= 0) return;
    this.frame.updateWorldMatrix(true, false);
    SEGMENTS.forEach((s, i) => this.kept[i].copy(this.bones.get(s.bone)!.quaternion));
    this.keptHips.copy(this.bones.get(SEGMENTS[0].bone)!.position);
    this.written = true;
    for (let i = 0; i < SEGMENTS.length; i++) {
      const s = SEGMENTS[i], b = this.bones.get(s.bone)!, parent = b.parent;
      if (!parent) continue;
      parent.updateWorldMatrix(true, false);
      const phys = this.body.bone(i);
      const anim = this.anim[i];
      const q = slerp(anim.q, phys.q, w);
      // The parent's turn in the frame's space, as it is now (its own bone written already).
      M.copy(this.frame.matrixWorld).invert().multiply(parent.matrixWorld).decompose(P, Q2, S);
      // Into the parent's frame: parent⁻¹ · q.
      Q.set(q[0], q[1], q[2], q[3]);
      b.quaternion.copy(Q2.invert().multiply(Q));
      if (s.name === 'pelvis') {
        // The hips placed too: where the animation has them, moved towards where the body is.
        const a = this.anchor;
        P.set(anim.p[0] + (phys.p[0] - anim.p[0]) * w + a[0], anim.p[1] + (phys.p[1] - anim.p[1]) * w + a[1], anim.p[2] + (phys.p[2] - anim.p[2]) * w + a[2]);
        P.applyMatrix4(this.frame.matrixWorld);
        b.position.copy(parent.worldToLocal(P));
      }
      b.updateMatrix();
    }
  }

  /** The bones back as the clips posed them before the last `write` (nothing if it wrote nothing). */
  unwrite(): void {
    if (!this.written) return;
    this.written = false;
    SEGMENTS.forEach((s, i) => { const b = this.bones.get(s.bone)!; b.quaternion.copy(this.kept[i]); b.updateMatrix(); });
    const h = this.bones.get(SEGMENTS[0].bone)!;
    h.position.copy(this.keptHips);
    h.updateMatrix();
  }
}
