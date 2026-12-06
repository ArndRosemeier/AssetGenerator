# Agent guide: Blender Asset Lab

How to generate 3D assets in this repo, and what usually goes wrong.

Cursor is the orchestrator. Headless Blender is a deterministic worker. You drive
everything through `tools/ag.py`. You do **not** open the Blender UI.

Also see:

- The asset kit (stable generator API, Blender version policy): [`ASSETKIT.md`](ASSETKIT.md)
- Always-on rules: [`.cursor/rules/asset-lab.mdc`](../.cursor/rules/asset-lab.mdc)
- Skill (short workflow): [`.cursor/skills/asset-lab/SKILL.md`](../.cursor/skills/asset-lab/SKILL.md)
- Human overview: [`README.md`](../README.md)

---

## Process (must follow)

This is the only supported asset workflow. Do not invent a parallel one.

| Layer | Path | In git? | Role |
| --- | --- | --- | --- |
| Spec / recipe | `assets/specs/<id>.json` | **Yes** | Exact generation recipe (params, materials, QA, `seed`) |
| Generator | `blender/generators/*.py` | **Yes** | Parametric builder, registered by name |
| Products | `assets/out/**` | **No** (gitignored) | Regenerable `.glb`, previews, bake dumps |

**Rules of the process**

1. Create or change an asset by editing a **spec**, not by hand-editing a `.glb`.
2. Same spec ⇒ same output. Use `seed` and params for controlled variation.
3. Register **generators** in `blender/lib/registry.py`. Do **not** maintain a separate
   list of asset IDs — `regenerate` discovers every `assets/specs/*.json` via glob.
4. Fresh clone / full library rebuild:

   ```bash
   python tools/regenerate_assets.py
   ```

   Blender already present:

   ```bash
   python tools/ag.py regenerate
   ```

5. Single-asset work:

   ```bash
   python tools/ag.py generate <id>
   ```

6. Commit the spec (and generator code if you added one). Do not commit `assets/out/`
   unless the user explicitly asks. Products stay rebuildable from specs.

If a future “recipes” rename happens, the pattern stays the same: committed JSON recipe
in, regenerable products out.

---

## Mental model

```text
JSON spec  -->  generator (kit)  -->  backend (bpy)  -->  QA gates  -->  .glb export
                      |                               |
                      +---- preview PNGs <------------+
                      |                               |
                      v                               v
                 agent reads report + looks at images, then iterates
```

- **Specs** (`assets/specs/*.json`) are the source of truth. Diffable, strict, no prose.
- **Generators** (`blender/generators/`) are parametric builders. Prefer tuning a
  parameter over inventing one-off geometry. Kit generators (`KIT_GENERATORS` in
  `blender/lib/registry.py`) return plain data through `assetkit/` and never touch `bpy`;
  the backend (`blender/backend/`) builds it in whatever Blender runs. See
  [`ASSETKIT.md`](ASSETKIT.md).
- **QA** measures the mesh that will ship. Modifiers are applied before export.
- **Previews** are how you judge look. Numbers alone are not enough.

---

## First actions in a session

```bash
python tools/ag.py doctor
```

| Result | What to do |
| --- | --- |
| Blender found, paths OK | Proceed |
| Blender not found | Run `python tools/regenerate_assets.py` or `python tools/bootstrap.py` (~400 MB) |
| Spec/generator missing | Create them; do not invent a parallel pipeline |

Fresh clone one-liner (prereq check + bootstrap + rebuild every spec):

```bash
python tools/regenerate_assets.py
```

That command first verifies clone-host requirements via `tools/prereqs.py`:

| Check | Why |
| --- | --- |
| Python ≥ 3.11 | Language baseline (`requires-python`) |
| Stdlib modules | No `pip install` — broken/embed Python fails here |
| Repo layout | `assets/specs/`, `blender/entrypoints/` present |
| Writable `assets/out/` and `tools/blender-bin/` | Outputs + Blender extract |
| Blender present **or** Windows + CDN + ~2 GiB free | Auto-bootstrap path |
| `BLENDER_BIN` | Non-Windows / custom installs |

