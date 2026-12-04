// @ts-nocheck -- three's TSL typings infer swizzles and vector widths poorly; checked by rendering (docs/WEBGPU_PLAN.md).
/**
 * Vegetation materials for the tree models (trees.ts) and canopy clumps as node materials (WebGPU, or
 * WebGL 2 through three's WebGPURenderer): bark, alpha-tested leaf cards (autumn tints,
 * translucency, crown occlusion), far canopy hulls (noise-dissolved edges), all swaying in the
 * wind; clumps darkened towards the base of the crown.
 *
 * Wind: vegWind (its motion `swayed`, exported for other shaders) works in the instance's own space and needs the instance matrix (origin, rotation
 * and scale). The node material applies instancing before `positionNode`, so `positionNode` here
 * recomputes the position from the geometry: wind in instance space, then the instance matrix
 * (read through its own nodes, see instanceCols). `positionNode` is also what the shadow pass
 * uses, so shadows sway like the WebGL depth materials.
 */
import * as THREE from 'three/webgpu';
import {
  Fn, float, int, vec2, vec3, vec4, mix, normalize, max, abs, fract, floor, length, smoothstep, sub, add, mul, dot, sin, clamp, pow,
  log2, cross, inverseSqrt, select, If, Discard, attribute, texture, uniformArray, uv, instancedBufferAttribute,
  instancedDynamicBufferAttribute, OnBeforeFrameUpdate, modelWorldMatrix, positionGeometry, normalGeometry, positionView,
  positionViewDirection, normalView, normalViewGeometry, diffuseColor, varying, dFdx, dFdy,
} from 'three/tsl';
import { mat4, positionLocal, normalLocal, transformNormal, uniform } from 'three/tsl';
import { BARK_STRIPS, srgbToLinear } from './trees';
import { AUTUMN, vegetationTextures } from './textures';
import { geometryInstancing } from '@futuremagic/instances/node';

/**
 * A uniform node that follows a shared `{ value }` object (vegetationUniforms). One node per object, so
 * every material shares it.
 */
const follow = new Map<object, ReturnType<typeof uniform>>();
function shared(u: { value: number }): ReturnType<typeof uniform> {
  let n = follow.get(u);
  if (!n) follow.set(u, (n = uniform(u.value).onRenderUpdate(() => u.value)));
  return n;
}

/**
 * The shared `{ value }` uniforms of props/vegetation (`vegetationUniforms`). `uOrigin`: a floating origin the
 * instances are drawn relative to (@futuremagic/stage FloatingOrigin; its `at`), so wind and tints stay put in the
 * world when it steps.
 */
export interface VegUniforms { uTime: { value: number }; uWind: { value: number }; uSeason: { value: number }; uOrigin?: { value: THREE.Vector3 } }

const follow3 = new Map<object, ReturnType<typeof uniform>>();
/** The floating origin as a node (zero without one). */
function originOf(U: VegUniforms) {
  const u = U.uOrigin;
  if (!u) return vec3(0.0);
  let n = follow3.get(u);
  if (!n) follow3.set(u, (n = uniform(u.value).onRenderUpdate(() => u.value)));
  return n;
}

/** Where the instance stands in the world (its matrix's origin, plus the floating origin it is drawn relative to). */
const instanceAt = (U: VegUniforms, I: Cols) => I.c3.xyz.add(originOf(U));

// ---------------------------------------------------------------------------------------------
// Instance matrix
// ---------------------------------------------------------------------------------------------

interface Cols { c0: unknown; c1: unknown; c2: unknown; c3: unknown }
const _cols = new WeakMap<THREE.InstancedBufferAttribute, Cols>();
const _ibufs = new WeakMap<THREE.InstancedBufferAttribute, THREE.InstancedInterleavedBuffer>();

