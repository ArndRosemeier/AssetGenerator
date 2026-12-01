/**
 * The GPU solver: `./cpu`'s steps as WebGPU compute passes, the same substeps in the same order (integrate; each
 * colour of joints, one thread a joint; each body's pins and ground, one thread a body; velocities), so it agrees
 * with the CPU to float rounding (`npm run test:gpu:ragdoll` checks it in Chromium). All substeps of a step go in
 * one command buffer; the state stays on the GPU between steps and is read back when asked (`read`).
 *
 * Meant for many bodies (crowds of the fallen, cloth): the CPU solver stays the one the game trusts.
 */
import { GRAVITY, GROUND, JOINT, PIN, PROPS, STATE, STATIC_FRICTION, DYNAMIC_FRICTION, World, substepsFor } from './world';
import { MAX_SPEED, MAX_SPIN } from './cpu';

const WG = 64;

const COMMON = /* wgsl */ `
struct U { h: f32, n: u32, first: u32, pad: u32 }
@group(0) @binding(0) var<uniform> u: U;
@group(0) @binding(1) var<storage, read_write> s: array<f32>;
@group(0) @binding(2) var<storage, read> props: array<f32>;
@group(0) @binding(3) var<storage, read> pins: array<f32>;
@group(0) @binding(4) var<storage, read> ground: array<f32>;
@group(0) @binding(5) var<storage, read> joint: array<f32>;
@group(0) @binding(6) var<storage, read> pair: array<i32>;
@group(0) @binding(7) var<storage, read> order: array<i32>;
const STATE = ${STATE}u; const PROPS = ${PROPS}u; const PIN = ${PIN}u; const GROUND = ${GROUND}u; const JOINT = ${JOINT}u;

fn rot(q: vec4<f32>, v: vec3<f32>) -> vec3<f32> {
  let t = 2.0 * cross(q.xyz, v);
  return v + q.w * t + cross(q.xyz, t);
}
fn conj(q: vec4<f32>) -> vec4<f32> { return vec4<f32>(-q.xyz, q.w); }
fn mul(a: vec4<f32>, b: vec4<f32>) -> vec4<f32> {
  return vec4<f32>(a.w * b.xyz + b.w * a.xyz + cross(a.xyz, b.xyz), a.w * b.w - dot(a.xyz, b.xyz));
}
fn nrm(q: vec4<f32>) -> vec4<f32> { let l = length(q); if (l == 0.0) { return vec4<f32>(0.0, 0.0, 0.0, 1.0); } return q / l; }
fn rotVec(q0: vec4<f32>) -> vec3<f32> {
  var q = q0; if (q.w < 0.0) { q = -q; }
  let l = length(q.xyz);
  if (l < 1e-9) { return 2.0 * q.xyz; }
  return q.xyz * (2.0 * atan2(l, q.w) / l);
}
fn fromVec(v: vec3<f32>) -> vec4<f32> {
  let a = length(v);
  if (a < 1e-9) { return vec4<f32>(v * 0.5, 1.0); }
  return vec4<f32>(v * (sin(a * 0.5) / a), cos(a * 0.5));
}
fn X(i: u32) -> vec3<f32> { let o = i * STATE; return vec3<f32>(s[o], s[o + 1u], s[o + 2u]); }
fn Q(i: u32) -> vec4<f32> { let o = i * STATE + 3u; return vec4<f32>(s[o], s[o + 1u], s[o + 2u], s[o + 3u]); }
fn setX(i: u32, x: vec3<f32>) { let o = i * STATE; s[o] = x.x; s[o + 1u] = x.y; s[o + 2u] = x.z; }
fn setQ(i: u32, q: vec4<f32>) { let o = i * STATE + 3u; s[o] = q.x; s[o + 1u] = q.y; s[o + 2u] = q.z; s[o + 3u] = q.w; }
fn invM(i: u32) -> f32 { return props[i * PROPS]; }
fn invI(i: u32, q: vec4<f32>, v: vec3<f32>) -> vec3<f32> {
  let p = i * PROPS + 1u;
  let l = rot(conj(q), v);
  return rot(q, l * vec3<f32>(props[p], props[p + 1u], props[p + 2u]));
}
fn wPos(i: u32, q: vec4<f32>, r: vec3<f32>, n: vec3<f32>) -> f32 {
  let rn = cross(r, n);
  return invM(i) + dot(rn, invI(i, q, rn));
}
fn turnBy(i: u32, q: vec4<f32>, o: vec3<f32>) {
  let d = mul(vec4<f32>(o, 0.0), q);
  setQ(i, nrm(q + 0.5 * d));
}
fn pushPos(i: u32, p: vec3<f32>, r: vec3<f32>, sg: f32) {
  let im = invM(i);
  if (im == 0.0) { return; }
  let q = Q(i);
  setX(i, X(i) + sg * p * im);
  turnBy(i, q, sg * invI(i, q, cross(r, p)));
}
fn pushTurn(i: u32, n: vec3<f32>, lambda: f32) {
  if (invM(i) == 0.0) { return; }
  let q = Q(i);
  turnBy(i, q, invI(i, q, n * lambda));
}
`;