Failures print a `fix:` line. Do not skip with `--skip-prereqs` unless debugging.

Override an existing Blender install with `BLENDER_BIN` if needed. Bootstrap still
pins and prefers the managed 4.5.12 LTS under `tools/blender-bin/` for reproducibility.

---

## Commands

| Command | Use when |
| --- | --- |
| `python tools/regenerate_assets.py` | Fresh clone / rebuild the whole library |
| `python tools/ag.py doctor` | Session start / toolchain suspicion |
| `python tools/ag.py generate <id>` | Build + QA + export + round-trip + previews |
| `python tools/ag.py generate <id> --no-preview` | Fast geometry iteration |
| `python tools/ag.py regenerate` | Rebuild all specs (Blender already present) |
| `python tools/ag.py preview <id>` | Re-render after a generate that skipped previews |
| `python tools/ag.py validate <id>` | Re-check the shipped `.glb` against its spec |
| `python tools/ag.py look <id>` | Nine-view inspection sheet + measurements (kit assets without Blender; others from their `.glb`) |
| `python tools/ag.py review <id>` | A round for fresh judges against the brief's reference image, or `--against <snapshot>` blind (docs/REVIEW.md) |
| `python tools/ag.py cull <id> [--upper]` | Count the faces nobody can see, with a before/after proof picture (changes nothing) |
| `python tools/ag.py specs` / `generators` | Discover what exists |
| `... --json` | Machine-readable report |
| `python tools/cave_profile.py <id>` | Read floor/ceiling heights out of a shipped cave `.glb`: flat rows mean flat rock |
| `python tools/texel_detail.py <id>` | Check a baked albedo really carries grain, not just large blotches |

Exit codes:

| Code | Meaning |
| --- | --- |
| `0` | Pass |
| `1` | Build or QA failed (report has the measured values) |
| `2` | Bad spec, unknown id, or missing toolchain |

Outputs:

- `assets/out/<id>.glb`
- `assets/out/look/<id>.png` (inspection sheet)
- `assets/out/previews/<id>_{hero,front,side}.png`

Never call `blender.exe` directly. Direct calls skip the report contract and lose
the feedback loop.

---

## The iteration loop (do this every time)

1. Write or edit `assets/specs/<id>.json`.
2. For a kit generator, iterate on shape with `python tools/ag.py look <id>`: about a second,
   no Blender. It writes `assets/out/look/<id>.png` and prints the measurements.
3. Run `generate` (use `--no-preview` until geometry is stable, then full generate). It writes
   the same inspection sheet from the shipped `.glb`.
4. Read the report. Failed gates print the actual measured value; the `look:` lines flag
   floating parts, holes, inside-out parts and an asset that would tip over.
5. **Open the inspection sheet with the image reader and look at it.** Its nine views:

   | Row | Views | Check |
   | --- | --- | --- |
   | 1 | FRONT, SIDE, TOP: orthographic, one shared scale and grid | proportions, real sizes against the grid, symmetry, what touches the ground line |
   | 2 | HERO, BACK: perspective; SCALE: front beside a 1.75 m person | silhouette, whether it reads as the object, whether its size is believable |
   | 3 | PARTS: a colour per material (legend); FACING: inside-out faces red, holes yellow; WIRE: polygon edges | which piece is which, normals, topology density |

6. **Open the preview PNGs** for materials and light: proportions are on the sheet, looks are
   here (plank rhythm, z-fighting speckles, blown-out or too-dark materials).
7. Fix the **spec** first. Touch the generator only when no parameter can express the change.
8. Stop when exit code is `0` **and** the sheet and previews look correct.

Do not declare success from a green report alone.

Interior pieces (cave tiles, rooms) are the exception to step 4: the fixed preview
cameras only see them from outside, where they are a box by design. Measure the
inside instead (`cave_profile.py`, `texel_detail.py`) and take an engine
screenshot from a first-person position before believing a shape or a texture.

---

## Writing specs

