#!/usr/bin/env python3
"""Make a source mesh for a `mesh.source` spec with fal.ai: a concept picture, a 3D model of it,
reduced to game size. Standard library only (plus Blender for the reduction).

    python tools/fal3d.py creature_murkwatcher             concept (if none yet), model, reduce
    python tools/fal3d.py creature_murkwatcher --concept   a new concept picture only, to look at
    python tools/fal3d.py creature_murkwatcher --model     a new model from the committed concept
    python tools/fal3d.py creature_murkwatcher --reduce    reduce the last raw model again (fetched
                                                           once more from fal when it is gone)

The recipe is `assets/sources/<id>/recipe.json`:

    {"concept": {"model": "fal-ai/flux/schnell", "args": {"prompt": "...", "seed": 21,
                 "num_images": 4}, "pick": 2},
     "mesh":    {"model": "fal-ai/hunyuan3d-v3/image-to-3d", "image_arg": "input_image_url",
                 "args": {"generate_type": "Normal", "enable_pbr": true},
                 "views": {"left_image_url": "concept_left.jpg", "back_image_url": "concept_back.jpg"}},
     "reduce":  {"max_triangles": 12000, "texture_size": 1024,
                 "bake": true, "lods": [{"max_triangles": 4000}, {"max_triangles": 1200}]}}

`reduce.bake` (optional) unwraps the reduced mesh anew and bakes the raw model's colours, shape
(a normal map) and folds (occlusion) into its maps: much sharper than its old maps shrunk, with
the same triangles. A minute or two each; needs `pip install xatlas` in Blender's Python.

`reduce.close` (optional, with `bake`; 0.006 is a good start) wraps the raw model's loose
scraps in one skin with cells of that share of its longest side: for heaps, nests and rubble, whose
thousand pieces thin no further and are open below.

`reduce.cut` (optional) takes parts away that the game adds as models of their own (lamps in a tree):
boxes from low to high corner in the raw model's metres, Z up.

`reduce.remesh` (optional, with `bake`; 0.004 is a good start, a level of `lods` may have a coarser one) is
the same for figures and furniture: a thin skin round every sheet, so what is hollow stays hollow.

`reduce.folds` (optional, with `bake`; 0.03 is a good start) is how near something must be to darken a spot,
for things one looks into: without it the inside of a cask is black.

`reduce.lods` (optional) also writes `mesh_lod1.glb`, ... from the raw model (maps half as large, at least 128 px,
per level unless a level gives `texture_size`); the spec's `lods` name them with
`"params": {"source": ".../mesh_lod1.glb"}`.

Several small things can share one model: a picture with wide gaps between them comes back as
loose pieces. Such a sheet is a source of its own (`"reduce": null`: `--model` only makes it), and
each thing's recipe cuts its piece out of the sheet's raw model with `--reduce`:

    {"sheet": {"of": "strewn_sheet_a", "box": [[-0.6, -0.32], [-0.14, -0.1]]},
     "reduce": {"max_triangles": 900, "texture_size": 256, "bake": true}}

`box` is the piece's place in plan (x, y; Z up, as `reduce_source` prints it).

`views` (optional) sends more pictures of the same creature, such as a turnaround's side and back
(Hunyuan3D v3: left_image_url, right_image_url, back_image_url); a concept you made elsewhere is
used as it is when `concept.jpg` already exists (the recipe then needs no `concept` step).

It writes `concept.jpg` (the picked picture), `raw/model.glb` (as fal sent it; git-ignored),
`mesh.glb` (reduced: commit it) and `made` in the recipe (what each call cost, and `raw_url`,
where fal keeps the raw model). A model comes out
different each time, so the committed `mesh.glb` is the source of truth, like a scan.

The key comes from FAL_KEY (or FAL_AI_KEY). It is sent to fal.ai only, never written anywhere.
Prices are fal's list prices as of 2026-12 (see PRICES); fal's dashboard has the real charges.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

QUEUE = "https://queue.fal.run"
#: USD per call at fal's list prices (2026-12), for the cost note in the recipe.
PRICES = {
    "fal-ai/flux/schnell": 0.003,  # per megapixel and picture
    "fal-ai/trellis": 0.02,
    "fal-ai/trellis-2": 0.30,  # at 1024p
    "fal-ai/hunyuan3d-v3/image-to-3d": 0.375,  # Normal; +0.15 each for PBR, multi-view, face_count
}


def _key() -> str:
    key = os.environ.get("FAL_KEY") or os.environ.get("FAL_AI_KEY")
    if not key:
        raise SystemExit("Set FAL_KEY (or FAL_AI_KEY) to your fal.ai key")
    return key


def _request(url: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET")
    request.add_header("Authorization", f"Key {_key()}")
    request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"fal.ai said {exc.code} for {url}: {exc.read().decode(errors='replace')[:800]}") from exc


def run(model: str, args: dict, wait_s: float = 3600.0, kept: Path | None = None) -> dict:
    """Queue a fal.ai call and wait for its result.

    `kept` is a file that remembers a call still in fal's queue: when the wait was cut short, the
    next run picks that call up instead of paying for a second one.
    """
    if kept and kept.is_file():
        queued = json.loads(kept.read_text(encoding="utf-8"))
        print(f"  {model}: picking up the call from before ({kept})", flush=True)
    else:
        queued = _request(f"{QUEUE}/{model}", args)
        if kept:
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps(queued), encoding="utf-8")
    status_url, response_url = queued["status_url"], queued["response_url"]
    started = time.monotonic()
    while True:
        status = _request(status_url)
        if status.get("status") == "COMPLETED":
            break
        if time.monotonic() - started > wait_s:
            again = "; run it again to go on waiting" if kept else ""
            raise SystemExit(f"{model}: still {status.get('status')} after {wait_s:.0f} s{again}")
        time.sleep(3.0)
    print(f"  {model}: {time.monotonic() - started:.0f} s")
    result = _request(response_url)
    if kept:
        kept.unlink()
    return result


def _download(url: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=300) as response:
        path.write_bytes(response.read())


def concept(folder: Path, recipe: dict) -> None:
    step = recipe["concept"]
    result = run(step["model"], step["args"])
    images = result["images"]
    for i, image in enumerate(images):
        _download(image["url"], folder / "raw" / f"concept_{i}.jpg")
    pick = int(step.get("pick", 0))
    (folder / "concept.jpg").write_bytes((folder / "raw" / f"concept_{pick}.jpg").read_bytes())
    megapixels = images[0]["width"] * images[0]["height"] / 1e6
    _note(recipe, "concept", PRICES.get(step["model"], 0.0) * megapixels * len(images))
    print(f"  {len(images)} pictures in {folder / 'raw'}; picked {pick} as concept.jpg (change `pick` to choose)")


def _data_url(picture: Path) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(picture.read_bytes()).decode()


def model(folder: Path, recipe: dict) -> None:
    step = recipe["mesh"]
    picture = folder / "concept.jpg"
    if not picture.is_file():
        raise SystemExit(f"No {picture}: make one with --concept first")
    args = {step.get("image_arg", "image_url"): _data_url(picture), **step.get("args", {})}
    # More views of the same creature (a turnaround's side and back): {"left_image_url":
    # "concept_left.jpg", ...}. Hunyuan3D v3 takes left, right and back views.
    for arg, name in step.get("views", {}).items():
        view = folder / name
        if not view.is_file():
            raise SystemExit(f"No {view} (named in the recipe's mesh.views)")
        args[arg] = _data_url(view)
    result = run(step["model"], args, kept=folder / "raw" / "queued.json")
    found = result.get("model_glb") or result.get("model_mesh")
    if not found:
        raise SystemExit(f"{step['model']} sent no model: {sorted(result)}")
    _download(found["url"], folder / "raw" / "model.glb")
    recipe.setdefault("made", {})["raw_url"] = found["url"]
    args = step.get("args", {})
    extras = 0.0
    if "hunyuan" in step["model"]:
        extras = sum(0.15 for flag in ("enable_pbr", "face_count") if args.get(flag))
        extras += 0.15 if step.get("views") else 0.0  # multi-view
    _note(recipe, "mesh", PRICES.get(step["model"], 0.0) + extras)


def reduce(folder: Path, recipe: dict) -> None:
    import blenderctl

    sheet = recipe.get("sheet")
    if sheet:  # one thing of several in another source's model
        folder_of_raw = folder.parent / sheet["of"]
        made = json.loads((folder_of_raw / "recipe.json").read_text()).get("made", {})
    else:
        folder_of_raw, made = folder, recipe.get("made", {})
    raw = folder_of_raw / "raw" / "model.glb"
    url = made.get("raw_url")
    if not raw.is_file():
        if not url:
            raise SystemExit(f"No {raw}: make a model first")
        _download(url, raw)
    step = recipe.get("reduce", {})
    bake = bool(step.get("bake", False))
    box = sheet["box"] if sheet else None
    report = blenderctl.run_entrypoint(
        blenderctl.require_blender(),
        "reduce_source",
        {
            "in": str(raw),
            "out": str(folder / "mesh.glb"),
            "max_triangles": int(step.get("max_triangles", 12000)),
            "texture_size": int(step.get("texture_size", 1024)),
            "bake": bake,
            "remesh": step.get("remesh"),
            "cut": step.get("cut"),
            "box": box,
            "close": step.get("close"),
            "folds": step.get("folds"),
            "lighten": step.get("lighten"),
            "fade": step.get("fade"),
        },
    ).report
    if not report.get("ok"):
        raise SystemExit(f"reduce failed: {json.dumps(report, indent=2)[:2000]}")
    stats = report["stats"]
    recipe.setdefault("made", {})["triangles_raw"] = stats["triangles_before"]
    print(f"  {stats['triangles_before']} -> {stats['triangles']} triangles; {'; '.join(stats['images'])}")
    # Distance versions, each reduced from the raw model (not from the level before), so a
    # spec's `lods` can name them: {"max_triangles": N, "params": {"source": ".../mesh_lod1.glb"}}.
    for level, lod in enumerate(step.get("lods", []), start=1):
        out = folder / f"mesh_lod{level}.glb"
        report = blenderctl.run_entrypoint(
            blenderctl.require_blender(),
            "reduce_source",
            {
                "in": str(raw),
                "out": str(out),
                "max_triangles": int(lod["max_triangles"]),
                "texture_size": int(lod.get("texture_size", max(128, int(step.get("texture_size", 1024)) // 2**level))),
                "bake": bake,
                "remesh": lod.get("remesh", step.get("remesh")),
                "cut": step.get("cut"),
                "box": box,
                "close": step.get("close"),
                "folds": step.get("folds"),
                "lighten": step.get("lighten"),
                "fade": step.get("fade"),
            },
        ).report
        if not report.get("ok"):
            raise SystemExit(f"reduce of LOD {level} failed: {json.dumps(report, indent=2)[:2000]}")
        print(f"  LOD {level}: {report['stats']['triangles']} triangles -> {out.name}")


def _note(recipe: dict, step: str, usd: float) -> None:
    made = recipe.setdefault("made", {})
    made["date"] = date.today().isoformat()
    made.setdefault("cost_usd", {})[step] = round(usd, 4)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("asset_id")
    only = parser.add_mutually_exclusive_group()
    only.add_argument("--concept", action="store_true", help="a new concept picture only")
    only.add_argument("--model", action="store_true", help="a new model from the committed concept, then reduce")
    only.add_argument("--reduce", action="store_true", help="reduce the last raw model again")
    args = parser.parse_args()

    folder = ROOT / "assets" / "sources" / args.asset_id
    recipe_path = folder / "recipe.json"
    if not recipe_path.is_file():
        raise SystemExit(f"No recipe at {recipe_path}")
    recipe = json.loads(recipe_path.read_text(encoding="utf-8"))
    try:
        if args.concept or not (args.model or args.reduce or (folder / "concept.jpg").is_file()):
            concept(folder, recipe)
            if args.concept:
                return
        if not args.reduce:
            model(folder, recipe)
        if recipe.get("reduce", {}) is None:  # a sheet: its pieces are reduced by their own recipes
            return
        reduce(folder, recipe)
    finally:
        recipe_path.write_text(json.dumps(recipe, indent=2) + "\n", encoding="utf-8")
    print(f"-> {folder / 'mesh.glb'}: now `python tools/ag.py look {args.asset_id}`")


if __name__ == "__main__":
    main()
