# @futuremagic/ragdoll

Physics-driven bodies for people: struck, they stagger and catch themselves; thrown, they fall and shield their head;
dead, they go limp. Engine-neutral and pure (no three.js in `.`), deterministic for the same inputs.

## Layers

| Module | What |
| --- | --- |
| `world.ts` | `World`: capsule bodies, joints and pins in flat `Float32Array`s (the GPU's layout). Joints carry swing-twist limits, a motor (a soft angular constraint towards a target relative turn) and damping. Joints are graph-coloured so no two in a colour share a body. |
| `cpu.ts` | `stepCpu(world, dt)` / `cpuSolver()`: XPBD (Müller et al. 2020, *Detailed Rigid Body Simulation with Extended Position Based Dynamics*) with small steps (one iteration each, at most 1/720 s): integrate, joints colour by colour, pins and ground (capsule against the ground's plane under it, static and dynamic friction), velocities, joint damping. |
| `gpu.ts` | `gpuSolver(device)`: the same passes as WGSL compute, one dispatch per colour; `step`, `read`, `destroy`. Same arithmetic, so it agrees with the CPU to float rounding (`npm run test:gpu:ragdoll`). |
| `human.ts` | `humanTemplate(bind)`: 14 capsules (pelvis, belly, chest, head, arms, thighs, calves, feet on their soles) and 13 joints with human ranges and strengths, built from a skeleton's bind pose with Unreal mannequin bone names (as Actors' people have). `humanWorld` makes the `World`. |
| `reflex.ts` | `Ragdoll`: the nervous system. Modes `still` (the animation's; no physics), `reel` (struck: the body's balance as a linear inverted pendulum, catch steps where the capture point says, back steps into the stance, legs by two-bone reach), `settle` (handing back to the animation), `fall` (legs give, arms to the guard by the head, the neck tucked; loose if dead), `down` (lying, asleep when still), `rise` (back to the animation over a get-up clip). |
| `three.ts` | `BodyOnSkeleton`: reads a three.js `SkinnedMesh`'s bones as the animation, writes the body back blended by `weight`. Runs in a frame's space less an anchor near the person (floating origin). |

## Use

```ts
import { BodyOnSkeleton } from '@futuremagic/ragdoll/three';
const body = new BodyOnSkeleton(mesh, worldRoot);    // once, from the bind pose
// each frame, after the mixer posed the bones:
body.pose(dt); body.update(dt, (x, z) => groundY(x, z)); body.write();
// a blow: segment, impulse (N·s, world), where it landed
body.body.hit(SEG.chest, [0, 0, -45], point);
body.body.hit(SEG.chest, impulse, point, { keepFeet: true }); // reels but cannot fall (the game says they stand)
body.body.fall(dead);   // goes down (guarding the head unless dead)
body.body.rise(1.2);    // back to the animation over 1.2 s (play a get-up clip)
body.body.takeDrift();  // how far the steps carried them; move the person by it once caught
```

Clips must pose every bone afresh each frame (a mixer does), or the body's last pose is read back as the animation; where a mixer may skip frames (far detail levels), call `unwrite()` before it runs.

Costs: about 0.3 ms per reeling person on the CPU; `still` and asleep bodies cost nothing.
