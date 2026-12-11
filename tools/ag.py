"""Asset Lab CLI - the single interface between Cursor and headless Blender.

    python tools/ag.py doctor
    python tools/ag.py generate crate_small
    python tools/ag.py regenerate
    python tools/ag.py preview crate_small
    python tools/ag.py validate crate_small
    python tools/ag.py look crate_small
    python tools/ag.py review crate_small
    python tools/ag.py variant creature_wharf_rat --count 3
    python tools/ag.py palette creature_redjaw_gnoll
    python tools/ag.py catalogue

For a fresh clone (bootstrap Blender + rebuild everything):

    python tools/regenerate_assets.py

Stdlib-only, so it runs with any Python 3.11+ and needs no virtualenv.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Final

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from blender.lib.registry import GENERATORS, UnknownGeneratorError, resolve_generator_module
from blender.lib.report import Report, format_report
from blender.lib.spec import AssetSpec, SpecError, load_spec, lod_spec
from tools.blenderctl import (
    BLENDER_VERSION,
    BlenderError,
    BlenderInstall,
    RunResult,
    find_blender,
    require_blender,
    run_entrypoint,
)
from tools.prereqs import collect_prereqs, failed_errors, format_prereqs

REPO_ROOT: Final[Path] = Path(__file__).resolve().parent.parent
SPEC_DIR: Final[Path] = REPO_ROOT / "assets" / "specs"
OUT_DIR: Final[Path] = REPO_ROOT / "assets" / "out"

DEFAULT_RESOLUTION: Final[int] = 640
DEFAULT_SAMPLES: Final[int] = 48


def resolve_spec_path(reference: str) -> Path:
    """Accept a spec id, a bare filename or a path; `<id>_lod<n>` names an asset's LOD level."""
    candidate = Path(reference)
    if candidate.is_file():
        return candidate.resolve()
    for guess in (SPEC_DIR / reference, SPEC_DIR / f"{reference}.json"):
        if guess.is_file():
            return guess.resolve()
    base, _, level = reference.removesuffix(".json").rpartition("_lod")
    if base and level.isdigit() and (SPEC_DIR / f"{base}.json").is_file():
        spec = load_spec(SPEC_DIR / f"{base}.json")
        return lod_spec(spec, int(level), OUT_DIR / "lods" / f"{base}_lod{level}.json").source_path
    available = sorted(path.stem for path in SPEC_DIR.glob("*.json"))
    raise SpecError(f"No spec matches '{reference}'. Available specs: {available}")


def load_and_check_spec(reference: str) -> AssetSpec:
    spec = load_spec(resolve_spec_path(reference))
    resolve_generator_module(spec.generator)
    return spec


def _emit(result: RunResult, as_json: bool) -> int:
    report: Report = result.report  # type: ignore[assignment]
    if as_json:
        print(json.dumps(report, indent=2))
    else:
        print(format_report(report))
    return 0 if report.get("ok") else 1


def _run_preview(
    install: BlenderInstall,
    asset_id: str,
    glb_path: Path,
    resolution: int,
    samples: int,
) -> RunResult:
    return run_entrypoint(
        install,
        "preview",
        {
            "glb_path": str(glb_path),
            "out_dir": str(OUT_DIR / "previews"),
            "asset_id": asset_id,
            "resolution": resolution,
            "samples": samples,
        },
    )


def cmd_doctor(args: argparse.Namespace) -> int:
    print(f"repo root      : {REPO_ROOT}")
    print(f"pinned Blender : {BLENDER_VERSION}")
    print()
    # Doctor reports readiness for generation; if Blender is missing it still
    # explains how bootstrap will obtain it.
    checks = collect_prereqs(for_bootstrap=find_blender() is None)
    print(format_prereqs(checks))
    print()
    specs = sorted(path.stem for path in SPEC_DIR.glob("*.json"))
    print(f"generators     : {sorted(GENERATORS)}")
    print(f"specs          : {specs}")
    if failed_errors(checks):
        print("\nRun `python tools/regenerate_assets.py` after fixing the FAIL items.")
        return 1
    return 0


