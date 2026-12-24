"""What stands on the battlefields of the far north, written out as specs.

    python tools/props/frost.py        # writes assets/specs/prop_frost_*.json

The Stoneborn Thanes (giants, and everything in their size):
- `prop_frost_slab_wall`: slabs of slate as tall as a house, leaning, roped to a tree trunk.
- `prop_frost_tusk`: one mammoth tusk, stood up in a heap of stones and bound with iron.
- `prop_frost_hide_tent`: a giant's shelter, pelts over mammoth ribs.
- `prop_frost_horn`: a war horn as long as a cart, on two piers of stone.
- `prop_frost_hammer`: a giant's hammer, lying where it was dropped.

The Scalebound Broods (dragons, and the drakeborn who serve them):
- `prop_frost_sail`: a patched ship's sail on four spears, to keep the wind off a nest.
- `prop_frost_ice_spire`: a cluster of ice blades, split along flat planes.

Between them:
- `prop_frost_bones`: a mammoth, picked clean where it fell.
- `prop_frost_furrow`: four claw furrows through the crust, the ice thrown up beside them.
- `prop_frost_shell`: pieces of a dragon's egg.

Metres, Z up, front -Y, feet at the origin.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import coast
from coast import few, hoop
from marches import plain, risen
from war import MATS, cyl, mottle, r3

SNOW = [0.72, 0.77, 0.84]

SLOTS = {
    "rope": MATS["rope"],
    # The inside of a horn.
    "dark": {"base_color": [0.012, 0.01, 0.009, 1.0], "roughness": 1.0, "metallic": 0.0},
    "iron": MATS["iron"],
    "timber": coast.SLOTS["timber"],
    # Slate, split along its bed: dark, streaked, rime in the hollows.
    "slate": plain(
        [0.12, 0.13, 0.15], 0.85,
        mottle([0.06, 0.066, 0.08], 5.0, 0.45, 3, stretch=[1.0, 1.0, 4.0], relief=-0.006),
        mottle([0.22, 0.235, 0.26], 14.0, 0.36, 5, stretch=[1.0, 1.0, 3.0], amount=0.65, relief=0.004),
        mottle([0.55, 0.6, 0.66], 7.0, 0.16, 11, amount=0.55),
        risen(SNOW, 0.55, 0.75),
        {"edges": {"color": [0.34, 0.36, 0.4], "radius": 0.03, "breakup": 0.7, "amount": 0.65}}),
    "stone": plain(
        [0.2, 0.21, 0.225], 0.9,
        mottle([0.1, 0.105, 0.12], 6.0, 0.45, 3, relief=-0.005),
        mottle([0.36, 0.38, 0.41], 15.0, 0.34, 5, amount=0.6, relief=0.003),
        risen(SNOW, 0.35, 0.6),
        {"edges": {"color": [0.42, 0.44, 0.48], "radius": 0.02, "breakup": 0.7, "amount": 0.6}}),
    "ivory": plain(
        [0.56, 0.49, 0.36], 0.6,
        mottle([0.33, 0.25, 0.15], 5.0, 0.4, 3, stretch=[1.0, 1.0, 6.0], relief=-0.004),
        mottle([0.72, 0.66, 0.54], 16.0, 0.32, 6, stretch=[1.0, 1.0, 8.0], amount=0.6, relief=0.002),
        risen([0.26, 0.21, 0.15], 0.8, 0.6)),
    "bone": plain(
        [0.6, 0.56, 0.47], 0.88,
        mottle([0.36, 0.3, 0.21], 7.0, 0.42, 3, relief=-0.004),
        mottle([0.74, 0.71, 0.64], 18.0, 0.32, 6, amount=0.6),
        risen([0.3, 0.27, 0.22], 0.5, 0.5)),
    "pelt": plain(
        [0.15, 0.1, 0.07], 0.98,
        {"grain": {"color": [0.05, 0.034, 0.025], "axis": "z", "spacing": 0.03, "warp": 0.5, "amount": 0.8}},
        mottle([0.3, 0.21, 0.13], 4.5, 0.4, 4, stretch=[1.0, 1.0, 3.0], amount=0.7, relief=0.006),
        mottle([0.62, 0.65, 0.68], 9.0, 0.18, 8, amount=0.5),
        risen(SNOW, 0.5, 0.7)),
    # Ice, blue where it is thick and white where it has cracked.
    "ice": plain(
        [0.19, 0.46, 0.64], 0.16,
        mottle([0.06, 0.22, 0.4], 2.0, 0.42, 3, stretch=[1.0, 1.0, 3.0]),
        mottle([0.68, 0.83, 0.92], 6.0, 0.28, 5, stretch=[1.0, 1.0, 5.0], amount=0.75, roughness=0.6, relief=0.004),
        mottle([0.42, 0.68, 0.82], 17.0, 0.3, 9, amount=0.5, relief=-0.003),
        risen(SNOW, 0.8, 0.85),
        {"edges": {"color": [0.8, 0.91, 0.97], "radius": 0.035, "breakup": 0.6, "amount": 0.8}}),
    "sail": plain(
        [0.2, 0.25, 0.36], 0.95,
        {"grain": {"color": [0.12, 0.15, 0.24], "axis": "x", "spacing": 0.014, "warp": 0.3, "amount": 0.4}},
        mottle([0.4, 0.44, 0.52], 2.2, 0.38, 4, amount=0.55),
        mottle([0.09, 0.1, 0.15], 8.0, 0.24, 6, amount=0.6)),
    "patch": plain(
        [0.42, 0.4, 0.36], 0.95,
        {"grain": {"color": [0.28, 0.26, 0.22], "axis": "x", "spacing": 0.014, "warp": 0.3, "amount": 0.4}},
        mottle([0.2, 0.19, 0.18], 6.0, 0.26, 6, amount=0.6)),
    "steel": plain(
        [0.3, 0.34, 0.42], 0.4,
        mottle([0.13, 0.15, 0.2], 15.0, 0.36, 3, amount=0.7, roughness=0.7),
        {"edges": {"color": [0.66, 0.72, 0.82], "radius": 0.01, "breakup": 0.5, "amount": 0.7}}, metallic=0.7),
    "shell": plain(
        [0.46, 0.52, 0.6], 0.5,
        {"cells": {"color": [0.17, 0.2, 0.3], "size": 0.07, "width": 0.008, "fill": 0.3, "relief": -0.003}},
        mottle([0.3, 0.27, 0.46], 4.0, 0.36, 5, amount=0.6),
        mottle([0.74, 0.77, 0.8], 12.0, 0.24, 8, amount=0.55)),
}


def slab(w: float, d: float, h: float, slot: str, rng: random.Random, x: float, y: float, lean: float, roll: float, turn: float) -> dict:
    """A flat stone split off its bed, its head broken aslant. Its foot stays clear of the ground's plane."""
    a, b = sorted((rng.uniform(0.74, 0.86), rng.uniform(0.9, 1.0)), reverse=rng.random() < 0.5)
    k = rng.uniform(-0.18, 0.18)
    outline = [[-w / 2, 0.0], [w / 2, 0.0], [w / 2 * rng.uniform(0.9, 1.02), h * a * 0.6], [w * 0.42, h * a], [w * k, h * (a + b) / 2 + h * 0.05],
               [-w * 0.4, h * b], [-w / 2 * rng.uniform(0.92, 1.02), h * b * 0.55]]
    up = d / 2 * math.sin(math.radians(abs(lean))) + w / 2 * math.sin(math.radians(abs(roll))) + 0.012
    return {"extrude": {"outline": [r3(p) for p in outline], "height": d}, "slot": slot, "rotate": [90 + lean, roll, turn], "at": r3([x, y, up])}


