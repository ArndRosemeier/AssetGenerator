"""What stands on the battlefields of the Ashen Marches, written out as prop.assembly specs.

    python tools/props/marches.py        # writes assets/specs/prop_marches_*.json

- `prop_marches_pyre`: a crib of birch logs, burnt black on top, sunk in its own ash.
- `prop_marches_coffin`: a coffin stood on end against a stake, its lid slipped aside.
- `prop_marches_coffin_open`: a coffin lying open, its lid beside it.
- `prop_marches_jars`: lidded ash jars, one of them broken.
- `prop_marches_ledger`: a great open book on a lectern of bones, candles at its foot.
- `prop_marches_linen`: a drying rack with long sheets of linen on its lines.
- `prop_marches_bell`: a bronze bell in a braced timber frame.

Metres, Z up, front -Y, feet at the origin.
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from war import EDGES, MATS, ROOT, cyl, mottle, r3, sides

ASH = [0.46, 0.45, 0.43]


def risen(color: list, top: float, amount: float) -> dict:
    """Mud or ash that has crept up from the ground."""
    return {"gradient": {"color": color, "axis": "z", "from": 0.0, "to": top, "breakup": 0.8, "amount": amount}}


def plain(color: list, roughness: float, *layers: dict, metallic: float = 0.0) -> dict:
    return {
        "base_color": [*color, 1.0],
        "roughness": roughness,
        "metallic": metallic,
        "pattern": {"layers": list(layers)},
    }


SLOTS = {
    "bone": MATS["bone"],
    "iron": MATS["iron"],
    "rope": MATS["rope"],
    # Grey weathered oak: what stands out in the ash for years.
    "oak": plain(
        [0.2, 0.165, 0.135], 0.9,
        mottle([0.09, 0.07, 0.055], 13.0, 0.45, 2, stretch=[1.0, 1.0, 7.0], relief=-0.0018),
        mottle([0.34, 0.31, 0.27], 28.0, 0.34, 7, stretch=[1.0, 1.0, 8.0], amount=0.6, relief=0.0008),
        risen([0.13, 0.11, 0.095], 0.45, 0.8), EDGES),
    "birch": plain(
        [0.6, 0.57, 0.51], 0.85,
        mottle([0.09, 0.075, 0.065], 8.0, 0.32, 3, relief=-0.002),
        mottle([0.42, 0.35, 0.27], 20.0, 0.35, 5, amount=0.6),
        risen([0.11, 0.1, 0.09], 0.7, 0.75)),
    "charred": plain(
        [0.03, 0.027, 0.025], 0.94,
        mottle([0.1, 0.09, 0.085], 17.0, 0.42, 4, relief=-0.003),
        mottle([0.36, 0.35, 0.33], 7.0, 0.26, 9, amount=0.7),
        {"edges": {"color": [0.3, 0.29, 0.28], "radius": 0.02, "breakup": 0.7, "amount": 0.6}}),
    "ash": plain(
        ASH, 1.0,
        mottle([0.24, 0.23, 0.215], 3.0, 0.5, 6, amount=0.7, relief=0.004),
        mottle([0.62, 0.61, 0.59], 15.0, 0.3, 8, amount=0.6),
        mottle([0.09, 0.085, 0.08], 30.0, 0.13, 11, amount=0.6, relief=0.003)),
    "clay": plain(
        [0.27, 0.235, 0.21], 0.8,
        mottle([0.13, 0.11, 0.1], 9.0, 0.45, 2, amount=0.7),
        mottle([0.44, 0.41, 0.37], 21.0, 0.25, 6, amount=0.6, relief=-0.001),
        risen([0.36, 0.35, 0.33], 0.12, 0.7), EDGES),
    "wax": plain([0.68, 0.63, 0.5], 0.6, mottle([0.46, 0.4, 0.28], 18.0, 0.35, 3, amount=0.6)),
    "page": plain(
        [0.66, 0.58, 0.43], 0.95,
        {"grain": {"color": [0.2, 0.15, 0.1], "axis": "y", "spacing": 0.03, "warp": 0.05, "amount": 0.55}},
        mottle([0.42, 0.32, 0.2], 9.0, 0.35, 3, amount=0.6)),
    "leather": plain([0.1, 0.055, 0.045], 0.75, mottle([0.2, 0.13, 0.09], 16.0, 0.35, 5, amount=0.7), EDGES),
    "linen": plain(
        [0.62, 0.59, 0.53], 0.96,
        {"grain": {"color": [0.5, 0.47, 0.41], "axis": "z", "spacing": 0.01, "warp": 0.3, "amount": 0.4}},
        mottle([0.4, 0.37, 0.32], 2.6, 0.42, 4, amount=0.65),
        mottle([0.15, 0.13, 0.11], 10.0, 0.18, 6, amount=0.7),
        risen([0.17, 0.15, 0.125], 0.9, 0.85)),
    "bronze": plain(
        [0.2, 0.13, 0.065], 0.5,
        mottle([0.12, 0.23, 0.18], 7.0, 0.42, 3, roughness=0.9, stretch=[1.0, 1.0, 3.0]),
        mottle([0.05, 0.04, 0.03], 18.0, 0.3, 8),
        {"edges": {"color": [0.5, 0.36, 0.17], "radius": 0.012, "breakup": 0.5, "amount": 0.7}},
        metallic=0.75),
}


def log(a: list, b: list, r: float, slot: str, rng: random.Random) -> list:
    """A log that is not a rod: a bend in its middle, a thinner end, a cut branch."""
    mid = [(p + q) / 2 + rng.uniform(-0.05, 0.05) for p, q in zip(a, b, strict=True)]
    out = [cyl(r3(a), r3(mid), r, slot, r * 0.95), cyl(r3(mid), r3(b), r * 0.95, slot, r * 0.8)]
    if rng.random() < 0.6:
        up = [mid[0] + rng.uniform(-0.1, 0.1), mid[1] + rng.uniform(-0.1, 0.1), mid[2] + r * 1.8]
        out.append(cyl(r3(mid), r3(up), r * 0.36, slot, r * 0.28))
    return out


def heap(x: float, y: float, rx: float, ry: float, h: float) -> dict:
    """A low heap with a flat foot: ash, earth, or a stone half sunk."""
    dome = [[1.0, 0.0], [0.93, 0.22], [0.78, 0.5], [0.55, 0.78], [0.27, 0.95], [0.004, 1.0]]
    n = 24 if rx > 1 else 16 if rx > 0.5 else 8
    return {"lathe": {"profile": [[0.004, 0.0], *dome]}, "scale": [rx, ry, h], "at": [x, y, round(max(0.0, 0.035 - 0.02 * rx), 4)],
            "slot": "ash", "segments": n}


def pyre() -> dict:
    """Six courses crosswise. What lies on top has burnt through and fallen in."""
    rng = random.Random(7)
    out: list = [
        heap(0, 0, 1.75, 1.35, 0.2),
        heap(0.9, 0.7, 0.9, 0.7, 0.12),
        heap(-1.1, -0.5, 0.72, 0.6, 0.13),
    ]
    z = 0.13
    for course in range(6):
        r = 0.135 - course * 0.007
        slot = "birch" if course < 2 else "charred"
        along = course % 2 == 0
        reach, spread, n = (1.45, 0.8, 4) if along else (1.05, 1.15, 5)
        for i in range(n):
            if course >= 4 and i in (1, 2):
                continue  # burnt through
            s = -spread + 2 * spread * i / (n - 1) + rng.uniform(-0.05, 0.05)
            e = reach * rng.uniform(0.82, 1.05)
            f = reach * rng.uniform(0.82, 1.05)
            sag = rng.uniform(-0.03, 0.03)
            a, b = ([-e, s, z + sag], [f, s + rng.uniform(-0.1, 0.1), z - sag])
            if not along:
                a, b = [a[1], a[0], a[2]], [b[1], b[0], b[2]]
            out += log(a, b, r * rng.uniform(0.85, 1.1), slot, rng)
        z += r * 1.72
    # The heart of it, fallen in, with what is left of somebody.
    for i in range(7):
        t = i * 0.9
        out += log([0.5 * math.cos(t), 0.4 * math.sin(t), 0.55], [-0.35 * math.cos(t + 0.5), -0.3 * math.sin(t), 1.2 + 0.05 * i],
                   0.07, "charred", rng)
    out.append({"sphere": {"centre": [0.05, 0, 0.72], "radius": 0.62}, "scale": [1.1, 0.8, 0.6], "slot": "ash",
                "segments": 16})
    for x, y in ((-1.7, -1.05), (1.75, 0.95)):
        out.append(cyl([x, y, 0], [x * 0.98, y, 1.9], 0.035, "iron", 0.026))
        out.append({"torus": {"centre": [x * 0.98, y, 1.93], "radius": 0.07, "thickness": 0.016, "axis": "y"}, "slot": "iron"})
    return {"pieces": out, "slots": ["birch", "charred", "ash", "iron"], "qa": 9000, "dim": 4.6}


HEX = [[-0.17, 0.0], [0.17, 0.0], [0.33, 1.36], [0.19, 1.92], [-0.19, 1.92], [-0.33, 1.36]]


def shrunk(by: float) -> list:
    return [[round(x * (1 - by / 0.3), 4), round(0.96 + (y - 0.96) * (1 - by / 0.96), 4)] for x, y in HEX]


def lid(rng: random.Random) -> list:
    """Three boards that run the length, two battens and the nails."""
    out: list = [{"extrude": {"outline": HEX, "height": 0.03}, "slot": "oak"}]
    for y, w in ((0.42, 0.44), (1.36, 0.62)):
        out.append({"box": {"size": [w, 0.075, 0.022]}, "at": [0, y, 0.041], "rotate": [0, 0, rng.uniform(-2, 2)],
                    "slot": "oak"})
        for x in (-w * 0.4, w * 0.4):
            out.append({"sphere": {"centre": [x, y, 0.053], "radius": 0.013}, "slot": "iron"})
    out.append({"box": {"size": [0.045, 0.5, 0.02]}, "at": [0, 0.98, 0.04], "slot": "iron"})
    out.append({"box": {"size": [0.22, 0.045, 0.02]}, "at": [0, 1.1, 0.041], "slot": "iron"})
    return out


def chest() -> dict:
    """The coffin itself, hollow, its foot at y = 0 and its open side up."""
    hollow = {"extrude": {"outline": shrunk(0.026), "height": 0.5}, "at": [0, 0, 0.028]}
    return {"extrude": {"outline": HEX, "height": 0.36}, "slot": "oak", "cut": [hollow]}


def coffin() -> dict:
    rng = random.Random(3)
    upright = [chest(), {"group": lid(rng), "rotate": [0, 3, 7], "at": [0.13, 0.0, 0.375]}]
    out: list = [
        {"group": upright, "rotate": [78, 0, 0], "at": [0, 0.05, 0.08]},
        cyl([0.1, 0.72, 0], [-0.05, 0.42, 1.62], 0.05, "oak", 0.042),
        {"torus": {"centre": [0, 0, 0], "radius": 0.36, "thickness": 0.016, "axis": "z"}, "scale": [1.0, 1.05, 1], "at": [0, 0.22, 1.3], "slot": "rope"},
        heap(0, 0.25, 0.62, 0.52, 0.12),
    ]
    for x, y, s in ((-0.42, -0.2, 0.13), (0.45, -0.1, 0.16), (0.3, 0.62, 0.15)):
        out.append(heap(x, y, s, s * 0.8, s * 0.8))
    return {"pieces": out, "slots": ["oak", "iron", "rope", "ash"], "qa": 4000, "dim": 2.4}


def coffin_open() -> dict:
    rng = random.Random(8)
    ribs = [{"torus": {"centre": [0, 1.12 + i * 0.07, 0.12], "radius": 0.12, "thickness": 0.011, "axis": "y"},
             "slot": "bone"} for i in range(5)]
    out: list = [
        {"group": [chest(), *ribs, {"sphere": {"centre": [0, 1.62, 0.13], "radius": 0.1}, "slot": "bone"},
                   cyl([-0.07, 0.2, 0.06], [-0.1, 0.95, 0.08], 0.024, "bone"),
                   cyl([0.08, 0.25, 0.06], [0.1, 0.95, 0.08], 0.024, "bone")],
         "rotate": [3, 0, 0], "at": [0, -0.96, 0.0]},
        {"group": lid(rng), "rotate": [0, 38, 9], "at": [0.52, -0.8, 0.22]},
        heap(-0.55, 0.3, 0.46, 0.76, 0.22),
        heap(0.1, 1.05, 0.54, 0.3, 0.17),
    ]
    return {"pieces": out, "slots": ["oak", "iron", "bone", "ash"], "qa": 4500, "dim": 2.8}


def jar(h: float, rng: random.Random, broken: bool = False) -> list:
    r = h * rng.uniform(0.3, 0.38)
    top = 0.6 if broken else 1.0
    outer = [[r * 0.55, 0], [r * 0.85, h * 0.18], [r, h * 0.45], [r * 0.9, h * 0.68]]
    if broken:
        inner = [[r * 0.82, h * 0.68], [r * 0.9, h * 0.45], [r * 0.7, h * 0.18], [0.004, h * 0.12]]
        return [{"lathe": {"profile": [[0.004, 0], *outer, *inner]}, "slot": "clay"},
                {"sphere": {"centre": [0, 0, h * 0.2], "radius": r * 0.86}, "scale": [1, 1, 0.8 * top], "slot": "ash"}]
    neck = [[r * 0.5, h * 0.86], [r * 0.5, h * 0.93], [r * 0.6, h * 0.96], [0.004, h * 0.96]]
    knob = [[0.004, h * 0.96], [r * 0.66, h * 0.965], [r * 0.62, h * 1.02], [r * 0.16, h * 1.06], [r * 0.2, h * 1.12], [0.004, h * 1.14]]
    return [{"lathe": {"profile": [[0.004, 0], *outer, *neck]}, "slot": "clay"},
            {"lathe": {"profile": knob}, "slot": "clay"},
            {"torus": {"centre": [0, 0, h * 0.9], "radius": r * 0.53, "thickness": 0.012, "axis": "z"}, "slot": "rope"},
            {"box": {"size": [0.07, 0.006, 0.09]}, "rotate": [-14, 0, 0], "at": [0, -r * 0.93, h * 0.62], "slot": "page"}]


def jars() -> dict:
    rng = random.Random(21)
    out: list = [heap(0, 0, 0.92, 0.6, 0.06)]
    for x, y, h, turn in ((0, 0.12, 0.72, 10), (0.44, 0.2, 0.52, -25), (-0.42, 0.22, 0.58, 30), (0.22, -0.26, 0.4, -8),
                          (-0.24, -0.24, 0.46, 18)):
        out.append({"group": jar(h, rng), "rotate": [rng.uniform(-4, 4), rng.uniform(-4, 4), turn], "at": [x, y, 0.02]})
    out.append({"group": jar(0.5, rng, broken=True), "rotate": [74, 0, 40], "at": [0.62, -0.3, 0.15]})
    for x, y, t in ((0.82, -0.52, 20), (0.5, -0.62, 80), (0.95, -0.2, 140)):
        out.append({"extrude": {"outline": [[0, 0], [0.13, 0.02], [0.1, 0.1], [0.02, 0.09]], "height": 0.012},
                    "rotate": [8, 5, t], "at": [x, y, 0.03], "slot": "clay"})
    return {"pieces": out, "slots": ["clay", "ash", "rope", "page"], "qa": 7000, "dim": 2.2}


def ledger() -> dict:
    """The Court's book. The lectern is made of people who are in it."""
    rng = random.Random(12)
    out: list = []
    for course in range(8):
        n = 12 - course
        r = 0.46 - course * 0.044
        for i in range(n):
            a = 2 * math.pi * (i + 0.5 * (course % 2)) / n
            at = r3([r * math.cos(a), r * math.sin(a), 0.1 + course * 0.13])
            if (i + course) % 3:
                skull = [{"sphere": {"centre": [0, 0, 0], "radius": 0.1}, "scale": [0.85, 1.05, 0.95], "slot": "bone", "segments": 9},
                         {"box": {"size": [0.1, 0.09, 0.07]}, "at": [0, -0.07, -0.075], "slot": "bone"}]
                skull += [{"sphere": {"centre": [s * 0.036, -0.082, -0.012], "radius": 0.024}, "slot": "leather", "segments": 5} for s in (-1, 1)]
                out.append({"group": skull, "rotate": [rng.uniform(-15, 10), rng.uniform(-14, 14), math.degrees(a) + 90], "at": at})
            else:
                b = [at[0] * 0.75 + rng.uniform(-0.1, 0.1), at[1] * 0.75, at[2] + 0.32]
                out.append(cyl(at, r3(b), 0.026, "bone", 0.022))
                out.append({"sphere": {"centre": r3(b), "radius": 0.042}, "slot": "bone", "segments": 6})
    out.append(cyl([0, 0, 0], [0, 0, 1.12], 0.16, "oak", 0.12))
    out.append(cyl([0, 0, 0], [0, 0, 1.02], 0.42, "leather", 0.13))  # what the skulls lie on
    book: list = [{"box": {"size": [1.0, 0.66, 0.035]}, "at": [0, 0, 0], "slot": "leather"}]
    for s in (-1, 1):
        book.append({"box": {"size": [0.46, 0.6, 0.075]}, "rotate": [0, s * 4, 0], "at": [s * 0.235, 0, 0.05], "slot": "page"})
        book.append({"box": {"size": [0.44, 0.58, 0.012]}, "rotate": [0, s * 9, 0], "at": [s * 0.232, 0.004, 0.106], "slot": "page"})
    book.append({"box": {"size": [0.03, 0.8, 0.008]}, "at": [0.06, -0.06, 0.108], "slot": "leather"})
    out.append({"group": book, "rotate": [28, 0, 0], "at": [0, -0.03, 1.2]})
    for i in range(9):
        a = 0.4 + i * 0.7
        d, h = rng.uniform(0.55, 0.8), rng.uniform(0.07, 0.22)
        x, y = d * math.cos(a), d * math.sin(a)
        out.append(cyl(r3([x, y, 0]), r3([x, y, h]), 0.03, "wax", 0.026))
        out.append(cyl(r3([x, y, 0]), r3([x, y, 0.02]), 0.055, "wax", 0.035))
    return {"pieces": out, "slots": ["bone", "leather", "oak", "page", "wax"], "qa": 14500, "dim": 2.0}