def cmd_generators(args: argparse.Namespace) -> int:
    for name, module in sorted(GENERATORS.items()):
        print(f"{name}  ->  {module}")
    return 0


def cmd_specs(args: argparse.Namespace) -> int:
    for path in sorted(SPEC_DIR.glob("*.json")):
        spec = load_spec(path)
        print(f"{spec.asset_id:24s} {spec.generator:22s} {path}")
    return 0


def _is_blender_asset_spec(path: Path) -> bool:
    """Skip 2D Pillow recipes so regenerate stays 3D-only."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return True
    if data.get("kind") in {"status_icons", "2d_icons"}:
        return False
    if data.get("pipeline") == "pillow":
        return False
    return True


def list_spec_paths() -> list[Path]:
    return sorted(path for path in SPEC_DIR.glob("*.json") if _is_blender_asset_spec(path))


def generate_one(
    install: BlenderInstall,
    spec: AssetSpec,
    *,
    no_preview: bool,
    resolution: int,
    samples: int,
    as_json: bool,
) -> int:
    result = run_entrypoint(
        install,
        "generate",
        {"spec_path": str(spec.source_path), "out_dir": str(OUT_DIR)},
    )
    status = _emit(result, as_json)
    if status != 0:
        return status
    # The lighter levels, each built and checked like the asset itself (no previews).
    for level in range(1, len(spec.lods) + 1):
        lod = lod_spec(spec, level, OUT_DIR / "lods" / f"{spec.asset_id}_lod{level}.json")
        print(f"\n--- LOD {level}: {lod.asset_id} (max {lod.qa.max_triangles} triangles) ---")
        lod_result = run_entrypoint(
            install, "generate", {"spec_path": str(lod.source_path), "out_dir": str(OUT_DIR)}
        )
        if _emit(lod_result, as_json) != 0:
            return 1
    if no_preview:
        return 0

    glb_path = OUT_DIR / spec.glb_name
    preview_result = _run_preview(install, spec.asset_id, glb_path, resolution, samples)
    return _emit(preview_result, as_json)


def cmd_generate(args: argparse.Namespace) -> int:
    spec = load_and_check_spec(args.spec)
    install = require_blender()
    return generate_one(
        install,
        spec,
        no_preview=args.no_preview,
        resolution=args.resolution,
        samples=args.samples,
        as_json=args.json,
    )


def cmd_regenerate(args: argparse.Namespace) -> int:
    """Rebuild every spec under assets/specs/. Continues after failures; exits 1 if any failed."""
    paths = list_spec_paths()
    if not paths:
        raise SpecError(f"No specs found in {SPEC_DIR}")

    install = require_blender()
    print(f"Regenerating {len(paths)} asset(s) from {SPEC_DIR}")
    failures: list[str] = []

    for index, path in enumerate(paths, start=1):
        print(f"\n=== [{index}/{len(paths)}] {path.stem} ===")
        try:
            spec = load_and_check_spec(str(path))
            status = generate_one(
                install,
                spec,
                no_preview=args.no_preview,
                resolution=args.resolution,
                samples=args.samples,
                as_json=args.json,
            )
        except (SpecError, BlenderError, UnknownGeneratorError) as exc:
            print(f"[FAIL] {path.stem}: {exc}")
            status = 1
        if status != 0:
            failures.append(path.stem)

    print("\n=== regenerate summary ===")
    print(f"total   : {len(paths)}")
    print(f"passed  : {len(paths) - len(failures)}")
    print(f"failed  : {len(failures)}")
    if failures:
        print(f"failures: {failures}")
        return 1
    print("All assets regenerated.")
    return 0


def cmd_preview(args: argparse.Namespace) -> int:
    install = require_blender()
    reference = Path(args.target)
    if reference.suffix.lower() == ".glb":
        glb_path = reference.resolve()
        asset_id = glb_path.stem
    else:
        spec = load_and_check_spec(args.target)
        glb_path = OUT_DIR / spec.glb_name
        asset_id = spec.asset_id
    if not glb_path.is_file():
        raise BlenderError(f"{glb_path} does not exist. Run `generate` first.")
    return _emit(_run_preview(install, asset_id, glb_path, args.resolution, args.samples), args.json)


def cmd_validate(args: argparse.Namespace) -> int:
    spec = load_and_check_spec(args.spec)
    install = require_blender()
    glb_path = OUT_DIR / spec.glb_name
    if not glb_path.is_file():
        raise BlenderError(f"{glb_path} does not exist. Run `generate` first.")
    result = run_entrypoint(
        install,
        "validate",
        {"glb_path": str(glb_path), "spec_path": str(spec.source_path)},
    )
    return _emit(result, args.json)


def cmd_look(args: argparse.Namespace) -> int:
    """The inspection sheet, in this Python when it has numpy, else in Blender's (which always does)."""
    try:
        import numpy  # noqa: F401
    except ImportError:
        install = require_blender()
        payload = {"target": args.target, "out_dir": str(OUT_DIR), "glb": args.glb}
        report = run_entrypoint(install, "look", payload).report
        if not report.get("ok"):
            print(format_report(report))  # type: ignore[arg-type]
            return 1
        look = report["look"]
    else:
        from assetview.cli import look_target

        look = look_target(args.target, OUT_DIR, args.glb)
    if args.json:
        print(json.dumps(look, indent=2))
    else:
        for line in [*look["summary"], *look.get("rig_summary", [])]:  # type: ignore[index, union-attr]
            print(line)
        print(f"-> look: {look['sheet']}")  # type: ignore[index]
        if "rig_sheet" in look:  # type: ignore[operator]
            print(f"-> rig: {look['rig_sheet']}")  # type: ignore[index]
    return 0


