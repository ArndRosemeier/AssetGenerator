#!/usr/bin/env python3
"""The Last Lecture of the Emerald Reef (Solvane docs/overland/the_emerald_reef_sea_cliffs.md): a half-round
lecture hall of pale marble that the sea took, laid bare at low water.

    python tools/props/tide_hall.py        write the specs prop_tide_benches_*, prop_tide_lectern, prop_tide_column*

Sections of benches are WEDGE degrees of the same circle, their origin its middle, the hall's front toward -Y: turn them
round that point to set one beside the other. What the sea covers twice a day is green and brown, up to SEA_M."""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

SPECS = Path(__file__).resolve().parents[2] / "assets" / "specs"
WEDGE, ROWS, INNER, DEEP, HIGH = 30.0, 5, 6.3, 0.98, 0.44
SEA_M = 1.6
# whole: how likely a seat still lies where it was. gone: from which row up a part has slid away, and where (share of the wedge).
SECTIONS = {
    "a": {"seed": 21, "whole": 0.97, "gone": None},
    "b": {"seed": 22, "whole": 0.8, "gone": None},
    "c": {"seed": 23, "whole": 0.72, "gone": (2, 0.45, 1.0)},
    "stair": {"seed": 24, "whole": 0.95, "gone": None},
}


def wedge(r0: float, r1: float, a0: float, a1: float, step: float = 5.0) -> list[list[float]]:
    """A piece of a ring, seen from above; 0 degrees is +Y (the back of the hall)."""
    n = max(1, round((a1 - a0) / step))
    at = lambda r, a: [round(r * math.sin(math.radians(a)), 4), round(r * math.cos(math.radians(a)), 4)]
    angles = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    return [at(r1, a) for a in reversed(angles)] + [at(r0, a) for a in angles]


def stone(r0, r1, a0, a1, z0, z1, rng, slot="marble", loose=0.0) -> dict:
    """One block of a ring, a little out of true, `loose` degrees more so."""
    mid, r = math.radians((a0 + a1) / 2), (r0 + r1) / 2
    x, y = r * math.sin(mid), r * math.cos(mid)
    outline = [[round(p - x, 4), round(q - y, 4)] for p, q in wedge(r0, r1, a0, a1)]
    t = lambda k: round(rng.uniform(-k, k), 3)
    return {"extrude": {"outline": outline, "height": round(z1 - z0, 4)}, "rotate": [t(0.4 + loose), t(0.4 + loose), t(0.3 + loose)],
            "at": [round(x + t(0.012), 4), round(y + t(0.012), 4), round(z0 + t(0.012), 4)], "slot": slot}


def benches(name: str, s: dict, far: bool = False) -> dict | list:
    rng = random.Random(s["seed"])
    pieces, half = [], WEDGE / 2
    aisle = 5.2 if name == "stair" else 0.0
    for row in range(ROWS):
        r0, top = INNER + row * DEEP, (row + 1) * HIGH
        for lo, hi in ([(-half, -aisle), (aisle, half)] if aisle else [(-half, half)]):
            n = max(1, round(math.radians(hi - lo) * r0 / 1.5))
            cuts = [lo + (hi - lo) * i / n + (rng.uniform(-0.9, 0.9) if 0 < i < n else 0) for i in range(n + 1)]
            for a0, a1 in zip(cuts, cuts[1:]):
                share = ((a0 + a1) / 2 + half) / WEDGE
                slid = s["gone"] and row >= s["gone"][0] and s["gone"][1] < share < s["gone"][2]
                body = top - 0.13 - (HIGH * (row - s["gone"][0] + 0.75) if slid else 0)
                pieces.append(stone(r0, r0 + DEEP + 0.1, a0 + 0.06, a1 - 0.06, -0.4, body, rng, "core"))
                if slid:
                    continue
                if rng.random() < s["whole"]:
                    pieces.append(stone(r0 - 0.06, r0 + DEEP - 0.015, a0 + 0.09, a1 - 0.09, top - 0.13, top, rng))
                elif rng.random() < 0.6:  # tipped forward off its place
                    pieces.append(stone(r0 - 0.4, r0 + DEEP * 0.5, a0 + 0.3, a1 - 1.2, top - 0.2, top - 0.07, rng, loose=7))
        if aisle:  # two steps for every seat
            for k in range(2):
                pieces.append(stone(r0 + k * DEEP / 2 - 0.03, r0 + (k + 1) * DEEP / 2 + 0.05, -aisle + 0.15, aisle - 0.15, -0.4, top - HIGH / 2 * (1 - k), rng))
    if s["gone"]:  # what slid lies at the foot
        for i in range(17):
            a, r, big = math.radians(rng.uniform(0, half)), INNER + rng.uniform(-1.9, 2.6), rng.uniform(0.3, 0.8)
            z = max(0.0, (r - INNER) / DEEP) * HIGH * 0.9
            pieces.append({"box": {"size": [big, round(big * rng.uniform(0.5, 0.9), 3), round(big * rng.uniform(0.3, 0.5), 3)]},
                           "rotate": [rng.uniform(-24, 24), rng.uniform(-24, 24), rng.uniform(0, 180)],
                           "at": [round(r * math.sin(a), 3), round(r * math.cos(a), 3), round(z + big * 0.12, 3)], "slot": "marble" if i % 3 else "core"})
    if far:
        return pieces
    return spec(f"prop_tide_benches_{name}", pieces, 6500, 13.0, 110, [{"max_triangles": 2600, "params": {"bevel": 0, "pieces": pieces}}])