def rubble(x: float, y: float, s: float, slot: str, rng: random.Random, flat: float = 0.5) -> dict:
    """A stone (or a lump of ice) as it broke: five uneven sides, a sloping top."""
    h = s * flat * rng.uniform(0.8, 1.2)
    a, b = s * 0.5, s * rng.uniform(0.32, 0.46)
    dx, dy = rng.uniform(-0.1, 0.1) * s, rng.uniform(-0.1, 0.1) * s
    return {"loft": {"sections": [r3(q) for q in ([0, a, b, 0, 0], [h * 0.55, a * rng.uniform(0.86, 1.04), b * rng.uniform(0.86, 1.0), dy * 0.5, dx * 0.5],
                                                   [h, a * rng.uniform(0.45, 0.7), b * rng.uniform(0.4, 0.75), dy, dx])]},
            "slot": slot, "segments": rng.choice((5, 5, 6)), "rotate": [0, 0, round(rng.uniform(0, 360), 1)], "at": r3([x, y, 0.0])}


def slab_wall() -> dict:
    rng = random.Random(5)
    out: list = []
    for i, (w, h) in enumerate(((0.95, 3.0), (1.05, 3.7), (0.8, 2.7), (1.1, 3.9), (0.9, 3.2))):
        x = -1.86 + i * 0.93
        out.append(slab(w, 0.3 + 0.06 * (i % 3), h, "slate", rng, x, 0.1 * (i % 2), -6 - 2 * (i % 2), rng.uniform(-4, 4), rng.uniform(-6, 6)))
    for i, (x, h) in enumerate(((-1.35, 1.5), (0.5, 1.9), (1.45, 1.2))):
        out.append(slab(0.75, 0.26, h, "slate", rng, x, -0.42, -13, rng.uniform(-7, 7), rng.uniform(-14, 14)))
    # The trunk they are roped to, and the props behind it.
    out.append(cyl([-2.35, 0.72, 1.72], [2.35, 0.78, 1.86], 0.13, "timber", 0.11, segments=9))
    for x in (-1.5, 1.45):
        out.append(cyl([x, 1.75, 0.0], [x * 0.96, 0.7, 2.1], 0.11, "timber", 0.085, segments=8))
        out.append(hoop([x * 0.965, 0.76, 1.78], 0.16, 0.03, "rope", 10, "x"))
    for x in (-0.95, 0.05, 0.98):
        for dz in (0.0, 0.075):
            out.append({"tube": {"path": [r3(p) for p in ([x, 0.94, 1.8 + dz], [x + 0.03, 0.62, 1.98 + dz], [x + 0.02, -0.16, 2.02 + dz], [x, -0.28, 1.8 + dz],
                                                       [x, -0.2, 1.62 + dz], [x - 0.02, 0.62, 1.6 + dz], [x, 0.94, 1.8 + dz])], "radius": 0.03}, "slot": "rope"})
    for x, y, s in ((-2.1, -0.75, 0.5), (-0.5, -1.05, 0.42), (1.0, -1.1, 0.5), (2.25, -0.4, 0.44), (-2.35, 0.3, 0.4), (0.3, 1.2, 0.45), (-1.3, -0.95, 0.28),
                    (1.7, -0.85, 0.3), (0.2, -0.9, 0.24)):
        out.append(rubble(x, y, s * 1.15, "slate", rng, 0.4))
    return {"pieces": out, "slots": ["slate", "timber", "rope"], "qa": 5700, "dim": 5.4, "bevel": 0}


