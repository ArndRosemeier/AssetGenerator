import { test } from 'node:test';
import assert from 'node:assert/strict';
import { BoxGeometry, BufferAttribute, Material, Matrix4, PlaneGeometry } from 'three/webgpu';
import { AT, INSTANCE_ATTRIBUTES, INSTANCE_STRIDE, SURFACE_ATTRIBUTES, SurfaceDraw, writeBlock, writePose } from '../src/surface/mesh';
import { LookTable } from '../src/surface/looks';
import { AlbedoArray, ATLAS_ROWS, Palette, PALETTE_TEXELS, PoseAtlas } from '../src/surface/tables';

const material = {} as Material;

test('one layout for every draw, within WebGPU\'s 16 attributes and 8 buffers', () => {
  assert.ok(SURFACE_ATTRIBUTES.length + INSTANCE_ATTRIBUTES.length <= 16);
  const a = new SurfaceDraw([{ geometry: new BoxGeometry(), look: 0 }], 4, material);
  const g = new PlaneGeometry();
  g.setAttribute('slot', new BufferAttribute(new Float32Array(4).fill(2), 1));
  const b = new SurfaceDraw([{ geometry: g, look: 3, twoSided: { inside: [0.1, 0.1, 0.1] } }], 1, material);
  const names = (d: SurfaceDraw) => Object.keys(d.mesh.geometry.attributes).sort();
  assert.deepEqual(names(a), names(b));
  const buffers = new Set(Object.values(b.mesh.geometry.attributes).map((x) => (x as unknown as { data: unknown }).data));
  assert.equal(buffers.size, 2);
});

test('a new instance is white, palette row 0, at rest, wholly shown everywhere; writers fill its fields', () => {
  const d = new SurfaceDraw([{ geometry: new BoxGeometry(), look: 0 }], 2, material);
  const o = INSTANCE_STRIDE;
  assert.deepEqual([...d.data.slice(o + AT.tint, o + AT.tint + 4)], [1, 1, 1, 0]);
  assert.equal(d.data[o + AT.opacity], 1);
  assert.ok(d.data[o + AT.range + 1]! > 1e20);
  writeBlock(d.data, 1, 5, 6, 2, 3, 4, 7, 0);
  assert.deepEqual([d.data[o], d.data[o + 5], d.data[o + 10], d.data[o + 12], d.data[o + 13], d.data[o + 14]], [2, 3, 4, 5, 7, 6]);
  writePose(d.data, 1, 10, 11, 0.25, 0.5, 20, 21, 0.75);
  assert.deepEqual([...d.data.slice(o + AT.poseA, o + AT.poseA + 7)], [10, 11, 0.25, 0.5, 20, 21, 0.75]);
  assert.equal(d.data[o + AT.opacity], 1);
  d.set(0, new Matrix4().makeTranslation(1, 2, 3));
  assert.equal(d.count, 1);
  assert.throws(() => { d.count = 3; }, /capacity/);
});

test('back faces: wound the other way, normals turned unless kept, insides in their own colour off the palette', () => {
  const g = new PlaneGeometry();
  g.setAttribute('slot', new BufferAttribute(new Float32Array(4).fill(1), 1));
  const d = new SurfaceDraw([{ geometry: g, twoSided: { inside: [0.05, 0.03, 0.03] }, look: 2 }], 1, material);
  const attr = d.mesh.geometry.attributes, n = attr.position!.count;
  assert.equal(n, 12);
  assert.equal(attr.normal!.getZ(0), 1);
  assert.equal(attr.normal!.getZ(6), -1);
  assert.deepEqual([Math.fround(0.05), 2, 0], [attr.color!.getX(6), attr.look!.getX(6), attr.look!.getZ(6)]);
  assert.equal(attr.look!.getZ(0), 1);
  const same = new SurfaceDraw([{ geometry: new PlaneGeometry(), twoSided: 'same normals', look: 0 }], 1, material);
  assert.equal(same.mesh.geometry.attributes.normal!.getZ(6), 1);
});

