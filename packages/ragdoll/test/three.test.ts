import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Bone, BufferGeometry, Group, MeshBasicMaterial, Quaternion, Skeleton, SkinnedMesh, Vector3 } from 'three';
import { BodyOnSkeleton } from '../src/three';
import { SEG } from '../src/index';
import { standing } from './rig';

const PARENT: Record<string, string> = {
  pelvis: 'root', spine_01: 'pelvis', spine_02: 'spine_01', spine_03: 'spine_02', neck_01: 'spine_03', head: 'neck_01',
  clavicle_l: 'spine_03', upperarm_l: 'clavicle_l', lowerarm_l: 'upperarm_l', hand_l: 'lowerarm_l',
  thigh_l: 'pelvis', calf_l: 'thigh_l', foot_l: 'calf_l', ball_l: 'foot_l',
};
for (const [c, p] of Object.entries({ ...PARENT })) if (c.endsWith('_l')) PARENT[c.slice(0, -2) + '_r'] = p.endsWith('_l') ? p.slice(0, -2) + '_r' : p;

/** A person in a world group at (x, 0, z): the rig's skeleton, as a skinned mesh. */
function person(x: number, z: number) {
  const world = new Group(), place = new Group();
  world.position.set(-1000, 0, 500); // a floating origin: the world's root moved
  place.position.set(x, 0, z);
  world.add(place);
  const pose = standing();
  const bones = new Map<string, Bone>([['root', new Bone()]]);
  bones.get('root')!.name = 'root';
  for (const name of Object.keys(PARENT)) { const b = new Bone(); b.name = name; bones.set(name, b); }
  for (const [name, p] of Object.entries(PARENT)) {
    const b = bones.get(name)!, par = bones.get(p)!;
    par.add(b);
    const at = pose[name].p, pa = p === 'root' ? [0, 0, 0] : pose[p].p;
    b.position.set(at[0] - pa[0], at[1] - pa[1], at[2] - pa[2]);
  }
  const all = [...bones.values()];
  const mesh = new SkinnedMesh(new BufferGeometry(), new MeshBasicMaterial());
  mesh.add(bones.get('root')!);
  place.add(mesh);
  world.updateMatrixWorld(true);
  mesh.bind(new Skeleton(all));
  const rest = all.map((b) => [b.position.clone(), b.quaternion.clone()] as const);
  /** The clip's pose again (a mixer sets every bone each frame). */
  const clip = () => all.forEach((b, i) => { b.position.copy(rest[i][0]); b.quaternion.copy(rest[i][1]); });
  return { world, place, mesh, bones, clip };
}

test('the body reads a skeleton, and writes nothing back while untouched', () => {
  const p = person(3, 4);
  const b = new BodyOnSkeleton(p.mesh, p.world);
  const before = p.bones.get('spine_03')!.quaternion.clone();
  for (let i = 0; i < 10; i++) { p.clip(); b.pose(1 / 60); b.update(1 / 60, 0); b.write(); }
  assert.ok(p.bones.get('spine_03')!.quaternion.equals(before));
  assert.ok(Math.abs(b.body.template.stature - 1.76) < 0.1, `stature ${b.body.template.stature}`);
});

test('struck, the bones follow the body: the chest bends back from the blow, the hips go with it', () => {
  const p = person(3, 4);
  const b = new BodyOnSkeleton(p.mesh, p.world);
  b.pose(1 / 60); b.update(1 / 60, 0);
  b.body.hit('chest', [0, 0, -40]);
  for (let i = 0; i < 12; i++) { p.clip(); b.pose(1 / 60); b.update(1 / 60, 0); b.write(); }
  p.world.updateMatrixWorld(true);
  const chest = p.bones.get('spine_03')!, pelvis = p.bones.get('pelvis')!;
  const q = chest.getWorldQuaternion(new Quaternion());
  const up = new Vector3(0, 1, 0).applyQuaternion(q);
  assert.ok(up.z < -0.02, `the chest leans back (up ${up.toArray().map((x) => x.toFixed(2))})`);
  // The drawn hips are where the physics has them (world = frame + its offset).
  const drawn = pelvis.getWorldPosition(new Vector3()).sub(p.world.position);
  const phys = b.body.bone(SEG.pelvis).p;
  const hips = b.hipsAt(new Vector3());
  assert.ok(hips.distanceTo(new Vector3(phys[0], phys[1], phys[2]).add(new Vector3(3, 0, 4))) < 0.3);
  assert.ok(drawn.z < 4 - 0.02, `the hips are pushed back (${drawn.z.toFixed(3)})`);
});

test('unwrite puts the clips’ pose back, so a mixer that skips a frame is not read back as the body', () => {
  const p = person(0, 0);
  const b = new BodyOnSkeleton(p.mesh, p.world);
  b.pose(1 / 60); b.update(1 / 60, 0);
  b.body.hit('chest', [0, 0, -40]);
  p.clip(); b.pose(1 / 60); b.update(1 / 60, 0);
  const chest = p.bones.get('spine_03')!, before = chest.quaternion.clone(), hips = p.bones.get('pelvis')!.position.clone();
  for (let i = 0; i < 8; i++) { b.pose(1 / 60); b.update(1 / 60, 0); b.write(); b.unwrite(); }
  assert.ok(chest.quaternion.angleTo(before) < 1e-9);
  assert.ok(p.bones.get('pelvis')!.position.distanceTo(hips) < 1e-9);
});

test('the body is the size the person is drawn, though reshaped since bound', () => {
  const p = person(0, 0);
  for (const b of p.bones.values()) b.position.multiplyScalar(0.7);
  const b = new BodyOnSkeleton(p.mesh, p.world);
  assert.ok(Math.abs(b.body.template.stature - 0.7 * 1.76) < 0.08, `stature ${b.body.template.stature}`);
});

test('the animation is read afresh, not the body’s pose of last frame held in bones between those it reads', () => {
  const p = person(0, 0);
  const b = new BodyOnSkeleton(p.mesh, p.world);
  p.clip(); b.pose(1 / 60); b.update(1 / 60, 0);
  b.body.hit('chest', [0, 0, -60], undefined, { keepFeet: true });
  for (let i = 0; i < 20; i++) { b.unwrite(); p.clip(); b.pose(1 / 60); b.update(1 / 60, 0); b.write(); p.world.updateMatrixWorld(true); }
  b.unwrite(); p.clip(); b.pose(1 / 60);
  // The chest as the clip has it, whatever the body did (its parent, spine_02, was drawn bent last frame).
  p.world.updateMatrixWorld(true);
  const want = p.bones.get('spine_03')!.getWorldQuaternion(new Quaternion());
  const anim = (b as unknown as { anim: { q: number[] }[] }).anim[2].q;
  assert.ok(want.angleTo(new Quaternion(anim[0], anim[1], anim[2], anim[3])) < 1e-4);
});
