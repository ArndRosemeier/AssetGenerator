# The asset kit

The stable layer between asset generators and Blender. Read this before writing or changing
a generator.

```text
spec (JSON)  -->  kit generator  -->  Asset (plain data)  -->  Blender backend  -->  QA, .glb, previews
                  assetkit/ only                               blender/backend/
                  no bpy, testable                             the only place that knows
                  without Blender                              which Blender is running
```

## The line

| Layer | Path | Changes when Blender changes? |
| --- | --- | --- |
| Spec | `assets/specs/*.json` | No |
| Kit API | `assetkit/` | No. `API_VERSION` counts breaking changes |
| Kit generators | `blender/generators/*` listed in `KIT_GENERATORS` | No |
| Backend | `blender/backend/` (realize, `compat.py`), `blender/lib/` | Yes, and only here |

A kit generator imports `assetkit` and the standard library, never `bpy`, `bmesh` or
`mathutils`. `tests/test_assetkit.py` blocks those modules and builds every kit spec,
so a stray import fails in under a second, without Blender.

Version differences live in `blender/backend/compat.py`, one function each
(`set_sharp_from_angle`, `action_fcurves`, ...). Nothing else checks `bpy.app.version`
or probes with `hasattr`. Generators not moved to the kit yet (creatures, trees, kit
cells) still use `bpy` directly, but they call `compat` for anything version-dependent too.

## Version policy

Blender versions are **not** required to produce identical assets. A newer Blender may make
a better one (a better unwrap, a better bevel, a better bake); the backend should use it.
What versions are held to:

- **The contract holds on every supported version.** Every QA gate and the export round trip
  pass; the material slots are the same; the size is the same to 1 mm.
- **Changes are visible.** Geometry or UV differences between versions are listed, so an
  upgrade never changes an asset unseen.
- **Same spec, same version, same asset.** Reproducibility is per Blender version. A game
  that must not see its assets shift pins the version and upgrades on purpose.

`tools/backend_matrix.py` checks this. It builds the specs on two or more Blender installs and
prints one line per asset:

| Status | Meaning | Exit |
| --- | --- | --- |
| `same` | Same geometry (to 0.1 mm) and UV layout | 0 |
| `changed` | Contract holds; geometry or UVs differ. Read the notes, look at the previews | 0 (1 with `--strict`) |
| `BROKEN` | A gate failed on some version, or materials or size differ | 1 |

```bash
python tools/backend_matrix.py --python bpy45/bin/python --python bpy52/bin/python
python tools/backend_matrix.py --blender <blender-4.5> --blender <blender-5.2> prop_barrel
```

Supported range: `SUPPORTED_MIN` to below `SUPPORTED_BELOW` in `compat.py` (now 4.5 to 5.x).
`python tools/check.py` runs the fast kit tests after every merge (not on GitHub); the matrix on
4.5 LTS and 5.2 is in the slow suite (`.github/workflows/slow.yml`, by hand only).

## API (version 1)

Everything below is exported from `assetkit`.

### Geometry

`MeshBuilder(slots)`: one mesh with named material slots.

| Method | What it does |
| --- | --- |
| `add_box(center, size, slot, rotation=None)` | Box round `center`; `rotation` is XYZ Euler in radians |
| `add_box_bounds(lower, upper, slot)` | Box between two corners |
| `add(shell, slot)` / `add_shell(verts, faces, slot)` | A closed shell; faces counter-clockwise seen from outside |
| `add_painted(verts, faces, slots)` | A closed shell with a material slot per face (`sdf.paint`) |
| `set_point_attribute(name, values)` | One float per vertex (`shade` is multiplied into colours by `ag.py pack`) |
| `build() -> Mesh` | Freeze it |

`Mesh.settled()` moves a mesh so its footprint is centred on the origin and it rests on Z=0.
`Mesh.bounds()`, `Mesh.triangle_count()` measure it.

`assetkit.shells`: closed shells as `(vertices, faces)`. `box`, `grid_cube` (subdivided unit
cube to bend into blocks and boulders), `lathe`, `ring`, `sweep`, `circle`, `rect`,
`transform`, `place`. Shells may overlap each other (timber through iron); each stays closed.

`assetkit.noise.noise(x, y, z)`: seeded gradient noise in about [-1, 1], identical on every
machine. Use it instead of `mathutils.noise`.

### The result

```python
Asset(parts=(Part(name, mesh, materials, finish=(...)),))
```

`materials` maps each slot to the spec's material (`spec.materials`). `finish` is carried
out in order by the backend:

| Step | Meaning |
| --- | --- |
| `Bevel(width, segments=1, angle_deg=30)` | Bevel edges sharper than the angle, applied |
| `ShadeFlat()` | Every face flat |
| `ShadeSmooth(sharp_angle_deg=None)` | Smooth; edges turning more than the angle stay hard |
| `Unwrap(angle_limit_deg=66, island_margin=0.02)` | UVs into the unit square |

A step says *what*, never *how*: how Blender 4.5 or 5.2 does it is the backend's business.

A moving asset adds `Asset(parts, skeleton=Skeleton(...), clips=(Clip(...), ...))` and a
`Part(..., skin=Skin(...))` (`assetkit/rig.py`): bones with heads, tails and parents; per vertex
up to four bone weights; per clip, per frame, each bone's rigid motion of the rest skeleton
(rotation and translation, asset space). The backend turns the motions into Blender's local
bone transforms from Blender's own rest matrices, so bone roll never reaches a generator.
`assetkit.skinning.deform` moves a mesh exactly as Blender's armature does.

## Sculpting organic forms

Boxes, lathes and sweeps model furniture and tools well and bodies, roots and rocks badly.
For those, say what the form *is* and let the kit find the vertices: `assetkit.sdf` builds
shapes as signed distance functions, and `organic.sculpt` takes the shape tree straight from
the spec, so a new organic asset is a JSON file, not code.

```json
"generator": "organic.sculpt",
"params": {
  "parts": {
    "eye": {"sphere": {"centre": [0.095, -0.215, 0.33], "radius": 0.045}}
  },
  "shape": {"above": {"height": 0.0, "shape": {
    "displace": {"amount": 0.006, "scale": 22.0, "seed": 11, "shape":
      {"smooth_union": {"k": 0.05, "shapes": [
        {"ellipsoid": {"centre": [0, 0.04, 0.2], "radii": [0.2, 0.25, 0.15]}},
        {"mirror_x": {"ref": "eye"}}
      ]}}}}}},
  "base_slot": "skin",
  "paint": {"eye": {"mirror_x": {"ref": "eye"}}},
  "max_triangles": 5000
}
```

