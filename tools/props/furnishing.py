"""Furniture in every style of form: writes its specs and packs them for a game.

    python tools/props/furnishing.py                          # writes assets/specs/furnishing_*.json
    python tools/props/furnishing.py --pack furnishing.fmpk   # and all of them into one pack (needs Blender)
    python tools/props/furnishing.py --pack some.fmpk --only stove stall   # or only some of them

Each piece is written once in assetkit/furnishing.py and drawn in 20 styles (5 shapes by 4 lines),
most of them borne in three ways. The colours here are only for looking at them: a game puts its
own on the slots.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from assetkit.furnishing import SIZES, THINGS, bearings, furnishing  # noqa: E402
from assetkit.homeware import LINES, SHAPES  # noqa: E402

COLOURS = {
    "body": ([0.33, 0.17, 0.08], 0.5, 0.0),
    "other": ([0.72, 0.66, 0.54], 0.4, 0.0),
    "accent": ([0.03, 0.22, 0.26], 0.3, 0.0),
    "frame": ([0.36, 0.22, 0.12], 0.35, 1.0),
    "glass": ([0.05, 0.16, 0.18], 0.08, 0.0),
    "cloth": ([0.5, 0.45, 0.36], 0.9, 0.0),
    "throw": ([0.5, 0.16, 0.05], 0.85, 0.0),
    "wall": ([0.62, 0.60, 0.54], 0.35, 0.0),
    "water": ([0.02, 0.10, 0.11], 0.05, 0.0),
    "lamp": ([1.0, 0.86, 0.62], 0.4, 0.0),
    "soil": ([0.05, 0.03, 0.02], 1.0, 0.0),
}
MOST = 24_000  # triangles


def name(thing: str, bearing: str, shape: str, line: str) -> str:
    return f"furnishing_{thing}_{bearing}_{shape}_{line}"


def spec(thing: str, bearing: str, shape: str, line: str) -> dict:
    used = {
        s
        for _, slot, _, _ in furnishing(thing, bearing, shape, line)
        for s in ((slot,) if isinstance(slot, str) else slot)
    }
    return {
        "spec_version": 1,
        "id": name(thing, bearing, shape, line),
        "generator": "prop.furnishing",
        "params": {"thing": thing, "bearing": bearing, "shape": shape, "line": line},
        "materials": {
            s: {"base_color": [*colour, 1], "roughness": rough, "metallic": metal}
            for s, (colour, rough, metal) in COLOURS.items()
            if s in used
        },
        "qa": {
            "max_triangles": MOST,
            "require_uvs": True,
            "require_manifold": True,
            "require_origin_at_base": bearing != "hung",
            "max_dimension_m": round(max(2.4 * max(SIZES[thing][:2]), SIZES[thing][2] + 0.1), 2),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pack", type=Path, help="also build all of them and write this .fmpk file")
    parser.add_argument("--only", nargs="+", choices=list(THINGS), help="pack only these things")
    parser.add_argument("--samples", type=int, default=24, help="how finely the pack's shadows are measured")
    args = parser.parse_args()
    ids, many = [], 0
    for shape in SHAPES:
        for line in LINES:
            for thing in THINGS:
                for bearing in bearings(thing):
                    one = spec(thing, bearing, shape, line)
                    if not args.only or thing in args.only:
                        ids.append(one["id"])
                    many += 1
                    path = ROOT / "assets" / "specs" / f"{one['id']}.json"
                    path.write_text(json.dumps(one, indent=2) + "\n", encoding="utf-8")
    print(f"{many} specs")
    if args.pack:
        ag = [sys.executable, str(ROOT / "tools" / "ag.py"), "pack", *ids, "--slots"]
        return subprocess.run([*ag, "--samples", str(args.samples), "--out", str(args.pack)], check=False).returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
