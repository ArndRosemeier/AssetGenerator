#!/usr/bin/env python3
"""The Bee Wall of the Ashen Marches (Solvane docs/overland/the_ashen_marches.md): sections of an old
limewashed wall with arched niches, a straw hive in each, to be set side by side along a bow.

    python tools/props/bee_wall.py        write the specs prop_bee_wall_* and prop_straw_skep*

Every section is WIDE metres along X and faces -Y; the pilaster on its left covers the joint. What
differs between them (missing hives, a fallen top, ribbons, honey) is the table SECTIONS."""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

SPECS = Path(__file__).resolve().parents[2] / "assets" / "specs"
WIDE, HIGH, DEEP = 2.3, 3.35, 0.85
COLUMNS, ROWS = (-0.5, 0.56), (0.42, 1.36, 2.30)
NICHE_W, NICHE_H = 0.66, 0.74
# hives: rows from the ground up, left and right: s a hive, r one with a mourning ribbon, h one that
# ran over with honey, x a broken one, . nothing. top: how the wall ends (heights along X).
SECTIONS = {
    "a": {"hives": ["sh", "rs", "hr"], "top": [3.35, 3.35, 3.33, 3.35, 3.36], "seed": 11},
    "b": {"hives": ["rs", "h.", "sr"], "top": [3.35, 3.34, 3.36, 3.34, 3.35], "seed": 12},
    "c": {"hives": ["sx", "rh", ".s"], "top": [3.35, 3.2, 3.28, 3.35, 3.35], "seed": 13},
    "end": {"hives": ["hs", "x.", ".."], "top": [3.35, 3.05, 2.35, 2.05, 1.3], "seed": 14},
}


def arch(w: float, h: float, x: float = 0.0, z: float = 0.0, grow: float = 0.0) -> list[list[float]]:
    """An upright opening with a round head: `w` wide, `h` high to the crown."""
    r = w / 2 + grow
    spring = h - w / 2
    head = [[x + r * math.cos(a), z + spring + r * math.sin(a)] for a in (math.pi * i / 9 for i in range(10))]
    return [[round(p, 4), round(q, 4)] for p, q in [[x - r, z - grow * 0.0], [x + r, z - grow * 0.0], *head]]


def upright(outline: list, depth: float, front: float, slot: str, **more) -> dict:
    """An outline in X and Z, `depth` thick, its front face at y = `front`."""
    return {"extrude": {"outline": outline, "height": depth}, "rotate": [90, 0, 0], "at": [0, front + depth, 0], "slot": slot, **more}


def skep(at: list[float], size: float = 1.0, lean: float = 0.0, sides: int = 16, coils: int = 12) -> list[dict]:
    """A domed hive of coiled straw: its coils, a knot on top, a flight hole."""
    r0, high = 0.235, 0.47
    profile = []
    for i in range(coils):
        t = (i + 0.5) / coils
        r = r0 * math.sqrt(max(0.0, 1 - max(0.0, (t - 0.25) / 0.78) ** 2))
        z, half = t * high, high / coils / 2
        profile += [[max(r - 0.004, 0.02), z - half * 0.94], [r + 0.006, z]]
    profile += [[0.018, high * 1.0]]
    body = {"lathe": {"profile": [[round(r * size, 4), round(z * size, 4)] for r, z in profile]}, "slot": "straw", "segments": sides, "bevel": False}
    knot = {"sphere": {"centre": [0, 0, high * size * 1.02], "radius": 0.034 * size}, "slot": "straw", "segments": 8, "bevel": False}
    hole = {"tube": {"path": [[0, -0.15 * size, 0.062 * size], [0, -0.2445 * size, 0.062 * size]], "radius": round(0.032 * size, 4)}, "slot": "dark", "segments": 10, "bevel": False}
    return [{"group": [body, knot, hole], "rotate": [0, lean, 0], "at": at}]