def ring_of_stones(n: int, r: float, size: float, rng: random.Random) -> list:
    out = []
    for i in range(n):
        a = 2 * math.pi * (i + rng.uniform(-0.2, 0.2)) / n
        out.append(rubble(r * math.cos(a), r * math.sin(a), size * rng.uniform(0.7, 1.2), "stone", rng, 0.75))
    return out


def tusk() -> dict:
    """It grows out of the stones, out to the front, and its point comes back up over whoever passes."""
    rng = random.Random(8)
    spine = [(0.0, 0.15, 0.3), (0.7, -0.05, 0.31), (1.5, -0.42, 0.29), (2.3, -0.68, 0.255), (3.1, -0.72, 0.21), (3.9, -0.45, 0.155), (4.6, 0.12, 0.095), (5.05, 0.68, 0.0)]
    out: list = [{"loft": {"sections": [r3([z, r, r * 0.92, y, 0.02 * math.sin(z * 2)]) for z, y, r in spine]}, "slot": "ivory", "segments": 14}]
    for z, y, r in ((1.0, -0.19, 0.31), (1.18, -0.28, 0.305)):
        out.append(hoop([0.02, y, z], r, 0.03, "iron", 16))
    for z, y, r in ((2.45, -0.7, 0.25), (2.53, -0.71, 0.245), (2.61, -0.715, 0.24)):
        out.append(hoop([0, y, z], r, 0.024, "rope", 14))
    # A strip of hide with iron plates hangs from the rope.
    out.append({"box": {"size": [0.24, 0.025, 0.95]}, "at": [0.0, -0.99, 2.06], "rotate": [-3, 0, 0], "slot": "pelt"})
    out.append({"box": {"size": [0.17, 0.03, 0.17]}, "at": [0.0, -1.0, 1.72], "rotate": [-3, 45, 0], "slot": "iron"})
    out += ring_of_stones(9, 0.5, 0.66, rng) + ring_of_stones(11, 0.92, 0.44, rng) + ring_of_stones(6, 1.25, 0.24, rng)
    return {"pieces": out, "slots": ["ivory", "iron", "rope", "pelt", "stone"], "qa": 2100, "dim": 5.4, "bevel": 0}