Specs are strict. Unknown keys, missing keys, wrong types, and material slot mismatches
all fail **before** Blender launches.

Required top-level keys:

- `spec_version` (currently `1`)
- `id` (letters, digits, `_`, `-` only)
- `generator` (must exist in `blender/lib/registry.py`)
- `params` (generator-specific)
- `materials` (exact slot names the generator declares)
- `qa` (`max_triangles`, `require_uvs`, `require_manifold`, `require_origin_at_base`, `max_dimension_m`)

Conventions:

- Units are **meters**.
- Authoring is **Z-up**; glTF export converts to Y-up.
- Dungeon `storey_role` (`cell` / `floor` / `rise` / `vault`) only changes the mesh. Vertical openness is a catalog profile (`storey_void`), not this flag.
- Origin is footprint centre, base on Z=0.
- Materials are Principled BSDF values (`base_color` RGBA 0–1, `roughness`, `metallic`).
  On a kit generator a material can add a `pattern` (mottle, grain, spots, gradient, edges,
  cavities), baked to colour and roughness textures: "Materials" in
  [`ASSETKIT.md`](ASSETKIT.md). Iterate on it with `ag.py look <id>` (no Blender), and read the
  `pattern` lines: a layer under 1% does not show, one over 90% hides the rest.
  Older generators bake their own (`nature.rock`, `hard_surface.kit_cell` with
  `texture_resolution`).

Reference sample: [`assets/specs/crate_small.json`](../assets/specs/crate_small.json).

---

## Interpreting QA gates

| Gate | Typical cause | Fix direction |
| --- | --- | --- |
| `triangle_budget` | Too many planks/segments/bevels | Lower counts, or raise the budget deliberately and say why |
| `size_limit` | Spec dimensions too large | Shrink params or raise `max_dimension_m` deliberately |
| `uvs_present` / `uvs_in_unit_square` | Missing unwrap or bad smart-project | Ensure generator calls `unwrap`; inspect UV packing |
| `manifold` / `no_loose_geometry` | Open boxes, stranded verts (authoring only) | Fix builder; do not disable the gate |
| `normals_outward` | Inside-out faces | Rebuild with outward normals; will look black in engines if ignored |
| `no_degenerate_faces` | A dimension collapsed to ~0 | Param validation / spacing math |
| `materials_assigned` | Slot name mismatch or unused faces | Match `MATERIAL_SLOTS` exactly |
| `transforms_identity` | Location/rotation/scale left on the object | Apply transforms / build in place |
| `origin_at_base` | Pivot not centred/grounded | Rebuild so footprint centre is (0,0) and min Z is 0 |
| `roundtrip_*` | Export lost tris/materials/UVs/size | Export flags, materials, or applied-modifier state |

### Important: `validate` vs `generate` topology

`generate` checks manifoldness on the **authored** mesh.

`validate` deliberately **omits** `manifold` and `no_loose_geometry` on the reimported
`.glb`. glTF stores one vertex per unique normal/UV combination, so flat-shaded meshes
look non-manifold after import even when authored correctly. That is a format limit, not
a pipeline bug. Do not “fix” this by weakening authoring checks.

---

## What to watch for (known failure modes)

These are the defects that already bit this project. Prefer fixing the cause over
papering over the symptom.

### 1. Coplanar faces / z-fighting

Two boxes that **butt** with coplanar outer faces produce black speckles or shimmering
in every renderer (including our previews).

**Rule:** let structural pieces **interpenetrate** slightly, or sink posts into lids/floors,
instead of perfectly flush contact on visible surfaces.

**Measured:** `ag.py look` reports it for every asset (`z-fighting 64.8 cm2 at (x, y, z)`:
faces of two parts in one plane, facing the same way, overlapping) and marks them yellow in
the FACING view. Two crossed beams of the same width do it too. Several assets that must fit
together (wall tiles): look at them as a kit (`look kit:<name>`, docs/ASSETKIT.md "Kits").