def lectern() -> dict:
    rng = random.Random(31)
    pieces = [{"lathe": {"profile": [[2.0 - k * 0.42, k * 0.17 - 0.2], [2.0 - k * 0.42, k * 0.17 + 0.17 - 0.0]]}, "slot": "marble", "segments": 28, "rotate": [0, 0, k * 7]} for k in range(3)]
    pieces += [
        {"box": {"size": [0.95, 0.72, 0.22]}, "at": [0, 0, 0.6], "slot": "marble"},
        {"box": {"size": [0.74, 0.52, 0.86]}, "at": [0, 0, 1.1], "slot": "marble", "cut": [{"box": {"size": [0.5, 0.06, 0.56]}, "at": [0, -0.27, 1.1]}]},
        {"box": {"size": [0.5, 0.04, 0.56]}, "at": [0, -0.225, 1.1], "slot": "bronze"},
        {"box": {"size": [1.02, 0.78, 0.13]}, "rotate": [14, 0, 0], "at": [0, 0, 1.62], "slot": "marble"},
        # The book that was open when the sea came. It is stone by now.
        {"box": {"size": [0.33, 0.44, 0.07]}, "rotate": [14, 5, 0], "at": [-0.17, -0.02, 1.71], "slot": "page"},
        {"box": {"size": [0.33, 0.44, 0.07]}, "rotate": [14, -5, 0], "at": [0.17, -0.02, 1.71], "slot": "page"},
    ]
    for i in range(11):  # flags of the floor round it, half under the sand
        a, r, w = math.tau * i / 11 + rng.uniform(-0.2, 0.2), rng.uniform(2.6, 4.6), rng.uniform(0.7, 1.2)
        pieces.append({"box": {"size": [w, round(w * rng.uniform(0.6, 0.9), 3), 0.14]}, "rotate": [rng.uniform(-3, 3), rng.uniform(-3, 3), math.degrees(-a) + rng.uniform(-8, 8)],
                       "at": [round(r * math.sin(a), 3), round(r * math.cos(a), 3), round(rng.uniform(-0.05, 0.01), 3)], "slot": "marble"})
    return spec("prop_tide_lectern", pieces, 4200, 11.0, 160, [{"max_triangles": 1500, "params": {"bevel": 0, "pieces": pieces}}])


def column(name: str, high: float, seed: int, crown: bool) -> dict:
    """A fluted column on its base, whole with its cap, or broken off at `high`."""
    rng = random.Random(seed)
    r = 0.4
    star = [[round(q * math.cos(a), 4), round(q * math.sin(a), 4)] for i in range(18) for q, a in
            ((r, math.tau * (i - 0.22) / 18), (r, math.tau * (i + 0.22) / 18), (r * 0.9, math.tau * (i + 0.5) / 18))]
    pieces = [{"box": {"size": [1.2, 1.2, 0.5]}, "at": [0, 0, -0.05], "slot": "marble"},
              {"torus": {"centre": [0, 0, 0.28], "radius": 0.42, "thickness": 0.1, "axis": "z"}, "slot": "marble", "segments": 20}]
    z, k = 0.3, 0
    while z < high:
        h = min(rng.uniform(0.9, 1.3), high - z)
        drum = {"extrude": {"outline": star, "height": round(h - 0.012, 3)}, "scale": 1 - 0.02 * k, "rotate": [rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(-3, 3)],
                "at": [rng.uniform(-0.015, 0.015), rng.uniform(-0.015, 0.015), round(z, 3)], "slot": "marble", "bevel": False}
        if z + h >= high and not crown:  # where it broke
            drum["cut"] = [{"box": {"size": [2, 2, 1]}, "rotate": [rng.uniform(16, 30), rng.uniform(-18, 18), 0], "at": [0, 0, round(high + 0.36, 3)], "slot": "core"}]
        pieces.append(drum)
        z, k = z + h, k + 1
    if crown:
        pieces += [{"lathe": {"profile": [[0.36, high - 0.02], [0.4, high + 0.05], [0.56, high + 0.22], [0.56, high + 0.28]]}, "slot": "marble", "segments": 20},
                   {"box": {"size": [1.2, 1.2, 0.18]}, "at": [0, 0, high + 0.36], "slot": "marble"}]
    return spec(f"prop_tide_column{name}", pieces, 2600, high + 1.5, 220, [{"max_triangles": 1800, "params": {"bevel": 0, "pieces": pieces}}])