def hide_tent() -> dict:
    """Four pairs of ribs, pelts laid over them like tiles, open to the front."""
    rng = random.Random(12)
    out: list = []

    def rib(y: float, s: float, k: float) -> list:
        return [r3([s * x * k, y, z * k]) for x, z in ((2.05, 0.0), (2.2, 0.9), (1.95, 1.8), (1.35, 2.6), (0.55, 3.1), (-0.18, 3.32))]

    spans = [(-1.75, 1.0), (-0.6, 1.02), (0.6, 0.97), (1.75, 0.84)]
    for y, k in spans:
        for s in (-1, 1):
            out.append({"tube": {"path": rib(y + 0.05 * s, s, k), "radius": 0.09}, "slot": "bone"})
    out.append(cyl([0.0, -2.35, 3.36], [0.0, 2.1, 2.8], 0.08, "timber", 0.07))
    for (y0, k0), (y1, k1) in zip(spans, spans[1:], strict=False):
        for s in (-1, 1):
            path0, path1 = rib(y0, s, k0 * 1.045), rib(y1, s, k1 * 1.045)
            for i in range(5):
                a, b, c = path0[i], path0[i + 1], path1[i]
                mid = [(a[0] + b[0] + c[0] + path1[i + 1][0]) / 4, (y0 + y1) / 2, (a[2] + b[2] + c[2] + path1[i + 1][2]) / 4]
                long = math.hypot(b[0] - a[0], b[2] - a[2])
                lean = math.degrees(math.atan2(b[0] - a[0], b[2] - a[2]))
                fall = math.degrees(math.atan2(k1 - k0, y1 - y0)) * mid[2]
                out.append({"box": {"size": r3([0.05 + 0.02 * (i % 2), (y1 - y0) + 0.24, long + 0.3])}, "slot": "pelt",
                            "rotate": r3([fall + rng.uniform(-2, 2), lean, rng.uniform(-2, 2)]), "at": r3([mid[0], mid[1], max(mid[2], long / 2 + 0.17)])})
    # The back is closed with one great pelt; pegs of bone hold the foot.
    out.append({"extrude": {"outline": [[-1.7, 0.0], [1.7, 0.0], [1.78, 0.8], [1.5, 1.6], [1.0, 2.2], [0.1, 2.75], [-1.0, 2.25], [-1.55, 1.55], [-1.75, 0.8]], "height": 0.06},
                "rotate": [90, 0, 0], "at": [0, 1.82, 0.01], "slot": "pelt"})
    for y in (-1.8, -0.6, 0.6, 1.7):
        for s in (-1, 1):
            out.append(cyl(r3([s * 2.44, y, 0.0]), r3([s * 2.3, y, 0.42]), 0.035, "bone", 0.02, segments=5))
    out.append({"tube": {"path": [[0.0, -2.2, 3.36], [-0.12, -2.2, 3.2], [-0.95, -2.25, 2.4], [-1.0, -2.2, 2.1]], "radius": 0.02}, "slot": "rope"})
    for x, y, t, s in ((-0.9, 0.5, 8, 1.0), (0.85, 0.2, -12, 0.92)):
        out.append({"box": {"size": r3([1.25 * s, 2.3 * s, 0.14])}, "rotate": [0, 0, t], "at": [x, y, 0.08], "slot": "pelt"})
    for x in (-1.05, 1.05):
        out.append({"loft": {"sections": [[0, 0.16, 0.16], [0.5, 0.14, 0.14], [1.3, 0.05, 0.06], [1.6, 0, 0]]}, "slot": "bone", "segments": 7, "at": [x * 1.95, -2.1, 0.0]})
    return {"pieces": out, "slots": ["bone", "timber", "pelt", "rope"], "qa": 6600, "dim": 5.4, "bevel": 0}