**Kit cells:** a wall that extends past `cell_y` occupies the next storey and z-fights
whatever sits there (floor, jetty, roof). A wall that sits on `z=0` shares a plane
with the plinth below. `hard_surface.kit_cell` fails the build if either happens.
Storey pieces occupy `[overlap, cell_y]`. Join-axis shiplap is the only allowed overrun.

The same generator also fails if two boxes share a **Z** face with overlapping area
(intra-mesh, or a stacked phantom: plinth below, ground under a jetty, wall/window
under a roof). That is the guard against looking-up flicker. Do not delete it or
raise the epsilon to get a green generate — offset the box on Z.

### 2. Green report, wrong-looking asset

QA cannot see “crate looks like a filing cabinet.” Always inspect `hero` / `front` /
`side` previews. If the silhouette is wrong, change params (or the generator).

This is the single most expensive failure class in the repo. `docs/CREATURE_TRANSFORMS.md`
works through a week of green `EXIT 0` bakes whose renders were wrong, and the
rules that came out of it — chiefly: a gate that re-reads the buffer the edit
wrote cannot detect a discarded edit, and anything whose purpose is to be
visible needs one pixel or ray gate. Read it before writing a new gate. The same
file is the recipe for turning `male_base` into a new creature (goblin, kobold,
ogre, elf): which constants to change, in which order, and what is not yet
possible.

### 3. Blown-out or mud-dark previews

Preview lighting is tuned for mid-grey subjects under Standard view transform. If an
asset looks clipped white or crushed black, check material `base_color` / roughness
first; only then touch `blender/lib/preview.py` light powers.

### 4. One-off geometry edits

Do not hardcode a single asset’s sizes into a generator. Put the values in the spec.
Generators stay reusable; specs stay the dials.

### 5. Weakening QA to get a green check

Never delete gates, catch-and-ignore exceptions, or add silent defaults for missing
fields. If a budget is genuinely wrong, change the number in the **spec** and say why.

### 6. Calling Blender or inventing a second pipeline

No MCP, no GUI, no ad-hoc `blender --python` one-liners for production assets. The
report JSON from `ag.py` is the feedback channel.

### 7. Bootstrap / download surprises

- First bootstrap downloads ~400 MB; expect a few minutes **with** progress lines.
- `download.blender.org` returns **403** without a real User-Agent (already handled in
  `tools/blenderctl.py`). If download fails oddly, check that code path before blaming
  the network.
- Checksums are pinned. A mismatch deletes the archive and fails loudly — re-run bootstrap.

### 8. Timing expectations (so you know when something is stuck)

| Operation | Normal | Something is wrong |
| --- | --- | --- |
| `doctor` | < 5 s | — |
| `generate --no-preview` | a few seconds | > 60 s with no report |
| `generate` / `preview` (3 Cycles PNGs) | ~15–30 s | > 2–3 min with no report |
| First `bootstrap` download | a few minutes + progress | Silent for minutes with no % lines |

If a command is silent far beyond these windows, kill it and diagnose. Do not wait
without feedback.

### 9. Scope boundaries (do not invent these yet)

Out of scope for the current pipeline:

- AI mesh APIs as a live step of `generate`. A generated model enters once, through
  `tools/fal3d.py`, as a committed source mesh that `mesh.source` rigs and animates
  ("Generated source meshes" in ASSETKIT.md)
- Engine-specific packaging (Godot `.tres`, Unity prefabs, …)
- Blender MCP / live GUI bridge

Rigging and animation exist for sculpts (`organic.sculpt` `rig`), and textures for any kit
asset (material `pattern`): see [`ASSETKIT.md`](ASSETKIT.md).

If asked for those, say they are deferred and either stay inside the current loop or
propose a concrete extension that still ends in QA + previews + `.glb`.

---

## Nature generators (current)

| Generator | Spec knobs | Notes |
| --- | --- | --- |
| `nature.pine` | height, canopy, branch counts, seed | Stylized icosphere foliage; no leaf textures yet |
| `nature.rock` | `elongation`, `stretch_axis`, `smoothness`, `displace_amount`, vein_*, `seed` | Bakes albedo/roughness/normal into the `.glb` via Cycles |