def ribbon(x: float, z: float, y: float) -> list[dict]:
    band = {"torus": {"centre": [x, y, z + 0.2], "radius": 0.243, "thickness": 0.011, "axis": "z"}, "slot": "crape", "segments": 16, "bevel": False}
    tails = [{"sheet": {"size": [0.045, h], "thickness": 0.005, "divisions": [1, 3]}, "at": [x + dx, y - 0.262, z + 0.2 - h / 2], "rotate": [0, turn, 0], "slot": "crape"}
             for dx, h, turn in ((-0.03, 0.42, 5), (0.035, 0.31, -8))]
    return [band, *tails]


def honey(rng: random.Random, x: float, z: float) -> list[dict]:
    """What ran out over the sill and down the wall, long since hard."""
    out = [{"sphere": {"centre": [x, -DEEP / 2 - 0.03, z + 0.01], "radius": 0.12}, "scale": [1.0, 1.0, 1.0], "slot": "honey", "segments": 10, "bevel": False,
            "cut": [{"box": {"lower": [x - 1, -DEEP / 2 + 0.06, z - 1], "upper": [x + 1, 2, z + 1]}}, {"box": {"lower": [x - 1, -2, z - 1], "upper": [x + 1, -DEEP / 2 - 0.05, z + 1]}}]}]
    for i in range(5):
        a, long = x + rng.uniform(-0.17, 0.17), rng.uniform(0.09, 0.27)
        long = min(long, z - 0.03)
        r = rng.uniform(0.012, 0.026)
        y = -DEEP / 2 - 0.008
        out.append({"tube": {"path": [[a, y - 0.03, z + 0.03], [a + 0.005, y - 0.01, z - 0.06], [a - 0.006, y, z - long * 0.6], [a, y, z - long]], "radius": round(r, 4)}, "slot": "honey", "segments": 6, "bevel": False})
        out.append({"sphere": {"centre": [a, y, z - long], "radius": round(r * 1.5, 4)}, "slot": "honey", "segments": 6, "bevel": False})
    return out