def horn() -> dict:
    """The mouthpiece is at a giant's chin, the bell at the front, over a pier of its own."""
    rng = random.Random(14)
    spine = [([0.0, 1.95, 2.2], 0.055), ([0.0, 1.5, 1.98], 0.085), ([0.0, 0.85, 1.72], 0.14), ([0.0, 0.1, 1.55], 0.205), ([0.0, -0.65, 1.55], 0.285),
             ([0.0, -1.35, 1.78], 0.37), ([0.0, -1.95, 2.24], 0.47)]
    out: list = []
    for (a, ra), (b, rb) in zip(spine, spine[1:], strict=False):
        out.append(cyl(a, b, ra, "ivory", rb, segments=16))
        out.append({"sphere": {"centre": b, "radius": round(rb * 0.99, 3)}, "slot": "ivory", "segments": 14} if b is not spine[-1][0] else hoop(b, 0.001, 0.001, "iron", 4))
    out.pop()  # the bell stays open: its face is a dark disc a little way in
    lip = math.degrees(math.atan2(2.24 - 1.78, -1.95 + 1.35))
    out.append({"lathe": {"profile": [[0.004, -0.06], [0.46, -0.06], [0.53, -0.05], [0.55, 0.05], [0.47, 0.06], [0.44, 0.02], [0.004, 0.012]]}, "slot": "iron", "segments": 18,
                "rotate": [90 - (180 - lip), 0, 0], "at": [0, -1.95, 2.24]})
    out.append({"lathe": {"profile": [[0.004, 0.01], [0.445, 0.01], [0.445, 0.024], [0.004, 0.02]]}, "slot": "dark", "segments": 18,
                "rotate": [90 - (180 - lip), 0, 0], "at": [0, -1.95, 2.24]})
    for i in (2, 3, 4):
        p, r = spine[i]
        out.append({"torus": {"centre": [0, 0, 0], "radius": round(r * 1.02, 3), "axis": "y", "section": [r3([0.035 * math.cos(q * math.pi / 3), 0.05 * math.sin(q * math.pi / 3)]) for q in range(6)]},
                    "at": r3([p[0], p[1], p[2]]), "slot": "iron", "segments": 14})
    for y, h, w in ((-0.75, 1.27, 1.1), (0.95, 1.55, 0.85)):
        z = 0.0
        course = 0
        while z < h - 0.05:
            t = min(rng.uniform(0.27, 0.36), h - z)
            k = 1.0 - 0.06 * course
            for s in (-1, 1):
                out.append({"box": {"size": r3([w * 0.5 * k * rng.uniform(0.96, 1.06), 0.72 * k * rng.uniform(0.94, 1.08), t - rng.uniform(0.004, 0.02)])},
                            "at": r3([s * w * 0.27 * k, y + rng.uniform(-0.02, 0.02), z + t / 2]), "slot": "stone",
                            "rotate": [0, 0, 0 if course == 0 else rng.uniform(-4, 4)]})
            z += t
            course += 1
    for y, z, r in ((-0.72, 1.56, 0.33), (0.93, 1.73, 0.17)):
        for dy in (-0.05, 0.05):
            out.append({"tube": {"path": [r3(p) for p in ([-0.5, y + dy, 1.0], [-r, y + dy, z + 0.02], [-r * 0.6, y + dy, z + r * 0.86], [0, y + dy, z + r * 1.05],
                                                       [r * 0.6, y + dy, z + r * 0.86], [r, y + dy, z + 0.02], [0.5, y + dy, 1.0])], "radius": 0.026}, "slot": "rope"})
    for x, y, s in ((1.0, -0.8, 0.5), (-0.95, 1.0, 0.45), (0.75, 1.3, 0.36), (-0.8, -1.35, 0.42), (0.9, -0.3, 0.3), (-0.85, 0.5, 0.3), (0.55, -1.4, 0.3)):
        out.append(rubble(x, y, s, "stone", rng, 0.6))
    return {"pieces": out, "slots": ["ivory", "iron", "stone", "rope", "dark"], "qa": 4800, "dim": 4.6, "bevel": 0}


def hammer() -> dict:
    """A block of slate on a young tree. The far end of the shaft lies on the ground, the head half in it."""
    rng = random.Random(18)
    a, b = [-1.7, 0.1, 0.1], [1.05, -0.1, 0.52]
    out: list = [cyl(a, b, 0.085, "timber", 0.1, segments=9)]
    tilt = math.degrees(math.atan2(b[2] - a[2], b[0] - a[0]))
    head = {"group": [
        {"box": {"size": [0.66, 1.24, 0.7]}, "slot": "slate"},
        {"box": {"size": [0.78, 0.3, 0.82]}, "at": [0.01, -0.68, 0], "slot": "slate"},
        {"box": {"size": [0.75, 0.26, 0.77]}, "at": [-0.01, 0.67, 0.01], "slot": "slate"},
        {"box": {"size": [0.7, 0.09, 0.74]}, "at": [0, -0.3, 0], "slot": "iron"},
        {"box": {"size": [0.7, 0.09, 0.74]}, "at": [0, 0.3, 0], "slot": "iron"},
    ], "rotate": [12, -tilt, 6], "at": [0.95, -0.1, 0.56]}
    out.append(head)
    for k in range(5):
        t = 0.08 + k * 0.045
        p = [a[i] + (b[i] - a[i]) * t for i in range(3)]
        out.append(hoop(p, 0.093, 0.017, "rope", 10, "x"))
    out.append({"tube": {"path": [[-1.68, 0.1, 0.12], [-1.86, 0.28, 0.05], [-1.72, 0.46, 0.03], [-1.5, 0.42, 0.03]], "radius": 0.022}, "slot": "rope"})
    # What it broke when it came down.
    for x, y, s in ((1.65, -0.1, 0.5), (1.45, 0.95, 0.4), (0.4, -0.95, 0.42), (1.3, -1.05, 0.34), (0.3, 0.95, 0.3), (1.75, 0.5, 0.3), (0.95, 0.95, 0.44), (0.9, -1.0, 0.36)):
        out.append(rubble(x, y, s, "ice", rng, 0.45))
    return {"pieces": out, "slots": ["slate", "timber", "iron", "rope", "ice"], "qa": 1200, "dim": 4.0, "bevel": 0}


def blade(x: float, y: float, h: float, r: float, lean: float, turn: float, rng: random.Random) -> dict:
    """A crystal of ice: five uneven sides, a head broken to one side."""
    off = rng.uniform(-0.35, 0.35) * r
    sections = [[0, r, r * 0.7, 0, 0], [h * 0.3, r * 1.02, r * 0.72, off * 0.2, 0], [h * 0.68, r * 0.74, r * 0.5, off * 0.5, off * 0.2],
                [h * 0.88, r * 0.42, r * 0.24, off, off * 0.4], [h, 0, 0, off * 1.5, off * 0.6]]
    return {"loft": {"sections": [r3(s) for s in sections]}, "slot": "ice", "segments": 5, "rotate": [0, lean, turn],
            "at": r3([x, y, r * math.sin(math.radians(abs(lean))) + 0.012])}