def cmd_pack(args: argparse.Namespace) -> int:
    specs = [load_and_check_spec(reference) for reference in args.specs]
    install = require_blender()
    result = run_entrypoint(
        install,
        "pack",
        {"specs": [str(spec.source_path) for spec in specs], "out": str(Path(args.out).resolve()), "samples": args.samples, "slots": args.slots},
    )
    report = result.report
    if not report.get("ok"):
        print(format_report(report))  # type: ignore[arg-type]
        return 1
    for name, stats in report["models"].items():  # type: ignore[union-attr]
        print(f"  {name}: {stats}")
    print(f"-> pack: {report['outputs']['pack']}")  # type: ignore[index]
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    """A round for a fresh reviewer (docs/REVIEW.md): pictures, references and a filled-in prompt."""
    from tools import review

    asset_id = load_and_check_spec(args.spec).asset_id
    try:
        if args.init:
            print(f"-> brief: {review.init_brief(asset_id)} (fill in the feel, add the reference image)")
            return 0
        if args.snapshot:
            folder = review.snapshot(asset_id, args.snapshot, OUT_DIR, args.glb, args.size)
            print(f"-> snapshot: {folder}")
            return 0
        result = review.make_round(asset_id, OUT_DIR, args.against, args.glb, args.size)
    except review.ReviewError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    rule = result["pass"]
    print(f"round {result['round']}: {len(result['files'])} files in {result['folder']}")
    print(f"-> prompt: {result['prompt']}")
    print(
        f"Start {rule.get('judges', 2)} fresh subagents, each with the prompt as it stands and nothing else "
        "(no spec, no build notes, no earlier rounds)."
    )
    if result["key"]:
        print(f"The key (which side is now) is {result['key']}: read it after the judges answer.")
    return 0


def cmd_cull(args: argparse.Namespace) -> int:
    """How many faces nobody can see, and the proof picture (assetview/cull.py). Changes nothing."""
    import importlib

    from assetview import from_asset, from_glb, write_png
    from assetview.cull import proof, seen_faces
    from blender.lib.registry import KIT_GENERATORS

    spec = load_and_check_spec(args.spec)
    if spec.generator in KIT_GENERATORS and not args.glb:
        model = from_asset(importlib.import_module(resolve_generator_module(spec.generator)).build(spec))
    else:
        glb = OUT_DIR / spec.glb_name
        if not glb.is_file():
            raise SpecError(
                f"{glb} does not exist yet: run `python tools/ag.py generate {spec.asset_id}` first"
            )
        model = from_glb(glb)
    keep = seen_faces(model, count=args.directions, upper_only=args.upper)
    image, differ = proof(model, keep)
    out = OUT_DIR / "look" / f"{spec.asset_id}_cull.png"
    write_png(out, image)
    unseen = int((~keep).sum())
    print(
        f"{spec.asset_id}: {unseen} of {len(keep)} triangles never seen ({unseen / max(len(keep), 1):.0%})"
        f"{' from above the ground' if args.upper else ''}; the views differ in {differ} pixels"
    )
    print(f"-> proof (whole above, culled below): {out}")
    return 0


