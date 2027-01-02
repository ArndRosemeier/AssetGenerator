# Working in this repo (for coding agents)

This repo builds engine-agnostic 3D assets (.glb) from JSON specs, with Blender running
headless underneath. You never open Blender and never write `bpy` in a generator.

**Read first:** [`docs/AGENT_GUIDE.md`](docs/AGENT_GUIDE.md) (process, commands, QA gates,
known pitfalls), then [`docs/ASSETKIT.md`](docs/ASSETKIT.md) (the kit: shapes, rigs and
animation, materials, the inspection sheet).

## The loop

1. An asset is a spec: `assets/specs/<id>.json`. Change the **spec** first; change a
   generator only when no parameter can express what you need.
2. `python tools/ag.py look <id>`: the inspection sheet `assets/out/look/<id>.png` in seconds,
   without Blender (kit generators). **Open the PNG and look at it**, and read the report: one
   line of size, triangles, parts and watertightness, then a `flag:` line for each problem
   (floating parts, holes, inside-out faces, tipping, z-fighting, a pattern layer that does not
   show, skin tears and sinking per clip; rigs also draw `<id>_rig.png`). No flags means clean.
   `look <id> --json` gives everything, flags or not: bounds, every part, how much each pattern
   layer covers, each clip's length and the balance. Assets that fit together (tiles):
   `look kit:<name>` measures every joint.
3. `python tools/ag.py generate <id>`: build in Blender, QA gates, export, previews. Exit 0 is
   green. Blender as a Python module: set `BLENDER_PYTHON` (see README).
4. Merge once `npm run typecheck` passes with main merged in, then run `python tools/check.py` (the
   fast suites, kit and packages) on main: tests run here, not on GitHub. Commit specs and code, never `assets/out/`.

## What exists, and where to start

| You want | Write | Reference |
| --- | --- | --- |
| Rocks, stumps, creatures, any organic form | an `organic.sculpt` spec: a JSON tree of shapes | "Sculpting organic forms" in ASSETKIT.md, `assets/specs/sculpt_*.json`, `creature_*.json` |
| It moves | a `rig` in that spec: bones, skin, clips (gait, limps, turns, keys) | "Rigging and animating a sculpt", `creature_gloom_crawler.json` (six legs), `creature_crypt_husk.json` (biped, limp) |
| Lanterns, chests, tools, furniture, pierced doors: turned, cut, holed and stacked parts | a `prop.assembly` spec: exact pieces, `boolean`/`cut` CSG, holed `extrude`, `on`/`align` placement, repeated and mirrored; `tools/props/dungeon.py` writes the dungeon set (cell door, portcullis, grate, grille, strongbox, altar, reliquary) | "Hard-surface props in JSON", `prop_crypt_lantern.json`, `prop_arched_iron_door.json`, `prop_dungeon_cell_door.json` |
| Bark, rust, moss, chitin, worn edges, dirt, glass, grooves and bumps | a `pattern` (or `alpha`; `relief` for a normal map) on the spec's material | "Materials", `sculpt_tree_stump.json`, `prop_crypt_lantern.json` |
| Weapons, tools, shields, instruments: things a hand holds | `blade` and `loft` pieces in a `prop.assembly` spec, and `marks` (`grip`, `grip2`, `tip`, `sheath`, `mouth`) that become .glb nodes; `tools/weapons/kit.py` writes the weapon set, `instruments.py` the bards' instruments | "Held items: grips and marks", `weapon_short_sword_t1.json` |
| Wheels, doors, cranks; cloth, banners, sails | a `rig` in a `prop.assembly` spec: pieces tied to a `bone` (rigid) or `bones` (bending); `spin`, `wave` | "Moving parts", `prop_mill_waterwheel.json`, `prop_hanging_banner.json` |
| Bigger, smaller, heavier, other-coloured versions of a rigged fal creature (red spiders, gnoll clans) | `python tools/ag.py variant <base> --seed N`, `--recolour` with ranges from `ag.py palette <base>` (a spec with `params.base` and `mutate`); `ag.py catalogue` after | "Generated source meshes" in ASSETKIT.md, `creature_cavern_rat_giant.json` |
| A close-up version and distant ones | a high `max_triangles` and `textures`, and `lods` levels in the spec | "LODs and close-ups", `sculpt_clay_urn.json`, `sculpt_cave_toad.json` |
| Trunks, roots, branches, tails; urns, bottles, barrels | `sweep` and `loft` in an `organic.sculpt` shape; `layer` for moss or a crust | "Sculpting organic forms", `sculpt_driftwood_log.json`, `sculpt_clay_urn.json` |
| A form from a picture (an AI image-to-3D model): monsters too fiddly to sculpt | `tools/fal3d.py` makes `assets/sources/<id>/mesh.glb`; a `mesh.source` spec scales, rigs and animates it | "Generated source meshes" in ASSETKIT.md, `creature_murkwatcher.json` |
| A large hero animal for close-ups, made from code alone: single scales, folds, a horse's skeleton moved onto it, planted feet | `tools/beasts` (the crestback, a 9 m plant eater: six coats, eleven clips, three levels of detail); needs numba, scipy and friends, not Blender's generators | [`tools/beasts/README.md`](tools/beasts/README.md) |
| Clothes, uniforms and space suits, with folds from a cloth simulation, for the people of Actors | `tools/tailor`: a garment is a row in `wardrobe.py`; same extra packages as `tools/beasts` | [`tools/tailor/README.md`](tools/tailor/README.md) |
| Ship's boats: clinker hulls from their lines | a `prop.boat` spec: hull curves, strakes, thwarts; oars as pieces | "Ship's boats", `prop_boat_cutter.json` |
| Cups, bowls, lamps, tools and other small things in 20 styles, for a game that colours them itself | a `prop.homeware` spec (thing, shape, line); a new thing is a function in `assetkit/homeware.py`; `tools/props/homeware.py` writes them all | "Household things in many styles", `homeware_jug_hexagon_stepped.json` |
| Tables, benches, seats, beds, lockers, chests, planters, stoves, market stalls, shrines, machines, shelves, basins, instruments, perches, leaning boards and holding posts in the same 20 styles, for a game that stretches and colours them | a `prop.furnishing` spec (thing, bearing, shape, line); `assetkit/furnishing.py`; `tools/props/furnishing.py` writes them all | "Furniture in many styles", `furnishing_table_frame_hexagon_stepped.json` |
| Fruit, vegetables and roots in crates, baskets and bowls, a market stall and its wares | a `prop.goods` spec (kind, holder, size, count); `assetkit/goods.py`, `assetkit/heap.py`; `tools/props/market.py` writes the set | "Goods in crates, baskets and bowls", `market_plum_crate.json` |
| Gear of a hangar or a landing field, freight containers, a freight lighter, a truck, a tanker; the counter, seats, shelves and pots of a port and its shops; a founders' memorial of torn ship's hull | `prop.assembly` specs written by `tools/props/hangar.py`, `field_craft.py`, `port.py` and `founders.py`; skins laid on a hull by CSG: `skin` in `field_craft.py` | the docstrings there, `field_lighter.json` |
| Walls, floors, fences: tiles that fit together | `prop.assembly` with `settle: false`, patterns with a `period` (`bricks`), and a kit `assets/kits/<name>.json` | "Tiles that fit together", "Kits", `tile_brick_wall.json`, `brick_wall_run.json` |
| A verdict on how good it looks, from an agent that did not build it | a brief `assets/reviews/<id>.json` with a reference image (OpenRouter skill), then `ag.py review <id>` and two fresh subagents; `--snapshot`/`--against` for a blind before/after | [`docs/REVIEW.md`](docs/REVIEW.md), `assets/reviews/prop_crypt_lantern.json` |
| Fewer triangles where nobody looks | `ag.py cull <id>` measures the faces no view shows, with a proof picture (opt-in, changes nothing) | "Faces nobody can see" in [`docs/REVIEW.md`](docs/REVIEW.md) |