test('a piece needs a look', () => {
  assert.throws(() => new SurfaceDraw([{ geometry: new BoxGeometry() }], 1, material), /neither a look/);
});

test('the pose atlas: frame 0 at rest, frames allocated in rows, the texture grows by layers and its readers follow', () => {
  const atlas = new PoseAtlas(4);
  const reader = { value: atlas.texture };
  atlas.follow(reader);
  const data = () => atlas.texture.image.data as unknown as Float32Array;
  assert.deepEqual([...data().slice(0, 12)], [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]);
  const first = atlas.alloc(ATLAS_ROWS);
  assert.equal(first, 1);
  assert.equal(atlas.texture.image.depth, 2);
  assert.equal(reader.value, atlas.texture);
  atlas.write(first + 1, 2, new Matrix4().makeTranslation(1, 2, 3));
  const o = ((first + 1) * 4 + 2) * 12;
  assert.deepEqual([data()[o + 3], data()[o + 7], data()[o + 11]], [1, 2, 3]);
  assert.throws(() => atlas.write(1, 4, new Matrix4()), /at most 4/);
});

test('the palette: row 0 white with every piece shown; rows allocated and set', () => {
  const p = new Palette(8), data = p.texture.image.data as unknown as Float32Array;
  assert.deepEqual([...data.slice(0, 4)], [1, 1, 1, 2 ** 24 - 1]);
  const r = p.alloc(2);
  assert.equal(r, 1);
  p.set(r, { skin: [0.5, 0.4, 0.3], tints: [[0.1, 0.2, 0.3]], shows: 5 });
  const o = r * PALETTE_TEXELS * 4;
  assert.deepEqual([...data.slice(o, o + 4)].map((v) => Math.round(v * 10) / 10), [0.5, 0.4, 0.3, 5]);
  assert.deepEqual([...data.slice(o + 8, o + 11)].map((v) => Math.round(v * 10) / 10), [0.1, 0.2, 0.3]);
  assert.throws(() => p.alloc(6), /full/);
});

test('looks: one row each, by name once', () => {
  const t = new LookTable();
  assert.equal(t.add({ name: 'oak', color: '#b08a62', roughness: 0.8, sway: 0.5 }), 0);
  assert.throws(() => t.add({ name: 'oak', color: '#000000', roughness: 1 }), /twice/);
  assert.equal(t.id('oak'), 0);
});

test('the growing textures are made to their own sizes, and keep them as they grow', () => {
  const albedo = new AlbedoArray(64, 1), atlas = new PoseAtlas(10);
  const dims = (t: { image: { width: number; height: number; depth: number } }) => [t.image.width, t.image.height, t.image.depth];
  assert.deepEqual(dims(albedo.texture), [64, 64, 1]);
  assert.deepEqual(dims(atlas.texture), [30, ATLAS_ROWS, 1]);
  albedo.add('a', new Uint8Array(64 * 64 * 4)); albedo.add('b', new Uint8Array(64 * 64 * 4));
  assert.deepEqual(dims(albedo.texture), [64, 64, 2]);
  assert.equal(albedo.texture.image.data?.length, 64 * 64 * 4 * 2);
});

test('a texture that grew sends every layer it already held, though one was added before its first upload', () => {
  // three sends only the marked layers once any is marked, the first upload too (WebGPUTextureUtils.updateTexture).
  const px = new Uint8Array(4 * 4 * 4);
  const albedo = new AlbedoArray(4, 2);
  albedo.add('a', px); albedo.add('b', px);
  albedo.add('c', px); // grows: 2 → 4 layers
  assert.deepEqual([...albedo.texture.layerUpdates].sort(), [0, 1, 2]);
  const atlas = new PoseAtlas(2);
  atlas.alloc(ATLAS_ROWS); // grows: 1 → 2 layers
  atlas.write(ATLAS_ROWS, 0, new Matrix4());
  atlas.send();
  assert.deepEqual([...atlas.texture.layerUpdates].sort(), [0, 1]);
});