def cmd_variant(args: argparse.Namespace) -> int:
    """Write variant specs of a rigged mesh.source creature (tools/variants.py)."""
    from tools.variants import make_variant, parse_recolour

    seeds = [args.seed] if args.count is None else list(range(args.seed, args.seed + args.count))
    if args.id and len(seeds) > 1:
        raise SpecError("--id names one variant; leave it out with --count")
    bones = {}
    for item in args.bone or []:
        name, _, value = item.partition("=")
        bones[name] = float(value)
    for seed in seeds:
        spec = make_variant(
            args.base, seed, strength=args.strength, asset_id=args.id, scale=args.scale, bulk=args.bulk,
            tint=tuple(args.tint) if args.tint else None, bones=bones or None, tempo=args.tempo,
            recolour=[parse_recolour(r) for r in args.recolour] if args.recolour else None,
        )
        print(f"{spec['id']}: {json.dumps(spec['params']['mutate'])}, colour {spec['materials'][next(iter(spec['materials']))]['base_color']}")
    print("now `python tools/ag.py look <id>`, then `generate`; `python tools/ag.py catalogue` lists them")
    return 0


def cmd_palette(args: argparse.Namespace) -> int:
    """A creature's colour groups, to pick `--recolour` ranges from."""
    from tools.variants import palette

    print(f"{args.spec}: colour groups (hue degrees, saturation and brightness 0..1, 10th-90th percentile)")
    for g in palette(args.spec):
        hue = "grey" if g["hue"] is None else f"hue {g['hue'][0]:>3}-{g['hue'][1]:<3}"
        print(f"  {g['share']:6.1%}  {g['typical']}  {hue:12} sat {g['sat_range'][0]:.2f}-{g['sat_range'][1]:.2f}"
              f"  val {g['val_range'][0]:.2f}-{g['val_range'][1]:.2f}")
    return 0


