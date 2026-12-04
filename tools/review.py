"""A fresh judge's review of an asset: the files a reviewer may open, and nothing else.

The agent that built an asset is the worst judge of it: it knows what it meant. This makes a
round for a reviewer that built nothing (a fresh subagent): clean pictures of the asset, the
reference images that show the intended look, and a filled-in prompt with the criteria and the
pass rule, written down in the brief before the first round.

    python tools/ag.py review <id> --init            write assets/reviews/<id>.json to fill in
    python tools/ag.py review <id>                   a round against the brief's reference images
    python tools/ag.py review <id> --snapshot before keep today's pictures under a name
    python tools/ag.py review <id> --against before  blind A/B: is the asset now better than then?

Everything goes to assets/out/review/<id>/ (not committed). The brief and its reference images
(assets/reviews/) are committed. See docs/REVIEW.md.
"""

from __future__ import annotations

import importlib
import json
import secrets
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BRIEF_DIR = REPO_ROOT / "assets" / "reviews"
SPEC_DIR = REPO_ROOT / "assets" / "specs"
PLACEHOLDER = "TODO"
DEFAULT_NOTE = "The reference shows the intended look and level of finish, not a design to copy."

DEFAULT_CRITERIA = [
    {
        "name": "silhouette",
        "question": "Does the outline read as the thing at a glance, with believable proportions?",
    },
    {
        "name": "form",
        "question": "Do the parts have weight, thickness and sensible joins, or do they look thin, "
        "pasted on or floating?",
    },
    {
        "name": "material",
        "question": "Do the surfaces read as their materials (wood, iron, stone, cloth), with wear "
        "where use and weather would put it?",
    },
    {
        "name": "detail",
        "question": "Is the detail where the eye goes, at a level that matches the reference, "
        "without noise or clutter?",
    },
    {"name": "finish", "question": "Taken as a whole, how close is it to the reference's level of finish?"},
]


class ReviewError(Exception):
    pass


def brief_path(asset_id: str) -> Path:
    return BRIEF_DIR / f"{asset_id}.json"


def init_brief(asset_id: str) -> Path:
    path = brief_path(asset_id)
    if path.exists():
        raise ReviewError(
            f"{path.relative_to(REPO_ROOT)} exists already; edit it (the pass rule is never "
            "changed after round 1)"
        )
    brief = {
        "feel": f"{PLACEHOLDER}: one paragraph. What the asset is, where it is seen (distance, light), "
        "and the "
        "level of finish it is after.",
        "reference": [f"assets/reviews/{asset_id}/reference.png"],
        "reference_note": DEFAULT_NOTE,
        "criteria": DEFAULT_CRITERIA,
        "pass": {"judges": 2, "overall": 7, "criterion": 6},
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(brief, indent=2) + "\n", encoding="utf-8")
    return path


def load_brief(asset_id: str) -> dict:
    path = brief_path(asset_id)
    if not path.is_file():
        raise ReviewError(
            f"no brief for {asset_id}: run `python tools/ag.py review {asset_id} --init`, fill in "
            f"{path.relative_to(REPO_ROOT)} and add a reference image first"
        )
    brief = json.loads(path.read_text(encoding="utf-8"))
    if PLACEHOLDER in json.dumps(brief):
        raise ReviewError(
            f"{path.relative_to(REPO_ROOT)} still has {PLACEHOLDER} in it: fill in the feel "
            "before the first round"
        )
    for key in ("feel", "criteria", "pass"):
        if key not in brief:
            raise ReviewError(f"{path.relative_to(REPO_ROOT)} has no '{key}'")
    return brief


def candidate_images(asset_id: str, out_dir: Path, from_shipped: bool, size: int) -> dict:
    """Clean views of the asset: from the generator for a kit asset, else from its shipped .glb."""
    from assetview import from_asset, from_glb
    from assetview.views import clean_views
    from blender.lib.registry import KIT_GENERATORS, resolve_generator_module
    from blender.lib.spec import load_spec

    spec = load_spec(SPEC_DIR / f"{asset_id}.json")
    if spec.generator in KIT_GENERATORS and not from_shipped:
        module = importlib.import_module(resolve_generator_module(spec.generator))
        model = from_asset(module.build(spec))
    else:
        glb = out_dir / spec.glb_name
        if not glb.is_file():
            raise ReviewError(f"{glb} does not exist yet: run `python tools/ag.py generate {asset_id}` first")
        model = from_glb(glb)
    return clean_views(model, size)


def _write_views(images: dict, folder: Path, prefix: str) -> list[Path]:
    from assetview import write_png

    written = []
    for name, image in images.items():
        path = folder / f"{prefix}{name}.png"
        write_png(path, image)
        written.append(path)
    return written


def _renders(asset_id: str, out_dir: Path) -> list[Path]:
    """Cycles previews from `generate`, if any: they show materials and light better than the rasterizer."""
    return sorted((out_dir / "previews").glob(f"{asset_id}_*.png"))


def snapshot(asset_id: str, name: str, out_dir: Path, from_shipped: bool, size: int) -> Path:
    folder = out_dir / "review" / asset_id / "snapshots" / name
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    _write_views(candidate_images(asset_id, out_dir, from_shipped, size), folder, "")
    return folder


def _next_round(base: Path) -> int:
    rounds = [int(p.name[5:]) for p in base.glob("round*") if p.is_dir() and p.name[5:].isdigit()]
    return max(rounds, default=0) + 1


