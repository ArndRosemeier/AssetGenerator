# @futuremagic/motion

Motion matching for game bodies, after Daniel Holden's open motion matching code and articles (Ubisoft La Forge,
theorangeduck.com, MIT): no state machine and no blend trees. A body plays a database of motion capture and, every
tenth of a second, looks for the frame that best fits its pose and where it means to be over the next second, jumps
there and inertializes the jump away. Starts, stops, pivots and turns come out of the data, feet and travel agree
because the travel comes from the data, and planted feet are held where they came down. Pure TypeScript over flat
typed arrays: no three.js, no DOM, runs in workers and tests. Built new for Adventron's people (its plan, A14 and
phase 2's body), to be reused by any game.

## The parts

| Part | What it does | After |
| --- | --- | --- |
| Skeleton and poses (`skeleton.ts`) | Bone-local rotations and the hips' position, the shape of Actors' `FittedSkeleton` and `Pose`; forward kinematics; left/right bone pairs by name | |
| Clips (`clip.ts`) | Poses at a frame rate with their root motion; resampling (loops across their seam); mirror images (each bone's change from bind reflected and handed to its opposite, whatever the bones' rolls) | |
| Database (`database.ts`) | Every clip and its mirror at one rate (60 fps), each pose relative to the body's place on the ground (hips over the floor, facing where the hips face, both smoothed); angular and root velocities; the place's own travel and turn; foot contacts; normalized features | Holden's `generate_database.py` |
| Features (`features.ts`) | What the search compares: feet positions and velocities, hip velocity, the place a third, two thirds and one second ahead and its facing then; each term normalized as a group and weighted | Holden's 27 features |
| Search (`search.ts`) | The nearest frame, exact: bounding boxes over runs of 16 and 64 frames skip only frames that cannot win, so it returns what a full scan returns (tested); tags to require or leave out frames; frames near the playing one and at the ends of clips left out | Holden's AABB acceleration |
| Inertialization (`inertialize.ts`) | At a jump the old pose's difference and momentum become offsets that fade on critically damped springs: the new motion plays at once, nothing blends | Bollo (GDC 2018), Holden's spring form |
| Mover (`mover.ts`) | A place on the ground moved by springs towards a wanted velocity and facing, predicting its next second in closed form; `arriveGoal` walks to a spot and stops on it within a centimetre | Holden's "Spring-It-On" controller |
| Matcher (`matcher.ts`) | One body: searches every 0.1 s, at once when its wanted future changes sharply or its clip ends, plays on with root motion, and is pulled towards where the game holds it no faster than half its own speed (a body at rest does not glide) and never more than 0.3 m off | Holden's demo loop |
| Foot locking (`footlock.ts`) | Planted feet held where they came down (the heel may still lift), let go smoothly when the data lifts them, standing on uneven ground at their height in the data; hips come down smoothly where a leg would not reach; analytic two-bone reach, the foot keeping its own turn | Holden's contact handling and "Simple Two Joint IK" |

## Use

```ts
import {
  MotionMatcher, FootLock, bipedSchema, buildDatabase, cpuSearch, createMover, makeSkeleton, moverGoal, stepMover,
} from '@futuremagic/motion';

const skeleton = makeSkeleton({ names, parents, offsets, rotations, root: 'pelvis' });
const db = buildDatabase(skeleton, clips, {
  schema: bipedSchema(['foot_l', 'foot_r'], 'pelvis'),
  feet: ['foot_l', 'foot_r'], toes: ['ball_l', 'ball_r'],
});
const search = cpuSearch(db);                       // one per database, shared by every body
const body = new MotionMatcher(db, search);
const feet = new FootLock(skeleton, [
  { hip: 'thigh_l', knee: 'calf_l', foot: 'foot_l' },
  { hip: 'thigh_r', knee: 'calf_r', foot: 'foot_r' },
], { ground: (x, z) => land.height(x, z) });
const mover = createMover(x, z, yaw);
body.place(x, z, yaw);

// Every frame:
const goal = { vx, vz, yaw: facing };               // what the player's stick or the NPC's steering wants
stepMover(mover, goal, dt);
body.update(dt, moverGoal(mover, goal));
feet.apply(body.pose, { x: body.x, y: land.height(body.x, body.z), z: body.z, yaw: body.yaw }, [body.planted(0), body.planted(1)], dt);
// Draw: the character at (body.x, y, body.z) turned by body.yaw, its bones from body.pose.rotations and body.pose.root.
```

An NPC whose world simulation already walks it along a path does not need the mover: give the matcher its own
future (`future(t, out)` returns where the simulation will have it after t seconds, `t = 0` being where it is now).
`arriveGoal(mover, x, z, speed)` brings a body to a stop on a spot (the anvil, a chair, a place in a circle of people).

Tags on clips (`tired`, `carrying`, `run`...) let a body require or leave out frames:
`moverGoal(mover, goal, {}, { exclude: tagMask(db, ['run']) })`.

### Clips from Actors

The database takes poses on the game's fitted skeleton, which is exactly what Actors' `Retargeter` gives, so any Actors
clip works as it is (`ClipDef` unchanged):

```ts
import { Retargeter, createPose } from '@actors/core';
import { clipFromPoses, makeSkeleton } from '@futuremagic/motion';

const skeleton = makeSkeleton({ names: fitted.names, parents: fitted.parents, offsets: fitted.localPositions, rotations: fitted.localRotations, root: def.rootBone });
const rt = new Retargeter(fitted, { def, data });   // keep the root motion: no inPlace
const poses = [];
for (let f = 0; f < def.frameCount; f++) {
  const p = rt.sampleInto(f / def.fps, createPose(fitted.names.length));
  poses.push({ rotations: p.rotations, root: p.root });
}
const clip = clipFromPoses(def.name, def.fps, poses, { loop: def.loop });
```

What makes a clip useful here: its root motion kept (travel and turning; an in-place loop says nothing about where a
body goes), whole starts and stops (a little standing before and after), long unbroken takes rather than short trimmed
ones, 30 fps or more, and left/right bone names, since every clip is mirrored. A loop must not repeat its first frame
at its end.

## CPU and GPU

The CPU search is exact and authoritative. Everything a GPU backend needs is already flat (`db.features`, `size`
numbers per frame; the bounding boxes; tag bits), and `PoseSearch.findMany(queries)` takes every body that searches in
a frame at once, the batch a compute pass would take. A GPU backend must return what `find` returns (the test against a
full scan is the template). It pays only with many bodies on big databases; until then the CPU is the better place.

## What to expect

Node 22, one core: the test database (8 synthetic clips and their mirrors, 3 000 frames) builds in about 70 ms; a
body's update with foot locking takes about 26 µs, a search about 4 µs. Ten minutes of motion (39 000 frames) builds in
about 0.35 s; an update then takes about 44 µs and a search about 39 µs, so 50 bodies cost about 2 ms a frame.

## Tests

`test/rig.ts` makes a small biped and synthetic "motion capture": a planned path of the body's place, hips over it,
feet stepping on a gait clock and planted exactly where they land, legs solved with the package's own reach. With it
the tests measure: the pruned search equals a full scan on 400 seeded queries; a body stands, walks at its speed,
walks off from a stand and stops on its spot, turns on the spot with the turn clips; no joint snaps whatever the wishes
do (and the same run without inertialization does, so the test can see it); the same wishes give the same body bit for
bit; tags keep frames out; locked feet move less than 0.1 mm a frame while the body drifts under them; feet on a slope
sit exactly as high above it as on flat ground.

Not here yet: gaze, hands on props, conversation circles and the physics-driven body (the plan's later steps).