/**
 * The columns of the instance matrix of the object being built (null when not instanced), read as
 * instanced vertex attributes (our own interleaved copy, kept in step with the matrix's version). Never a
 * uniform buffer (three's choice for small batches): its size and name are part of the shader's code, so
 * every batch of another size or object would build its own shaders. Call inside a Fn (it registers the
 * per-frame sync).
 */
function instanceCols(builder): Cols | null {
  // Instances as geometry attributes (`instancedGeometry`): fixed names, so every batch shares its shaders.
  if (builder.geometry?.getAttribute?.('iM0')) {
    return { c0: attribute('iM0', 'vec4'), c1: attribute('iM1', 'vec4'), c2: attribute('iM2', 'vec4'), c3: attribute('iM3', 'vec4') };
  }
  const object = builder.object;
  if (!object || object.isInstancedMesh !== true || !object.instanceMatrix || object.instanceMatrix.isInstancedBufferAttribute !== true) return null;
  const im = object.instanceMatrix as THREE.InstancedBufferAttribute;
  let cols = _cols.get(im);
  if (!cols) {
    const ib = new THREE.InstancedInterleavedBuffer(im.array, 16, 1);
    _ibufs.set(im, ib);
    const fn = im.usage === THREE.DynamicDrawUsage ? instancedDynamicBufferAttribute : instancedBufferAttribute;
    cols = { c0: fn(ib, 'vec4', 16, 0), c1: fn(ib, 'vec4', 16, 4), c2: fn(ib, 'vec4', 16, 8), c3: fn(ib, 'vec4', 16, 12) };
    _cols.set(im, cols);
  }
  const ib = _ibufs.get(im);
  if (ib) {
    OnBeforeFrameUpdate(() => {
      if (ib.version !== im.version) {
        ib.clearUpdateRanges();
        ib.updateRanges.push(...im.updateRanges);
        ib.version = im.version;
      }
    });
  }
  return cols;
}

// ---------------------------------------------------------------------------------------------
// Wind (WIND_PARS)
// ---------------------------------------------------------------------------------------------

/** The wind's direction over the land (world xz, normalized): every plant sways along it. */
export const WIND_DIR = new THREE.Vector3(1.0, 0.0, 0.42).normalize();

/** vegWind(p, n, w, flutter, seed) in the instance's space (I: instance matrix columns or null). */
function vegWind(U: VegUniforms, I: Cols | null, p, n, w, flutter: number, seed) {
  const org = I ? I.c3.xyz : vec3(0.0);
  const wo = modelWorldMatrix.mul(vec4(org, 1.0)).xyz.add(originOf(U));
  const dirW = vec3(WIND_DIR.x, WIND_DIR.y, WIND_DIR.z);
  let dir;
  if (I) {
    const sc = max(1e-3, length(I.c0.xyz));
    // transpose(rot) * dirW / sc
    dir = vec3(dot(I.c0.xyz, dirW), dot(I.c1.xyz, dirW), dot(I.c2.xyz, dirW)).div(sc);
  } else dir = dirW;
  return swayed(shared(U.uTime), shared(U.uWind), wo, dir, p, n, w, flutter, seed);
}

/**
 * A plant's point swayed by the wind (TSL), for any shader that draws plants: `time` (s) and `wind` (its strength,
 * vegetationUniforms' uTime and uWind), `where` the plant's foot in the world (its phase: neighbours sway apart),
 * `dir` WIND_DIR in the plant's own space (its rotation's transpose times WIND_DIR, over its scale), `p` and `n` the
 * point and its normal in that space, `w` its wind weight (the models' aWind: 0 at the foot, 1 at the twigs),
 * `flutter` how much the leaves flutter about their normal (0: none) and `seed` the card's own phase.
 */