def section(name: str, spec: dict, far: bool = False) -> dict | list:
    rng = random.Random(spec["seed"])
    tops = spec["top"]
    xs = [-WIDE / 2 + WIDE * i / (len(tops) - 1) for i in range(len(tops))]
    crown = []
    for i in range(len(tops) - 1):  # broken stone, not a smooth ramp: steps between the heights
        crown += [[xs[i], tops[i]], [xs[i] + (xs[i + 1] - xs[i]) * rng.uniform(0.55, 0.9), tops[i] - rng.uniform(0.0, 0.05)]]
    crown.append([xs[-1], tops[-1]])
    outline = [[-WIDE / 2, 0], [WIDE / 2, 0], *[[round(x, 4), round(z, 4)] for x, z in reversed(crown)]]
    holes, pieces = [], []
    for row, z in enumerate(ROWS):
        for col, x in enumerate(COLUMNS):
            above = min(h for h, at in zip(tops, xs) if abs(at - x) < 0.62)
            if z + NICHE_H + 0.1 > above:
                continue
            holes.append(upright(arch(NICHE_W, NICHE_H, x, z), 0.58, -DEEP / 2 - 0.02, "shade"))
            # The arch's stones, a finger proud of the wash, and the sill.
            ring = {"boolean": {"op": "cut", "base": upright(arch(NICHE_W, NICHE_H, x, z, 0.1), 0.09, -DEEP / 2 - 0.035, "stone"),
                                "tools": [upright(arch(NICHE_W - 0.02, NICHE_H - 0.01, x, z - 0.02), 0.3, -DEEP / 2 - 0.1, "stone")]}, "slot": "stone"}
            sill = {"box": {"size": [NICHE_W + 0.24, 0.2, 0.075]}, "at": [x, -DEEP / 2 - 0.02, z - 0.035], "slot": "stone"}
            pieces += [ring, sill]
            kind = spec["hives"][row][col]
            y = -DEEP / 2 + 0.27
            if kind in "srh":
                pieces += skep([x + rng.uniform(-0.03, 0.03), y, z], rng.uniform(0.94, 1.08), rng.uniform(-3, 3), *((8, 4) if far else (14, 11)))
            if kind == "r":  # from afar the loose ends of a ribbon and one patch of honey are enough
                pieces += ribbon(x, z, y)[1:] if far else ribbon(x, z, y)
            if kind == "h":
                pieces += [{"box": {"size": [0.2, 0.02, 0.4]}, "at": [x, -DEEP / 2 - 0.1, z - 0.2], "slot": "honey"}] if far else honey(rng, x, z)
            if kind == "x":
                pieces += skep([x + 0.1, y + 0.02, z + 0.2], 0.95, -78, *((8, 4) if far else (14, 11)))
    wall = {"boolean": {"op": "cut", "base": upright(outline, DEEP, -DEEP / 2, "wash"), "tools": holes}, "slot": "wash", "bevel": False}
    pieces.insert(0, wall)
    # The pilaster on the joint, the plinth, and the slates on what is left of the top.
    pieces.append({"box": {"lower": [-WIDE / 2 - 0.13, -DEEP / 2 - 0.09, -0.03], "upper": [-WIDE / 2 + 0.13, DEEP / 2 + 0.05, tops[0] - 0.02]}, "slot": "wash"})
    pieces.append({"box": {"lower": [-WIDE / 2 + 0.01, -DEEP / 2 - 0.06, -0.02], "upper": [WIDE / 2 - 0.01, DEEP / 2 + 0.03, 0.24]}, "slot": "stone"})
    x = -WIDE / 2 - 0.12
    while x < WIDE / 2 - 0.1:
        wide = rng.uniform(0.3, 0.5)
        height = min(h for h, at in zip(tops, xs) if abs(at - (x + wide / 2)) < 0.5)
        if height > 2.9 and rng.random() < 0.88:
            pieces.append({"box": {"size": [round(wide - 0.015, 3), DEEP + rng.uniform(0.14, 0.24), rng.uniform(0.05, 0.075)]}, "rotate": [rng.uniform(-3, 3), rng.uniform(-3, 3), rng.uniform(-4, 4)],
                           "at": [round(x + wide / 2, 3), rng.uniform(-0.03, 0.03), round(height + 0.035, 3)], "slot": "stone"})
        x += wide
    if name == "end":  # the core of the wall shows where it broke, and what fell off lies at its foot
        for i in range(15):
            u = rng.uniform(0.12, 0.98)
            k = min(int(u * (len(tops) - 1)), len(tops) - 2)
            z = tops[k] + (tops[k + 1] - tops[k]) * (u * (len(tops) - 1) - k)
            s = rng.uniform(0.18, 0.36)
            pieces.append({"box": {"size": [s, s * rng.uniform(0.8, 1.2), s * rng.uniform(0.5, 0.75)]}, "rotate": [rng.uniform(-12, 12), rng.uniform(-14, 14), rng.uniform(0, 180)],
                           "at": [round(-WIDE / 2 + WIDE * u, 3), rng.uniform(-0.28, 0.28), round(z - s * 0.12, 3)], "slot": "stone"})
        for i in range(16):
            s = rng.uniform(0.12, 0.34)
            pieces.append({"box": {"size": [s, s * rng.uniform(0.6, 0.9), s * rng.uniform(0.45, 0.7)]}, "rotate": [rng.uniform(-22, 22), rng.uniform(-22, 22), rng.uniform(0, 180)],
                           "at": [rng.uniform(0.2, 1.7), rng.uniform(-1.1, 0.7), s * 0.2], "slot": "stone" if i % 3 else "wash"})
    if far:
        return pieces
    return {"spec_version": 1, "id": f"prop_bee_wall_{name}", "generator": "prop.assembly",
            "params": {"settle": False, "bevel": 0.012, "pieces": pieces}, "materials": used(pieces),
            "textures": {"texels_per_metre": 200, "max_size": 1024},
            "qa": {"max_triangles": 11000, "require_uvs": True, "require_manifold": True, "require_origin_at_base": False, "max_dimension_m": 4.5},
            "lods": [{"max_triangles": 5000, "params": {"bevel": 0, "detail": 0.5, "pieces": section(name, spec, far=True)}}]}