def rough(colour, r, *layers):
    return {"base_color": [*colour, 1], "roughness": r, "metallic": 0.0, "pattern": {"layers": list(layers)}}


# What the sea does to stone: weed and slime up to its line, a dark rim there, barnacles, and white above.
SEA = [
    {"gradient": {"color": [0.2, 0.22, 0.08], "axis": "z", "from": SEA_M - 0.55, "to": SEA_M + 0.12, "breakup": 0.8, "amount": 0.5, "roughness": 0.5}},
    {"gradient": {"color": [0.15, 0.11, 0.06], "axis": "z", "from": 0.35, "to": 1.0, "breakup": 0.95, "amount": 0.5, "roughness": 0.4}},
]
MATERIALS = {
    "marble": rough([0.8, 0.77, 0.7], 0.72,
                    {"mottle": {"color": [0.62, 0.58, 0.5], "scale": 1.6, "coverage": 0.5, "contrast": 1.6, "amount": 0.6, "seed": 3}},
                    {"cells": {"color": [0.3, 0.27, 0.22], "size": 0.75, "width": 0.012, "amount": 0.55, "relief": -0.006, "seed": 5}},
                    {"mottle": {"color": [0.38, 0.34, 0.26], "scale": 9, "coverage": 0.3, "contrast": 5, "amount": 0.6, "relief": -0.005, "seed": 8}},
                    *SEA,
                    {"spots": {"color": [0.6, 0.57, 0.5], "size": 0.035, "spacing": 0.075, "density": 0.35, "amount": 0.8, "relief": 0.008, "seed": 9}},
                    {"facing": {"color": [0.1, 0.13, 0.03], "direction": [0, 0, 1], "angle": 25, "breakup": 0.95, "scale": 3, "amount": 0.3}},
                    {"edges": {"color": [0.72, 0.69, 0.61], "radius": 0.025, "breakup": 0.7, "amount": 0.7}}),
    "core": rough([0.4, 0.36, 0.29], 0.92,
                  {"cells": {"color": [0.2, 0.18, 0.13], "size": 0.24, "width": 0.03, "fill": 0.3, "amount": 0.7, "relief": -0.014, "seed": 4}},
                  {"mottle": {"color": [0.22, 0.2, 0.15], "scale": 5, "coverage": 0.45, "contrast": 3, "amount": 0.7, "relief": -0.008, "seed": 6}},
                  *SEA,
                  {"spots": {"color": [0.55, 0.52, 0.45], "size": 0.04, "spacing": 0.07, "density": 0.5, "amount": 0.8, "relief": 0.01, "seed": 12}}),
    "bronze": rough([0.09, 0.2, 0.16], 0.6, {"mottle": {"color": [0.2, 0.13, 0.05], "scale": 9, "coverage": 0.35, "contrast": 3, "amount": 0.8}}),
    "page": rough([0.55, 0.5, 0.38], 0.9, {"grain": {"color": [0.3, 0.26, 0.17], "spacing": 0.02, "axis": "z", "warp": 0.4, "amount": 0.6}},
                  {"mottle": {"color": [0.16, 0.18, 0.07], "scale": 7, "coverage": 0.35, "contrast": 3, "amount": 0.7}}),
}


def spec(name: str, pieces: list[dict], budget: int, wide: float, texels: int, lods: list[dict]) -> dict:
    said = json.dumps(pieces)
    return {"spec_version": 1, "id": name, "generator": "prop.assembly", "params": {"settle": False, "bevel": 0.018, "pieces": pieces},
            "materials": {k: v for k, v in MATERIALS.items() if f'"slot": "{k}"' in said}, "textures": {"texels_per_metre": texels, "max_size": 1024},
            "qa": {"max_triangles": budget, "require_uvs": True, "require_manifold": True, "require_origin_at_base": False, "max_dimension_m": wide}, "lods": lods}


def main() -> None:
    specs = [benches(k, v) for k, v in SECTIONS.items()]
    specs += [lectern(), column("", 4.3, 41, True), column("_broken", 2.5, 42, False), column("_stump", 1.2, 43, False)]
    for s in specs:
        (SPECS / f"{s['id']}.json").write_text(json.dumps(s, indent=1, ensure_ascii=False, default=float) + "\n", encoding="utf-8")
        print(s["id"])


if __name__ == "__main__":
    main()