export function swayed(time, wind, where, dir, p, n, w, flutter: number, seed) {
  const ph = dot(where.xz, vec2(0.137, 0.213)).toVar();
  const t = time;
  const gust = add(0.55, mul(0.45, sin(t.mul(0.37).add(ph.mul(0.5)))).mul(sin(t.mul(0.23).add(ph.mul(0.9)).add(1.3))));
  const s = wind.mul(add(0.35, gust)).toVar();
  const w2 = w.mul(w).toVar();
  const sway = add(0.55, mul(0.45, sin(t.mul(1.05).add(ph))));
  const off = dir.mul(s.mul(w2).mul(0.42).mul(sway)).toVar();
  const bp = ph.mul(3.0).add(dot(p, vec3(0.45, 0.31, 0.38))).toVar();
  const osc = vec3(sin(t.mul(2.1).add(bp)), mul(0.35, sin(t.mul(2.7).add(bp.mul(1.3)))), sin(t.mul(1.8).add(bp.mul(0.8)).add(1.7)));
  off.addAssign(osc.mul(s.mul(w2).mul(w).mul(0.13)));
  if (flutter !== 0) off.addAssign(n.mul(sin(t.mul(9.0).add(seed.mul(40.0)).add(bp.mul(2.0))).mul(flutter).mul(s).mul(w).mul(0.05)));
  // off.y -= dot(off.xz, off.xz) * 0.12
  const o = vec3(off.x, off.y.sub(dot(off.xz, off.xz).mul(0.12)), off.z);
  return p.add(o);
}

// The iM0..iM3 batches live in @futuremagic/instances (shared with other repeated meshes).
export { instancedGeometry, batchCap } from '@futuremagic/instances/geometry';

/** Normals turned by the instance matrix when the instances are geometry attributes (iM0..iM3). */
function instanceNormals(mat: THREE.NodeMaterial): void {
  const pos = mat.setupPosition;
  mat.setupPosition = function (builder) {
    if (builder.geometry?.getAttribute?.('iM0')) {
      const M = mat4(attribute('iM0', 'vec4'), attribute('iM1', 'vec4'), attribute('iM2', 'vec4'), attribute('iM3', 'vec4'));
      normalLocal.assign(transformNormal(normalLocal, M));
    }
    return pos.call(this, builder);
  };
}

/** positionNode: the swaying vertex (transformed = vegWind(...)) followed by the instance matrix. */
function windPosition(U: VegUniforms, flutter: number, seed: () => unknown) {
  return Fn((builder) => {
    const I = instanceCols(builder);
    const p = vegWind(U, I, positionGeometry, normalGeometry, attribute('aWind', 'float'), flutter, flutter !== 0 ? seed() : float(0.0)).toVar();
    if (!I) return p;
    return I.c0.xyz.mul(p.x).add(I.c1.xyz.mul(p.y)).add(I.c2.xyz.mul(p.z)).add(I.c3.xyz);
  })();
}

/** Like setDiffuse (webgpu/ground.ts) but with a free body run after the default diffuse colour. */
function afterDiffuse(mat: THREE.NodeMaterial, body: (builder) => void): void {
  const base = mat.setupDiffuseColor;
  mat.setupDiffuseColor = function (builder) {
    base.call(this, builder);
    body(builder);
  };
}

/** Physical lighting with the crown occlusion / translucency tweaks of the GLSL patches. */
class VegLightingModel extends THREE.PhysicalLightingModel {
  constructor(private occ, private trans, private leaf: boolean) { super(); }

  direct(data, builder) {
    super.direct(data, builder);
    if (!this.leaf) return;
    const { lightDirection, lightColor, reflectedLight } = data;
    // Light through the leaves: seen against the light, and wrapped around the crown.
    const bk = pow(clamp(dot(positionViewDirection, lightDirection.negate()), 0.0, 1.0), 6.0);
    const wr = clamp(sub(0.5, mul(0.5, dot(normalView, lightDirection))), 0.0, 1.0);
    reflectedLight.directDiffuse.addAssign(lightColor.mul(diffuseColor.rgb).mul(bk.mul(0.8).add(wr.mul(0.18))).mul(this.trans).mul(sub(1.0, this.occ.mul(0.6))));
  }