def rough(colour, r=0.95, *layers):
    return {"base_color": [*colour, 1], "roughness": r, "metallic": 0.0, **({"pattern": {"layers": list(layers)}} if layers else {})}


MATERIALS = {
    # Limewash over rubble: the stones show through, more of them near the ground, grey ash on what lies level.
    "wash": rough([0.74, 0.72, 0.66], 0.95,
                  {"mottle": {"color": [0.44, 0.42, 0.36], "scale": 2.2, "coverage": 0.5, "contrast": 1.6, "amount": 0.55, "seed": 2}},
                  {"cells": {"color": [0.42, 0.4, 0.34], "size": 0.3, "width": 0.02, "fill": 0.12, "amount": 0.35, "relief": -0.004}},
                  {"mottle": {"color": [0.24, 0.23, 0.17], "scale": 4.5, "coverage": 0.3, "contrast": 3.0, "stretch": [1, 1, 5], "amount": 0.55, "seed": 5}},
                  {"mottle": {"color": [0.33, 0.3, 0.25], "scale": 3.2, "coverage": 0.26, "contrast": 6.0, "amount": 0.85, "seed": 9, "relief": -0.012}},
                  {"gradient": {"color": [0.17, 0.17, 0.11], "axis": "z", "from": 0.0, "to": 1.0, "breakup": 0.9, "amount": 0.75}},
                  {"facing": {"color": [0.42, 0.41, 0.38], "direction": [0, 0, 1], "angle": 40, "breakup": 0.5, "amount": 0.7}}),
    "stone": rough([0.33, 0.31, 0.27], 0.92,
                   {"mottle": {"color": [0.2, 0.19, 0.16], "scale": 7, "coverage": 0.5, "contrast": 2, "amount": 0.7, "relief": -0.004}},
                   {"mottle": {"color": [0.55, 0.53, 0.47], "scale": 5, "coverage": 0.35, "contrast": 4, "amount": 0.7, "seed": 4}},
                   {"edges": {"color": [0.5, 0.48, 0.43], "radius": 0.02, "breakup": 0.6}},
                   {"facing": {"color": [0.42, 0.41, 0.38], "direction": [0, 0, 1], "angle": 35, "breakup": 0.6, "amount": 0.7}}),
    "shade": rough([0.2, 0.19, 0.16], 1.0, {"mottle": {"color": [0.11, 0.1, 0.08], "scale": 5, "coverage": 0.5, "amount": 0.7}}),
    "straw": rough([0.42, 0.29, 0.12], 0.9,
                   {"grain": {"color": [0.2, 0.12, 0.045], "spacing": 0.012, "axis": "z", "warp": 0.5, "sharpness": 2.0, "amount": 0.5}},
                   {"grain": {"color": [0.55, 0.42, 0.22], "spacing": 0.055, "axis": "x", "warp": 0.35, "sharpness": 6, "amount": 0.5}},
                   {"mottle": {"color": [0.27, 0.22, 0.14], "scale": 9, "coverage": 0.4, "contrast": 2, "amount": 0.6}},
                   {"cavities": {"color": [0.07, 0.045, 0.02], "radius": 0.02, "amount": 0.9}}),
    "honey": rough([0.3, 0.145, 0.022], 0.22, {"mottle": {"color": [0.12, 0.05, 0.008], "scale": 14, "coverage": 0.5, "contrast": 2, "amount": 0.8}}),
    "paper": rough([0.52, 0.45, 0.31], 0.95, {"mottle": {"color": [0.3, 0.24, 0.15], "scale": 12, "coverage": 0.4, "contrast": 2, "amount": 0.6}}),
    "crape": rough([0.018, 0.017, 0.02], 0.85),
    "dark": rough([0.012, 0.01, 0.008], 1.0),
}


def used(pieces: list[dict]) -> dict:
    said = json.dumps(pieces)
    return {k: v for k, v in MATERIALS.items() if f'"slot": "{k}"' in said}


