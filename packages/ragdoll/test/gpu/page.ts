// In the browser: the GPU solver must step a world as the CPU one does: twelve people (each a body of fourteen
// capsules, joints with motors and limits), some with stiff motors, some with bent ones, some limp, all struck, some
// on sloping ground. One frame from the same state agrees to float rounding; over half a second the GPU stays within
// what a nudge of one part in ten million does to the CPU itself (stiff bodies thrown about are chaotic). Then times
// both on 64 people.
import { STATE, type World } from '../../src/index';
import { crowd } from './crowd';
import { stepCpu } from '../../src/cpu';
import { gpuSolver } from '../../src/gpu';

const log = (s: string) => { document.getElementById('out')!.textContent += s + '\n'; console.log(s); };
const DT = 1 / 60;

/** The largest difference in place or turn between two worlds' bodies. */
function gap(a: World, b: World): number {
  let e = 0;
  for (let i = 0; i < a.bodies; i++) for (let k = 0; k < 7; k++) e = Math.max(e, Math.abs(a.state[i * STATE + k] - b.state[i * STATE + k]));
  return e;
}

async function main() {
  const gpu = await gpuSolver();
  // One frame from the same state: the same to float rounding.
  const a1 = crowd(12), b1 = crowd(12);
  stepCpu(a1, DT); await gpu.step(b1, DT); await gpu.read(b1);
  const oneFrame = gap(a1, b1);
  // Thirty frames: bodies thrown about by stiff motors are chaotic (a nudge of one part in ten million on the CPU
  // grows to millimetres), so the GPU must stay within what such a nudge does to the CPU itself.
  const a = crowd(12), b = crowd(12), n = crowd(12);
  for (let i = 0; i < n.bodies * STATE; i++) n.state[i] = Math.fround(n.state[i] * (1 + 1e-7));
  for (let f = 0; f < 30; f++) { stepCpu(a, DT); stepCpu(n, DT); await gpu.step(b, DT); }
  await gpu.read(b);
  const gpuGap = gap(a, b), nudgeGap = gap(a, n);
  let moved = 0;
  const c0 = crowd(12);
  for (let i = 0; i < a.bodies; i++) moved = Math.max(moved, Math.hypot(a.state[i * STATE] - c0.state[i * STATE], a.state[i * STATE + 1] - c0.state[i * STATE + 1], a.state[i * STATE + 2] - c0.state[i * STATE + 2]));
  // Timing: 64 people, a frame each way.
  const big = crowd(64), big2 = crowd(64);
  const runs = Number(new URLSearchParams(location.search).get('runs') ?? 20);
  let t = performance.now();
  for (let r = 0; r < runs; r++) stepCpu(big, DT);
  const cpuMs = (performance.now() - t) / runs;
  await gpu.step(big2, DT); await gpu.read(big2);
  t = performance.now();
  for (let r = 0; r < runs; r++) await gpu.step(big2, DT);
  await gpu.read(big2);
  const gpuMs = (performance.now() - t) / runs;
  const res = { bodies: a.bodies, joints: a.joints, colours: a.colourStart.length - 1, oneFrame, gpuGap, nudgeGap, movedMetres: moved, match: oneFrame < 5e-4 && gpuGap < 3 * Math.max(nudgeGap, 2e-3) && moved > 0.2, cpuMsFor64: cpuMs, gpuMsFor64: gpuMs };
  log(JSON.stringify(res, null, 2));
  (window as any).__result = res;
}
main().catch((e) => { log('ERROR ' + (e?.stack ?? e)); (window as any).__result = { error: String(e) }; });