const INTEGRATE = COMMON + /* wgsl */ `
@compute @workgroup_size(${WG}) fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let i = g.x;
  if (i >= u.n) { return; }
  let o = i * STATE;
  for (var k = 0u; k < 3u; k++) { s[o + 13u + k] = s[o + k]; }
  for (var k = 0u; k < 4u; k++) { s[o + 16u + k] = s[o + 3u + k]; }
  if (invM(i) == 0.0) { return; }
  s[o + 8u] += ${GRAVITY} * u.h;
  let v = vec3<f32>(s[o + 7u], s[o + 8u], s[o + 9u]);
  let w = vec3<f32>(s[o + 10u], s[o + 11u], s[o + 12u]);
  setX(i, X(i) + u.h * v);
  turnBy(i, Q(i), w * u.h);
}`;

const JOINTS = COMMON + /* wgsl */ `
fn turnToward(a: u32, b: u32, fa: vec4<f32>, fb: vec4<f32>, goal: vec4<f32>, compliance: f32) {
  let qa = mul(Q(a), fa); let qb = mul(Q(b), fb);
  let err = rotVec(mul(mul(qa, goal), conj(qb)));
  let ang = length(err);
  if (ang < 1e-7) { return; }
  let n = err / ang;
  let wa = select(dot(n, invI(a, Q(a), n)), 0.0, invM(a) == 0.0);
  let wb = select(dot(n, invI(b, Q(b), n)), 0.0, invM(b) == 0.0);
  let denom = wa + wb + compliance / (u.h * u.h);
  if (denom < 1e-12) { return; }
  let lambda = ang / denom;
  pushTurn(a, n, -lambda);
  pushTurn(b, n, lambda);
}
fn v3(o: u32) -> vec3<f32> { return vec3<f32>(joint[o], joint[o + 1u], joint[o + 2u]); }
fn q4(o: u32) -> vec4<f32> { return vec4<f32>(joint[o], joint[o + 1u], joint[o + 2u], joint[o + 3u]); }
@compute @workgroup_size(${WG}) fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= u.n) { return; }
  let j = u32(order[u.first + g.x]);
  let o = j * JOINT;
  let a = u32(pair[j * 2u]); let b = u32(pair[j * 2u + 1u]);
  let fa = q4(o + 6u); let fb = q4(o + 10u);
  let mc = joint[o + 24u];
  if (mc >= 0.0) { turnToward(a, b, fa, fb, q4(o + 20u), mc); }
  let rel = mul(conj(mul(Q(a), fa)), mul(Q(b), fb));
  var tw = vec4<f32>(rel.x, 0.0, 0.0, rel.w);
  let tl = length(tw);
  if (tl < 1e-9) { tw = vec4<f32>(0.0, 0.0, 0.0, 1.0); } else { tw = tw / tl; }
  if (tw.w < 0.0) { tw = -tw; }
  let twist = 2.0 * atan2(tw.x, tw.w);
  let sv = rotVec(mul(rel, conj(tw)));
  let t2 = clamp(twist, joint[o + 14u], joint[o + 15u]);
  let sy = clamp(sv.y, joint[o + 16u], joint[o + 17u]);
  let sz = clamp(sv.z, joint[o + 18u], joint[o + 19u]);
  if (t2 != twist || sy != sv.y || sz != sv.z) {
    let goal = mul(fromVec(vec3<f32>(0.0, sy, sz)), vec4<f32>(sin(t2 * 0.5), 0.0, 0.0, cos(t2 * 0.5)));
    turnToward(a, b, fa, fb, goal, joint[o + 25u]);
  }
  let qa = Q(a); let qb = Q(b);
  let ra = rot(qa, v3(o)); let rb = rot(qb, v3(o + 3u));
  let d = X(b) + rb - X(a) - ra;
  let c = length(d);
  if (c < 1e-9) { return; }
  let n = d / c;
  let denom = wPos(a, qa, ra, n) + wPos(b, qb, rb, n);
  if (denom < 1e-12) { return; }
  let p = n * (c / denom);
  pushPos(a, p, ra, 1.0);
  pushPos(b, p, rb, -1.0);
}`;