def sheet_of(w: float, long: float, rng: random.Random, torn: bool) -> list:
    """Linen over a line: folds side by side, the hem not level."""
    n = 6
    step = w / n
    out: list = []
    for i in range(n):
        d = long * rng.uniform(0.9, 1.0) * (0.55 if torn and i >= 4 else 1.0)
        outline = [[step + 0.03, 0], [step + 0.03, -d * rng.uniform(0.93, 1)], [step * 0.4, -d], [0, -d * rng.uniform(0.92, 1)], [0, 0]]
        out.append({"extrude": {"outline": [r3(p) for p in outline], "height": 0.008},
                    "rotate": [90 + rng.uniform(-2, 2), 0, 16 if i % 2 else -16],
                    "at": r3([-w / 2 + step * i, -0.03 if i % 2 else 0.02, 0]), "slot": "linen"})
    return out


def linen() -> dict:
    rng = random.Random(5)
    out: list = []
    for x in (-2.3, 2.3):
        for s in (-1, 1):
            out.append(cyl([x, s * 0.72, 0], [x, s * -0.1, 2.5], 0.05, "oak", 0.04))
        out.append(cyl([x, -0.42, 0.95], [x, 0.42, 0.95], 0.032, "oak"))
        out.append({"torus": {"centre": [x, 0, 2.16], "radius": 0.07, "thickness": 0.02, "axis": "x"}, "slot": "rope"})
    out.append(cyl([-2.6, 0, 2.2], [2.6, 0, 2.16], 0.04, "oak", 0.034))
    for x, w, long, torn in ((-1.5, 1.15, 1.85, False), (-0.1, 1.2, 1.7, True), (1.35, 1.2, 1.95, False)):
        out.append({"group": sheet_of(w, long, rng, torn), "at": [x, 0, 2.2]})
    out.append({"group": [{"box": {"size": [0.9, 0.5, 0.05]}, "slot": "linen"}, {"box": {"size": [0.84, 0.46, 0.05]}, "at": [0.02, 0, 0.05], "slot": "linen"},
                          {"box": {"size": [0.88, 0.48, 0.05]}, "at": [-0.02, 0.01, 0.1], "slot": "linen"}],
                "rotate": [0, 0, 24], "at": [0.6, -1.1, 0.03]})
    return {"pieces": out, "slots": ["oak", "linen", "rope"], "qa": 2500, "dim": 5.6}


