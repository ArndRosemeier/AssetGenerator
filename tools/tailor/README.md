# Tailor: clothes and suits made from code

Garments cut round the base body of Actors, draped by a cloth simulation so that their folds are real, and baked to
maps. No scan and no AI 3D model. The first wardrobe is the near future: a pressure suit, ship crews, a fleet, city
clothes, a jungle colony and a spaceport. In Actors they are `near-future` outfits; they fit its MetaHumans too.

| File | What it holds |
| --- | --- |
| `body.py` | the base body of an Actors pack as a distance field, its bones, arms and legs as curves |
| `suit.py` | the pressure suit: soft suit, chest shell with pack, gloves, helmet, visor, cap |
| `wardrobe.py` | `CUTS` (coveralls, jackets, trousers, dresses ...), `SHOES` and a hat, each one row of numbers; `Tailor` cuts them |
| `cloth.py` | the cloth: stretch, bend and contact with the body, compiled with numba |
| `make.py` | surfaces, cuts, hems, fewer triangles, unwrap (Blender) and the bake to colour, normal, ORM and glow |
| `clay.py`, `looks.py`, `weave.py` | shapes, materials, and threads, seams and stitches |
| `bundle.py` | ties each garment to the body's skin and writes what Actors imports |
| `shoot.py` | Cycles pictures, for looking only |

```bash
pip install bpy==4.5.* numpy numba scipy scikit-image fast-simplification xatlas pillow   # Python 3.11
P=<Actors>/apps/viewer/public/packs/human   # a built human pack: the body the clothes are cut round
python -m tools.tailor.suit assets/out/tailor $P body,shell,gloves,helmet,cap,visor 1
python -m tools.tailor.wardrobe assets/out/tailor $P crew-jacket,slim-trousers 1   # 40 s to 3 minutes each; 0.5 is a quick draft
python -m tools.tailor.bundle assets/out/tailor $P assets/out/tailored
(cd <Actors> && npm run import:tailored -- --bundle <this repo>/assets/out/tailored)
```

**A new garment** is a new row in `CUTS`: what it covers, colours, ease (how far off the skin), hem, sleeve, collar,
fullness and stiffness of the cloth, pockets and zips. Look at it on a walking and a sitting figure, not only standing
(Actors: `apps/viewer/scripts/outfit-sheet.mjs`, `mh-wardrobe.mjs`).

Things that went wrong once:

- Trousers need their legs apart from just under the crotch (`Suit.inseam`), or cloth grown together webs in a stride.
- A hem's lining must hang on the same skin as the cloth in front of it (`bundle.ride`), or it comes through.
- Garments are published for Actors as one archive on a release (`tailored-data-<n>` in Actors), not in git.