def ice_spire() -> dict:
    rng = random.Random(21)
    out = [blade(0, 0.1, 5.4, 0.72, 3, 10, rng), blade(0.62, 0.35, 3.9, 0.52, 13, 20, rng), blade(-0.66, 0.2, 3.3, 0.5, 15, 170, rng),
           blade(0.1, -0.62, 2.5, 0.42, 17, 275, rng), blade(-0.35, 0.8, 2.8, 0.44, 14, 115, rng), blade(0.85, -0.45, 1.7, 0.32, 24, 325, rng),
           blade(-0.95, -0.4, 1.5, 0.3, 27, 205, rng), blade(1.15, 0.5, 1.2, 0.26, 30, 30, rng)]
    for i in range(15):
        a = 2 * math.pi * i / 15
        far = rng.uniform(1.15, 1.95)
        out.append(rubble(far * math.cos(a), far * math.sin(a), rng.uniform(0.25, 0.65), "ice", rng, 0.6))
    return {"pieces": out, "slots": ["ice"], "qa": 900, "dim": 6.4, "bevel": 0}


def sail() -> dict:
    """A sail that has seen the sea, patched, on spears. High in front, low behind, where the wind comes from."""
    rng = random.Random(23)
    out: list = []
    posts = ((-2.5, -1.8, 3.4), (2.5, -1.8, 3.4), (-2.5, 1.8, 2.2), (2.5, 1.8, 2.2))
    for x, y, h in posts:
        out.append(cyl([x, y, 0], [x, y, h + 0.5], 0.05, "timber", 0.04))
        out.append({"loft": {"sections": [r3([h + 0.44, 0.03, 0.03]), r3([h + 0.64, 0.02, 0.09]), r3([h + 1.1, 0, 0])]}, "at": [x, y, 0], "slot": "steel", "segments": 4})
        out.append(hoop([x, y, h + 0.44], 0.052, 0.016, "steel", 8))
        out.append(hoop([x, y, h - 0.04], 0.056, 0.02, "rope", 7))
        out.append({"tube": {"path": [r3([x, y, h]), r3([x * 1.3, y * 1.36, 0.02])], "radius": 0.014}, "slot": "rope"})
        out.append(cyl(r3([x * 1.27, y * 1.32, 0.0]), r3([x * 1.32, y * 1.38, 0.28]), 0.026, "timber"))
    # Cloth in cells that sag to the middle; a few have been patched, one is torn out.
    nx, ny = 9, 6

    def z(u: float, v: float) -> float:
        return 3.38 - 0.6 * (v + 1) - 0.42 * (1 - u * u) * (1 - 0.6 * v * v) + 0.03 * math.sin(u * 9 + v * 4)

    for i in range(nx):
        for k in range(ny):
            u0, u1, v0, v1 = (i / nx * 2 - 1), ((i + 1) / nx * 2 - 1), (k / ny * 2 - 1), ((k + 1) / ny * 2 - 1)
            um, vm = (u0 + u1) / 2, (v0 + v1) / 2
            if (i, k) in ((6, 1), (2, 4)):
                continue
            dx, dy = 5.0 / nx, 3.6 / ny
            sx, sy = (z(u1, vm) - z(u0, vm)) / dx, (z(um, v1) - z(um, v0)) / dy
            slot = "patch" if (i * 7 + k * 5) % 11 == 0 else "sail"
            out.append({"box": {"size": r3([dx * math.hypot(1, sx) + 0.03, dy * math.hypot(1, sy) + 0.03, 0.012 + 0.004 * ((i + k) % 2)])}, "slot": slot,
                        "rotate": r3([math.degrees(math.atan(sy)), -math.degrees(math.atan(sx)), 0]), "at": r3([um * 2.5, vm * 1.8, z(um, vm)])})
    # The ragged edge, front and sides.
    for i in range(nx):
        u = (i + 0.5) / nx * 2 - 1
        d = rng.uniform(0.25, 0.6)
        w = 5.0 / nx / 2 + 0.01
        out.append({"extrude": {"outline": [r3(p) for p in ([-w, 0.02], [-w, -d * rng.uniform(0.4, 0.9)], [w * rng.uniform(-0.4, 0.4), -d], [w, -d * rng.uniform(0.4, 0.9)], [w, 0.02])], "height": 0.012},
                    "rotate": [90 + rng.uniform(-9, 9), 0, 0], "at": r3([u * 2.5, -1.8, z(u, -1)]), "slot": "sail"})
    return {"pieces": out, "slots": ["timber", "steel", "rope", "sail", "patch"], "qa": 2400, "dim": 7.4, "bevel": 0}