def alone(name: str, pieces: list[dict], budget: int) -> dict:
    return {"spec_version": 1, "id": name, "generator": "prop.assembly", "params": {"bevel": 0, "pieces": pieces}, "materials": used(pieces),
            "textures": {"texels_per_metre": 400, "max_size": 512},
            "qa": {"max_triangles": budget, "require_uvs": True, "require_manifold": True, "require_origin_at_base": True, "max_dimension_m": 1.5}}


def lying_open() -> list[dict]:
    """A hive on its side, its mouth to the front and broken, combs in it."""
    out = skep([0, 0, 0.2], 1.05, 82)
    for i, (y, w) in enumerate(((-0.12, 0.2), (-0.05, 0.27), (0.03, 0.29), (0.1, 0.23))):
        out.append({"box": {"size": [0.13, 0.026, w]}, "rotate": [4 * (i - 1), 6, 0], "at": [-0.06, y, 0.21], "slot": "honey"})
    for x, y, t in ((-0.34, 0.12, 25), (-0.42, -0.14, 100), (-0.2, -0.3, 60)):
        out.append({"box": {"size": [0.17, 0.12, 0.026]}, "rotate": [3, -4, t], "at": [x, y, 0.014], "slot": "honey"})
    return out


def table(rng: random.Random) -> list[dict]:
    """The stone table: a round slab out of true on a drum, chipped, with a hive, a comb and the keeper's things on it."""
    rim = []
    for i in range(22):
        a, r = 2 * math.pi * i / 22, 0.74 * (rng.uniform(0.9, 0.95) if i in (3, 4, 13) else rng.uniform(0.985, 1.01))
        rim.append([round(r * math.cos(a), 3), round(r * math.sin(a), 3)])
    out = [{"extrude": {"outline": rim, "height": 0.12}, "at": [0, 0, 0.7], "rotate": [0.8, -0.6, 0], "slot": "stone"},
           {"lathe": {"profile": [[0.42, 0], [0.43, 0.1], [0.32, 0.16], [0.27, 0.4], [0.31, 0.62], [0.4, 0.72]]}, "slot": "stone", "segments": 14}]
    out += skep([-0.3, 0.2, 0.815], 0.8, 0)
    out.append({"box": {"size": [0.3, 0.2, 0.035]}, "rotate": [0, 0, 24], "at": [0.24, -0.26, 0.838], "slot": "honey"})
    out.append({"box": {"size": [0.23, 0.31, 0.006]}, "rotate": [0, 0, -17], "at": [0.24, 0.24, 0.825], "slot": "paper"})
    out.append({"box": {"size": [0.09, 0.07, 0.05]}, "rotate": [0, 0, 40], "at": [0.2, 0.33, 0.85], "slot": "stone"})
    return out


def bench() -> list[dict]:
    return [{"box": {"size": [1.7, 0.42, 0.13]}, "at": [0, 0, 0.44], "rotate": [0, 1.2, 0], "slot": "stone"},
            {"box": {"size": [0.24, 0.36, 0.41]}, "at": [-0.58, 0, 0.2], "rotate": [0, 0, 4], "slot": "stone"},
            {"box": {"size": [0.26, 0.34, 0.4]}, "at": [0.56, 0.01, 0.195], "rotate": [0, 0, -5], "slot": "stone"}]


def main() -> None:
    specs = [section(k, v) for k, v in SECTIONS.items()]
    specs.append(alone("prop_straw_skep", skep([0, 0, 0], 1.0, 0, 18), 1500))
    specs.append(alone("prop_straw_skep_open", lying_open(), 1800))
    for name, pieces in (("prop_bee_table", table(random.Random(21))), ("prop_bee_bench", bench())):
        spec = alone(name, pieces, 2600)
        spec["params"]["bevel"], spec["qa"]["max_dimension_m"] = 0.012, 2.0
        specs.append(spec)
    for s in specs:
        (SPECS / f"{s['id']}.json").write_text(json.dumps(s, indent=1, ensure_ascii=False, default=float) + "\n", encoding="utf-8")
        print(s["id"])


if __name__ == "__main__":
    main()
