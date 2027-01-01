# Beasts: big animals made from code

One large animal, sculpted, skinned, rigged and animated by this package alone: no scan and no AI 3D model.
The first is the **crestback**, a beaked plant eater about 9 m long (90,000 triangles, 45 bones, four clips:
`Idle`, `Walk`, `Eat`, `Bellow`). It is a close-up hero animal. For small creatures use an `organic.sculpt` spec.

| File | What it holds |
| --- | --- |
| `crestback.py` | the animal: joints, head, every form of the body, in metres |
| `field.py` | the clay: ellipsoids, round cones and lofts pressed together, compiled with numba |
| `folds.py` | creases (drawn in the skin) and big rolls (in the mesh) where the body bends |
| `build.py` | steps `dense` (6 mm mesh), `folds`, `game` (fewer triangles, three texture sets: head, trunk, legs) |
| `skin.py` | single scales, folds, horn and colour, baked to colour, normal and ORM maps |
| `motion.py` | bones, weights and clips; the trunk's play comes from a horse, the legs are solved so feet stay planted |
| `ship.py` | eyes, lids, teeth, tongue, and the .glb |
| `shot.py` | Cycles pictures, for looking only |

```bash
pip install bpy==4.5.* numpy numba scipy scikit-image fast-simplification xatlas pillow   # Python 3.11
python -m tools.beasts.build assets/out/crestback dense folds game         # about 3 minutes on 4 cores
python -m tools.beasts.skin assets/out/crestback 4096 0,1,2                # 2048 is much quicker
python -m tools.beasts.ship assets/out/crestback horse.glb assets/out/crestback/crestback.glb 4096
```

`horse.glb` is Mesh2Motion's rigged horse (CC0), the skeleton the horse and the cow in Actors share. Actors'
`tools/import-animals/src/source.ts` names the pinned commit and fetches it.

**A second animal** is a second file like `crestback.py` and its own paint in `skin.py`; `field`, `mesh` and the bake
stay as they are. `build`, `folds` and `motion` still name the crestback, so split what differs then.

What helped: look at the clay from every side before any skin; draw a target by letting an image model repaint the
clay render (same camera, every shape kept); give folds and scales their own directions and sizes, because anything
parallel and even reads as plastic.

Not there yet: no distant levels (`lods`), no run, turn, lie-down or death clip.