def furrow() -> dict:
    """Four strokes of one claw. The crust stands up in broken teeth to both sides of each."""
    rng = random.Random(27)
    out: list = []
    for c in range(4):
        x0 = -1.65 + c * 1.1
        long = (3.4, 4.7, 4.9, 3.7)[c]
        for s in (-1, 1):
            y = -long / 2 + rng.uniform(0, 0.3)
            while y < long / 2:
                t = (y + long / 2) / long
                bend = 0.42 * math.sin(t * 2.2) - 0.2
                deep = math.sin(math.pi * min(1.0, t * 0.9 + 0.08))
                size = rng.uniform(0.16, 0.44) * (0.55 + 0.6 * deep)
                h = size * rng.uniform(0.7, 1.7)
                x = x0 + bend + s * (0.3 + rng.uniform(0, 0.09))
                lean = s * rng.uniform(14, 40)
                off = rng.uniform(-0.3, 0.3) * size
                out.append({"loft": {"sections": [r3(q) for q in ([0, size * 0.62, size * 0.34, 0, 0], [h * 0.6, size * 0.5, size * 0.24, off * 0.4, 0], [h, size * 0.16, size * 0.05, off, 0])]},
                            "slot": "ice", "segments": 5, "rotate": r3([rng.uniform(-9, 9), lean, rng.uniform(-16, 16)]), "at": r3([x, y, 0.36 * size * math.sin(math.radians(abs(lean))) + 0.06 * size])})
                if rng.random() < 0.4:
                    out.append(rubble(x + s * rng.uniform(0.12, 0.3), y + rng.uniform(-0.1, 0.1), size * 0.45, "ice", rng, 0.5))
                y += size * rng.uniform(0.75, 1.5)
    return {"pieces": out, "slots": ["ice"], "qa": 4200, "dim": 6.4, "bevel": 0}


def shell() -> dict:
    """An egg as tall as a child, hatched or broken: the cup that still stands, and what lies round it."""
    rng = random.Random(29)
    out: list = []
    n = 9
    for i in range(n):
        a = 2 * math.pi * i / n
        rows = rng.choice((2, 3, 3, 1))
        for k in range(rows):
            lo, hi = -62 + k * 34, -62 + (k + 1) * 34
            m = math.radians((lo + hi) / 2)
            r, up = 0.47, 0.6
            wide = 2 * math.pi * r * math.cos(m) / n * 1.05
            out.append({"box": {"size": r3([0.035, wide, 0.36 if k else 0.33])}, "slot": "shell",
                        "rotate": r3([0, -math.degrees(m) * 0.92, math.degrees(a)]),
                        "at": r3([r * math.cos(m) * math.cos(a), r * math.cos(m) * math.sin(a), 0.56 + up * math.sin(m)])})
    for x, y, t, s in ((0.95, 0.0, 0, 0.36), (-0.95, 0.05, 0, 0.34), (0.1, -0.95, 0, 0.38), (-0.05, 0.98, 0, 0.32), (0.7, -0.62, 40, 0.3), (-0.6, 0.62, 70, 0.26)):
        lean = rng.uniform(12, 24) if t else 0
        out.append({"box": {"size": r3([s, s * 0.8, 0.035])}, "rotate": [lean, 0, t], "at": r3([x, y, 0.02 + s * 0.4 * math.sin(math.radians(lean)) + 0.012]), "slot": "shell"})
    return {"pieces": out, "slots": ["shell"], "qa": 700, "dim": 2.6, "bevel": 0}