  indirect(builder) {
    super.indirect(builder);
    const { reflectedLight } = builder.context;
    if (this.leaf) {
      reflectedLight.indirectDiffuse.mulAssign(sub(1.0, this.occ.mul(0.45)));
      reflectedLight.indirectSpecular.mulAssign(sub(1.0, this.occ.mul(0.8)).mul(0.3));
      // (all direct lights are accumulated before the indirect term)
      reflectedLight.directSpecular.mulAssign(0.45);
    } else {
      reflectedLight.indirectDiffuse.mulAssign(sub(1.0, this.occ.mul(0.5)));
      reflectedLight.indirectSpecular.mulAssign(sub(1.0, this.occ.mul(0.7)));
    }
  }
}

// ---------------------------------------------------------------------------------------------
// Bark
// ---------------------------------------------------------------------------------------------

/** normalize(tbn * mapN) with three's getTangentFrame (screen derivatives, no tangents). */
const tangentFrameNormal = Fn(([eyePos, N, st, mapN]) => {
  const q0 = dFdx(eyePos), q1 = dFdy(eyePos);
  const st0 = dFdx(st), st1 = dFdy(st);
  const q1perp = cross(q1, N), q0perp = cross(N, q0);
  const T = q1perp.mul(st0.x).add(q0perp.mul(st1.x));
  const B = q1perp.mul(st0.y).add(q0perp.mul(st1.y));
  const det = max(dot(T, T), dot(B, B));
  const sc = select(det.equal(0.0), 0.0, inverseSqrt(det));
  return normalize(T.mul(sc.mul(mapN.x)).add(B.mul(sc.mul(mapN.y))).add(N.mul(mapN.z)));
}, { eyePos: 'vec3', N: 'vec3', st: 'vec2', mapN: 'vec3', return: 'vec3' });

export function createBarkNodeMaterial(map: THREE.Texture, normalMap: THREE.Texture, strips: number, U: VegUniforms): THREE.MeshStandardNodeMaterial {
  const mat = new THREE.MeshStandardNodeMaterial({ color: 0xffffff, roughness: 0.92, metalness: 0 });
  mat.positionNode = windPosition(U, 0.0, null);
  instanceNormals(mat);
  const vMapUv = uv();
  const vOcc = attribute('aOcc', 'float');
  const S = float(strips);
  const normalScale = vec2(1.1, 1.1);

  // uv.x = strip * 16 + u: the strip's column of the bark atlas, with gradients of the unwrapped uv.
  const bStrip = floor(vMapUv.x.div(16.0));
  const bUv = vec2(vMapUv.x.sub(bStrip.mul(16.0)), vMapUv.y);
  const bAt = vec2(bStrip.add(0.012).add(fract(bUv.x).mul(0.976)).div(S), bUv.y);
  const bGx = dFdx(bUv).mul(vec2(float(0.976).div(S), 1.0));
  const bGy = dFdy(bUv).mul(vec2(float(0.976).div(S), 1.0));

  afterDiffuse(mat, () => {
    const c = texture(map, bAt).grad(bGx, bGy);
    diffuseColor.assign(vec4(diffuseColor.rgb.mul(c.rgb).mul(sub(1.0, vOcc.mul(0.6))), diffuseColor.a.mul(c.a)));
  });
  mat.normalNode = Fn(() => {
    const m = texture(normalMap, bAt).grad(bGx, bGy).xyz.mul(2.0).sub(1.0);
    const mapN = vec3(m.xy.mul(normalScale), m.z);
    return tangentFrameNormal(positionView, normalViewGeometry, vMapUv, mapN);
  })();
  mat.setupLightingModel = () => new VegLightingModel(vOcc, float(0.0), false);
  return mat;
}

// ---------------------------------------------------------------------------------------------
// Leaves
// ---------------------------------------------------------------------------------------------