## Merging, and the check afterwards

- **Merge first, check afterwards** (Arnd, 2026-12-29). With main merged into the branch and
  `npm run typecheck` passing, merge. Then run `python tools/check.py` (the kit's fast suite, the
  packages' typecheck and fast tests) on the newest main. When main fails, whoever sees it fixes
  it or takes the change back, with another merge. Tests run where the work is done, not on
  GitHub; the `assetkit` and `packages` workflows run the same, but only by hand.
- **Never ask whether to merge** (Arnd, 2026-12-17). Merge to main yourself and never wait for a review. Going back to an
  earlier version is cheap, and he tries things out on main. A slow run in an agent's own cloud
  container that should finish within 30 minutes needs no OK either; ask first only for longer
  runs and for runs on his PCs.

- **A fast test finishes in 100 ms or less** (Arnd, 2026-12-11; this rule comes first). Every
  other test is slow: `@slow` in Python (`tests/suites.py`), the `SLOW` option in the
  TypeScript packages (`test(name, SLOW, fn)`, skipped unless `AG_SLOW=1`). `python
  tools/test.py` and `npm test` (`tools/fast-reporter.mjs`) time each test and fail any fast one
  over 100 ms. A test that is the first to build a shared fixture pays for it: if the fixture
  is slow, every test that needs it is slow. The limit keeps the tests from inflating: a really
  important test may stay over it for a good reason (Arnd, 2026-12-22), written in the line above
  it as `# Over budget: <reason>` (Python) or `// Over budget: <reason>` (TypeScript).
- **Test budget: 2 minutes.** Each fast suite finishes within 2 minutes (the time the tests
  run; installing doesn't count). `python tools/test.py` is the kit's fast suite and fails past
  it; `npm test` (packages) should stay well inside it. Never raise a
  limit to fit a test: make it faster or move it to the slow suite.
- **Slow suite:** `python tools/test.py --slow` and `AG_SLOW=1 npm test` run everything. On
  GitHub the `slow` workflow runs it and the Blender version matrix (about 30 minutes). It never
  starts on its own, and runs only when Arnd starts it or approves it (a bug hunt): ask him
  first, unless it runs in an agent's cloud within 30 minutes (see "Merge when the work is
  ready"). To start it once approved: "Run workflow", or `gh api -X POST
  repos/ArndRosemeier/AssetGenerator/actions/workflows/slow.yml/dispatches -f ref=<branch>`.

## Rules

- Generators listed in `KIT_GENERATORS` import `assetkit` and the standard library only.
  Blender-version differences live in `blender/backend/compat.py`, nowhere else.
- Same spec, same output: vary with `seed`, never with unseeded randomness.
- One home for the small maths of the TypeScript packages: easing, vectors, sRGB, hashes and seeded
  random numbers come from `@futuremagic/core` (`math.ts`, `rng.ts`). `npm run typecheck` fails on a
  second copy (`seams.json`, checked by `tools/check-seams.mjs`) and names what to use; add a line
  there when you centralize something else no type can guard. `stage` depends on no other package:
  there, and wherever a second place is right, write `// seam-ok: <why>`.
- Do not weaken a QA gate to get green; fix the spec or the generator.
- Read the report's flags before you look: they name what to fix and where (`skin tears ...
  at chest/upper_arm.L`, `cavities (layer 4) does not show`, `1 floating part`, `tips over`).