def bones() -> dict:
    """It lies on its belly as it sank down: skull and tusks to the front, ribs open to the sky."""
    ridge = [[0.0, -1.45, 1.75], [0.0, -0.9, 2.1], [0.0, 0.0, 2.05], [0.0, 1.0, 1.75], [0.0, 1.9, 1.3], [0.0, 2.7, 0.8], [0.05, 3.4, 0.35]]
    knobs = []
    for i in range(16):
        t = i / 15 * (len(ridge) - 1)
        k = min(int(t), len(ridge) - 2)
        p = [ridge[k][j] + (ridge[k + 1][j] - ridge[k][j]) * (t - k) for j in range(3)]
        tall = 0.42 * (1 - i / 17) + 0.08
        knobs.append({"cone": {"a": r3(p), "b": r3([p[0], p[1] + 0.16, p[2] + tall]), "radius": 0.085, "radius_b": 0.035}})
    ribs = []
    for i in range(8):
        y = -0.95 + i * 0.36
        k = 1.0 - 0.05 * max(0, i - 3) ** 1.35
        top = 2.05 - 0.05 * i - (0.07 * max(0, i - 4))
        end = 0.12 if i % 3 else 0.5
        ribs.append({"sweep": {"points": [r3(p) for p in ([0.06, y, top], [0.62 * k, y + 0.03, top - 0.05], [1.12 * k, y + 0.1, top - 0.62], [1.2 * k, y + 0.18, top * 0.42], [0.92 * k, y + 0.26, end])],
                               "radius": [0.07, 0.075, 0.07, 0.06, 0.035]}})
    skull = {"smooth_union": {"k": 0.12, "shapes": [
        {"ellipsoid": {"centre": [0, -2.2, 1.5], "radii": [0.55, 0.52, 0.68]}},
        {"ellipsoid": {"centre": [0, -2.62, 0.98], "radii": [0.36, 0.36, 0.62]}},
        {"mirror_x": {"sweep": {"points": [[0.24, -2.62, 1.05], [0.32, -2.86, 0.62]], "radius": [0.17, 0.2]}}},
        {"mirror_x": {"ellipsoid": {"centre": [0.46, -2.08, 1.12], "radii": [0.16, 0.34, 0.2]}}},
    ]}}
    holes = {"union": [{"mirror_x": {"ellipsoid": {"centre": [0.42, -2.6, 1.4], "radii": [0.17, 0.16, 0.18]}}}, {"ellipsoid": {"centre": [0, -2.8, 1.62], "radii": [0.24, 0.24, 0.17]}}]}
    parts = {
        "spine": {"union": [{"sweep": {"points": ridge, "radius": [0.13, 0.15, 0.15, 0.14, 0.12, 0.085, 0.04]}}, *knobs]},
        "neck": {"sweep": {"points": [[0, -1.45, 1.75], [0, -1.8, 1.7]], "radius": [0.14, 0.18]}},
        "ribs": {"mirror_x": {"union": ribs}},
        "skull": {"subtract": {"from": skull, "cut": [holes]}},
        "hips": {"mirror_x": {"smooth_union": {"k": 0.08, "shapes": [
            {"ellipsoid": {"centre": [0.42, 1.95, 1.2], "radii": [0.42, 0.13, 0.36]}},
            {"sweep": {"points": [[0.62, 1.95, 1.0], [0.98, 1.5, 0.78], [1.2, 1.25, 0.2]], "radius": [0.15, 0.1, 0.13]}},
            {"sweep": {"points": [[1.2, 1.25, 0.2], [1.35, 1.9, 0.13], [1.3, 2.3, 0.12]], "radius": [0.12, 0.08, 0.12]}}]}}},
        "forelegs": {"mirror_x": {"smooth_union": {"k": 0.06, "shapes": [
            {"ellipsoid": {"centre": [0.95, -1.05, 1.3], "radii": [0.1, 0.32, 0.52]}},
            {"sweep": {"points": [[1.08, -1.2, 0.95], [1.32, -1.5, 0.22]], "radius": [0.13, 0.12]}},
            {"sweep": {"points": [[1.32, -1.5, 0.22], [1.45, -2.2, 0.13]], "radius": [0.11, 0.13]}}]}}},
        "tusks": {"mirror_x": {"sweep": {"points": [[0.32, -2.84, 0.66], [0.55, -3.3, 0.3], [0.98, -3.85, 0.22], [1.38, -4.1, 0.66], [1.42, -3.95, 1.25], [1.12, -3.65, 1.62]],
                                         "radius": [0.17, 0.165, 0.15, 0.12, 0.085, 0.03]}}},
    }
    return {"shape": {"displace": {"amount": 0.014, "scale": 5.0, "octaves": 3, "seed": 4, "shape": {"union": [{"ref": k} for k in parts]}}},
            "parts": parts, "material": "bone", "paint": {"ivory": {"ref": "tusks"}}, "qa": 12000, "dim": 8.2}


BUILT = {"slab_wall": slab_wall, "tusk": tusk, "hide_tent": hide_tent, "horn": horn, "hammer": hammer, "ice_spire": ice_spire, "sail": sail, "furrow": furrow,
         "shell": shell}
CUT = {"bones": bones}


def main() -> int:
    for name, make in BUILT.items():
        made = make()
        params = {"pieces": [few(p) for p in made["pieces"]], "settle": True, "bevel": made["bevel"]}
        coast.write(name, "prop.assembly", params, {slot: SLOTS[slot] for slot in made["slots"]}, made, "frost")
    for name, make in CUT.items():
        made = make()
        params = {"parts": made["parts"], "shape": made["shape"], "base_slot": made["material"], "paint": made["paint"],
                  "max_triangles": int(made["qa"] * 0.95)}
        coast.write(name, "organic.sculpt", params, {slot: SLOTS[slot] for slot in (made["material"], *made["paint"])}, made, "frost")
    return 0


if __name__ == "__main__":
    sys.exit(main())
