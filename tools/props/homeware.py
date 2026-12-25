"""Household things in every style of form: writes their specs and packs them for a game.

    python tools/props/homeware.py                        # writes assets/specs/homeware_*.json
    python tools/props/homeware.py --pack homeware.fmpk   # and all of them into one pack (needs Blender)

A thing is written once in assetkit/homeware.py and drawn in 20 styles (5 shapes by 4 lines). The
colours here are only for looking at them: a game puts its own on the slots, which say what a part
is (`wall`, `other`, `accent`, `frame`, `glass`, `lamp`, `throw`).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from assetkit.homeware import LINES, SHAPES, THINGS, homeware  # noqa: E402

COLOURS = {
    "wall": ([0.72, 0.66, 0.54], 0.35, 0.0),
    "other": ([0.34, 0.33, 0.31], 0.45, 0.0),
    "accent": ([0.03, 0.22, 0.26], 0.3, 0.0),
    "frame": ([0.36, 0.22, 0.12], 0.35, 1.0),
    "glass": ([0.05, 0.16, 0.18], 0.08, 0.0),
    "lamp": ([1.0, 0.72, 0.38], 0.4, 0.0),
    "throw": ([0.5, 0.16, 0.05], 0.55, 0.0),
}
MOST = 16_000  # triangles: these are seen from as near as a hand


def name(thing: str, shape: str, line: str) -> str:
    return f"homeware_{thing}_{shape}_{line}"


def spec(thing: str, shape: str, line: str) -> dict:
    used = {
        s
        for _, slot, _, _ in homeware(thing, shape, line)
        for s in ((slot,) if isinstance(slot, str) else slot)
    }
    return {
        "spec_version": 1,
        "id": name(thing, shape, line),
        "generator": "prop.homeware",
        "params": {"thing": thing, "shape": shape, "line": line},
        "materials": {
            s: {"base_color": [*colour, 1], "roughness": rough, "metallic": metal}
            for s, (colour, rough, metal) in COLOURS.items()
            if s in used
        },
        "qa": {
            "max_triangles": MOST,
            "require_uvs": True,
            "require_manifold": True,
            "require_origin_at_base": thing != "sconce",
            "max_dimension_m": 0.5,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pack", type=Path, help="also build all of them and write this .fmpk file")
    parser.add_argument("--samples", type=int, default=24, help="how finely the pack's shadows are measured")
    args = parser.parse_args()
    ids = []
    for shape in SHAPES:
        for line in LINES:
            for thing in THINGS:
                one = spec(thing, shape, line)
                ids.append(one["id"])
                path = ROOT / "assets" / "specs" / f"{one['id']}.json"
                path.write_text(json.dumps(one, indent=2) + "\n", encoding="utf-8")
    print(f"{len(ids)} specs")
    if args.pack:
        ag = [sys.executable, str(ROOT / "tools" / "ag.py"), "pack", *ids, "--slots"]
        return subprocess.run([*ag, "--samples", str(args.samples), "--out", str(args.pack)], check=False).returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