def bell() -> dict:
    """A church bell, brought out of its tower and hung low, so that it can be struck by hand."""
    out: list = []
    for x in (-1.25, 1.25):
        for s in (-1, 1):
            out.append(cyl([x, s * 0.95, 0], [x, s * 0.12, 2.75], 0.1, "oak", 0.085))
        out.append(cyl([x, -0.75, 0.62], [x, 0.75, 0.62], 0.065, "oak"))
        out.append(cyl([x, -0.42, 1.7], [x, 0.42, 1.7], 0.06, "oak"))
        out.append(cyl([x, 0, 0.62], [x * 0.35, 0, 2.62], 0.055, "oak"))
        out.append({"torus": {"centre": [x, 0, 2.6], "radius": 0.14, "thickness": 0.03, "axis": "x"}, "slot": "rope"})
    out.append({"box": {"size": [3.0, 0.24, 0.26]}, "at": [0, 0, 2.66], "slot": "oak"})
    for x in (-0.16, 0.16):
        out.append({"box": {"size": [0.07, 0.28, 0.32]}, "at": [x, 0, 2.62], "slot": "iron"})
    outer = [[0.62, 0.0], [0.64, 0.05], [0.55, 0.16], [0.45, 0.42], [0.39, 0.72], [0.34, 0.9], [0.2, 0.99], [0.004, 1.0]]
    inner = [[0.004, 0.9], [0.28, 0.85], [0.34, 0.68], [0.4, 0.4], [0.5, 0.14], [0.56, 0.0]]
    hung: list = [{"lathe": {"profile": [*inner, *outer]}, "slot": "bronze"}]
    for z, r in ((0.2, 0.545), (0.26, 0.522), (0.78, 0.385)):
        hung.append({"torus": {"centre": [0, 0, z], "radius": r, "thickness": 0.014, "axis": "z"}, "slot": "bronze"})
    hung.append(cyl([0, 0, 0.98], [0, 0, 1.16], 0.09, "bronze", 0.07))
    hung.append(cyl([0, 0, 0.92], [0.07, 0, 0.06], 0.026, "iron"))
    hung.append({"sphere": {"centre": [0.075, 0, 0.0], "radius": 0.085}, "slot": "iron"})
    out.append({"group": hung, "at": [0, 0, 1.38]})
    out.append({"tube": {"path": [[0.08, 0, 1.36], [0.1, -0.03, 0.9], [0.05, -0.06, 0.35], [0.2, -0.2, 0.03], [0.5, -0.15, 0.03]], "radius": 0.02},
                "slot": "rope"})
    for x, y, s in ((-1.3, -1.1, 0.2), (1.35, 1.12, 0.22), (1.2, -1.15, 0.17), (-1.35, 1.1, 0.18)):
        out.append(heap(x, y, s, s * 0.8, s * 0.9))
    return {"pieces": out, "slots": ["oak", "bronze", "iron", "rope", "ash"], "qa": 6000, "dim": 3.4}


PROPS = {"pyre": pyre, "coffin": coffin, "coffin_open": coffin_open, "jars": jars, "ledger": ledger, "linen": linen, "bell": bell}


def main() -> int:
    for name, make in PROPS.items():
        made = make()
        spec = {
            "spec_version": 1,
            "id": f"prop_marches_{name}",
            "generator": "prop.assembly",
            "textures": {"texels_per_metre": 400, "max_size": 512},
            "params": {"pieces": [p if "segments" in p else sides(p) for p in made["pieces"]], "settle": True},
            "materials": {slot: SLOTS[slot] for slot in made["slots"]},
            "qa": {
                "max_triangles": made["qa"],
                "require_uvs": True,
                "require_manifold": True,
                "require_origin_at_base": True,
                "max_dimension_m": made["dim"],
            },
        }
        path = ROOT / "assets" / "specs" / f"prop_marches_{name}.json"
        path.write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8")
        print(path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