| Kind | Nodes |
| --- | --- |
| Primitives | `sphere`, `ellipsoid`, `box` (rounded), `capsule` (tapering with `radius_b`: limbs, horns, roots), `cylinder`, `cone` (flat ends: cups, spikes, shades), `torus` |
| Long forms | `sweep` (a smooth tube through `points`, its `radius` flowing from one point's to the next: trunks, branches, roots, tails, tentacles, handles), `loft` (horizontal ellipses up Z, `sections` [[z, half_width, half_depth, y?, x?], ...]: urns, bottles, barrels, oval trunks, torsos) |
| Combinations | `union`, `smooth_union` (`k` metres of blend, like clay pressed together), `subtract` (optional `k`), `intersect` |
| Cuts | `below` / `above` a height: flat tops and flat bottoms |
| Placement | `move`, `rotate` (degrees, X then Y then Z, `about` a pivot: tilt a chest at the waist), `scale`, `squash` (scale along any `axis` `by` a factor `about` a point: flatten, deepen, spread), `mirror_x` (model one side of a body, get both) |
| Many | `repeat` (`count` copies a `step` apart, or `around` the Z axis: segments, ribs, legs), `scatter` (copies set on another shape's surface: barnacles, warts, spikes; below) |
| Surface | `displace` (seeded noise: `amount` metres, features `1/scale` across, `octaves`), `round`, `shell` (hollow), `layer` (a coat `thickness` thick over a shape, `within` a region: moss on a log's top, a crust, armour plates, a strap; paint it with its own node) |
| Reuse | `parts` names nodes; `{"ref": "name"}` uses one, in the shape or in `paint` |

`scatter` places copies of a shape modelled at the origin, pointing up, on the surface of
another: `{"scatter": {"on": {"ref": "rock"}, "shape": {"ref": "barnacle"}, "count": 7,
"seed": 3, "spacing": 0.15, "angle": 55, "sink": 0.012, "sizes": [0.8, 1.15]}}` drops seven
at seeded places at least 15 cm apart where the rock faces within 55 degrees of up, stands each
along the surface and sinks it 12 mm in; `"at": [[x, y], ...]` sets copies at chosen places.
It returns only the copies: union them with the rock, and paint them with the same node.

Stacked spheres and capsules show their seams (a trunk of three blobs reads as a stack of
pots); a `sweep` or a `loft` is one continuous form, swelling and narrowing where its radii
or sections say:

```json
"trunk": {"sweep": {"points": [[-1.1, 0, 0.13], [-0.55, 0.05, 0.16], [0.15, -0.04, 0.15], [1.12, 0, 0.08]],
                    "radius": [0.17, 0.14, 0.15, 0.045]}},
"moss":  {"layer": {"on": {"ref": "log"}, "thickness": 0.014, "within": {"ref": "moss_patch"}}}
```

Articulated bodies (insects, skeletons, armour) read as articulated when their pieces stay
distinct: join segments with `smooth_union` of a small `k` (1 to 2 cm), not one big blend; a
blob with limbs comes from a single large `k` over everything.

The full node reference, with every key, is at the top of `assetkit/sculpt.py`. Errors name
the path to the bad node (`params.shape.subtract.cut[1].sphere.radius: ...`).

`paint` gives regions their own material: a face inside a region (or within `paint_reach`)
takes its slot. A region can be a part of the shape (eyes, horns) or any volume laid over it
(moss over the top). The mesh is cut along each region's edge, so borders follow the region
instead of zigzagging along triangles. Other keys: `sharp_angle` (degrees; smooth shading
keeps sharper edges hard), `smooth`, `settle` (default on: footprint centred, resting on z=0),
`detail` (default 4, up to 16: how finely the shape is sampled, in times the budget; raise it
when small features such as a cup's rim come out torn, at the cost of build time).

How it is meshed, and what that guarantees:

1. **Marching tetrahedra** on a grid fine enough for about `detail` times the budget: always
   closed and manifold (marching cubes is not), wound outward. Where a tenth of the surface is
   thinner than a cell across its radius (legs, fingers), it samples again up to twice as
   finely, so thin parts are resolved at all.
2. **Quadric edge collapse** (`assetkit/simplify.py`) down to 85% of `max_triangles`, most
   of the way in batches of independent collapses in numpy, the last stretch one at a time:
   triangles gather where the form bends and thin out where it is flat. Each vertex's error is
   weighed by how thin the shape is there, so a 2 cm leg keeps its roundness next to a 30 cm
   body. A collapse that would pinch the surface, turn a face over or line three corners up is
   refused, so the result stays closed, manifold, outward and free of zero-area faces.
3. **Refining** spends the rest of the budget splitting the edges longest for the thickness
   where they lie, each new vertex put on the true surface, then **relaxing** evens the
   triangles out along the surface. Every vertex ends on the true surface.
4. **The same spec gives the same mesh bit for bit** on numpy 1.26 (Blender 4.5) and 2.x
   (Blender 5, CI): all vector maths is written out element by element, never through BLAS
   (`@`, `einsum`, `norm`), whose rounding differs between builds. A test holds a golden hash.

`assetkit.sdf` and `organic.sculpt` need numpy (Blender's Python has it; the rest of the kit
is standard library only). A sculpt builds in two to fifteen seconds (thin parts, noise over
everything and many scattered copies cost the most), so `ag.py look` takes about that long.

Examples: `sculpt_driftwood_log` (sweeps, a moss `layer`), `sculpt_clay_urn` (a hollow
`loft`, swept handles, painted bands, LODs), `sculpt_boulder_mossy`, `sculpt_tree_stump`, `sculpt_barnacle_rock` (scatter),
`sculpt_cave_toad`, `creature_gloom_crawler` (an insect of distinct segments),
`creature_crypt_husk` (a hunched biped, ribs by `repeat`, a ragged skirt) in `assets/specs/`.

## Hard-surface props in JSON

Lanterns, cages, chests, tools, furniture, fittings: things made of turned, cut and bent parts
with crisp edges. `prop.assembly` takes them from the spec as exact pieces, each a closed shell
with its own material slot, placed, repeated, mirrored and grouped. A new prop is a spec.

```json
"generator": "prop.assembly",
"params": {
  "parts": {"rivet": {"sphere": {"centre": [0, 0, 0], "radius": 0.0045}, "slot": "iron", "segments": 6}},
  "pieces": [
    {"lathe": {"profile": [[0.105, 0], [0.105, 0.012], [0.094, 0.03], [0.088, 0.034]]}, "slot": "iron"},
    {"cylinder": {"a": [0, 0, 0.034], "b": [0, 0, 0.318], "radius": 0.074}, "slot": "glass"},
    {"box": {"size": [0.016, 0.016, 0.31]}, "at": [0.084, 0, 0.172], "slot": "iron",
     "repeat": {"around": 4, "start": 45}},
    {"ref": "rivet", "at": [0.094, 0, 0.03], "repeat": {"around": 8}},
    {"torus": {"centre": [0, 0, 0.497], "radius": 0.032, "thickness": 0.009, "axis": "y"}, "slot": "iron"}
  ],
  "bevel": 0.0015
}
```

| Shape | Keys |
| --- | --- |
| `box` | `size` round the origin, or `lower` and `upper` corners |
| `cylinder` | `a`, `b`, `radius`, `radius_b` (a cone; 0 for a point): a rod between two points |
| `sphere` | `centre`, `radius` |
| `torus` | `centre`, `radius`, `thickness`, `axis` x, y or z: rings, hoops, handles. `section` [[out, up], ...] in place of `thickness` turns any closed section about the ring (out from `radius`, up the axis): a wheel's flat rim, a cask's hoop, a moulded collar |
| `lathe` | `profile` [[r, z], ...] turned about Z (open ends close to the axis): caps, bases, bottles |
| `tube` | `path` [[x, y, z], ...], `radius`, `smooth` (default true): bent rods, bails, wires |
| `extrude` | `outline` [[x, y], ...] raised `height` from z = 0: plates, blades, brackets. Any simple outline, concave too (its caps are cut into triangles). Optional `holes` (list of 2D cutout loops) and `bevel` (chamfer width in metres) use `assetkit.csg` (`manifold3d`) for watertight holed plates, frames and keyholes |
| `sheet` | `size` [w, h], `thickness` (4 mm), `divisions` [nx, nz] (about 6 cm squares): a thin panel facing -Y, centred on the origin: cloth, banners, sails, paper. Divided so it can bend when rigged |
| `skin` | `rows` of points [[[x, y, z], ...], ...], as many in each row, `thickness` (4 mm), `open` [[row, column], ...]: a thin skin through a grid of points, torn where cells are open: hide over ribs, a shed skin, a ragged awning. Two open cells may not meet at a corner alone |
| `loft` | `sections` [[z, half_y, half_x, y?, x?], ...] stacked up Z, `power` (2 an ellipse, 4 or more a rounded box; a half size of 0 closes to a point): grips, pommels, axe heads, stocks, guards. `flat`: `front` or `back` cuts every section flat through its middle on the -Y or +Y side: a lute's bowl, a neck |
| `blade` | `stations` [[z, front, back, thick, y?], ...] up Z, sharp toward -Y; `edge` (0.8 mm), `back` `edge` or `spine`, `grind` (share of each half that is ground to the edge: 1 a diamond, 0.3 flat with ground edges), `round` (a lens), `fuller` {`from`, `to`, `width`, `depth`, `at`?}, `edge_slot` (the ground edges take this material: a polished bevel), `curl` (bends it across its width, for a dished shield board). Front + back 0 at a station is a point. Swords, daggers, axe bits, spear heads |
| `boolean` | `op` (`cut`, `union`, or `intersect`), `base` (a piece or list of pieces), and `tools` (a piece or list of pieces): real watertight manifold CSG backed by `manifold3d` (`assetkit/csg.py`). Tool pieces without their own `slot` inherit the boolean's slot; a tool with its own `slot` paints the newly cut inner faces with that material |

Every piece takes `name`, `slot`, `scale`, `rotate` (degrees, X then Y then Z), `align`, `on`
(with optional `side` and `gap`), `at`, `cut`, `repeat` (`{"count", "step"}` or
`{"around", "start"}`), `mirror` (`x` or `y`), `segments` and `bevel`, applied in that order;
a `group` (a list of pieces) and `boolean` take them too, and `ref` uses a named piece from
`parts`. Round shapes get their sides from their size (rods, tubes and rings at least 12, so
they shade round). Pieces may overlap (a post through a cap); each stays closed, so QA holds.
The reference is at the top of `assetkit/assembly.py`.

**CSG booleans & inline cuts:** use a `boolean` piece for `cut`, `union`, or `intersect`, or add
an inline `"cut": [<piece>, ...]` modifier directly on any piece to carve openings, grooves or
recesses in its placed space before `repeat`/`mirror`. Both require `manifold3d` (Apache-2.0) and
output guaranteed watertight, outward-wound meshes that flow straight into pattern baking, rigs,
LODs and Blender QA.

**Relational placement (`name`, `on`, `align`):** give a piece `"name": "door_leaf"` so later
pieces can stack against its exact evaluated bounds without manual Z-stack math:

- `"on": "door_leaf"` (optional `"side": "top"|"bottom"|"left"|"right"|"front"|"back"`, default
  `"top"`, and `"gap": 0.0`, or `"on": {"to": "door_leaf", "side": "front", "gap": -0.004}`):
  translates the piece along the stack axis so it sits flush against the target (`gap > 0` leaves
  clearance; `gap < 0` embeds slightly to avoid floating gaps or z-fighting).
- `"align": "door_leaf"` (centres X and Y on the target's bounds) or
  `"align": {"to": "door_leaf", "x": "min"|"center"|"max", "y": ..., "z": ..., "offset": [dx, dy, dz]}`.

Unknown targets, duplicate names, and forward/circular references raise a clear `AssemblyError`.

`bevel` (metres) rounds the edges of pieces at least 8 bevels thick (caps, posts, plates) and
leaves thinner ones alone (rivets, wires, thin hoops), where a bevel would collapse or bloat
them; `"bevel": true | false` on a piece decides instead. The generator checks the triangle
count the bevel will produce against `qa.max_triangles` before Blender starts.

Examples: `prop_crypt_lantern` (rusted iron, see-through glass, a candle),
`prop_arched_iron_door` (CSG-cut arched viewing grille with iron-clad reveal, holed keyhole
escutcheon and arch rim, strap hinges and bronze drop-ring placed with `on`/`align`).

### Held items: grips and marks

Weapons, tools and shields carry **marks**: named frames that the game and the animation code
attach to. A mark becomes an empty node in the .glb (no mesh), so any glTF reader finds it by
name.

```json
"marks": {
  "grip": {"at": [0, 0, 0]},
  "grip2": {"at": [0, 0, -0.5]},
  "tip": {"at": [0, 0, 0.67]},
  "sheath": {"at": [0, 0, 0.06]}
}
```

- Each mark has `at`, `along` (default +Z: up the handle toward the business end) and `edge`
  (default -Y: the leading edge, the front). In the .glb they turn Y-up: `along` is the node's
  +Y and `edge` its +Z.
- Known names: `grip` (main hand), `grip2` (off hand), `sheath` (where it hangs on the body),
  `tip` (the business end; on a bow the string's upper end), `tip2` (a bow string's lower
  end), `nock` (where the arrow sits on the string at rest), `strap` (a shield's forearm
  strap), `mouth` (where the lips meet a wind instrument) and `chin` (a fiddle's chin rest).
  `mouth` and `chin` are the player's head frame while playing: `along` the player's up,
  `edge` the way the player faces; put that node on the head and the instrument sits as it is
  played.
- `"separate": ["string"]` puts the pieces of that material slot in their own mesh node, named
  after the slot: a bow's string, which the game hides and draws live from `tip` through the
  hand to `tip2`. `{"node": "beater", "slots": ["beater_stick", "beater_head"]}` puts several
  slots in one node: a part the other hand takes away (a drum's beater, a fiddle's bow), built
  at rest beside the instrument with its own `grip` on it.
- `grip` and `grip2` measure the handle across its narrow side and store it as
  `extras.thickness` (metres); a given `thickness` must agree within 25%. For a grip that is not
  a solid handle (a fist wrap, a shuriken) give `thickness` and `"measure": false`.
- Build the item with `grip` at the origin, handle up +Z and the edge toward -Y, so the grip
  frame is the identity. The generate report lists the marks it wrote (`marks: 4 mark(s) in the
  .glb (grip 31.0 mm)`).
- `tools/weapons/kit.py` writes the weapon specs (`weapon_<kind>_t<tier>.json`, tiers as
  material rows), `tools/weapons/instruments.py` the bards' instruments
  (`instrument_<kind>_t<tier>.json`: lute, wind flute, drum, brass horn, lyre, fiddle); `tools/weapons/render.py` makes a studio render of any .glb (Cycles, run with
  the Blender Python).

### Moving parts: wheels, doors, cranks, cloth

Give the spec a `rig` and tie pieces to bones: `"bone": "wheel"` moves a piece (or a group)
rigidly with that bone; `"bones": ["cloth1", ..., "cloth6"]` bends it smoothly along a chain
(each vertex follows the nearest of those bones, blended over `softness` metres, default
0.05). Pieces tied to nothing follow the first (root) bone. Bones are `head`, `tail` and
`parent`, in the spec's coordinates; clips use the motions of "Rigging and animating a sculpt"
below, and two made for mechanisms:

```json
"rig": {
  "bones": {"frame": {"head": [0, 0, 0], "tail": [0, 0, 0.4]},
            "wheel": {"parent": "frame", "head": [-0.62, 0, 1.2], "tail": [0.62, 0, 1.2]}},
  "clips": {"Turn": {"seconds": 6, "motions": [{"spin": {"bone": "wheel", "turns": 1}}]}}
}
```

- **A wheel, a drum, a crank, a fan**: build it in its own group, tie the group to a bone whose
  head-to-tail line is the axle, and `spin` it. A loop needs whole `turns`.
- **A door, a lid, a lever**: a bone with its head on the hinge, and a `turn` or `keys`.
- **Cloth, a banner, a sail, a rope**: a `sheet` piece tied to a chain of bones hanging down
  it, and a `wave` (`pitch`, `yaw`, `roll` degrees; `cycles`; `lag`, the delay per bone in
  cycles; `grow`, the swing's growth bone to bone so the free end flaps most).

- **A body of hard parts that walks** (a statue, a suit of armour): `legs` as in a sculpt's rig, so
  `gait` and `feet` keep its soles on the ground.

Examples: `prop_mill_waterwheel` (a wheel on a frame), `prop_hanging_banner` (cloth on six
bones), `creature_sun_guard` (stone blocks with legs, `tools/props/sun_guard.py`). `generate` holds Blender's skinning to the kit's (`rig_matches_kit`).

### Ship's boats: `prop.boat`

A clinker-built boat (cutter, jolly boat, gig, launch) follows a curved hull no assembly piece
can describe. `prop.boat` lays her from her lines: `hull` gives `length`, `beam`, `depth` and
four curves along her (`t` 0 at the stem, 1 at the transom): `breadth` (of the beam), `keel`
and `sheer` (heights above her lowest point, of `depth`) and `fullness` (0 a sharp V, 1 a
round bilge). `build` lays the overlapping strakes, keel, stem, transom, timbers, gunwales,
thwarts, floor boards and thole pins on them, and `slots` names the material of the
`planks`, the `timber` and the painted `gunwale` (the sheer strake). Oars, a rudder or ring
bolts are ordinary assembly `pieces` on top, as in `prop.assembly`.

```json
"generator": "prop.boat",
"params": {
  "hull": {"length": 5.5, "beam": 1.75, "depth": 0.72,
           "breadth": [[0, 0.02], [0.35, 0.92], [0.55, 1.0], [1, 0.7]],
           "keel": [[0, 0.42], [0.1, 0.12], [0.8, 0.07], [1, 0.1]],
           "sheer": [[0, 0.98], [0.3, 0.76], [1, 0.84]],
           "fullness": [[0, 0.1], [0.3, 0.8], [1, 0.6]]},
  "build": {"strakes": 8, "thwarts": [[0.3, 0.28], [0.5, 0.28]]},
  "slots": {"planks": "hull", "timber": "wood", "gunwale": "paint"}
}
```

Examples: `prop_boat_cutter`, `prop_boat_jolly`, `prop_boat_gig`. The reference is at the top
of `blender/generators/prop_boat.py`; the shells come from `assetkit/boat.py`.

### Goods in crates, baskets and bowls: `prop.goods`

Fruit, vegetables, roots and sacks, heaped as they fell. `assetkit/heap.py` drops them (each a few
balls that keep their places) into the holder until they rest, so nothing stands in anything else and
nothing floats; `assetkit/goods.py` draws them: `kind` (`breadfruit`, `plum`, `pod`, `banana`, `gourd`,
`pepper`, `tuber`, `mushroom`, `greens`, `sack`), `holder` (`crate`, `basket`, `bowl`, `none`), its
`size`, `count`, `seed`, `lining` (leaves between them) and `detail` (1 near, less for the levels further
away; the heap stays the same). A new kind is a function there. Needs numpy.
`python tools/props/market.py` writes a whole market: these, the stall, its cloth, jars, scales, slates.

### Household things in many styles: `prop.homeware`

For a game whose peoples each have a style of their own. A thing (`cup`, `bowl`, `jug`, `dish`,
`vase`, `jar`, `lamp`, `sconce`, `leaves`, `casket`, `tool`, `lens`, `machine`) is written once, in
`assetkit/homeware.py`, and drawn in any of 20 styles: `shape` is what it is like from above
(`box`, `ball`, `hexagon`, `tube`, `wedge`), `line` how its outline goes (`straight`, `curved`,
`stepped`, `pointed`).

```json
"generator": "prop.homeware",
"params": {"thing": "jug", "shape": "hexagon", "line": "stepped"}
```

The slots say what a part is (`wall`, `other`, `accent`, `frame`, `glass`, `lamp`, `throw`), and the
colours in the specs are only for looking at them: the game puts its own on. Things stand on z = 0
and look to -Y; a `sconce` hangs on a wall at y = 0. `python tools/props/homeware.py` writes all
260 specs, and `--pack <file>.fmpk` builds them into one pack (Space's rooms use it).

### Furniture in many styles: `prop.furnishing`

The larger brother of `prop.homeware`, with the same `shape` and `line`, and a `bearing`: on a
`frame` with legs, as one `block` down to the floor, or `hung` (only what hangs; the ropes are the
game's, and come down where `ROPES` in `assetkit/furnishing.py` says).

```json
"generator": "prop.furnishing",
"params": {"thing": "bench", "bearing": "block", "shape": "box", "line": "curved"}
```

`table`, `bench`, `seat` and `bed` come in all three bearings; `locker`, `chest`, `planter`, `stove`,
`stall`, `shrine`, `machine`, `shelf`, `basin`, `instrument`, `perch`, `leaner`
and `holdfast` (for bodies that don't sit: to grip, lean on and hold) are always a `block`. They are made at a middling size (`SIZES`: half the width, half the depth, the
height) for the game to stretch, and their top is level and lies exactly at that height, so things
can be put down on it. Only a stall's counter is lower, at 0.84 of its 2.10 m, and shrines, machines, basins,
instruments and what bodies rest on without sitting have no such top. Slots: `body`, `wall` (a second body), `other`, `accent`, `frame`, `glass`,
`cloth`, `throw`, `soil`, `water`, and `lamp` for what shines while somebody tends it.
`python tools/props/furnishing.py` writes all 500 specs, `--pack <file>.fmpk` builds them (`--only stove stall` for some).

### Tiles that fit together

Modular pieces (wall runs, floors, fences) want their origin on the grid, not centred:
`"settle": false` keeps the coordinates as written, with `qa.require_origin_at_base: false`.
Then give their materials a `period` (see "Materials") equal to the grid step, so the patterns
run on across every joint, and look at them together as a kit (see "Kits").
A `bevel` rounds a tile's ends too, so each joint shows as a groove that wide (here 4 mm, it
reads as one more mortar joint); leave it off where the joint must vanish.
`tile_brick_wall` and `tile_brick_corner` are a 2 m wall and its corner;
`assets/kits/brick_wall_run.json` lays four of them out.

## Rigging and animating a sculpt

A sculpt rigs itself from what it already knows: which part every point of its surface lies
on. Add a `rig` to an `organic.sculpt` spec and the kit builds the skeleton, the skin weights
and the clips; the backend makes them a Blender armature and glTF animations.
`assets/specs/sculpt_cave_toad.json` (four legs) and `sculpt_cave_imp.json` (two legs, arms)
are complete examples.

### The recipe

1. **Model limbs as capsule parts, one per bone, on the left (+X) side**, and put them in
   the shape with `mirror_x`. Model the body in an A-pose: arms out from the flanks, legs
   apart, every limb further from the body than the smooth-union `k`. A limb within `k` is
   glued to the body, and that skin tears when the limb moves.
2. **Bones**: one per moving piece. Take limb bones `from` their capsule part (head at `a`,
   tail at `b`); place the others (body, head, feet) by `head` and `tail`. Name left bones
   `*.L`: the `*.R` twin is made for you.
3. **Carry**: say which parts each bone carries (`"head": ["head", "snout"]`). A bone taken
   `from` a part carries it already. The skin weights follow from the distance to those parts.
4. **Legs**: name each two-bone limb that walks (`"hind.L": {"upper", "lower", "foot"}`).
5. **Clips**: a few motions each (below).
6. **Look**: `python tools/ag.py look <id>` writes `assets/out/look/<id>_rig.png` and prints a
   line per clip. Fix what it flags, then `generate`.

### Conventions

| Word | Means |
| --- | --- |
| front, up, left | -Y, +Z, +X (the creature's left; `*.L` bones) |
| `pitch` | turn about X: a nose, or a limb's far end, up and forward (+) |
| `yaw` | turn about Z: towards the creature's left (+) |
| `roll` | turn about Y: its right side down (+) |

Turns are in degrees, in the rest pose's axes, about the bone's head, after its parent has
moved. `"bone": "ear.*"` turns both ears, the right one mirrored. Times `t` run 0..1 over a clip.

### Motions

| Motion | Does |
| --- | --- |
| `turn` | a bone swings: `pitch`/`yaw`/`roll` degrees times a wave (`sine`, `bounce`, `constant`) at `cycles` per clip, `phase` 0..1 |
| `move` | the whole body moves `x`/`y`/`z` metres: bob (`bounce`), sway, hop |
| `keys` | poses at times (`at: [{t, turns, move, feet}]`), eased `smooth` or `linear`; a key leaves out what is at rest. `feet: {"fore.*": [x, y, z]}` holds a leg's foot at its rest place plus that offset in metres (x mirrored on `.R`) while the body moves: a sit, a crouch, a paw lifted to the face; `null` frees the leg, which then follows its own `turns` (a leap, a tuck). Between a held key and a free one the leg blends from one to the other, so a paw leaves the ground without a jump; the foot bone's own `turns` still tilt the paw |
| `spin` | a bone turns steadily about its own axis (head to tail), `turns` per clip: wheels, drums, propellers |
| `wave` | a chain of `bones` (root first) swings the same way, each `lag` of a cycle after the one before, `grow` times as far: flags, tails, tentacles, ropes |
| `gait` | legs step in place: `legs: {name: phase}`, `stride`, `lift`, `duty` (share of a cycle on the ground). Feet are planted by inverse kinematics; knees bend the way they were modelled. A `.L` leg's twin steps half a cycle later unless listed. `per_leg: {"leg.R": {"lift": 0.015, "duty": 0.5}}` gives one leg its own lift and duty: a **limp** (its stride follows from its duty, so no foot skates) |

Recipes that work: a **walk** staggers four feet (`hind.L 0, fore.L 0.25, hind.R 0.5,
fore.R 0.75`) or alternates two (`leg.L 0`), with a `bounce` bob at two cycles. **Arms** swing
against the legs: `upper_arm.L` and `upper_arm.R` as two `turn`s half a cycle apart (`.*`
would swing them together). **Feet stay put** in a clip that is not a walk (idle, attack):
add a `gait` with `stride: 0`. A **pose held by its feet** (sit, crouch, groom) is `keys` with `feet`: the body drops and tilts, the legs fold to where the feet are. A **jump** keys `feet: {"fore.*": null, "hind.*": null}` from take-off to landing. A **loop** must hold whole cycles; the clip ends where it began.

A **tail that wraps round the feet** (a sitting cat) cannot be one yaw on a raised tail: each bone turns in its rest axes after its parents, so a yaw on a pitched chain curls it into an upright loop. Pitch the first bone down to the ground, yaw the second to aim along it, then curl the rest with `pitch` (now a sideways bend): `creature_house_cat`'s Sit.

Every clip lasts exactly its `seconds`: without an `fps` the rig picks the first of 24, 30, 25,
60, ... at which every clip is a whole number of frames (3.0, 1.2 and 0.9 s give 30), and
`generate` reads the clips back from the shipped file (`roundtrip_clips_match`: names, lengths,
loops that end where they start). For an intentionally motionless statue, add `"hold": true`
to its clip (see Perch on `creature_slate_gargoyle`). Every solved frame must agree and the
exported channels must hold a pose distinct from the bind pose. Other clips must move.

A clip in which the body **falls and stays down** (Death) gets `"rest": true` (not for a loop). You
pose the fall, the kit finishes it (`assetkit/rest.py`): from your last pose the body goes limp, rolls
over what it stands on and gives way at every joint until its weight lies as low as it can, so no
stiff leg or raised wing holds it in the air. It settles over the middle of the clip and may press
3% of its size into the ground (claws, a sword's tip). Leave it out where a body is meant to melt or
hang (`creature_vat_slime`).

### What the checks mean

The rig sheet shows the bones, the weights (each bone's colour, mixed by weight: a joint is a
gradient) and six frames of every clip. Its frames are the skinning sum Blender runs:
`generate` holds Blender to it (`rig_matches_kit`, measured at 5e-7 m on 4.5 and 5.2).

| Flag | Cause | Fix |
| --- | --- | --- |
| `skin tears ... at chest/upper_arm.L` | the named bones' skin stretches past 2x (or folds under 0.25x) | turn those joints less, soften those bones, or model them further apart |
| `X shares skin with Y: model them apart` | a limb fused to the body or another limb | move the limb out of the smooth-union `k` (A-pose, legs apart) |
| `skin tears` (over 2x) / `skin folds` (under 0.25x) | a joint turned too far for its blend, or fused geometry | turn less, soften that bone (`softness`), model apart |
| `sinks into the ground` | the body moves down while feet are not planted | add a `gait` with `stride: 0`, or move less |
| `nothing moves` | every motion is zero or cancels | check bones and amplitudes |
| `barely moves: 3% of the asset's size between quarter frames` | a walk (run, trot, crawl, ...) whose feet travel too little to see in four stills or a glance | raise the gait's `stride` (two thirds of the leg reads as a walk) and the swings |
| `X is fused to Y along 70% of its length` | a limb lying against the body inside the blend, so the skin of its whole length borders the body's | model it further out (an A-pose for arms, legs apart) or blend it in with a smaller `k` |

Limits worth knowing:
- glTF engines skin by linear blending, and a thick joint (a shoulder against a chest)
  turned much past 80 to 90 degrees tears there. The flag catches it; keep such turns smaller.
- A feature thinner than the meshing step (a 1 cm ear tip on a 1 m body) is dropped as a
  crumb. Thicken it, or raise `max_triangles`.
- Weights blend over `softness` metres (default 2% of the size): smaller is a crisper joint.
  Then they are joined and smoothed. A vertex never belongs to two bones that do not touch;
  where they meet, the bone between them takes over. Then each joint's blend is spread over
  a few vertices.

## Generated source meshes: `mesh.source`

Some forms come faster from a picture than from a sculpt: a monster with a skirt of a hundred
tendrils. `tools/fal3d.py <id>` makes one with fal.ai from `assets/sources/<id>/recipe.json`: a
concept picture (`concept.jpg`), a 3D model of it (Hunyuan3D, Trellis, ...), then reduced to
game size in Blender (`blender/entrypoints/reduce_source.py`: the file's split vertices welded,
so the patches of the unwrap do not tear apart into holes, then collapse decimation that keeps the
UV seams, maps scaled down, PNG). The result, `mesh.glb`, is committed: a model comes out
different every time, so it is a source like a scan, not a product. The raw model stays in
`raw/` (git-ignored). The key comes from `FAL_KEY`; the recipe's `made` notes what each call cost.
A model that takes more views (Hunyuan3D's side and back pictures) gets them from the recipe's
`views`, `{"left_image_url": "concept_left.jpg", "back_image_url": "concept_back.jpg"}`: crops of
a turnaround give a much truer shape than one front picture. An existing `concept.jpg` is used
as it is, so a concept painted elsewhere can be the start.

**Bake it** (`"bake": true` in the recipe's `reduce`): the reduced mesh gets a new unwrap (xatlas,
few and large charts) and maps baked from the raw model instead of its old seams and shrunk maps
(`blender/lib/rebake.py`): the raw model's shape as a normal map, the shade of its folds as
occlusion (in the red of the roughness map) and its colours. With the same triangles and 512 px maps it looks
sharper than 1024 px did before, and has no cracks. All creatures are made so. It takes a minute or two and
needs `pip install xatlas` in Blender's Python. The normal map is written for a renderer that
takes its frame from the UVs (Engine, three.js without tangents). `made.raw_url` in the recipe
says where fal keeps the raw model, and `--reduce` fetches it from there when `raw/` is empty.

**A model that will not get small** (`"remesh": 0.004` in the recipe's `reduce`, with `bake`): Trellis models are thousands of loose, crossing
sheets, and thinning stops at three to five times the budget (`within_budget` fails). `remesh` first draws one closed skin round them, a grid of
that share of the longest side, and thins the skin; the maps are baked from the raw model as always. 0.004 keeps mugs on a table, 0.007
the straw of a scarecrow. Each entry of `lods` may have a coarser one of its own (0.012, 0.02). For heaps, nests and rubble that should be solid inside use
`close` instead. For something one looks into (a cask, a hut) add `folds` 0.012 to 0.03: else its inside is baked black. A model that came back too dark gets `lighten` 0.7 to 0.9, one with too much colour `fade` (0 to 1, 1 is grey). Look at thin things afterwards: leaves of ivy
turn into thick ones (`prop_great_tun`, `prop_scarecrow_feather`).

**Several small things from one call** (a sheet): paint five small things side by side in one picture,
well apart, and have it modelled once (`"reduce": null` in that recipe: it only makes the raw model,
`assets/sources/strewn_sheet_a`). Each thing then has a source of its own whose recipe says
`"sheet": {"of": "<the sheet>", "box": [[x0, y0], [x1, y1]]}`, the rectangle it lies in seen from
above in metres of the raw model, and `fal3d.py <id> --reduce` cuts it out, bakes it and makes its LODs
(`prop_strewn_gear`). Fine for things that lie on the ground and are seen from a few metres.

The `mesh.source` generator reads that file without Blender, scales it to `height`, turns it by
`turn` degrees to face -Y, settles it, keeps its UVs and its maps (colour, metallic-roughness,
normal; the spec's material multiplies them, so white, roughness 1 and metallic 1 keep them), and
rigs it as a sculpt is rigged: `parts` are rough shapes (capsules, ellipsoids, cylinders, any
sculpt node) that say where each bone's flesh lies, `rig` places the bones and carries the parts,
and the kit derives the weights from them. The weights are bound on the welded surface, so
vertices split along a UV seam move as one, and shaded smooth over the seams. A reduced model also has seams whose two sides were thinned apart; open edges closer than a quarter of the median edge are welded for the weights too, when their bones are the same or joined (never across `apart`), or they would crack open into white lines when the body bends. The clips, `look` flags and `generate` checks are the
sculpt's. `creature_murkwatcher` is the example: 32 bones (body, collar, two feelers of three bones,
eight tentacles of three) and Idle, Drift, Lunge, Recoil, Death.

Props made this way (the Nomad Caravan Oasis set: `prop_orc_yurt`, `prop_caravan_cart`,
`prop_hide_rug`, `prop_pelt`, `prop_firewood_heap`, `prop_cook_spit`) use three more things:
- **`glow`** (a lantern's glass, a crystal, embers): picks the texels that give light by `hue`,
  `saturation`, `value` and how high they sit (`above`, metres over the foot), and writes them to an
  emissive map (`assetkit/glow.py`): `"glow": {"hue": [190, 230], "value": [0.5, 1], "above": 1.5,
  "strength": 3}`. The light has the surface's own colour (`prop_light_frost_rune_lantern.json`).
- A `pattern` on the slot's material paints its layers over the model's own colour map
  (`assetkit/weather.py`), at the 3D point each texel maps to: a `gradient` of dirt up the
  bottom 60 cm, soot under a crown, dust on tops, stains by `mottle`. No `relief` (a source has
  no exact shape).
- `tilt` (degrees about X) lays down a model made upright from a top-down picture (a rug), and
  `flatten` scales its heights only.
- Heaps, nests and rubble come back as thousands of loose scraps, open below, that thin no further:
  `"close": 0.0055` in the recipe's `reduce` wraps them in one skin first (cells of that share of the
  longest side; `prop_refuse_heap`).
- Distance versions: the recipe's `reduce.lods` writes `mesh_lod1.glb`, ... from the raw model,
  and the spec's `lods` name them: `{"max_triangles": N, "params": {"source": ".../mesh_lod1.glb"}}`.
  A level below a few thousand triangles may miss its budget (UV seams hold the decimation):
  raise it. Maps stay at 512 px or less (Arnd, 2026-12-14), the levels at 256 and 128.

What a generated model brings with it:
- It is open (thin strands, UV seams), so its spec sets `qa.require_manifold: false`, and `look`
  reports open edges and many parts: expected.
- Parts the model fused (a feeler lying along the tendrils, a hand resting on a thigh) cannot
  move apart without tearing. Let one bone carry both, keep that joint's turns small, or cut
  them apart: `apart: [["hand.L", "thigh.L"], ["hand.L", "hips"]]` (a `.L` pair stands for its
  `.R` twin too) removes every triangle that joins a vertex of one bone to a vertex of the
  other (a vertex belongs to the bone whose part is nearest) before the skin is bound. The gap
  sits where the two surfaces touched, usually hidden. `look` says where it still tears.
- `creature_redjaw_gnoll` is a biped made this way (a Hunyuan3D model from three views of a
  concept turnaround, `views` in its recipe): 19 bones with gait legs and a spear on the right
  hand, Idle, Walk, Run, Attack, Death; `apart` cuts the hands and the spear free of the hips.
- Wings, tails, anything that must later spread or fold: ask the concept for it spread out
  (wings straight out to the sides, like a T-pose). A model of folded wings fuses them to the
  body; spread ones come back as clean separate surfaces, and folding them is a turn.
  `creature_cliff_harpy` is that case: Meta Muse drew front and back modelling views from the
  harpy's concept sheet with the wings spread (a side view of spread wings came out wrong, so
  only the two are sent), three bones per arm-wing with flat ellipsoid `parts` over each panel
  of feathers (a capsule along the leading edge alone would leave the trailing feathers to the
  hips), and Idle (wings mantled), Walk, Fly, Attack and Death. Hunyuan paled the plumage; the
  material's `base_color` multiplies the maps back toward the sheet's greys.
- A creature holding a staff or a shield out to one side has its footprint off its body, and
  the left limbs would mirror onto the wrong place: `shift: [x, y]` moves the model after it is
  centred so the body's middle is at x = 0, and the spec sets `qa.require_origin_at_base:
  false` (the origin is the body, not the footprint). The Redjaw ranks and bosses
  (`creature_redjaw_pup`, `_scryer`, `_elite_guard`, `_shaman`, `creature_gnoll_grizzak`,
  `_snarltooth`, `_ironmaw`) are the scout's rig and clips fitted to seven more models: props
  on their own bones (club, staff, shield, keg, sword) with `apart` from the legs, a cloak's
  back carried by the chest (`cloak_hi`) so a swinging arm does not drag it, and Death keys
  raised until the body lies on the ground instead of in it.
- Four legs: a front, side and back set made a stubby, upright, egg-shaped rat (the front
  view of a long low animal hides its length), while one side-on picture alone gave a true one;
  `turn` faces it front if the model comes out sideways (`creature_wharf_rat`, `turn: -90`).
  `creature_cavern_rat` has 20 bones (three per leg, a four-bone tail) and Idle, Walk (a
  four-beat gait), Run (a bound), Attack (a lunge and bite) and Death (onto its side).
  `creature_forest_spider` has eight two-bone legs placed from the model itself (leg points
  grouped by their angle round the body: root nearest, knee highest, tip lowest) and a
  tetrapod Walk; `creature_adult_griffin` and `_young_griffin` are the four-legged rig with
  three wing bones a side, wings half folded on the ground and beating in Fly. The oozes
  (`creature_cellar_ooze`, `_cistern_ooze`, `creature_vat_slime`) are three stacked bones that
  wobble, surge, rear and slump; `creature_briar_spriggan` is the biped rig without a tail.
- Spectres hover: `creature_spectral_wraith`, `_blood_wraith`, `creature_pale_crown_banshee` and
  `creature_highland_spirit` have a biped's upper body over a robe carried by a two-bone chain
  down the middle (`skirt1`, `skirt2`) whose ripple is the cloth; thin legs inside go with it.
  Clips: Idle (a bob above the ground), Walk (a drift, robe trailing), Attack (both claws),
  Death (onto the face). Rags hanging from a forearm need their own part on it (`sleeve`), or
  they stay with the body and tear when the arm lifts. `creature_slate_gargoyle` is the biped
  with harpy-style wing bones added. `creature_blight_cinder_crust` and `_twisted` are human
  bipeds; fused baggy trousers want `["thigh.L", "thigh.R"]` in `apart` (a pair across the
  middle is its own mirror image). `creature_blight_ash_spire` stands rooted in its crystals:
  a still `root` bone carries the base, the body above it sways, rakes and slumps.
- A stray piece the model added (`creature_blight_twisted`'s hatchet floating beside the hand)
  goes with `drop`: boxes whose triangles are cut away. A leg left hanging short of its hip reaches it
  with `rejoin`: the loose piece nearest a point, stretched about it and moved.
- Variants: a spec with `params.base` (a rigged `mesh.source` creature) and `params.mutate`
  (`scale`, `bulk`, `bones` per group or bone, `tempo`) reuses the base's model, rig and clips,
  reshaped by its own skin weights. Size slows the clips by its square root (a giant takes longer
  steps and covers more ground per second, as real animals do) and every keyed pose keeps its
  height above the ground. `python tools/ag.py variant <base> --seed N` (or `--count`, `--scale
  2.5`, `--bone head=1.2`, `--tint r g b`) draws one from a seed and writes its spec;
  `creature_cavern_rat_giant`, `creature_redjaw_gnoll_v5` are examples. Details in
  `blender/generators/mesh_variant.py`.
- Other colours: `mutate.recolour` is a list of rules, each taking a colour range of the texture
  (a hue range, optionally narrowed by saturation and brightness) to a new colour with its
  shading kept, or turning its hue (`assetkit/recolour.py`). `python tools/ag.py palette <id>`
  lists a model's colour groups with the ranges that pick them; `ag.py variant ... --recolour
  0-70=#7a1a10` (repeatable, `,sat=LO-HI`, `,val=LO-HI`, `=+180` to turn) writes the rules.
  Examples: `creature_forest_spider_red`, `creature_vat_slime_purple`, and two gnoll clans,
  `creature_redjaw_gnoll_ashpelt` (grey fur, blue paint) and `_duskfang` (dark plum).
  Coats of one animal: `creature_house_cat_grey`, `_ginger` (a second rule turns the dark
  stripes of the same hue rust, picked by `val_range`) and `_black` (the white bib and paws are
  grey pixels, so they stay).
- The catalogue `assets/catalogue/creatures.json` lists every rigged creature with its name,
  height, clips and the ground speed of each stepping clip (what a game moves it by while the
  clip plays); `python tools/ag.py catalogue` rewrites it, and a test fails when it is stale.
- One model, one material: the reduction joins the meshes, and `mesh.source` reads one primitive.
- No `lods` yet: the source has one size. Reduce again (`--reduce`, a smaller `max_triangles`)
  for a lighter asset.

## Materials: recipes baked to textures

A material in a spec can carry a `pattern`: layers painted over its base colour and roughness,
each through a mask the kit computes from the surface. The backend bakes them into one colour
and one roughness texture per part, on the part's final mesh and UVs, and wires them into
every patterned slot. glTF carries the result; any engine shows it.

```json
"bark": {"base_color": [0.17, 0.11, 0.07, 1], "roughness": 0.92, "metallic": 0.0,
         "pattern": {"layers": [
           {"mottle":   {"color": [0.07, 0.045, 0.03], "scale": 7, "stretch": [1, 1, 6], "coverage": 0.45}},
           {"mottle":   {"color": [0.13, 0.19, 0.05], "scale": 4, "coverage": 0.22, "seed": 7}},
           {"cavities": {"color": [0.03, 0.02, 0.012], "radius": 0.05}},
           {"edges":    {"color": [0.3, 0.23, 0.15], "radius": 0.03, "amount": 0.45, "breakup": 0.6}}
         ]}}
```

Layers paint in order. Each has a `color` (linear 0..1, like `base_color`), an `amount`
(default 1), optionally a `roughness` it blends in too and a `relief` (metres, raised or sunk
where it paints; see "Normal maps" below). Distances are metres.

| Layer | Paints | Keys (defaults) |
| --- | --- | --- |
| `mottle` | patches of noise | `scale` features per metre (6), `coverage` 0..1 (0.5), `contrast` (2), `octaves` (3), `seed`, `stretch` [x, y, z] ([1, 1, 1]; [1, 1, 6] makes streaks six times taller) |
| `grain` | stripes | `spacing` (required), `axis` x, y, z (layers across that axis) or `radial` (rings round Z: a cut log), `warp` in spacings (1), `sharpness` (2: higher is thinner lines), `seed` |
| `spots` | round spots | `size` diameter (required), `spacing` on the surface (2 x size), `density` share of places with a spot (0.7), `softness` 0 crisp to 1 blurred (0.3), `seed` |
| `gradient` | a fade | `axis` (z), full at `from`, none at `to`: grime at the base, sun-bleached tops; `breakup` 0..1 makes the line ragged |
| `facing` | where the surface faces `direction` ([0, 0, 1]: up) within `angle` degrees (45), fading over `soft` more (20) | `breakup`, `scale`, `seed`: moss and snow on tops, dust on ledges, rust under overhangs ([0, 0, -1]) |
| `cells` | lines where cells `size` across meet, `width` wide (8% of size) | `fill` 0..1 paints each cell's inside by a random share: plates, scales, cracks, cobbles |
| `edges` | outward bends tighter than `radius` (0.05) | `breakup` 0..1 breaks the line with noise; worn, lighter edges |
| `cavities` | inward bends tighter than `radius` | the same keys; dirt in creases and joins |
| `inside` | wherever a `shape` is (a sculpt node, or `{"ref": part}` in a sculpt): `soft` metres of border (0.002), `grow` metres outward | painted bands, an emblem, eyes, rust patches: the border runs through the texture, so it is crisp and smooth at any triangle count, where a `paint` region follows the mesh |
| `bricks` | the mortar joints of a running bond: courses `size` [length, height] up Z, bricks running along both X and Y, so every wall face and corner shows the bond | `mortar` joint width (0.012; 0 for none), `fill` 0..1 paints each brick by a random share (a second `bricks` layer with `mortar: 0` and `fill` tints brick by brick), `seed`; with a negative `relief` the joints are sunk |

`edges` and `cavities` read the surface two ways, so they work on any mesh: smooth bends by
curvature (a sculpt's shoulders, where a leg joins the body), sharp ones by distance to the
crease (a crate's bevelled corners, which no vertex curvature sees). A right-angled edge reads
the same before and after a one-segment bevel.

**Tiles: `period`.** `"pattern": {"period": 2, "layers": [...]}` makes every layer repeat
every 2 m (or `[x, y, z]`, 0 for an axis that need not repeat): noise, cells, spots, grain and
bricks fit a whole number of features into the period (a 0.24 m brick becomes 0.25 m in a 2 m
period), so a tile 2 m long placed next to another shows one continuous wall. Bricks also line
up across a 90 degree turn (a corner tile); noise and cells do not, so keep them subtle where
turned tiles meet. `look kit:<name>` measures it.

A material's `alpha` (0..1, default 1) makes it see-through: glass, a membrane. It ships as
glTF `alphaMode: BLEND`, and the inspection sheet draws it as a fine checker so what is behind
it shows.

A material's `emission` (0..20, default 0) makes it give off its own base colour that strongly: lamp
glass, embers. It ships as glTF's `emissiveFactor` and strength; the inspection sheet does not show it.
Generated meshes (`mesh.source`) pick glowing texels with `glow` instead.

Patterns are written in the coordinates the asset was written in: a sculpt's patterns in its
shape's coordinates, before it is settled on the ground (the same as its rig). A kit generator
says where that origin went with `Part(..., pattern_origin=...)`. A part with a patterned slot
needs an `Unwrap` step.

How it is built:
- `assetkit/material.py` parses the pattern (standard library, so a spec fails before Blender
  starts) and evaluates it (numpy). `Surface` holds the mesh's curvature and creases.
- `assetkit/texbake.py` fills every texel inside a UV triangle with the pattern at the 3D point
  it maps to, grows each island 8 texels outward so filtering never reaches the empty gap, and
  picks the size: about 512 texels per metre, the nearest power of two, 256 to 1024 (a spec's
  `textures` changes both; see "LODs and close-ups").
- The backend (`_paint` in `blender/backend/__init__.py`) only reads the final mesh and UVs and
  wires two packed images. The kit does the baking, so the maps do not depend on the Blender
  version beyond the UV layout it unwraps.

What `look` shows:
- A kit asset's sheet evaluates the patterns at each pixel (no Blender, no UVs). The rig sheet
  does it at rest, so the patterns move with the skin.
- A shipped file's sheet (`--glb`) samples its base colour textures through its UVs. The two
  agree to within 8-bit rounding (median 0.002 on the stump), so the kit sheet is what ships.
- The report gives each layer's coverage, the share of its material it paints:
  `pattern bark: mottle 42%, mottle 20%, cavities 21%, edges 8%`, measured at points spread
  evenly over the surface (a 4 mm worn edge registers on a large flat face). A layer under 1% does not
  show (`spots` too small or sparse, `radius` too small for the mesh); over 90% hides every
  layer beneath it. Both are flagged.

### Normal maps: detail the triangles cannot hold

A sculpt ships its exact shape along with its mesh (`Part.shape`, the distance function it was
meshed from), and any pattern layer can take a `relief` in metres (`+` raised, `-` sunk:
`{"cells": {..., "relief": -0.003}}` cuts grooves between plates). Where either applies, the
kit bakes a tangent-space normal map: per texel, the point moves onto the exact surface and
takes its normal there, tilted by the relief's slope. It is baked against the shading frames
Blender computes (MikkTSpace tangents, `compat.corner_frames`) and the .glb stores the tangents,
so a viewer reads it back as baked: on `sculpt_barnacle_rock`, normals read back from the
shipped file lie 0.5 degrees (median) from the exact shape's, against 6.6 from the mesh alone.
So displacement noise, cup rims and small bumps show without more triangles. `ag.py look` lights
the kit sheet with the same normals.

Limits:
- Patterns are solid textures (they fill space, the surface cuts them), so a pattern has no
  idea which way a plank runs. Pick the `axis`/`stretch` that suits most faces.
- Detail finer than a texel (a 2 mm grain line at 512 texels per metre) aliases. Keep
  `spacing` above about 5 mm.
- `ag.py pack` (vertex colours, no textures) colours each vertex by its material's pattern
  there, so detail finer than the triangles is lost in a pack (no normal maps either).

Examples: `sculpt_tree_stump` (bark, moss, rings), `sculpt_boulder_mossy` (strata, lichen),
`sculpt_barnacle_rock` (moss creeping down by `facing`), `sculpt_cave_toad` (warts),
`creature_gloom_crawler` (chitin plates by `cells`), `crate_small` (grain, worn edges),
`prop_crypt_lantern` (rust, worn edges, glass).

## LODs and close-ups

Build the asset for the closest view it will get, and let `lods` make the distant versions:

```json
"textures": {"texels_per_metre": 1024, "max_size": 4096},
"lods": [{"max_triangles": 2400}, {"max_triangles": 900, "params": {"detail": 3}}]
```

- `max_triangles` (in the spec's `params` for a sculpt) is the asset's budget: spend it where a
  close-up must read (a hero prop, a creature the camera meets). A 40 000-triangle sculpt meshes in
  about a minute.
- `textures` sets how finely patterns are baked: `texels_per_metre` (512) and the largest map,
  `max_size` (1024; up to 4096).
- Each entry of `lods` is a lighter level, `<id>_lod1`, `<id>_lod2`, ...: its `max_triangles`
  (the QA budget, and the sculpt's own budget) and any `params` to override (an assembly's
  `detail`, its `bevel`), each level building on the one before. Its textures are half as dense
  per level unless it gives its own `textures`.
- `generate` builds every level after the asset, each through the same QA (skin against Blender,
  clips read back), into `<id>_lod1.glb`, ... . Every level keeps the materials, the skeleton and
  the clips, so a game swaps them in place. `look <id>_lod1` shows a level.

On `sculpt_cave_toad`: 4 900, 1 960 and 784 triangles, 1.7 MB, 0.76 MB and 0.33 MB.

## Looking at an asset

`assetview/` draws a nine-view inspection sheet and measures what pictures show badly. It uses
numpy and a small software rasterizer, not Blender, so a kit asset is drawn straight from its
generator in about a second:

```bash
python tools/ag.py look prop_shovel          # kit: from the generator, before bevel and unwrap
python tools/ag.py look prop_shovel --glb    # any asset: from the shipped .glb
python tools/ag.py look prop_shovel --json   # structured JSON: bounds, tris, part_list, watertight, flags
```

The console report stays compact (one summary line of dimensions, triangles, parts and
watertightness when clean, followed only by `flag: ...` lines when something is wrong: floating
parts, open edges, inside-out shells, tipping balance, z-fighting, or invisible pattern layers).
Pass `--json` for the full machine-readable breakdown (`bounds_m`, `part_list`, `patterns`,
`balance`, `flags`).

The colour views are lit as the asset ships: smooth where its shading is smooth, hard at
creases and on flat parts (a kit asset by its shading steps, a shipped file by its own
normals). The wire and facing views stay flat per triangle, to show the topology.

Every `generate` writes the same sheet from the shipped file (`assets/out/look/<id>.png`) and adds
its measurements to the report: size, triangles per material, parts, floating parts (not on the
ground and touching nothing that is), open edges, inside-out parts, and balance (centre of mass
against the hull of the footing). These are measurements, not gates: a chain hangs and a
bracket sits on a wall on purpose.

`z-fighting 64.8 cm2 at (-0.28, 0.25, 0.49)`: faces of two different parts lie in one plane,
facing the same way, and overlap; no renderer can tell which is in front, so that area
flickers. A plank flush with its frame, two crossed beams of the same width, a trim plate at
the wall's own depth. The FACING view marks them yellow. Move one part a millimetre or more,
or make one a little narrower. (Faces resting on the ground, or sealed behind a third part
pressed flat against them, are left out: nobody sees them.)

### Kits: assets that go together

A kit places several assets and looks at them as one: `assets/kits/<name>.json`,

```json
{"place": [
  {"asset": "tile_brick_wall", "at": [-2, 0, 0]},
  {"asset": "tile_brick_wall", "at": [0, 0, 0]},
  {"asset": "tile_brick_corner", "at": [2, 0, 0]},
  {"asset": "tile_brick_wall", "at": [2, 2, 0], "turn": 90}
]}
```

`python tools/ag.py look kit:brick_wall_run` draws the sheet (`assets/out/look/kit_<name>.png`)
with every asset painted in its own frame, as the game will show them, and adds a line per
joint between neighbours:

```
joint tile_brick_wall#2 | tile_brick_corner#3 at x = 1.00: meets cleanly
joint loose_tile#1 | loose_tile#2 at x = 1.00: 3.0 mm gap; pattern steps along 9% of it: give the pattern a `period` the tiles fit (the grid step)
```

A gap shows a crack of light, an overlap z-fights (the header says where); a pattern that
steps along more than 5% of a joint reads as a seam.

The sheet found an inside-out shovel blade that every QA gate passed (QA checks the whole mesh's
volume; one inverted shell hid in the positive total). The kit tests now hold every shell.

## Writing a kit generator

1. Parse `spec.params` with the strict helpers in `blender/lib/spec.py`, as before.
2. Build with `MeshBuilder` and `assetkit.shells`; vary with `random.Random(seed)` and
   `assetkit.noise`.
3. Return an `Asset`. Finish with the steps the old `apply_bevel -> shade_flat -> unwrap`
   chain did, in the same order.
4. Register it in `blender/lib/registry.py` and add its name to `KIT_GENERATORS`.
5. `python tools/test.py --slow` (every kit spec), then `python tools/ag.py generate <id>` and look at the
   previews, as for any asset.

Reference: `blender/generators/hard_surface_crate.py` (boxes and a bevel) and
`blender/generators/prop_kit.py` (shells, noise, a per-vertex shade).

## Growing the kit

When a generator needs something the kit lacks (a boolean, a modifier, a new kind of map):

- If it is geometry, prefer plain Python in `assetkit` (testable, version-proof).
- If it needs Blender, add a step (a frozen dataclass in `assetkit/asset.py`) and carry it
  out in `blender/backend/__init__.py`. The step names the result, not the Blender operator.
- Adding is not breaking. Renaming or changing what an export means bumps `API_VERSION` and
  moves every kit generator along in the same change.

Not in the kit: Blender node-tree materials. The generators built on those
(`nature.rock`, `hard_surface.kit_cell`) and the older creature generators (`creature.*`, with
their own rigs) stay on `bpy`. Sculpted creatures are rigged and animated by the kit, and kit
materials are recipes baked to textures.