const BODIES = COMMON + /* wgsl */ `
@compute @workgroup_size(${WG}) fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let i = g.x;
  if (i >= u.n || invM(i) == 0.0) { return; }
  let po = i * PIN;
  if (pins[po + 7u] >= 0.0) {
    let q = Q(i);
    let r = rot(q, vec3<f32>(pins[po + 9u], pins[po + 10u], pins[po + 11u]));
    let d = vec3<f32>(pins[po], pins[po + 1u], pins[po + 2u]) - X(i) - r;
    let c = length(d);
    if (c > 1e-9) {
      let n = d / c;
      let l = c / (wPos(i, q, r, n) + pins[po + 7u] / (u.h * u.h));
      pushPos(i, n * l, r, 1.0);
    }
  }
  if (pins[po + 8u] >= 0.0) {
    let q = Q(i);
    let err = rotVec(mul(vec4<f32>(pins[po + 3u], pins[po + 4u], pins[po + 5u], pins[po + 6u]), conj(q)));
    let ang = length(err);
    if (ang > 1e-7) {
      let n = err / ang;
      let l = ang / (dot(n, invI(i, q, n)) + pins[po + 8u] / (u.h * u.h));
      pushTurn(i, n, l);
    }
  }
  let go = i * GROUND;
  let gn = vec3<f32>(ground[go], ground[go + 1u], ground[go + 2u]);
  let gd = ground[go + 3u];
  let rad = props[i * PROPS + 4u]; let half = props[i * PROPS + 5u];
  for (var e = -1.0; e <= 1.0; e += 2.0) {
    let q = Q(i); let x = X(i);
    let end = rot(q, vec3<f32>(0.0, e * half, 0.0));
    let pen = rad - (dot(gn, x + end) - gd);
    if (pen <= 0.0) { continue; }
    let r = end - gn * rad;
    let l = pen / wPos(i, q, r, gn);
    pushPos(i, gn * l, r, 1.0);
    let o = i * STATE;
    let pq = vec4<f32>(s[o + 16u], s[o + 17u], s[o + 18u], s[o + 19u]);
    let pe = rot(pq, vec3<f32>(0.0, e * half, 0.0));
    let q2 = Q(i); let x2 = X(i);
    let r2 = rot(q2, vec3<f32>(0.0, e * half, 0.0)) - gn * rad;
    let moved = x2 + r2 - (vec3<f32>(s[o + 13u], s[o + 14u], s[o + 15u]) + pe - gn * rad);
    let t = moved - gn * dot(moved, gn);
    let tl = length(t);
    if (tl < 1e-9) { continue; }
    let back = select(min(tl, ${DYNAMIC_FRICTION} * pen), tl, tl < ${STATIC_FRICTION} * pen);
    let tn = -t / tl;
    let lt = back / wPos(i, q2, r2, tn);
    pushPos(i, tn * lt, r2, 1.0);
  }
}`;

const VELOCITIES = COMMON + /* wgsl */ `
@compute @workgroup_size(${WG}) fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  let i = g.x;
  if (i >= u.n) { return; }
  let o = i * STATE; let p = i * PROPS;
  if (invM(i) == 0.0) { for (var k = 0u; k < 6u; k++) { s[o + 7u + k] = 0.0; } return; }
  let ld = max(0.0, 1.0 - props[p + 6u] * u.h); let ad = max(0.0, 1.0 - props[p + 7u] * u.h);
  var v = (X(i) - vec3<f32>(s[o + 13u], s[o + 14u], s[o + 15u])) / u.h;
  let sp = length(v);
  v = v * (select(1.0, ${MAX_SPEED}.0 / sp, sp > ${MAX_SPEED}.0) * ld);
  let dq = mul(Q(i), conj(vec4<f32>(s[o + 16u], s[o + 17u], s[o + 18u], s[o + 19u])));
  let sg = select(1.0, -1.0, dq.w < 0.0);
  var w = 2.0 * dq.xyz * sg / u.h;
  let ss = length(w);
  w = w * (select(1.0, ${MAX_SPIN}.0 / ss, ss > ${MAX_SPIN}.0) * ad);
  s[o + 7u] = v.x; s[o + 8u] = v.y; s[o + 9u] = v.z;
  s[o + 10u] = w.x; s[o + 11u] = w.y; s[o + 12u] = w.z;
}`;