def cmd_catalogue(args: argparse.Namespace) -> int:
    """Rewrite assets/catalogue/creatures.json from the specs."""
    from tools.variants import write_catalogue

    path = write_catalogue()
    print(f"-> {path} ({len(json.loads(path.read_text(encoding='utf-8')))} creatures)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ag", description="Blender Asset Lab")
    parser.add_argument("--json", action="store_true", help="print the raw JSON report")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("doctor", help="check the toolchain").set_defaults(func=cmd_doctor)
    subparsers.add_parser("generators", help="list registered generators").set_defaults(func=cmd_generators)
    subparsers.add_parser("specs", help="list available specs").set_defaults(func=cmd_specs)

    generate = subparsers.add_parser("generate", help="build, QA and export an asset")
    generate.add_argument("spec", help="spec id or path")
    generate.add_argument("--no-preview", action="store_true", help="skip preview renders")
    generate.add_argument("--resolution", type=int, default=DEFAULT_RESOLUTION)
    generate.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
    generate.set_defaults(func=cmd_generate)

    regenerate = subparsers.add_parser(
        "regenerate",
        help="rebuild every asset in assets/specs/ (Blender must already be bootstrapped)",
    )
    regenerate.add_argument("--no-preview", action="store_true", help="skip preview renders")
    regenerate.add_argument("--resolution", type=int, default=DEFAULT_RESOLUTION)
    regenerate.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
    regenerate.set_defaults(func=cmd_regenerate)

    preview = subparsers.add_parser("preview", help="render preview images of an exported glb")
    preview.add_argument("target", help="spec id or path to a .glb")
    preview.add_argument("--resolution", type=int, default=DEFAULT_RESOLUTION)
    preview.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
    preview.set_defaults(func=cmd_preview)

    validate = subparsers.add_parser("validate", help="re-check an exported glb against its spec")
    validate.add_argument("spec", help="spec id or path")
    validate.set_defaults(func=cmd_validate)

    look = subparsers.add_parser(
        "look",
        help="nine-view inspection sheet + measurements (kit assets without Blender, others from their .glb)",
    )
    look.add_argument("target", help="spec id or path to a .glb")
    look.add_argument("--glb", action="store_true", help="look at the shipped .glb even for a kit asset")
    look.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="print structured JSON summary (bounds, tris, parts, watertightness, flags)",
    )
    look.set_defaults(func=cmd_look)

    pack = subparsers.add_parser(
        "pack", help="build specs and pack them, AO baked into vertex colours, into one .fmpk file"
    )
    pack.add_argument("specs", nargs="+", help="spec ids or paths")
    pack.add_argument("--out", required=True, help="the .fmpk file to write")
    pack.add_argument("--samples", type=int, default=32, help="AO bake samples")
    pack.add_argument("--slots", action="store_true", help="FMPK v2: also write each vertex's material slot")
    pack.set_defaults(func=cmd_pack)

    review = subparsers.add_parser(
        "review", help="a round for a fresh reviewer: clean pictures, reference, prompt (docs/REVIEW.md)"
    )
    review.add_argument("spec", help="spec id")
    review.add_argument("--init", action="store_true", help="write assets/reviews/<id>.json to fill in")
    review.add_argument("--snapshot", metavar="NAME", help="keep today's pictures under NAME for --against")
    review.add_argument("--against", metavar="NAME", help="blind A/B of now against snapshot NAME")
    review.add_argument("--glb", action="store_true", help="picture the shipped .glb even for a kit asset")
    review.add_argument("--size", type=int, default=640, help="picture size in pixels")
    review.set_defaults(func=cmd_review)

    cull = subparsers.add_parser(
        "cull", help="measure the faces nobody can see, with a before/after picture (changes nothing)"
    )
    cull.add_argument("spec", help="spec id")
    cull.add_argument("--upper", action="store_true", help="only views from above the ground (a floor prop)")
    cull.add_argument("--directions", type=int, default=48, help="how many view directions (more is slower)")
    cull.add_argument("--glb", action="store_true", help="measure the shipped .glb even for a kit asset")
    cull.set_defaults(func=cmd_cull)

    variant = subparsers.add_parser(
        "variant", help="write variant specs of a rigged mesh.source creature: size, build, proportions, colour"
    )
    variant.add_argument("base", help="the base creature's spec id")
    variant.add_argument("--seed", type=int, default=1, help="draws the variant (first seed with --count)")
    variant.add_argument("--count", type=int, help="this many variants, seeds seed..seed+count-1")
    variant.add_argument("--strength", type=float, default=1.0, help="how far from the base (0 none, 1 default)")
    variant.add_argument("--id", help="the variant's spec id (default <base>_v<seed>)")
    variant.add_argument("--scale", type=float, help="size factor (a giant: 2.5); clips slow down by its square root")
    variant.add_argument("--bulk", type=float, help="width and depth against height (1.15 heavier)")
    variant.add_argument("--tempo", type=float, help="clip length factor (default: square root of the scale)")
    variant.add_argument("--tint", type=float, nargs=3, metavar=("R", "G", "B"), help="multiplies the base colour")
    variant.add_argument("--bone", action="append", metavar="NAME=FACTOR",
                         help="a group (head, neck, arms, legs, tail, wings) or .L bone scaled; repeatable")
    variant.add_argument("--recolour", action="append", metavar="FROM-TO=#RRGGBB",
                         help="hue range (degrees) to a colour, or =+DEG to turn it; ,sat=LO-HI ,val=LO-HI narrow it; repeatable")
    variant.set_defaults(func=cmd_variant)

    palette = subparsers.add_parser("palette", help="list a creature's colour groups, for variant --recolour")
    palette.add_argument("spec", help="spec id")
    palette.set_defaults(func=cmd_palette)

    catalogue = subparsers.add_parser("catalogue", help="rewrite assets/catalogue/creatures.json")
    catalogue.set_defaults(func=cmd_catalogue)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (SpecError, BlenderError, UnknownGeneratorError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
