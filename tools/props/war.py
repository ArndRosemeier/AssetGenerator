"""What stands and lies about where two camps are at war, written out as prop.assembly specs.

    python tools/props/war.py            # writes assets/specs/prop_war_*.json

- `prop_war_drum`: a great drum on its side in a braced timber frame, tusks over it.
- `prop_war_banner`: a five metre pole with a long torn banner, its cloth pale so a game can
  tint it, and a skull on the cross-bar.
- `prop_war_spears`: spears stuck in the ground and one snapped off.
- `prop_war_shield`: a split round shield half sunk in the ground, an axe beside it.

Metres, Z up, front -Y, feet at the origin.
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = json.loads((Path(__file__).with_name("dungeon_materials.json")).read_text(encoding="utf-8"))


def mottle(color: list, scale: float, coverage: float, seed: int, **more: object) -> dict:
    return {"mottle": {"color": color, "scale": scale, "coverage": coverage, "contrast": 2.6, "seed": seed, **more}}


EDGES = {"edges": {"color": [0.42, 0.3, 0.18], "radius": 0.012, "breakup": 0.6, "amount": 0.5}}
DUST = {"gradient": {"color": [0.3, 0.17, 0.09], "axis": "z", "from": 0.0, "to": 0.5, "breakup": 0.7, "amount": 0.7}}
MATS = {
    **{k: SHARED[k] for k in ("bone",)},
    "timber": {
        "base_color": [0.17, 0.1, 0.06, 1.0],
        "roughness": 0.86,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                mottle([0.08, 0.048, 0.03], 14.0, 0.45, 2, stretch=[1.0, 1.0, 6.0], relief=-0.0016),
                mottle([0.27, 0.19, 0.12], 30.0, 0.3, 7, stretch=[1.0, 1.0, 7.0], amount=0.6, relief=0.0008),
                DUST,
                EDGES,
            ]
        },
    },
    "iron": {
        "base_color": [0.075, 0.07, 0.066, 1.0],
        "roughness": 0.55,
        "metallic": 0.65,
        "pattern": {
            "layers": [
                mottle([0.26, 0.1, 0.04], 12.0, 0.45, 1, roughness=0.92, relief=0.001),
                {"edges": {"color": [0.34, 0.33, 0.31], "radius": 0.008, "breakup": 0.45, "amount": 0.7}},
            ]
        },
    },
    "hide": {
        "base_color": [0.5, 0.35, 0.21, 1.0],
        "roughness": 0.8,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                mottle([0.3, 0.17, 0.09], 4.0, 0.45, 3, amount=0.75),
                mottle([0.62, 0.49, 0.33], 11.0, 0.3, 9, amount=0.6),
                mottle([0.12, 0.06, 0.04], 26.0, 0.18, 12, amount=0.7, relief=-0.0008),
            ]
        },
    },
    "rope": {"base_color": [0.33, 0.24, 0.14, 1.0], "roughness": 0.95, "metallic": 0.0},
    "cloth": {
        "base_color": [0.72, 0.68, 0.62, 1.0],
        "roughness": 0.95,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                {"grain": {"color": [0.55, 0.51, 0.45], "axis": "z", "spacing": 0.012, "warp": 0.3, "amount": 0.5}},
                mottle([0.4, 0.35, 0.29], 3.0, 0.42, 4, amount=0.7),
                mottle([0.16, 0.12, 0.09], 9.0, 0.2, 6, amount=0.75),
                {
                    "gradient": {
                        "color": [0.2, 0.13, 0.08],
                        "axis": "z",
                        "from": 1.5,
                        "to": 2.7,
                        "breakup": 0.8,
                        "amount": 0.75,
                    }
                },
            ]
        },
    },
    "paint": {
        "base_color": [0.3, 0.06, 0.035, 1.0],
        "roughness": 0.85,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                mottle([0.15, 0.09, 0.055], 9.0, 0.48, 5, stretch=[1.0, 5.0, 1.0], relief=-0.0015),
                mottle([0.05, 0.035, 0.03], 24.0, 0.25, 8, relief=-0.001),
                EDGES,
            ]
        },
    },
}


def cyl(a: list, b: list, r: float, slot: str, r_b: float | None = None, **more: object) -> dict:
    shape = {"a": a, "b": b, "radius": r}
    if r_b is not None:
        shape["radius_b"] = r_b
    return {"cylinder": shape, "slot": slot, **more}


def r3(p: list) -> list:
    return [round(v, 4) for v in p]


def war_drum() -> dict:
    """The drum lies on its side, its two skins to the front and the back."""
    axle, radius, deep = 1.42, 0.86, 0.52
    out: list = []
    # A staved shell, bulging in the middle.
    lines = [[radius - 0.03, -deep], [radius + 0.03, -deep * 0.5], [radius + 0.05, 0.0], [radius + 0.03, deep * 0.5]]
    shell = [[0.005, -deep], *lines, [radius - 0.03, deep], [0.005, deep]]
    out.append({"lathe": {"profile": shell}, "rotate": [90, 0, 0], "at": [0, 0, axle], "slot": "timber"})
    for y in (-deep - 0.012, deep + 0.012):
        out.append(cyl([0, y - 0.02, axle], [0, y + 0.02, axle], radius - 0.05, "hide"))
        ring = {"centre": [0, y * 0.94, axle], "radius": radius + 0.005, "thickness": 0.042, "axis": "y"}
        out.append({"torus": ring, "slot": "iron"})
    # Ropes in a zigzag from ring to ring.
    n = 22
    for i in range(n):
        y = -deep * 0.9 if i % 2 else deep * 0.9
        ends = []
        for k, side in ((i, 1), (i + 1, -1)):
            a = 2 * math.pi * k / n
            ends.append(r3([(radius + 0.045) * math.sin(a), side * y, axle + (radius + 0.045) * math.cos(a)]))
        mid = r3([(ends[0][0] + ends[1][0]) * 0.545, 0, axle + (ends[0][2] + ends[1][2] - 2 * axle) * 0.545])
        out.append({"tube": {"path": [ends[0], mid, ends[1]], "radius": 0.014}, "slot": "rope"})
    # The frame: two crossed legs before and behind, tied by rails.
    for y in (-0.74, 0.74):
        for s in (-1, 1):
            out.append(cyl([s * 1.12, y, 0.0], [s * 0.72, y * 0.93, 2.36], 0.085, "timber", 0.065))
            out.append(cyl([s * 1.1, y, 0.24], [s * -0.1, y, 0.62], 0.05, "timber"))
        out.append(cyl([-1.18, y, 0.42], [1.18, y, 0.42], 0.065, "timber"))
    for s in (-1, 1):
        for z, x in ((0.42, 1.03), (1.42, 0.93), (2.2, 0.76)):
            out.append(cyl([s * x, -0.92, z], [s * x, 0.92, z], 0.055, "timber"))
        for y in (-0.7, 0.7):
            out.append({"torus": {"centre": [s * 0.76, y, 2.2], "radius": 0.085, "thickness": 0.022, "axis": "y"},
                        "slot": "rope"})
        # A tusk curling up from each head of the frame.
        path = [[s * 0.74, 0, 2.2], [s * 1.02, 0, 2.36], [s * 1.2, 0, 2.62], [s * 1.12, 0, 2.94]]
        for a, b, ra, rb in zip(path, path[1:], (0.085, 0.072, 0.052), (0.072, 0.052, 0.008), strict=False):
            out.append(cyl(a, b, ra, "bone", rb))
            out.append({"sphere": {"centre": b, "radius": rb}, "slot": "bone"})
    # Two beaters lean on the frame.
    for x, lean in ((1.42, 0.3), (1.52, 0.12)):
        out.append(cyl([x, -0.62, 0.02], [x - 0.3, -0.62 + lean, 1.0], 0.026, "timber"))
        out.append({"sphere": {"centre": [x - 0.3, -0.62 + lean, 1.03], "radius": 0.1}, "slot": "hide"})
    return {"pieces": out, "slots": ["timber", "hide", "iron", "rope", "bone"], "qa": 14000, "dim": 3.4}


def war_banner() -> dict:
    """A long torn banner on a pole that is not quite straight."""
    rng = random.Random(51)
    out: list = [
        cyl([0, 0, 0], [0.03, 0, 2.5], 0.06, "timber", 0.052),
        cyl([0.03, 0, 2.46], [0, 0, 5.0], 0.052, "timber", 0.036),
        cyl([-0.82, -0.05, 4.42], [0.84, -0.05, 4.5], 0.036, "timber"),
        {"torus": {"centre": [0.005, -0.02, 4.46], "radius": 0.062, "thickness": 0.024, "axis": "z"}, "slot": "rope"},
        {"blade": {"stations": [[4.96, 0.07, 0.07, 0.03], [5.12, 0.1, 0.1, 0.024], [5.42, 0, 0, 0.008]]},
         "rotate": [0, 0, 90], "slot": "iron"},
        cyl([0, 0, 4.9], [0, 0, 5.02], 0.055, "iron", 0.048),
        # A skull hung under the point.
        {"sphere": {"centre": [0, -0.12, 4.74], "radius": 0.115}, "slot": "bone"},
        {"box": {"size": [0.12, 0.12, 0.1]}, "at": [0, -0.16, 4.63], "slot": "bone"},
    ]
    # Folds: strips side by side, each a hand before or behind its neighbour.
    n = 7
    width = 1.36 / n
    for i in range(n):
        x = -0.68 + width * i
        long = 2.3 + 0.5 * math.sin(i * 2.1) * rng.uniform(0.5, 1) - (0.5 if i in (0, 6) else 0)
        w = width + 0.05
        outline = [[0, 0], [0, -long * 0.6], [w * 0.1, -long * 0.83], [w * 0.3, -long], [w * 0.55, -long * 0.87],
                   [w * 0.8, -long * rng.uniform(0.9, 1.05)], [w, -long * 0.7], [w, 0]]
        fold = 0.045 if i % 2 else -0.015
        out.append({"extrude": {"outline": [r3(p) for p in reversed(outline)], "height": 0.012},
                    "rotate": [90 + rng.uniform(-1.5, 2.5), 0, 14 if i % 2 else -14], "at": r3([x, -0.075 - fold, 4.47]),
                    "slot": "cloth"})
    for i in range(5):
        x = -0.6 + 0.3 * i
        out.append({"torus": {"centre": [round(x, 3), -0.055, round(4.46 + x * 0.045, 3)], "radius": 0.05,
                              "thickness": 0.012, "axis": "x"}, "slot": "rope"})
    # Stones that wedge the foot.
    for a, s in ((20, 0.13), (140, 0.16), (255, 0.12)):
        t = math.radians(a)
        out.append({"sphere": {"centre": r3([0.13 * math.cos(t), 0.13 * math.sin(t), 0.04]), "radius": s},
                    "scale": [1, 0.8, 0.7], "slot": "bone"})
    return {"pieces": out, "slots": ["timber", "rope", "iron", "bone", "cloth"], "qa": 6000, "dim": 5.6}


def spear(long: float, head: bool = True) -> list:
    out = [cyl([0, 0, 0], [0, 0, long], 0.02, "timber", 0.017)]
    if head:
        out.append(cyl([0, 0, long - 0.1], [0, 0, long + 0.05], 0.024, "iron", 0.016))
        leaf = [[long + 0.03, 0.007, 0.03], [long + 0.12, 0.009, 0.06], [long + 0.36, 0.0, 0.0]]
        out.append({"loft": {"sections": leaf, "power": 1.2}, "segments": 6, "slot": "iron"})
    else:
        out.append(cyl([0, 0, long - 0.02], [0.012, 0, long + 0.09], 0.015, "timber", 0.002))
    return out


def war_spears() -> dict:
    out: list = []
    # Butts and points in the ground: the lean of each, and where it stands.
    for x, y, lean, turn, long, head in ((0, 0, 24, 30, 1.7, True), (0.42, 0.24, 38, 160, 1.45, True),
                                         (-0.36, 0.3, 14, 250, 0.85, False)):
        out.append({"group": spear(long, head), "rotate": [lean, 0, turn], "at": [x, y, -0.03]})
    out.append({"group": spear(1.2), "rotate": [88.6, 0, 74], "at": [-0.75, -0.32, 0.03]})
    return {"pieces": out, "slots": ["timber", "iron"], "qa": 1600, "dim": 2.4}


def war_shield() -> dict:
    planks: list = []
    radius = 0.46
    for i in range(6):
        x0, x1 = (-radius + i * 2 * radius / 6 + 0.004, -radius + (i + 1) * 2 * radius / 6 - 0.004)
        if i == 4:
            continue  # hacked away
        cut = 0.55 if i == 5 else 1.0
        up = [math.sqrt(max(radius**2 - x * x, 0.002)) for x in (x0, x1)]
        outline = [[x0, -up[0]], [x1, -up[1]], [x1, up[1] * cut], [x0, up[0] * cut]]
        planks.append({"extrude": {"outline": [r3(p) for p in outline], "height": 0.024 + 0.003 * (i % 2)},
                       "slot": "paint"})
    planks += [
        {"box": {"size": [0.84, 0.07, 0.02]}, "at": [-0.02, 0.05, -0.008], "slot": "timber"},
        {"sphere": {"centre": [0, 0, 0.02], "radius": 0.115}, "scale": [1, 1, 0.7], "slot": "iron"},
        {"torus": {"centre": [0, 0, 0.026], "radius": 0.125, "thickness": 0.013, "axis": "z"}, "slot": "iron"},
    ]
    out: list = [
        {"group": planks, "rotate": [24, 9, 15], "at": [0, 0, 0.17]},
        # The plank that was struck off, and an axe that did it.
        {"box": {"size": [0.13, 0.5, 0.024]}, "rotate": [0, 3, 58], "at": [0.62, 0.3, 0.014], "slot": "paint"},
        cyl([0.35, -0.62, 0.018], [0.98, -0.32, 0.024], 0.019, "timber"),
        {"extrude": {"outline": [[0, -0.05], [0.2, -0.13], [0.24, 0], [0.2, 0.13], [0, 0.05]], "height": 0.026},
         "rotate": [2, -5, 115], "at": [0.95, -0.34, 0.006], "slot": "iron"},
    ]
    return {"pieces": out, "slots": ["paint", "timber", "iron"], "qa": 2200, "dim": 1.8}


def sides(piece: dict) -> dict:
    """Fewer sides on what is thin: these stand about by the dozen."""
    if "group" in piece:
        return {**piece, "group": [sides(p) for p in piece["group"]]}
    thin = piece.get("cylinder", piece.get("tube", {})).get("radius")
    if thin is not None:
        n = 5 if thin < 0.03 else 8 if thin < 0.1 else 24
    elif "torus" in piece:
        n = 32 if piece["torus"]["radius"] > 0.5 else 10
    elif "sphere" in piece:
        n = 10
    elif "lathe" in piece:
        n = 28
    else:
        return piece
    return {**piece, "segments": n}


PROPS = {"drum": war_drum, "banner": war_banner, "spears": war_spears, "shield": war_shield}


def main() -> int:
    for name, make in PROPS.items():
        made = make()
        spec = {
            "spec_version": 1,
            "id": f"prop_war_{name}",
            "generator": "prop.assembly",
            "textures": {"texels_per_metre": 512, "max_size": 512},
            "params": {"pieces": [sides(p) for p in made["pieces"]], "settle": True},
            "materials": {slot: MATS[slot] for slot in made["slots"]},
            "qa": {
                "max_triangles": made["qa"],
                "require_uvs": True,
                "require_manifold": True,
                "require_origin_at_base": True,
                "max_dimension_m": made["dim"],
            },
        }
        path = ROOT / "assets" / "specs" / f"prop_war_{name}.json"
        path.write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8")
        print(path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