const DAMP = COMMON + /* wgsl */ `
@compute @workgroup_size(${WG}) fn main(@builtin(global_invocation_id) g: vec3<u32>) {
  if (g.x >= u.n) { return; }
  let j = u32(order[u.first + g.x]);
  let k = joint[j * JOINT + 26u];
  if (!(k > 0.0)) { return; }
  let a = u32(pair[j * 2u]); let b = u32(pair[j * 2u + 1u]);
  let oa = a * STATE + 10u; let ob = b * STATE + 10u;
  let rel = vec3<f32>(s[ob] - s[oa], s[ob + 1u] - s[oa + 1u], s[ob + 2u] - s[oa + 2u]);
  let m = length(rel);
  if (m < 1e-9) { return; }
  let n = rel / m;
  let fa = select(1.0, 0.0, invM(a) == 0.0); let fb = select(1.0, 0.0, invM(b) == 0.0);
  let ia = invI(a, Q(a), n); let ib = invI(b, Q(b), n);
  let denom = fa * dot(n, ia) + fb * dot(n, ib);
  if (denom < 1e-12) { return; }
  let l = m * min(1.0, k * u.h) / denom;
  for (var c = 0u; c < 3u; c++) { s[oa + c] += fa * ia[c] * l; s[ob + c] -= fb * ib[c] * l; }
}`;

export interface GpuSolver {
  /** Steps the world on the GPU (taking up its pins, ground and motors, and its state when set from outside). */
  step(world: World, dt: number): Promise<void>;
  /** Copies the GPU's state back into the world. */
  read(world: World): Promise<void>;
  destroy(): void;
}