def make_round(asset_id: str, out_dir: Path, against: str | None, from_shipped: bool, size: int) -> dict:
    brief = load_brief(asset_id)
    base = out_dir / "review" / asset_id
    number = _next_round(base)
    folder = base / f"round{number}"
    folder.mkdir(parents=True)
    images = candidate_images(asset_id, out_dir, from_shipped, size)

    if against is None:
        refs = []
        for k, ref in enumerate(brief.get("reference", []), start=1):
            source = REPO_ROOT / ref
            if not source.is_file():
                raise ReviewError(f"reference {ref} (in the brief) does not exist")
            target = folder / f"reference_{k}{source.suffix}"
            shutil.copyfile(source, target)
            refs.append(target)
        if not refs:
            raise ReviewError(
                "the brief names no reference image; use --against for a blind before/after instead"
            )
        files = refs + _write_views(images, folder, "candidate_")
        for k, render in enumerate(_renders(asset_id, out_dir), start=1):
            target = folder / f"candidate_render_{k}.png"
            shutil.copyfile(render, target)
            files.append(target)
        prompt = _reference_prompt(brief, files, folder)
        key = None
    else:
        old = base / "snapshots" / against
        if not old.is_dir():
            raise ReviewError(
                f"no snapshot '{against}': make one with --snapshot {against} before the change"
            )
        now_is_a = secrets.randbelow(2) == 0
        sides = {"A": "now" if now_is_a else against, "B": against if now_is_a else "now"}
        files = []
        for view in images:
            for side, which in sides.items():
                target = folder / f"{side}_{view}.png"
                if which == "now":
                    _write_views({view: images[view]}, folder, f"{side}_")
                else:
                    shutil.copyfile(old / f"{view}.png", target)
                files.append(target)
        # The key stays outside the round's folder, so a judge that looks around cannot find it.
        key = base / f"round{number}.key.json"
        key.write_text(json.dumps(sides, indent=2) + "\n", encoding="utf-8")
        prompt = _ab_prompt(brief, files, folder)

    (folder / "prompt.md").write_text(prompt, encoding="utf-8")
    return {
        "round": number,
        "folder": str(folder),
        "prompt": str(folder / "prompt.md"),
        "key": str(key) if key else None,
        "files": [str(f) for f in files],
        "pass": brief["pass"],
    }


def _criteria(brief: dict) -> str:
    return "\n".join(f"   - {c['name']}: {c['question']}" for c in brief["criteria"])


def _file_list(files: list[Path]) -> str:
    return "\n".join(f"- {f}" for f in files)


def _reference_prompt(brief: dict, files: list[Path], folder: Path) -> str:
    rule = brief["pass"]
    return f"""You are a fresh reviewer of one 3D game asset. You built nothing and change nothing except the
report file named at the end. You have not seen this asset before and you are told nothing about how it
was made.

What it should be: "{brief["feel"]}"

{brief.get("reference_note", DEFAULT_NOTE)}
The reference is a picture (often generated), the candidate is a real-time asset shown under plain light:
judge the level of the work and how well it carries the reference's intent, not the lighting or the
background.

Open ONLY these files, all of them. Do not open, list or search any other file or folder.
{_file_list(files)}

Answer in this order:
1. GUT READ, before looking closely: does the candidate look like it belongs beside the reference?
   Choose one: "same league" / "a step apart" / "not close".
2. OVERALL, 1-10, for the candidate measured against the reference.
3. THE THREE THINGS THAT GIVE IT AWAY, most damaging first. Each must be something a 3D artist can act on:
   which part, what is wrong, and the direction and rough amount of the fix ("the lid is about 30% too thin",
   "the planks are all one shade: vary them by about 10%").
4. Score the candidate 1-10 on each:
{_criteria(brief)}
5. Anything that looks like a mistake: parts passing through each other, floating, gaps, stretched or smeared
   texture, faces that look inside out, flat where it should have depth.

Be blunt and specific. Do not be generous: a pass that the owner then rejects wastes more time than a fail.
Say at the end what you could not judge from still pictures.

The pass rule, for your information only (do not aim at it): overall {rule.get("overall")} or more and no
criterion under {rule.get("criterion")}, from each of {rule.get("judges", 2)} judges.

Write your answers to {folder}/judge-<your letter or number>.md and reply with the same content in under
50 lines.
"""


def _ab_prompt(brief: dict, files: list[Path], folder: Path) -> str:
    return f"""You are a fresh reviewer of two versions of one 3D game asset, A and B, shown from the same
cameras under the same plain light. You built neither and change nothing except the report file named at the
end. You are not told which is newer, and nothing about how either was made.

What it should be: "{brief["feel"]}"

Open ONLY these files, all of them. Do not open, list or search any other file or folder: other files would
tell you which is which and spoil the test. Ignore any hint from file names other than A and B.
{_file_list(files)}

Answer in this order:
1. Which is better, A or B, and by how much? Choose one: "clearly better" / "a little better" / "no real
   difference". How sure are you (0-100%)? Say what tipped you.
2. OVERALL, 1-10, for A and for B.
3. Score A and B, 1-10 each, on:
{_criteria(brief)}
4. What the weaker one does better, if anything: a change should not lose it.
5. The three things that hold the better one back, most damaging first, each something a 3D artist can act on.

Be blunt and specific. Write your answers to {folder}/judge-<your letter or number>.md and reply with the same
content in under 50 lines.
"""