Rock materials need slots `rock` and `vein` (vein colour is baked into albedo streaks). Baked PNG dumps land in `assets/out/textures/` for inspection. Vein knobs that are too aggressive produce zebra/contour banding — prefer fewer thicker streaks.

## Adding a generator

Write it against the asset kit unless it needs something the kit does not have yet (rigs,
animation, baked textures): [`ASSETKIT.md`](ASSETKIT.md).

For anything organic (rocks, stumps, roots, bodies, horns, fungus) you may not need a
generator at all: `organic.sculpt` takes the shape as a JSON tree of spheres, capsules, smooth
unions, cuts and noise, and paints regions with their own materials. Write a spec, run
`python tools/ag.py look <id>`, adjust, repeat. See "Sculpting organic forms" in
[`ASSETKIT.md`](ASSETKIT.md).

To make it move, add a `rig` to the same spec: bones taken from its capsule parts, what each
bone carries, legs, and clips described as a few motions (turn, move, keys, gait). The kit
derives the skin weights and plants the feet; `look` writes a rig sheet with every clip's frames
and flags fused limbs, tearing skin and sinking feet. See "Rigging and animating a sculpt".

1. Create `blender/generators/<family>_<name>.py` with:
   - `MATERIAL_SLOTS: tuple[str, ...]`
   - `build(spec: AssetSpec) -> assetkit.Asset`
2. Register the module path in `blender/lib/registry.py` and add its name to `KIT_GENERATORS`.
3. Parse `spec.params` into a frozen dataclass using the strict helpers in
   `blender/lib/spec.py`. Reject impossible dimensions with messages that include the
   **actual numbers**.
4. Build with `assetkit.MeshBuilder` and `assetkit.shells`. Interpenetrate boxes; avoid
   coplanar exterior faces. No `bpy`, `bmesh` or `mathutils` (use `assetkit.noise`).
5. Finish with the steps `Bevel` → `ShadeFlat` → `Unwrap` so QA measures the shipped mesh.
6. Run `python tools/test.py` (no Blender needed; `--slow` builds every kit spec), then add a sample spec under
   `assets/specs/` and run `generate` until report + previews both look right.

A generator that must use `bpy` returns `list[bpy.types.Object]` as before; anything that
differs between Blender versions goes through `blender/backend/compat.py`.

Reference implementation: [`blender/generators/hard_surface_crate.py`](../blender/generators/hard_surface_crate.py).

---

## Repo map

```text
assets/specs/           committed asset definitions
assets/out/             generated .glb + previews (gitignored)
assetkit/               stable generator API: meshes, shells, noise, finishing steps (no bpy)
assetview/              inspection sheet and measurements (numpy, no Blender)
blender/backend/        turns a kit Asset into Blender objects; compat.py holds version shims
blender/lib/            scene, materials, QA, export, preview helpers
blender/generators/     parametric builders
blender/entrypoints/    scripts Blender runs; they only write a JSON report
tools/ag.py             the only CLI you should use day to day
tools/backend_matrix.py same specs on several Blender versions: contract holds, changes listed
tests/                  kit tests, run without Blender
tools/bootstrap.py      one-shot Blender install + smoke test
tools/blenderctl.py     locate / download / invoke Blender
.cursor/rules/          always-on working agreement
.cursor/skills/         short skill for the generate loop
docs/AGENT_GUIDE.md     this file
```

---

## Definition of done for an asset request

An asset request is done only when **all** of these are true:

1. Spec exists under `assets/specs/<id>.json` and is the recipe you would regenerate from.
2. `python tools/ag.py generate <id>` exits `0`.
3. You have inspected the preview PNGs and they match the request.
4. A full sweep would include it: `python tools/ag.py regenerate` globs that spec
   (no hard-coded allowlist to update).
5. You have not asked the user to click around in Blender.
6. Failures were fixed by changing specs/generators, not by silencing checks.
7. You did not rely on committing `assets/out/` as the source of truth.
