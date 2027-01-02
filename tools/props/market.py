"""A market's goods, and the stall they lie on: writes their specs (self-made models, no sources).

    python tools/props/market.py             # writes assets/specs/market_*.json
    python tools/props/market.py --list      # only their names

Fruit, vegetables and roots are `prop.goods` (assetkit/goods.py): heaps that settled by themselves.
What stands beside them (jars, tins, cloth, a scale, slates, a sack, the stall itself) is `prop.assembly`.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPECS = ROOT / "assets" / "specs"


def mat(colour, rough, *layers, metal=0.0, alpha=None):
    m = {"base_color": [*colour, 1], "roughness": rough, "metallic": metal}
    if layers:
        m["pattern"] = {"layers": list(layers)}
    if alpha:
        m["alpha"] = alpha
    return m


def mottle(colour, scale, coverage, amount=1.0, **more):
    return {"mottle": {"color": list(colour), "scale": scale, "coverage": coverage, "amount": amount, **more}}


def cavities(colour, radius, amount=0.7):
    return {"cavities": {"color": list(colour), "radius": radius, "amount": amount}}


WOOD = mat(
    [0.30, 0.215, 0.13], 0.86,
    mottle([0.2, 0.13, 0.075], 9, 0.5, 0.7, stretch=[0.25, 1, 3]),
    {"grain": {"color": [0.13, 0.085, 0.05], "spacing": 0.011, "axis": "z", "warp": 1.6, "sharpness": 3, "amount": 0.5, "relief": -0.0006}},
    mottle([0.42, 0.37, 0.3], 5, 0.35, 0.55, seed=4),
    {"edges": {"color": [0.5, 0.42, 0.31], "radius": 0.006, "amount": 0.5, "breakup": 0.6}},
    cavities([0.06, 0.04, 0.025], 0.01, 0.6),
)  # fmt: skip
WICKER = mat(
    [0.36, 0.22, 0.1], 0.78,
    mottle([0.22, 0.12, 0.05], 30, 0.45, 0.7),
    mottle([0.5, 0.34, 0.17], 22, 0.3, 0.6, seed=3),
    cavities([0.05, 0.028, 0.012], 0.006, 0.8),
)  # fmt: skip
TIN = mat(
    [0.5, 0.5, 0.48], 0.38,
    mottle([0.32, 0.31, 0.29], 25, 0.45, 0.6, roughness=0.55),
    {"spots": {"color": [0.6, 0.6, 0.58], "size": 0.014, "spacing": 0.019, "density": 0.9, "softness": 0.9, "amount": 0.3, "relief": -0.0006}},
    metal=1.0,
)  # fmt: skip
LEAF = mat(
    [0.06, 0.17, 0.03], 0.5,
    mottle([0.11, 0.24, 0.04], 12, 0.45, 0.8),
    mottle([0.33, 0.31, 0.07], 7, 0.16, 0.7, seed=8),
    {"grain": {"color": [0.13, 0.26, 0.07], "spacing": 0.012, "axis": "z", "warp": 0.6, "sharpness": 4, "amount": 0.4, "relief": 0.0004}},
)  # fmt: skip
STALK = mat([0.17, 0.15, 0.05], 0.85, mottle([0.08, 0.055, 0.025], 60, 0.5, 0.8))

FRUIT = {
    "breadfruit": mat(
        [0.40, 0.42, 0.05], 0.62,
        mottle([0.25, 0.34, 0.04], 14, 0.45, 0.8),
        {"cells": {"color": [0.16, 0.2, 0.025], "size": 0.0115, "width": 0.0026, "fill": 0.25, "relief": -0.0016}},
        mottle([0.36, 0.2, 0.04], 18, 0.14, 0.7, seed=5),
    ),
    "plum": mat(
        [0.24, 0.012, 0.022], 0.28,
        mottle([0.1, 0.006, 0.02], 28, 0.45, 0.8),
        mottle([0.42, 0.07, 0.04], 20, 0.25, 0.7, seed=3),
        {"spots": {"color": [0.45, 0.2, 0.12], "size": 0.0016, "spacing": 0.006, "density": 0.6, "amount": 0.5}},
    ),
    "pod": mat(
        [0.2, 0.025, 0.14], 0.42,
        mottle([0.34, 0.07, 0.24], 18, 0.4, 0.8),
        mottle([0.07, 0.012, 0.06], 26, 0.3, 0.7, seed=2),
        cavities([0.05, 0.008, 0.045], 0.006, 0.7),
    ),
    "banana": mat(
        [0.62, 0.27, 0.03], 0.5,
        mottle([0.7, 0.38, 0.06], 15, 0.45, 0.8),
        mottle([0.1, 0.045, 0.012], 42, 0.17, 0.85, seed=6),
        {"edges": {"color": [0.3, 0.13, 0.03], "radius": 0.008, "amount": 0.35, "breakup": 0.7}},
    ),
    "gourd": mat([0.045, 0.15, 0.022], 0.4, mottle([0.09, 0.22, 0.04], 30, 0.4, 0.7)),
    "gourd_pale": mat([0.36, 0.42, 0.16], 0.42, mottle([0.2, 0.31, 0.08], 45, 0.35, 0.8)),
    "pepper": mat(
        [0.035, 0.16, 0.016], 0.2,
        mottle([0.07, 0.25, 0.025], 16, 0.4, 0.8),
        mottle([0.35, 0.1, 0.015], 9, 0.12, 0.75, seed=9),
    ),
    "pepper_stalk": mat([0.13, 0.25, 0.06], 0.7),
    "tuber": mat(
        [0.17, 0.092, 0.05], 0.94,
        mottle([0.09, 0.045, 0.025], 30, 0.5, 0.8),
        {"grain": {"color": [0.06, 0.03, 0.016], "spacing": 0.009, "axis": "x", "warp": 1.2, "sharpness": 3, "amount": 0.55, "relief": -0.0007}},
        mottle([0.33, 0.24, 0.17], 22, 0.25, 0.7, seed=5),
    ),
    "mushroom": mat(
        [0.44, 0.31, 0.19], 0.72,
        mottle([0.27, 0.16, 0.085], 24, 0.45, 0.75),
        mottle([0.62, 0.52, 0.4], 30, 0.3, 0.6, seed=4),
    ),
    "greens": mat(
        [0.022, 0.085, 0.022], 0.45,
        mottle([0.05, 0.14, 0.03], 24, 0.45, 0.8),
        mottle([0.1, 0.03, 0.05], 16, 0.2, 0.6, seed=3),
    ),
    "twine": mat([0.4, 0.3, 0.17], 0.9),
    "gill": mat([0.58, 0.5, 0.39], 0.8, mottle([0.38, 0.3, 0.21], 60, 0.45, 0.6)),
}  # fmt: skip
HOLDER = {"wood": WOOD, "wicker": WICKER, "tin": TIN, "leaf": LEAF, "stalk": STALK,
          "nail": mat([0.2, 0.15, 0.11], 0.6, metal=0.8)}  # fmt: skip

CRATE, WIDE = [0.42, 0.3, 0.1], [0.5, 0.32, 0.105]
# name: kind, holder, size, how many, leaves between
HEAPS = {
    "breadfruit_crate": ("breadfruit", "crate", WIDE, 10, True),
    "plum_bowl": ("plum", "bowl", [0.19, 0.085], 62, False),
    "plum_crate": ("plum", "crate", CRATE, 120, True),
    "pod_crate": ("pod", "crate", CRATE, 75, False),
    "banana_crate": ("banana", "crate", WIDE, 17, True),
    "gourd_crate": ("gourd", "crate", WIDE, 15, True),
    "pepper_crate": ("pepper", "crate", CRATE, 44, False),
    "pepper_basket": ("pepper", "basket", [0.16, 0.085], 34, False),
    "tuber_basket": ("tuber", "basket", [0.18, 0.08], 22, False),
    "tuber_crate": ("tuber", "crate", CRATE, 30, False),
    "greens_crate": ("greens", "crate", CRATE, 14, False),
    "mushroom_basket": ("mushroom", "basket", [0.17, 0.07], 75, True),
}  # fmt: skip



ROPE = mat([0.36, 0.27, 0.16], 0.92, {"grain": {"color": [0.17, 0.12, 0.065], "spacing": 0.008, "axis": "x", "warp": 0.5, "amount": 0.7, "relief": -0.0006}})
CLAY = mat(
    [0.33, 0.125, 0.065], 0.72,
    mottle([0.2, 0.07, 0.04], 9, 0.45, 0.7),
    mottle([0.46, 0.27, 0.17], 16, 0.25, 0.6, seed=3),
    {"grain": {"color": [0.2, 0.08, 0.045], "spacing": 0.011, "axis": "z", "warp": 0.3, "sharpness": 3, "amount": 0.35, "relief": -0.0005}},
)  # fmt: skip
GLAZE = mat([0.05, 0.1, 0.085], 0.2, mottle([0.11, 0.2, 0.16], 14, 0.4, 0.8), mottle([0.2, 0.12, 0.06], 20, 0.15, 0.7, seed=5))
CAN = mat(
    [0.14, 0.2, 0.17], 0.5,
    mottle([0.26, 0.3, 0.26], 12, 0.35, 0.6),
    mottle([0.2, 0.085, 0.03], 24, 0.2, 0.85, seed=4, roughness=0.9),
    {"edges": {"color": [0.5, 0.48, 0.42], "radius": 0.005, "amount": 0.7, "breakup": 0.5}},
)  # fmt: skip


def weave(colour, dark, axis2="y", stripe=None, step=0.0055):
    layers = [
        mottle([c * 0.75 for c in colour], 6, 0.45, 0.5),
        {"grain": {"color": dark, "spacing": step, "axis": "x", "warp": 0.25, "amount": 0.45, "relief": -0.0004}},
        {"grain": {"color": dark, "spacing": step, "axis": axis2, "warp": 0.25, "amount": 0.45, "relief": -0.0004}},
    ]
    if stripe:
        layers.insert(1, {"grain": {"color": stripe, "spacing": 0.09, "axis": axis2, "warp": 0.05, "sharpness": 5, "amount": 0.9}})
    return mat(colour, 0.95, *layers)


def board(axis):
    m = json.loads(json.dumps(WOOD))
    m["pattern"]["layers"][1]["grain"]["axis"] = axis
    m["pattern"]["layers"][0]["mottle"]["stretch"] = [3, 1, 0.4] if axis == "y" else [0.4, 0.4, 4]
    return m


def stall():
    """Posts, lashed beams and a counter in two tiers. Front to -Y; x 3.5, y 2.3 m."""
    rng = random.Random(4)
    out = []

    def beam(a, b, w, slot, tip=0.0):
        mid = [(p + q) / 2 for p, q in zip(a, b)]
        d = [q - p for p, q in zip(a, b)]
        far = math.hypot(*d)
        k = max(range(3), key=lambda i: abs(d[i]))
        size = [w, w, w]
        size[k] = far
        u, v = (i for i in range(3) if i != k)
        turn = [0.0, 0.0, 0.0]
        # (small leans only: the turn about each other axis)
        if k == 2:
            turn = [-math.degrees(math.atan2(d[1], d[2])), math.degrees(math.atan2(d[0], d[2])), tip]
        elif k == 0:
            turn = [tip, -math.degrees(math.atan2(d[2], d[0])), math.degrees(math.atan2(d[1], d[0]))]
        else:
            turn = [math.degrees(math.atan2(d[2], d[1])), tip, 0]
        out.append({"box": {"size": size}, "rotate": turn, "at": mid, "slot": slot, "bevel": True})

    def lash(at, axis, r=0.062):
        for k in range(4):
            p = list(at)
            p["xyz".index(axis)] += (k - 1.5) * 0.0125
            out.append({"torus": {"centre": p, "radius": r, "thickness": 0.0065, "axis": axis}, "slot": "rope", "segments": 14})

    for x in (-1.68, 1.68):
        for y, high in ((-0.98, 2.32), (1.0, 2.74)):
            beam((x, y, 0), (x + rng.uniform(-0.02, 0.02), y + rng.uniform(-0.02, 0.02), high), 0.085, "wood", rng.uniform(-4, 4))
            lash((x, y, high - 0.13), "z")
        beam((x + 0.075 * (1 if x < 0 else -1), -1.3, 2.13), (x + 0.075 * (1 if x < 0 else -1), 1.28, 2.69), 0.065, "side")
        beam((x + 0.002, -0.92, 0.42), (x, 0.96, 0.4), 0.055, "side", 2)
    beam((-1.95, -0.99, 2.275), (1.95, -0.97, 2.255), 0.07, "board", 3)
    beam((-1.9, 1.0, 2.69), (1.9, 1.02, 2.7), 0.07, "board", -3)
    beam((-1.85, 0.0, 2.485), (1.85, 0.02, 2.475), 0.06, "board", 2)
    # The counter: a low tier in front, a high one behind, planks with gaps.
    for lo, deep, many, top in ((-0.9, 0.62, 4, 0.74), (-0.22, 0.56, 4, 0.98)):
        each = deep / many
        for k in range(many):
            y = lo + (k + 0.5) * each
            end = rng.uniform(0, 0.03)
            out.append({"box": {"size": [3.2 + end, each - 0.008, 0.032]}, "rotate": [rng.uniform(-0.5, 0.5), 0, rng.uniform(-0.1, 0.1)],
                        "at": [end / 2, y, top - 0.016 + rng.uniform(-0.002, 0.002)], "slot": "board", "bevel": True})
        for x in (-1.5, 0.0, 1.5):
            out.append({"box": {"size": [0.07, deep - 0.06, 0.07]}, "at": [x, lo + deep / 2, top - 0.068], "slot": "side", "bevel": True})
            for y in (lo + 0.07, lo + deep - 0.07):
                beam((x + 0.004, y, 0), (x, y, top - 0.1), 0.068, "wood", rng.uniform(-3, 3))
        out.append({"box": {"size": [3.1, 0.028, 0.11]}, "at": [0, lo + 0.022, top - 0.092], "slot": "board", "bevel": True})
    for k in range(3):  # a shelf near the ground for what is kept below
        out.append({"box": {"size": [3.05, 0.17, 0.024]}, "at": [0, -0.74 + k * 0.19, 0.2 + rng.uniform(-0.002, 0.002)], "slot": "board", "bevel": True})
    for x in (-1.5, 1.5):
        beam((x, -0.9, 0.165), (x, -0.26, 0.165), 0.045, "side")
    # What hangs about: loops of rope on two posts.
    for x, y, z in ((-1.68, -1.035, 1.5), (1.68, -1.035, 1.62)):
        for k in range(3):
            w, h = 0.05 + 0.012 * k, 0.19 + 0.035 * k
            path = [[x + w * math.sin(math.tau * i / 12), y - 0.012 * k, z - h + h * math.cos(math.tau * i / 12)] for i in range(12)]
            path.append([path[0][0] + 0.001, path[0][1] - 0.004, path[0][2]])
            out.append({"tube": {"path": path, "radius": 0.0065}, "slot": "rope", "segments": 6})
        out.append({"cylinder": {"a": [x, y + 0.01, z + 0.005], "b": [x, y - 0.05, z + 0.012], "radius": 0.007}, "slot": "nail", "segments": 7})
    return finish(
        "market_stall", "prop.assembly", {"pieces": out, "bevel": 0.004, "settle": False},
        {"wood": board("x"), "board": board("y"), "side": board("x"), "rope": ROPE, "nail": HOLDER["nail"]},
        [{"max_triangles": 6000, "params": {"detail": 0.35, "bevel": 0, "pieces": [p for p in out if "torus" not in p and "tube" not in p and "cylinder" not in p] + [dict(next(p for p in out if "cylinder" in p)), next(p for p in out if "tube" in p)]}, "textures": {"texels_per_metre": 160, "max_size": 512}}],
        24000, 4.5, rate=300,
    )  # fmt: skip


def shade():
    """The cloth over a stall: pale, so that a game can tint it. It sags between three beams."""
    rows = []
    nx, ny = 27, 23
    for j in range(ny):
        v = j / (ny - 1)
        y = -1.34 + 2.66 * v
        line = 2.335 + (y + 0.98) * 0.215
        part = (y + 0.98) / 0.99  # 0, 1, 2 at the beams
        sag = 0.085 * abs(math.sin(math.pi * min(max(part, 0), 2)))
        drop = 0.55 * max(0.0, -0.98 - y) ** 1.0 * 0.9 + 0.3 * max(0.0, y - 1.02)
        row = []
        for i in range(nx):
            u = i / (nx - 1) * 2 - 1
            z = line - sag * (1 - 0.35 * u * u) - drop + 0.012 * math.sin(7 * u + 3 * v) * (0.3 + sag * 8)
            z -= 0.05 * max(0.0, abs(u) - 0.9) * 10 * 0.6
            row.append([1.98 * u + 0.012 * math.sin(9 * v), y + 0.02 * math.sin(5 * u) * (1 if j in (0, ny - 1) else 0.3), z])
        rows.append(row)
    cloth = weave([0.62, 0.56, 0.44], [0.4, 0.35, 0.26], step=0.024)
    cloth["pattern"]["layers"].append(mottle([0.33, 0.29, 0.2], 1.6, 0.4, 0.5, seed=7))
    return finish(
        "market_shade", "prop.assembly", {"pieces": [{"skin": {"rows": rows, "thickness": 0.004}, "slot": "cloth"}], "settle": False, "sharp_angle": 60},
        {"cloth": cloth}, [], 4000, 4.5, rate=250,
    )  # fmt: skip


def jars():
    def jar(x, y, r, h, slot):
        prof = [[r * 0.62, 0], [r * 0.9, h * 0.18], [r, h * 0.42], [r * 0.93, h * 0.66], [r * 0.62, h * 0.84], [r * 0.56, h * 0.88], [r * 0.66, h * 0.93], [r * 0.68, h * 0.96], [r * 0.6, h * 0.97], [r * 0.5, h * 0.93]]
        lid = [[r * 0.49, h * 0.92], [r * 0.58, h * 0.975], [r * 0.6, h * 1.0], [r * 0.3, h * 1.035], [r * 0.14, h * 1.04], [r * 0.16, h * 1.1], [r * 0.08, h * 1.12]]
        return [{"lathe": {"profile": prof}, "at": [x, y, 0], "slot": slot, "segments": 26}, {"lathe": {"profile": lid}, "at": [x, y, 0], "slot": slot, "segments": 20}]

    def can(x, y, r, h):
        prof = [[r * 0.96, 0], [r, 0.004], [r, 0.01], [r * 0.97, 0.014], [r * 0.97, h * 0.33], [r * 0.99, h * 0.35], [r * 0.97, h * 0.37], [r * 0.97, h * 0.63], [r * 0.99, h * 0.65], [r * 0.97, h * 0.67], [r * 0.97, h * 0.82], [r * 1.02, h * 0.83], [r * 1.02, h * 0.99], [r, h], [r * 0.93, h], [r * 0.9, h * 0.975]]
        return [{"lathe": {"profile": prof}, "at": [x, y, 0], "slot": "can", "segments": 24}]

    pieces = [*jar(-0.27, 0.08, 0.085, 0.25, "clay"), *jar(-0.085, 0.1, 0.07, 0.2, "glaze"), *jar(-0.19, -0.085, 0.06, 0.15, "clay"),
              *can(0.085, 0.09, 0.062, 0.19), *can(0.225, 0.1, 0.055, 0.15), *can(0.03, -0.07, 0.05, 0.12), *can(0.155, -0.055, 0.045, 0.1), *jar(0.27, -0.06, 0.052, 0.14, "glaze")]
    return finish(
        "market_jars", "prop.assembly", {"pieces": pieces},
        {"clay": CLAY, "glaze": GLAZE, "can": CAN},
        [{"max_triangles": 3000, "params": {"pieces": light(pieces, 0.4)}, "textures": {"texels_per_metre": 300, "max_size": 256}}], 16000,
    )  # fmt: skip


def cloths():
    rng = random.Random(12)
    dyes = {"blue": [0.05, 0.085, 0.16], "rust": [0.34, 0.085, 0.035], "sand": [0.5, 0.42, 0.29], "green": [0.1, 0.17, 0.11]}
    pieces = []
    for x, names in ((-0.19, ["sand", "blue", "rust", "sand", "green"]), (0.17, ["rust", "green", "sand", "blue"])):
        z = 0.0
        for name in names:
            thick = rng.uniform(0.028, 0.045)
            w, d = rng.uniform(0.145, 0.16), rng.uniform(0.11, 0.125)
            turn = rng.uniform(-5, 5)
            dx, dy = rng.uniform(-0.008, 0.008), rng.uniform(-0.01, 0.01)
            folds = 3
            for f in range(folds):
                t = thick / folds
                a = [[z + f * t + t * s, d * k, w * k] for s, k in ((0.02, 0.95), (0.2, 0.99), (0.5, 1.0), (0.8, 0.99), (0.98, 0.95))]
                pieces.append({"loft": {"sections": a, "power": 9}, "rotate": [0, 0, turn + rng.uniform(-1, 1)], "at": [x + dx, dy + rng.uniform(-0.003, 0.003), 0], "slot": name, "segments": 40})
            z += thick + 0.0005
    return finish(
        "market_cloths", "prop.assembly", {"pieces": pieces},
        {n: weave(c, [v * 0.55 for v in c], stripe=[0.55, 0.47, 0.33] if n == "blue" else None) for n, c in dyes.items()},
        [{"max_triangles": 4000, "params": {"pieces": light(pieces, 0.3, 12)}, "textures": {"texels_per_metre": 300, "max_size": 256}}], 16000,
    )  # fmt: skip


def scale():
    """Hangs from a beam: its hook is at the origin, the pan below."""
    pieces = [
        {"torus": {"centre": [0, 0, -0.02], "radius": 0.02, "thickness": 0.0035, "axis": "y"}, "slot": "iron"},
        {"cylinder": {"a": [0, -0.03, -0.13], "b": [0, 0.03, -0.13], "radius": 0.085}, "slot": "can", "segments": 32},
        {"torus": {"centre": [0, -0.03, -0.13], "radius": 0.083, "thickness": 0.006, "axis": "y"}, "slot": "iron", "segments": 32},
        {"cylinder": {"a": [0, -0.0305, -0.13], "b": [0, -0.0325, -0.13], "radius": 0.076}, "slot": "dial", "segments": 32},
        {"box": {"size": [0.004, 0.002, 0.07]}, "rotate": [0, 24, 0], "at": [0.01, -0.0345, -0.108], "slot": "iron"},
        {"cylinder": {"a": [0, 0, -0.04], "b": [0, 0, -0.05], "radius": 0.012}, "slot": "iron"},
        {"cylinder": {"a": [0, 0, -0.21], "b": [0, 0, -0.27], "radius": 0.005}, "slot": "iron"},
        {"torus": {"centre": [0, 0, -0.283], "radius": 0.014, "thickness": 0.003, "axis": "y"}, "slot": "iron"},
        {"lathe": {"profile": [[0.03, -0.62], [0.1, -0.612], [0.15, -0.594], [0.165, -0.58], [0.17, -0.58], [0.154, -0.599], [0.1, -0.617], [0.03, -0.6245]][::-1]}, "slot": "tin", "segments": 36},
    ]
    for k in range(12):
        a = math.tau * (k + 0.5) / 12
        pieces.append({"box": {"size": [0.003, 0.0015, 0.012]}, "at": [0, -0.0333, 0.064], "rotate": [0, 0, 0], "slot": "iron"} | {"at": [0.064 * math.sin(a), -0.0333, -0.13 + 0.064 * math.cos(a)], "rotate": [0, math.degrees(a), 0]})
    for k in range(3):
        a = math.tau * k / 3 + 0.3
        n = 17
        for i in range(n):
            t = (i + 0.5) / n
            at = [0.16 * t * math.cos(a), 0.16 * t * math.sin(a), -0.292 - 0.29 * t]
            pieces.append({"torus": {"centre": [0, 0, 0], "radius": 0.0062, "thickness": 0.0013, "axis": "y" if i % 2 else "x"}, "scale": [1, 1, 1.75], "rotate": [0, -29, math.degrees(a)] if i % 2 == 0 else [0, -29, math.degrees(a) + 0], "at": at, "slot": "iron", "segments": 8})
    iron = mat([0.13, 0.12, 0.11], 0.55, mottle([0.25, 0.1, 0.04], 40, 0.35, 0.8, roughness=0.9), metal=0.9)
    return finish(
        "market_scale", "prop.assembly", {"pieces": pieces, "settle": False},
        {"iron": iron, "can": CAN, "tin": TIN, "dial": mat([0.72, 0.69, 0.6], 0.4, mottle([0.5, 0.45, 0.35], 20, 0.3, 0.5))},
        [{"max_triangles": 4000, "params": {"pieces": light(pieces, 0.45)}, "textures": {"texels_per_metre": 300, "max_size": 256}}], 16000,
    )  # fmt: skip


def slate():
    """A price board on a stick, without writing: lean it into a crate. Its foot is at the origin."""
    return finish(
        "market_slate", "prop.assembly",
        {"pieces": [
            {"box": {"size": [0.014, 0.008, 0.2]}, "at": [0, 0.006, 0.1], "slot": "wood", "bevel": True},
            {"box": {"size": [0.17, 0.006, 0.115]}, "at": [0, -0.0015, 0.205], "rotate": [0, 1.5, 0], "slot": "slate", "bevel": True},
            {"box": {"size": [0.18, 0.011, 0.01]}, "at": [0, -0.0015, 0.264], "rotate": [0, 1.5, 0], "slot": "wood", "bevel": False},
            {"box": {"size": [0.18, 0.011, 0.01]}, "at": [0, -0.0015, 0.146], "rotate": [0, 1.5, 0], "slot": "wood", "bevel": False},
        ], "bevel": 0.001, "settle": False},
        {"wood": board("x"), "slate": mat([0.035, 0.038, 0.04], 0.8, mottle([0.1, 0.105, 0.105], 11, 0.4, 0.6), mottle([0.2, 0.2, 0.19], 30, 0.12, 0.5, seed=3))},
        [], 1500,
    )  # fmt: skip


def sack():
    """Burlap, full, its neck tied."""
    burlap = weave([0.36, 0.265, 0.155], [0.17, 0.115, 0.06], "z", step=0.008)
    burlap["pattern"]["layers"] += [mottle([0.24, 0.16, 0.09], 5, 0.45, 0.6, seed=6, relief=-0.004),
                                    {"gradient": {"color": [0.16, 0.1, 0.06], "axis": "z", "from": 0.0, "to": 0.14, "breakup": 0.6, "amount": 0.6}}]
    return finish(
        "market_sack", "prop.goods", {"kind": "sack", "holder": "none", "size": [1], "count": 1, "seed": 5},
        {"burlap": burlap, "twine": ROPE},
        [{"max_triangles": 1500, "params": {"detail": 0.4}, "textures": {"texels_per_metre": 200, "max_size": 256}}], 6000, 1.2, rate=600,
    )  # fmt: skip


def rope():
    """A coil of rope on the ground."""
    pieces = [{"torus": {"centre": [0.004 * k, 0.003 * j, 0.0095 + 0.017 * k], "radius": 0.15 - 0.019 * j + 0.003 * k, "thickness": 0.0095}, "slot": "rope", "segments": 32}
              for k in range(4) for j in range(3 - k // 2)]
    return finish("market_rope", "prop.assembly", {"pieces": pieces}, {"rope": ROPE},
                  [{"max_triangles": 6000, "params": {"detail": 0.5, "pieces": light(pieces, 0.5)}, "textures": {"texels_per_metre": 200, "max_size": 256}}], 9000)  # fmt: skip


WARES = {"stall": stall, "shade": shade, "jars": jars, "cloths": cloths, "scale": scale, "slate": slate, "sack": sack, "rope": rope}


def light(pieces, share, least=6):
    """The pieces of a level further away: fewer sides, and no small rings."""
    out = []
    for p in pieces:
        if "torus" in p and p["torus"]["radius"] < 0.03:
            continue
        p = dict(p)
        if "segments" in p:
            p["segments"] = max(least, round(p["segments"] * share))
        out.append(p)
    return out


def finish(name, generator, params, materials, lods, most, size=1.0, rate=900, **qa):
    return {
        "spec_version": 1,
        "id": name,
        "generator": generator,
        "params": params,
        "materials": materials,
        "textures": {"texels_per_metre": rate, "max_size": 1024},
        "lods": lods,
        "qa": {"max_triangles": most, "require_uvs": True, "require_manifold": True,
               "require_origin_at_base": False, "max_dimension_m": size, **qa},
    }  # fmt: skip


def heap(name):
    import sys

    sys.path.insert(0, str(ROOT))
    from assetkit.goods import goods

    kind, holder, size, count, lining = HEAPS[name]
    seed = sum(map(ord, name))
    used = set()
    for _, slot, _, _ in goods(kind, holder, size, count, seed, 0.3, lining):
        used |= {slot} if isinstance(slot, str) else set(slot)
    for _, slot, _, _ in goods(kind, holder, size, count, seed, 1.0, lining):
        used |= {slot} if isinstance(slot, str) else set(slot)
    both = FRUIT | HOLDER
    return finish(
        f"market_{name}", "prop.goods",
        {"kind": kind, "holder": holder, "size": size, "count": count, "seed": seed, "lining": lining},
        {s: both[s] for s in sorted(used)},
        [{"max_triangles": 14000, "params": {"detail": 0.5}, "textures": {"texels_per_metre": 450, "max_size": 512}},
         {"max_triangles": 9000, "params": {"detail": 0.25}, "textures": {"texels_per_metre": 220, "max_size": 256}}],
        60000,
    )  # fmt: skip


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("only", nargs="*", help="parts of names")
    args = ap.parse_args()
    for name in [*WARES, *HEAPS]:
        if args.only and not any(o in name for o in args.only):
            continue
        if args.list:
            print(f"market_{name}")
            continue
        s = WARES[name]() if name in WARES else heap(name)
        (SPECS / f"{s['id']}.json").write_text(json.dumps(s, indent=1) + "\n")
        print(s["id"])


if __name__ == "__main__":
    main()