/** The leaf atlas through the cards' uv, alpha boosted in the smaller mips (LEAF_ALPHA_BOOST: thin leaves would vanish). */
function leafAtlas(atlas: THREE.Texture) {
  return Fn(() => {
    const vMapUv = uv();
    const c = texture(atlas, vMapUv).toVar();
    const dxA = dFdx(vMapUv.mul(1024.0)), dyA = dFdy(vMapUv.mul(1024.0));
    const lodA = max(0.0, mul(0.5, log2(max(dot(dxA, dxA), dot(dyA, dyA)))));
    return vec4(c.rgb, clamp(c.a.mul(add(1.0, lodA.mul(0.32))), 0.0, 1.0));
  })();
}

/** Cards seen edge-on fade (they would read as streaks): an opacity that the alpha test cuts. */
function leafEdgeFade() {
  return Fn(() => {
    const fN = normalize(cross(dFdx(positionView), dFdy(positionView)));
    const edgeOn = abs(dot(fN, normalize(positionView)));
    return smoothstep(0.04, 0.32, edgeOn).mul(0.55).add(0.45);
  })();
}

const LEAF_ALPHA_TEST = 0.45;

/**
 * Leaf cards. `autumn`: 16 atlas cells' autumn colours (linear rgb, a = turns), `trans`: the
 * translucency. The atlas goes in through colorNode (not `map`) so the shadow pass uses the
 * mip-boosted alpha like the WebGL depth material; the edge-on fade is the opacity (main pass only).
 */
export function createLeafNodeMaterial(atlas: THREE.Texture, autumn: THREE.Vector4[], trans: number, U: VegUniforms): THREE.MeshStandardNodeMaterial {
  const mat = new THREE.MeshStandardNodeMaterial({
    color: 0xffffff, alphaTest: LEAF_ALPHA_TEST, side: THREE.DoubleSide, roughness: 0.78, metalness: 0, alphaToCoverage: false,
  });
  mat.shadowSide = THREE.DoubleSide;
  const vTint = attribute('aLeafTint', 'float');
  const vOcc = attribute('aOcc', 'float');
  mat.positionNode = windPosition(U, 1.0, () => vTint);
  instanceNormals(mat);
  const uSeason = shared(U.uSeason);
  const uAutumn = uniformArray(autumn, 'vec4').setName('uAutumn');
  const vMapUv = uv();

  mat.colorNode = leafAtlas(atlas);
  mat.opacityNode = leafEdgeFade();
  afterDiffuse(mat, () => {
    const cellI = floor(clamp(vMapUv, 0.0, 0.9999).mul(4.0));
    const ci = int(cellI.y).mul(4).add(int(cellI.x));
    const aut = uAutumn.element(ci).toVar();
    const c = diffuseColor.rgb.toVar();
    const tv = vTint.sub(0.5).toVar();
    c.mulAssign(add(1.0, tv.mul(0.4)));
    c.assign(mix(c, c.mul(vec3(1.12, 1.06, 0.7)), max(tv, 0.0).mul(0.5)));
    const lum = dot(c, vec3(0.3, 0.59, 0.11));
    const turn = clamp(uSeason.mul(1.6).sub(vTint.mul(0.6)), 0.0, 1.0).mul(aut.a);
    c.assign(mix(c, aut.rgb.mul(lum.mul(3.2).add(0.015)), turn));
    c.mulAssign(sub(1.0, vOcc.mul(0.62)));
    diffuseColor.assign(vec4(c, diffuseColor.a));
  });
  // Crown (spherical) normals on both faces: not flipped on the back side.
  mat.normalNode = normalViewGeometry;
  mat.setupLightingModel = () => new VegLightingModel(vOcc, float(trans), true);
  return mat;
}

// ---------------------------------------------------------------------------------------------
// Far hulls
// ---------------------------------------------------------------------------------------------

const vhash = Fn(([p0]) => {
  const p = fract(p0.mul(0.3183099).add(0.1)).mul(17.0).toVar();
  return fract(p.x.mul(p.y).mul(p.z).mul(p.x.add(p.y).add(p.z)));
}, { p: 'vec3', return: 'float' });

