# Beasts: big animals made from code

One large animal, sculpted, skinned, rigged and animated by this package alone: no scan and no AI 3D model.
The first is the **crestback**, a beaked plant eater about 9 m long (90,000 triangles, 45 bones, eleven clips,
six coats, three levels of detail). It is a close-up hero animal. For small creatures use an `organic.sculpt` spec.

| File | What it holds |
| --- | --- |
| `crestback.py` | the animal: joints, head, every form of the body, in metres |
| `field.py` | the clay: ellipsoids, round cones and lofts pressed together, compiled with numba |
| `folds.py` | creases (drawn in the skin) and big rolls (in the mesh) where the body bends |
| `build.py` | steps `dense` (6 mm mesh), `folds`, `near`, `mid`, `far` (fewer triangles, three texture sets: head, trunk, legs) |
| `coats.py` | what differs between individuals, as data |
| `skin.py` | single scales, folds, horn and colour, baked to colour, normal and ORM maps |
| `motion.py` | bones, weights and clips; the trunk's play comes from a horse, the legs are solved so feet stay planted |
| `ship.py` | eyes, lids, teeth, tongue, and the .glb |
| `shot.py` | Cycles pictures, for looking only |

```bash
pip install bpy==4.5.* numpy numba scipy scikit-image fast-simplification xatlas pillow   # Python 3.11
O=assets/out/crestback
python -m tools.beasts.build $O dense folds near mid far              # 2 to 3 minutes on 4 cores
python -m tools.beasts.skin $O all near:4096 mid:3072 far:2048        # every coat; about 10 minutes
python -m tools.beasts.ship $O horse.glb clips near:bull:2048 mid:bull:1024 far:bull:512    # crestback_bull_near.glb, ...
```

Bake larger than you ship: `ship` shrinks the maps, and a map baked at its final size is grainy.

| Level | Triangles | Maps | Meant for |
| --- | --- | --- | --- |
| `near` | 90,000 | 2K or 4K, 3 sets | close enough to touch |
| `mid` | 16,000 | 1K | a few body lengths away |
| `far` | 4,800 | 512 | the far side of a clearing and beyond |

All levels have the same bones and clips, so an engine can swap one for another in the middle of a step
(Engine: `World::set_animated_model`, or `CrowdProfile::far_model`).

**Coats** (`coats.py`): `bull`, `cow`, `old` (scarred), `russet`, `wallower` (dried mud), `calf`. A coat is a list of
colours and amounts; all share the normal and ORM maps. The calf also has a bigger head; draw it at about 0.42.

**Clips**: `Idle`, `Walk` (1.03 m/s), `Run` (3.99 m/s), `TurnLeft` and `TurnRight` (on the spot, 20 degrees a second),
`Eat`, `Bellow`, `LieDown`, `Rest`, `GetUp`, `Die`. All in place: the game moves and turns the animal at these speeds.
`LieDown`, `GetUp` and `Die` are played once. `motion.Hide` feels the ground with the skin, so bellies, feet and tails
lie on it.

`horse.glb` is Mesh2Motion's rigged horse (CC0), the skeleton the horse and the cow in Actors share. Actors'
`tools/import-animals/src/source.ts` names the pinned commit and fetches it.

**A second animal** is a second file like `crestback.py` and its own paint in `skin.py`; `field`, `mesh` and the bake
stay as they are. `build`, `folds` and `motion` still name the crestback, so split what differs then.

What helped: look at the clay from every side before any skin; draw a target by letting an image model repaint the
clay render (same camera, every shape kept); give folds and scales their own directions and sizes, because anything
parallel and even reads as plastic.

Not there yet: a limp or a flinch, swimming, and young with a body of their own.