export async function gpuSolver(device?: GPUDevice): Promise<GpuSolver> {
  if (!device) {
    const adapter = await navigator.gpu?.requestAdapter();
    if (!adapter) throw new Error('no WebGPU adapter');
    device = await adapter.requestDevice();
  }
  const dev = device;
  // One layout for every pass (each pass uses only some of the buffers; 'auto' would drop the others).
  const C = GPUShaderStage.COMPUTE;
  const bindLayout = dev.createBindGroupLayout({
    entries: [
      { binding: 0, visibility: C, buffer: { type: 'uniform' } },
      { binding: 1, visibility: C, buffer: { type: 'storage' } },
      ...[2, 3, 4, 5, 6, 7].map((binding) => ({ binding, visibility: C, buffer: { type: 'read-only-storage' as const } })),
    ],
  });
  const layout = dev.createPipelineLayout({ bindGroupLayouts: [bindLayout] });
  const pipe = (code: string) => dev.createComputePipeline({ layout, compute: { module: dev.createShaderModule({ code }), entryPoint: 'main' } });
  const pipes = { integrate: pipe(INTEGRATE), joints: pipe(JOINTS), bodies: pipe(BODIES), velocities: pipe(VELOCITIES), damp: pipe(DAMP) };
  type Bufs = { state: GPUBuffer; props: GPUBuffer; pins: GPUBuffer; ground: GPUBuffer; joint: GPUBuffer; pair: GPUBuffer; order: GPUBuffer; read: GPUBuffer; uniforms: GPUBuffer[]; groups: Map<GPUComputePipeline, GPUBindGroup[]> };
  let bufs: Bufs | null = null;
  let sized: { bodies: number; joints: number; colours: number; world: World | null } = { bodies: -1, joints: -1, colours: -1, world: null };
  const STORAGE = GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST | GPUBufferUsage.COPY_SRC;
  const buf = (bytes: number, usage = STORAGE) => dev.createBuffer({ size: Math.max(16, Math.ceil(bytes / 16) * 16), usage });

  function build(w: World): Bufs {
    bufs?.state.destroy();
    const colours = w.colourStart.length - 1;
    const b: Bufs = {
      state: buf(w.bodies * STATE * 4), props: buf(w.bodies * PROPS * 4), pins: buf(w.bodies * PIN * 4), ground: buf(w.bodies * GROUND * 4),
      joint: buf(w.joints * JOINT * 4), pair: buf(w.joints * 8), order: buf(w.joints * 4),
      read: buf(w.bodies * STATE * 4, GPUBufferUsage.MAP_READ | GPUBufferUsage.COPY_DST),
      // One block of uniforms for the bodies' passes, one for each colour of joints.
      uniforms: Array.from({ length: colours + 1 }, () => buf(16, GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST)),
      groups: new Map(),
    };
    for (const p of Object.values(pipes)) {
      b.groups.set(p, b.uniforms.map((ub) => dev.createBindGroup({
        layout: bindLayout,
        entries: [ub, b.state, b.props, b.pins, b.ground, b.joint, b.pair, b.order].map((buffer, binding) => ({ binding, resource: { buffer } })),
      })));
    }
    dev.queue.writeBuffer(b.pair, 0, w.pair.buffer, w.pair.byteOffset, w.joints * 8);
    dev.queue.writeBuffer(b.order, 0, w.order.buffer, w.order.byteOffset, w.joints * 4);
    sized = { bodies: w.bodies, joints: w.joints, colours, world: w };
    return b;
  }

  const groups = (count: number) => Math.max(1, Math.ceil(count / WG));

  return {
    async step(w, dt) {
      if (dt <= 0) return;
      w.colour();
      let fresh = false;
      if (!bufs || sized.world !== w || sized.bodies !== w.bodies || sized.joints !== w.joints || sized.colours !== w.colourStart.length - 1) { bufs = build(w); fresh = true; }
      const b = bufs;
      const n = substepsFor(dt), h = dt / n;
      const q = dev.queue;
      if (fresh || w.stateChanged) q.writeBuffer(b.state, 0, w.state.buffer, w.state.byteOffset, w.bodies * STATE * 4);
      q.writeBuffer(b.props, 0, w.props.buffer, w.props.byteOffset, w.bodies * PROPS * 4);
      q.writeBuffer(b.pins, 0, w.pins.buffer, w.pins.byteOffset, w.bodies * PIN * 4);
      q.writeBuffer(b.ground, 0, w.ground.buffer, w.ground.byteOffset, w.bodies * GROUND * 4);
      q.writeBuffer(b.joint, 0, w.joint.buffer, w.joint.byteOffset, w.joints * JOINT * 4);
      const colours = w.colourStart.length - 1;
      const u = new ArrayBuffer(16), uf = new Float32Array(u), ui = new Uint32Array(u);
      uf[0] = h; ui[1] = w.bodies; ui[2] = 0;
      q.writeBuffer(b.uniforms[0], 0, u);
      for (let c = 0; c < colours; c++) {
        uf[0] = h; ui[1] = w.colourStart[c + 1] - w.colourStart[c]; ui[2] = w.colourStart[c];
        q.writeBuffer(b.uniforms[c + 1], 0, u);
      }
      const enc = dev.createCommandEncoder();
      const pass = enc.beginComputePass();
      const run = (p: GPUComputePipeline, slot: number, count: number) => { pass.setPipeline(p); pass.setBindGroup(0, b.groups.get(p)![slot]); pass.dispatchWorkgroups(groups(count)); };
      for (let k = 0; k < n; k++) {
        run(pipes.integrate, 0, w.bodies);
        for (let c = 0; c < colours; c++) run(pipes.joints, c + 1, w.colourStart[c + 1] - w.colourStart[c]);
        run(pipes.bodies, 0, w.bodies);
        run(pipes.velocities, 0, w.bodies);
        for (let c = 0; c < colours; c++) run(pipes.damp, c + 1, w.colourStart[c + 1] - w.colourStart[c]);
      }
      pass.end();
      q.submit([enc.finish()]);
      w.stateChanged = false;
    },
    async read(w) {
      if (!bufs) return;
      const enc = dev.createCommandEncoder();
      enc.copyBufferToBuffer(bufs.state, 0, bufs.read, 0, w.bodies * STATE * 4);
      dev.queue.submit([enc.finish()]);
      await bufs.read.mapAsync(GPUMapMode.READ);
      w.state.set(new Float32Array(bufs.read.getMappedRange(), 0, w.bodies * STATE));
      bufs.read.unmap();
    },
    destroy() {
      if (!bufs) return;
      for (const x of [bufs.state, bufs.props, bufs.pins, bufs.ground, bufs.joint, bufs.pair, bufs.order, bufs.read, ...bufs.uniforms]) x.destroy();
      bufs = null;
    },
  };
}