const vnoise3 = Fn(([x]) => {
  const i = floor(x).toVar();
  const f0 = fract(x);
  const f = f0.mul(f0).mul(sub(3.0, mul(2.0, f0))).toVar();
  return mix(
    mix(mix(vhash(i), vhash(i.add(vec3(1, 0, 0))), f.x), mix(vhash(i.add(vec3(0, 1, 0))), vhash(i.add(vec3(1, 1, 0))), f.x), f.y),
    mix(mix(vhash(i.add(vec3(0, 0, 1))), vhash(i.add(vec3(1, 0, 1))), f.x), mix(vhash(i.add(vec3(0, 1, 1))), vhash(i.add(vec3(1, 1, 1))), f.x), f.y),
    f.z,
  );
}, { x: 'vec3', return: 'float' });

/** Over this distance (m) a far hull's trunk darkens into the wood's shade (hulls start a few tens of metres out). */
const FAR_SHADE = [55, 130] as const;

export function createFarTreeNodeMaterial(U: VegUniforms): THREE.MeshStandardNodeMaterial {
  const mat = new THREE.MeshStandardNodeMaterial({ vertexColors: true, roughness: 0.9, metalness: 0 });
  mat.positionNode = windPosition(U, 0.0, null);
  instanceNormals(mat);
  const uSeason = shared(U.uSeason);
  const vAutumn = attribute('aAutumn', 'vec3');
  const vKind = uv();

  // Foliage clumps: the hull's normal bent by noise (two octaves, about 1 m and 0.4 m lumps), so a crown
  // catches the light in lumps instead of shading as one smooth ball.
  mat.setupNormal = function (builder) {
    const I = instanceCols(builder);
    const p = varying(I ? positionGeometry.add(instanceAt(U, I).mul(0.37)) : positionGeometry, 'vHullPos');
    const lump = (q, f) => vec3(vnoise3(q.mul(f)), vnoise3(q.mul(f).add(17.3)), vnoise3(q.mul(f).add(41.7))).sub(0.5);
    const bend = lump(p, 0.9).mul(1.5).add(lump(p, 2.4).mul(0.7));
    return normalize(normalViewGeometry.add(bend.mul(vKind.x.greaterThan(0.25).select(1.0, 0.0))));
  };

  afterDiffuse(mat, (builder) => {
    // vObjPos = position (+ instance origin * 0.37)
    const I = instanceCols(builder);
    const vObjPos = varying(I ? positionGeometry.add(instanceAt(U, I).mul(0.37)) : positionGeometry, 'vObjPos');
    // Each tree a little lighter or darker, greener or yellower (from its position).
    const tint = I ? vhash(floor(instanceAt(U, I).mul(0.5))) : float(0.5);
    const nV = normalViewGeometry.toVar();
    const nz = vnoise3(vObjPos.mul(2.2)).mul(0.6).add(vnoise3(vObjPos.mul(5.1)).mul(0.4)).toVar();
    If(vKind.x.greaterThan(0.75), () => {
      const edge = sub(1.0, abs(dot(nV, normalize(positionView.negate()))));
      If(edge.mul(edge).mul(1.25).greaterThan(nz.add(0.12)), () => { Discard(); });
    });
    // Trunks and limbs go into the wood's shade with distance: seen from outside, a wood is dark under its
    // crowns, and lit far trunks read as a row of bare posts.
    If(vKind.x.lessThan(0.25), () => {
      diffuseColor.assign(vec4(diffuseColor.rgb.mul(mix(1.0, 0.25, smoothstep(FAR_SHADE[0], FAR_SHADE[1], length(positionView)))), diffuseColor.a));
    });
    If(vKind.x.greaterThan(0.25), () => {
      const c = diffuseColor.rgb.mul(add(0.62, nz.mul(0.5))).mul(vec3(add(0.84, tint.mul(0.3)), add(0.9, tint.mul(0.18)), 0.92)).toVar();
      c.assign(mix(c, vAutumn.mul(add(0.78, nz.mul(0.45))), clamp(uSeason.mul(1.4).sub(nz.mul(0.4)), 0.0, 1.0).mul(vKind.y)));
      diffuseColor.assign(vec4(c, diffuseColor.a));
    });
  });
  return mat;
}

