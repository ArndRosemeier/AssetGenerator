# Fresh review, and faces nobody sees

Two opt-in tools taken from [blender-to-web](https://github.com/cth9191/blender-to-web) (MIT),
evaluated in December 2026. Neither runs by default and neither changes an asset.

## A fresh judge against a reference

The agent that built an asset is the worst judge of it: it knows what it meant, so it sees it.
The look sheet catches what can be measured (floating parts, holes, tipping over). Whether an
asset *looks good enough* needs a reviewer that built nothing, is told nothing about how it was
made, and is held to a rule written down before it looks.

Use it when an asset matters (a hero prop, a set piece) or when changes stop obviously helping.

### 1. The brief, written before the first round

```
python tools/ag.py review <id> --init        # writes assets/reviews/<id>.json
```

Fill in `feel`: what the asset is, where it is seen (distance, light), and the level of finish.
Keep the default criteria (silhouette, form, material, detail, finish) or write your own, and
set `pass`: by default each of 2 judges must give 7 or more overall and no criterion under 6.
**Do not change the pass rule after round 1.** If scores stall for two rounds, change the
approach, not the bar.

### 2. The reference image

A picture of the intended look and level of finish: not a design to copy. Generate one with
the OpenRouter skill (Meta Muse) and save it as `assets/reviews/<id>/reference.*`; record the
prompt and model under `reference_source` in the brief, so it can be made again:

```
Product shot of a single 3D game prop: <what it is, size, its parts and materials, its wear>.
Three-quarter view from slightly above, whole object in frame, plain neutral grey background,
soft even studio light, high-quality stylised-realistic game art, no text, no logos.
```

Make the reference **before** building where you can: drawn afterwards from the spec, it tends
to copy the asset's own weak points. Look at it yourself before using it. A reference that is
someone else's work stays out of the repo.

Worked example: `assets/reviews/prop_crypt_lantern.json`.

### 3. A round

```
python tools/ag.py review <id>
```

writes `assets/out/review/<id>/round<N>/`: the reference, clean pictures of the asset (hero,
back and low, anti-aliased, no grids or labels, from the generator for a kit asset or from the
shipped .glb with `--glb`), the Cycles previews if `generate` made them, and `prompt.md`.

Start **two fresh subagents**, each with the prompt exactly as written and nothing else: no
spec, no build notes, no earlier rounds, no hint of what you hope. They write
`judge-<n>.md` beside the pictures. Apply the pass rule as written. A fail gives you each
judge's three most damaging things: those are the next changes to the spec. Each round gets
new judges.

### 4. Before and after, blind

To ask "is it better now than before my change?":

```
python tools/ag.py review <id> --snapshot before    # before the change
# ... change the spec ...
python tools/ag.py review <id> --against before     # A and B, shuffled
```

The judges see `A_*.png` and `B_*.png` only. Which one is now is in
`assets/out/review/<id>/round<N>.key.json`, outside the folder they open: read it after
they answer.

### What a judge cannot tell you

Judges read still pictures. They cannot see motion, the asset in the game's own light, or how
it reads at play distance; say so when you report. A pass means "ready to show Arnd", not
"approved".

## Faces nobody can see

```
python tools/ag.py cull <id>            # from every direction
python tools/ag.py cull <id> --upper    # only from above the ground: a prop that stays on a floor
```

Counts the triangles that no view from 48 directions shows: insides of parts, faces pressed
into other parts, bottoms on the floor (`--upper`). It writes `assets/out/look/<id>_cull.png`
(whole model above, culled below, drawn with the same normals) and the number of pixels that
differ, which should be 0. It changes nothing: the function (`assetview.cull.seen_faces`) is
there for an export or pack step that wants it.

Measured on kit props (Dec 2026, whole sphere / `--upper`): skull 21% / 25%, niche bones
17% / 20%, crypt lantern 8% / 11%, inn bar counter 4% / 16%, barrel 4% / 12%, chain 1%,
bucket 0% / 4%, crate 11% / 27%. Our assets are not made of hundreds of overlapping parts, so
the saving is modest: worth it for a pack of many floor props, not as a default.

The proof matters. With `--upper` the barrel's proof differed in 40 pixels: inner faces seen
through the narrow gaps between staves, which no direction happened to look along. More
directions (`--directions 96`) shrank it to 13, not to 0. Pixels that differ mean the
cut is not safe for that asset as it stands.

If you wire it into an export:

- Cull **after** QA: the result has open edges by design, and QA wants closed parts.
- Keep the normals from before the cut, or shading changes where a hidden face shared a
  vertex with a seen one.
- Only for assets that never come apart or move relative to their parts. Nothing rigged.
- A face seen only through a narrow slot can fall between directions: look at the proof.
- Faces lying exactly on another face are kept, and at grazing angles a doubtful face is kept.

## Not adopted (yet)

- **meshopt compression with quantization** (`gltf-transform meshopt`): smaller glbs and
  faster loading, no fps gain. Worth doing at delivery time when a consumer loads many glbs;
  MasterWorld loads few today. Like Draco, apply it downstream, once.
- Parallel builder agents, rented-GPU film rendering and web-page patterns: built for a
  single film-quality model, not a library of game assets.