// ---------------------------------------------------------------------------------------------
// Countryside canopy clumps
// ---------------------------------------------------------------------------------------------

/** Clump material: instance colour, darker towards the base of the crown. */
export function createClumpNodeMaterial(): THREE.MeshStandardNodeMaterial {
  const mat = new THREE.MeshStandardNodeMaterial({ color: 0xffffff, roughness: 0.95, metalness: 0 });
  geometryInstancing(mat);
  const vClumpY = positionGeometry.y;
  afterDiffuse(mat, () => {
    diffuseColor.assign(vec4(diffuseColor.rgb.mul(mix(0.5, 1.1, smoothstep(0.2, 1.0, vClumpY))), diffuseColor.a));
  });
  return mat;
}

// ---------------------------------------------------------------------------------------------
// Ready-made materials over the procedural textures
// ---------------------------------------------------------------------------------------------

/** Bark for every tree model's `wood`. */
export function createBarkMaterial(U: VegUniforms): THREE.MeshStandardNodeMaterial {
  const t = vegetationTextures();
  return createBarkNodeMaterial(t.bark, t.barkNormal, BARK_STRIPS, U);
}

/** Leaves for a model's `leaves` (conifers let less light through). */
export function createLeafMaterial(U: VegUniforms, conifer = false): THREE.MeshStandardNodeMaterial {
  const autumn = AUTUMN.map((a) => new THREE.Vector4(srgbToLinear(a[0]), srgbToLinear(a[1]), srgbToLinear(a[2]), a[3]));
  return createLeafNodeMaterial(vegetationTextures().leaves, autumn, conifer ? 0.35 : 0.85, U);
}

/**
 * Leaves in two passes, so each leaf pixel is lit once instead of once per card on top of each other:
 * `depth` (draw it first: renderOrder lower) writes only the cut-out cards' depth with a cheap shader, and
 * `color` (the leaf material, made to test against that depth and not write it) shades only what is in
 * front. `color` keeps its alpha test (where a card is see-through the depth behind it would let it pass),
 * which costs nothing extra: with no depth write the GPU still rejects hidden pixels before shading.
 * The depth pass sits a hair further back (depth bias, `reversedDepth`: the renderer's reversedDepthBuffer),
 * so its depth and the color pass's never miss each other by rounding. Shadows: cast them with `color`
 * (as before), not with `depth`.
 */
export function createLeafPasses(U: VegUniforms, conifer: boolean, reversedDepth: boolean): { depth: THREE.MeshBasicNodeMaterial; color: THREE.MeshStandardNodeMaterial } {
  const color = createLeafMaterial(U, conifer);
  color.depthWrite = false;
  color.name = 'leaves (after depth)';
  const depth = new THREE.MeshBasicNodeMaterial({ alphaTest: LEAF_ALPHA_TEST, side: THREE.DoubleSide, colorWrite: false, fog: false });
  depth.name = 'leaf depth';
  depth.positionNode = windPosition(U, 1.0, () => attribute('aLeafTint', 'float'));
  depth.colorNode = leafAtlas(vegetationTextures().leaves);
  depth.opacityNode = leafEdgeFade();
  depth.polygonOffset = true;
  depth.polygonOffsetFactor = 0;
  depth.polygonOffsetUnits = reversedDepth ? -4 : 4;
  return { depth, color };
}

/** The far canopy hulls (a model's `far`). */
export function createFarTreeMaterial(U: VegUniforms): THREE.MeshStandardNodeMaterial {
  return createFarTreeNodeMaterial(U);
}

export * from './woods';
