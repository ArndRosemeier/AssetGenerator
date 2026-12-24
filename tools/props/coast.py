"""What stands on the battlefields of the Sundered Coast, written out as specs.

    python tools/props/coast.py        # writes assets/specs/prop_coast_*.json

The vanguard of Solkara (drakeborn in bronze, red and gold):
- `prop_coast_awning`: a red and gold cloth on spear poles over a rug and cushions.
- `prop_coast_shield_rack`: four round sun shields and long spears against a rail.
- `prop_coast_shield_fallen`: two dented sun shields and a snapped spear on the ground.

The Shattered Fang (scale-kin and naga):
- `prop_coast_serpent_idol`: a coiled stone serpent on a stepped base of old Concord stone.
- `prop_coast_fang`: a great curved fang of dark stone, sunk in the ground.
- `prop_coast_scale_hut`: a low reed hut with sheets of shed scale hung over it.

Between them:
- `prop_coast_terrace_wall`: a broken length of the old terrace walls, its stones lying before it.

Metres, Z up, front -Y, feet at the origin.
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from marches import plain, risen
from war import EDGES, MATS, ROOT, cyl, mottle, r3, sides

DRY = [0.42, 0.33, 0.21]

SLOTS = {
    "rope": MATS["rope"],
    "bone": MATS["bone"],
    "timber": plain(
        [0.25, 0.18, 0.12], 0.88,
        mottle([0.12, 0.08, 0.05], 14.0, 0.42, 2, stretch=[1.0, 1.0, 6.0], relief=-0.0016),
        mottle([0.4, 0.32, 0.23], 28.0, 0.3, 7, stretch=[1.0, 1.0, 7.0], amount=0.6),
        risen(DRY, 0.35, 0.6), EDGES),
    "bronze": plain(
        [0.36, 0.22, 0.09], 0.42,
        mottle([0.15, 0.2, 0.13], 13.0, 0.2, 3, amount=0.6, roughness=0.9),
        mottle([0.1, 0.065, 0.035], 19.0, 0.34, 8, roughness=0.75),
        {"edges": {"color": [0.68, 0.48, 0.22], "radius": 0.012, "breakup": 0.5, "amount": 0.75}},
        metallic=0.8),
    "red": plain(
        [0.36, 0.05, 0.03], 0.94,
        {"grain": {"color": [0.24, 0.03, 0.02], "axis": "x", "spacing": 0.012, "warp": 0.3, "amount": 0.4}},
        mottle([0.5, 0.17, 0.09], 2.4, 0.4, 4, amount=0.55),
        mottle([0.13, 0.03, 0.02], 9.0, 0.22, 6, amount=0.65)),
    "gold": plain(
        [0.6, 0.33, 0.07], 0.92,
        {"grain": {"color": [0.44, 0.22, 0.04], "axis": "x", "spacing": 0.012, "warp": 0.3, "amount": 0.4}},
        mottle([0.7, 0.5, 0.22], 2.6, 0.4, 5, amount=0.55),
        mottle([0.26, 0.13, 0.05], 10.0, 0.22, 7, amount=0.6)),
    # The limestone of the old terraces, weathered grey, with lichen on it.
    "stone": plain(
        [0.4, 0.35, 0.275], 0.92,
        mottle([0.24, 0.215, 0.175], 3.2, 0.46, 3, relief=-0.004),
        mottle([0.54, 0.48, 0.37], 12.0, 0.36, 5, amount=0.65, relief=0.002),
        mottle([0.42, 0.33, 0.12], 7.0, 0.14, 11, amount=0.5),
        mottle([0.13, 0.12, 0.09], 26.0, 0.16, 9, amount=0.7, relief=-0.004),
        risen([0.3, 0.23, 0.13], 0.3, 0.6),
        {"edges": {"color": [0.58, 0.53, 0.42], "radius": 0.02, "breakup": 0.7, "amount": 0.6}}),
    "reed": plain(
        [0.42, 0.32, 0.17], 0.95,
        {"grain": {"color": [0.2, 0.14, 0.07], "axis": "x", "spacing": 0.035, "warp": 0.25, "amount": 0.75}},
        mottle([0.58, 0.47, 0.28], 9.0, 0.4, 4, stretch=[1.0, 1.0, 5.0], amount=0.6, relief=0.004),
        mottle([0.13, 0.1, 0.06], 16.0, 0.26, 8, stretch=[1.0, 1.0, 4.0], relief=-0.005)),
    # Shed skin, sewn into sheets.
    "scale": plain(
        [0.05, 0.2, 0.16], 0.45,
        {"cells": {"color": [0.02, 0.05, 0.045], "size": 0.055, "width": 0.007, "fill": 0.45, "relief": -0.003}},
        mottle([0.2, 0.34, 0.12], 3.0, 0.36, 5, amount=0.6),
        mottle([0.3, 0.24, 0.12], 11.0, 0.2, 8, amount=0.5)),
    "obsidian": plain(
        [0.055, 0.052, 0.06], 0.5,
        mottle([0.14, 0.135, 0.15], 4.0, 0.42, 3, stretch=[1.0, 1.0, 4.0], relief=-0.005),
        mottle([0.02, 0.02, 0.024], 13.0, 0.35, 6, stretch=[1.0, 1.0, 3.0], relief=-0.004),
        risen([0.15, 0.13, 0.1], 0.3, 0.7),
        {"edges": {"color": [0.33, 0.32, 0.34], "radius": 0.03, "breakup": 0.7, "amount": 0.6}}),
}

SCULPT = {
    # Weathered serpentine, scales cut into it.
    "serpent": plain(
        [0.13, 0.2, 0.15], 0.72,
        {"cells": {"color": [0.045, 0.06, 0.05], "size": 0.085, "width": 0.011, "fill": 0.35, "relief": -0.007}},
        mottle([0.25, 0.32, 0.22], 4.0, 0.36, 4, amount=0.6),
        mottle([0.42, 0.4, 0.3], 11.0, 0.18, 7, amount=0.55),
        {"edges": {"color": [0.4, 0.42, 0.31], "radius": 0.03, "breakup": 0.6, "amount": 0.55}}),
    "eye": {"base_color": [0.12, 0.9, 0.3, 1.0], "roughness": 0.3, "metallic": 0.0,
            "emission": 3.0},
    "stone": SLOTS["stone"],
}


def hoop(centre: list, radius: float, thick: float, slot: str, segments: int = 12, axis: str = "z") -> dict:
    """A ring of six flats: from a step away nobody counts them."""
    six = [r3([thick * math.cos(k * math.pi / 3), thick * math.sin(k * math.pi / 3)]) for k in range(6)]
    return {"torus": {"centre": r3(centre), "radius": radius, "axis": axis, "section": six}, "slot": slot, "segments": segments}


def few(piece: dict) -> dict:
    """`sides` of war.py, but a piece that says how many it wants keeps them, in a group too."""
    if "group" in piece:
        return {**piece, "group": [few(p) for p in piece["group"]]}
    return piece if "segments" in piece else sides(piece)


def block(x: float, y: float, z: float, size: list, rng: random.Random, out_of_true: float = 2.0) -> dict:
    return {"box": {"size": r3(size)}, "at": r3([x, y, z + size[2] / 2]), "slot": "stone",
            "rotate": [rng.uniform(-1, 1) * out_of_true * 0.4, rng.uniform(-1, 1) * out_of_true * 0.4, rng.uniform(-1, 1) * out_of_true]}


def tumbled(x: float, y: float, size: list, tilt: float, turn: float, rng: random.Random) -> dict:
    """A stone that lies as it fell: tilted, its lowest corner just clear of the ground."""
    rx, ry = rng.uniform(-tilt, tilt), rng.uniform(-tilt, tilt)
    sx, cx, sy, cy = abs(math.sin(math.radians(rx))), math.cos(math.radians(rx)), abs(math.sin(math.radians(ry))), math.cos(math.radians(ry))
    half = (sy * size[0] + cy * (sx * size[1] + cx * size[2])) / 2
    return {"box": {"size": r3(size)}, "rotate": [rx, ry, turn], "at": r3([x, y, half + 0.012]), "slot": "stone"}


def terrace_wall() -> dict:
    """Coursed limestone, breached at one end. Every course ends sooner than the one below."""
    rng = random.Random(4)
    out: list = []
    z = 0.0
    ends = [2.0, 1.75, 1.7, 1.05, 0.75, 0.05]
    for course, reach in enumerate(ends):
        h = rng.uniform(0.24, 0.33)
        x = -2.05 + (0.18 if course % 2 else 0.0) - (0.06 if course == 0 else 0.0) + (0.35 if course == 5 else 0)
        while x < reach:
            w = rng.uniform(0.42, 0.85)
            d = rng.uniform(0.56, 0.66) - course * 0.015
            out.append(block(x + w / 2, rng.uniform(-0.03, 0.03), z, [w - 0.012, d, h + 0.006], rng, 1.6 if course else 0.0))
            x += w
        z += h
    for x, y, s, t in ((1.7, -0.85, 0.5, 20), (0.9, -0.95, 0.42, 70), (2.35, -0.2, 0.55, 0), (0.2, -0.75, 0.34, 130),
                       (-0.9, -0.7, 0.38, 40), (2.2, 0.75, 0.42, 15), (1.3, 0.9, 0.36, 0), (1.35, -1.4, 0.3, 0)):
        # The outermost lie square, or the bevel moves the middle of the footprint.
        out.append(tumbled(x, y, [s, s * 0.72, s * 0.55], 10 if t else 0, t, rng))
    return {"pieces": out, "slots": ["stone"], "qa": 6500, "dim": 5.6, "bevel": 0.022}


def disc(rng: random.Random) -> list:
    """A sun shield, face to +Z: a dished bronze plate, a boss, rays and a studded rim."""
    out: list = [
        {"lathe": {"profile": [[0.004, 0.0], [0.42, -0.035], [0.5, -0.05], [0.5, -0.03], [0.42, -0.006], [0.18, 0.028], [0.004, 0.034]]},
         "slot": "bronze", "segments": 24},
        hoop([0, 0, -0.035], 0.495, 0.017, "bronze", 24),
        hoop([0, 0, 0.004], 0.36, 0.008, "bronze", 20),
        {"sphere": {"centre": [0, 0, 0.02], "radius": 0.1}, "scale": [1, 1, 0.75], "slot": "bronze", "segments": 12},
    ]
    for i in range(14):
        a = 2 * math.pi * i / 14
        far = 0.335 if i % 2 else 0.29
        p, q = [0.1 * math.cos(a), 0.1 * math.sin(a), 0.024], [far * math.cos(a), far * math.sin(a), 0.012]
        out.append(cyl(r3(p), r3(q), 0.017, "bronze", 0.004, segments=5))
        out.append({"sphere": {"centre": r3([0.43 * math.cos(a), 0.43 * math.sin(a), -0.012]), "radius": 0.013}, "slot": "bronze", "segments": 4})
    out.append({"tube": {"path": [[-0.13, 0, -0.03], [-0.09, 0, -0.085], [0.09, 0, -0.085], [0.13, 0, -0.03]], "radius": 0.012}, "slot": "timber"})
    return out


def spear(long: float) -> list:
    """Point up, its butt at the origin."""
    return [
        cyl([0, 0, 0], [0, 0, long], 0.018, "timber", 0.015),
        cyl([0, 0, -0.04], [0, 0, 0.1], 0.008, "bronze", 0.022),
        cyl([0, 0, long - 0.07], [0, 0, long + 0.06], 0.022, "bronze", 0.014),
        {"blade": {"stations": [[long + 0.04, 0.012, 0.012, 0.01], [long + 0.12, 0.038, 0.038, 0.012], [long + 0.36, 0, 0, 0.004]]},
         "slot": "bronze"},
        hoop([0, 0, long - 0.1], 0.02, 0.009, "red"),
        {"box": {"size": [0.06, 0.008, 0.26]}, "at": [0.03, 0, long - 0.24], "rotate": [0, 8, 20], "slot": "red"},
    ]


def shield_rack() -> dict:
    rng = random.Random(6)
    out: list = []
    for x in (-1.55, 1.55):
        out.append(cyl([x, 0.12, 0], [x, 0.12, 1.5], 0.05, "timber", 0.042))
        out.append(cyl([x, 0.75, 0], [x, 0.12, 1.15], 0.036, "timber"))
        out.append(hoop([x, 0.12, 1.28], 0.052, 0.014, "rope"))
    out.append(cyl([-1.75, 0.1, 1.28], [1.75, 0.1, 1.3], 0.04, "timber"))
    out.append(cyl([-1.7, 0.1, 0.34], [1.7, 0.1, 0.32], 0.036, "timber"))
    for i in range(4):
        out.append({"group": disc(rng), "rotate": [76 + rng.uniform(-2, 2), 0, rng.uniform(-6, 6)],
                    "at": r3([-1.14 + i * 0.76, -0.12 - 0.05 * (i % 2), 0.53])})
    for i, x in enumerate((-1.45, -1.2, -0.76, -0.36, 0.02, 0.42, 0.8, 1.22, 1.46)):
        out.append({"group": spear(1.95 + 0.06 * (i % 3)), "rotate": [-8 + rng.uniform(-2, 2), rng.uniform(-3, 3), rng.uniform(0, 90)],
                    "at": r3([x, 0.33, 0.04])})
    return {"pieces": out, "slots": ["timber", "bronze", "red", "rope"], "qa": 19500, "dim": 3.9}


def shield_fallen() -> dict:
    rng = random.Random(16)
    out: list = [
        {"group": disc(rng), "rotate": [9, -4, 20], "at": [0, 0, 0.12]},
        {"group": disc(rng), "rotate": [58, 0, -38], "at": [0.86, 0.42, 0.4]},
        cyl([-0.9, -0.55, 0.025], [0.35, -0.72, 0.03], 0.018, "timber", 0.016),
        {"group": spear(0.75), "rotate": [86, 0, 66], "at": [0.52, -0.62, 0.035]},
        cyl([0.35, -0.72, 0.03], [0.43, -0.7, 0.05], 0.015, "timber", 0.003),
        cyl([1.02, 0.86, 0], [0.92, 0.62, 0.72], 0.018, "timber", 0.012),
        {"box": {"size": [0.55, 0.34, 0.03]}, "rotate": [0, 3, 32], "at": [-0.55, 0.4, 0.02], "slot": "red"},
    ]
    return {"pieces": out, "slots": ["timber", "bronze", "red"], "qa": 7000, "dim": 2.8}


def drape(length: float, width: float, hang: float, lift: float, slot: str, rng: random.Random, torn: bool) -> list:
    """Cloth over ropes: strips across the width that sag between the poles, and a hanging edge."""
    n = 10
    step = length / n
    out: list = []
    for i in range(n):
        u, v = i / n * 2 - 1, (i + 1) / n * 2 - 1
        za, zb = lift * u * u, lift * v * v
        tilt = -math.degrees(math.atan2(zb - za, step))
        out.append({"box": {"size": r3([math.hypot(step, zb - za) + 0.012, width, 0.012])}, "rotate": [0, tilt, 0],
                    "at": r3([-length / 2 + step * (i + 0.5), 0, (za + zb) / 2]), "slot": slot})
        d = hang * rng.uniform(0.75, 1.0) * (0.5 if torn and i in (2, 3, 7) else 1.0)
        z = (za + zb) / 2
        outline = [[-step / 2 - 0.01, 0.01], [-step / 2 - 0.01, -d * 0.9], [0.0, -d], [step / 2 + 0.01, -d * 0.88], [step / 2 + 0.01, 0.01]]
        out.append({"extrude": {"outline": [r3(p) for p in outline], "height": 0.01}, "rotate": [90 + rng.uniform(-7, 7), 0, 0],
                    "at": r3([-length / 2 + step * (i + 0.5), -width / 2, z]), "slot": slot})
    return out


def awning() -> dict:
    """Red over gold, on spears. Under it what a captain sits on."""
    rng = random.Random(9)
    out: list = []
    for x, y, h in ((-2.2, -1.5, 2.35), (2.2, -1.5, 2.35), (-2.2, 1.5, 2.95), (2.2, 1.5, 2.95), (0, -1.55, 2.2), (0, 1.55, 2.8)):
        out.append(cyl([x, y, 0], [x, y, h + 0.35], 0.045, "timber", 0.036))
        out.append(cyl(r3([x, y, h + 0.33]), r3([x, y, h + 0.62]), 0.036, "bronze", 0.002))
        out.append(hoop([x, y, h + 0.33], 0.05, 0.014, "bronze"))
        out.append(hoop([x, y, h - 0.05], 0.046, 0.013, "rope"))
        if x:
            out.append({"tube": {"path": [r3([x, y, h]), r3([x * 1.42, y * 1.5, 0.02])], "radius": 0.011}, "slot": "rope"})
            out.append(cyl(r3([x * 1.38, y * 1.46, 0.0]), r3([x * 1.44, y * 1.52, 0.24]), 0.022, "timber"))
    slope = math.degrees(math.atan2(0.6, 3.0))
    out.append({"group": drape(4.5, 1.62, 0.34, 0.16, "red", rng, True), "rotate": [slope, 0, 0], "at": [0, -0.78, 2.36]})
    out.append({"group": drape(4.5, 1.62, 0.2, 0.16, "gold", rng, False), "rotate": [slope, 0, 0], "at": [0, 0.8, 2.72]})
    out.append({"box": {"size": [3.1, 2.0, 0.025]}, "rotate": [0, 0, 3], "at": [0, 0.1, 0.02], "slot": "red"})
    out.append({"box": {"size": [2.6, 1.55, 0.02]}, "rotate": [0, 0, 3], "at": [0, 0.1, 0.034], "slot": "gold"})
    for x, y, t, slot in ((-0.9, 0.7, 12, "red"), (-0.25, 0.8, -8, "gold"), (0.5, 0.75, 20, "red"), (1.15, 0.3, 70, "gold")):
        out.append({"sphere": {"centre": [0, 0, 0], "radius": 0.3}, "scale": [1.0, 0.72, 0.42], "rotate": [0, 0, t], "at": [x, y, 0.14], "slot": slot,
                    "segments": 14})
    # A low table of one bronze tray, and a jug.
    out.append({"lathe": {"profile": [[0.004, 0.0], [0.26, 0.0], [0.2, 0.1], [0.08, 0.16], [0.08, 0.24], [0.4, 0.27], [0.42, 0.3], [0.38, 0.29], [0.004, 0.285]]},
                "at": [0.1, -0.15, 0.03], "slot": "bronze", "segments": 24})
    out.append({"lathe": {"profile": [[0.004, 0], [0.06, 0], [0.1, 0.09], [0.075, 0.17], [0.035, 0.22], [0.055, 0.28], [0.004, 0.27]]},
                "at": [0.22, -0.1, 0.31], "slot": "bronze", "segments": 14})
    return {"pieces": out, "slots": ["timber", "bronze", "red", "gold", "rope"], "qa": 9000, "dim": 7.2}


def scale_hut() -> dict:
    """Bundled reeds in rings, a dark mouth to the front and shed skins over the roof."""
    rng = random.Random(11)
    out: list = []
    rings = [(1.95, 0.0, 0.85), (1.9, 0.62, 1.4), (1.62, 1.2, 1.95), (1.15, 1.75, 2.4), (0.6, 2.2, 2.75)]
    for k, (r, low, high) in enumerate(rings):
        r_top = rings[k + 1][0] * 0.95 if k + 1 < len(rings) else 0.05
        n = 26 - k * 4
        for i in range(n):
            a = 2 * math.pi * (i + 0.5 * (k % 2)) / n - math.pi / 2
            front = abs((a + math.pi / 2 + math.pi) % (2 * math.pi) - math.pi)
            if front < 0.36 and k < 2:
                continue  # the way in
            wide = 2 * math.pi * r / n * 0.66
            b = [r_top * math.cos(a), r_top * math.sin(a), high + rng.uniform(-0.05, 0.05)]
            p = [(r + rng.uniform(0.0, 0.07)) * math.cos(a), (r + rng.uniform(0.0, 0.07)) * math.sin(a), low + rng.uniform(-0.08, 0.03) * (k > 0)]
            out.append(cyl(r3(p), r3(b), round(wide, 4), "reed", round(wide * (0.72 if k < 4 else 0.4), 4), segments=6))
    out.append({"lathe": {"profile": [[0.004, 0.02], [1.75, 0.02], [1.72, 0.7], [1.45, 1.35], [0.95, 1.95], [0.4, 2.4], [0.004, 2.6]]},
                "slot": "timber", "segments": 20,
                "cut": [{"box": {"size": [1.15, 1.6, 2.7]}, "at": [0, -1.5, 0]}]})
    for z, r in ((0.5, 1.99), (1.14, 1.86), (1.72, 1.42)):
        ring = [[(r + 0.09) * math.cos(t), (r + 0.09) * math.sin(t), z] for t in [-math.pi / 2 + 0.42 + i * (2 * math.pi - 0.84) / 22 for i in range(23)]]
        out.append({"tube": {"path": [r3(p) for p in ring], "radius": 0.03}, "slot": "rope"})
    # The mouth: two tusks and a lintel.
    for s in (-1, 1):
        out.append({"tube": {"path": [[s * 0.72, -1.92, 0], [s * 0.86, -2.08, 0.7], [s * 0.72, -2.0, 1.35], [s * 0.3, -1.82, 1.82]], "radius": 0.07}, "slot": "bone"})
    out.append(cyl([-0.85, -1.74, 1.46], [0.85, -1.74, 1.5], 0.07, "timber"))
    # Shed skins, each sheet in three widths that follow the roof.
    for a0, low, high, slack in ((0.35, 1.0, 2.2, 0.16), (2.5, 0.75, 2.25, 0.15), (4.05, 1.1, 2.3, 0.17)):
        for i in range(4):
            a = a0 + (i - 1.5) * 0.25
            path = [(1.96 + slack, low - rng.uniform(0, 0.25)), (1.86 + slack, low + 0.25), (1.46 + slack, 1.75), (0.8 + slack, high)]
            for (ra, za), (rb, zb) in zip(path, path[1:], strict=False):
                long = math.hypot(rb - ra, zb - za)
                mid = (ra + rb) / 2
                out.append({"box": {"size": r3([0.03, mid * 0.27, long + 0.05])}, "rotate": [0, -math.degrees(math.atan2(ra - rb, zb - za)), math.degrees(a)],
                            "at": r3([mid * math.cos(a), mid * math.sin(a), (za + zb) / 2]), "slot": "scale"})
    out.append(cyl([0, 0, 2.4], [0.04, 0, 3.15], 0.05, "timber", 0.03))
    out.append({"sphere": {"centre": [0, 0, 2.72], "radius": 0.2}, "scale": [1, 1, 0.7], "slot": "rope", "segments": 12})
    return {"pieces": out, "slots": ["reed", "timber", "rope", "bone", "scale"], "qa": 12500, "dim": 4.8}


def coil(turns: float, r0: float, r1: float, z0: float, z1: float, start: float, n: int) -> list:
    out = []
    for i in range(n + 1):
        t = i / n
        a = start + turns * 2 * math.pi * t
        r = r0 + (r1 - r0) * t
        out.append(r3([r * math.cos(a), r * math.sin(a), z0 + (z1 - z0) * t]))
    return out


def serpent_idol() -> dict:
    """Two and a half coils, a neck that rears out of them and a horned head that looks down at whoever comes."""
    body = coil(2.35, 1.12, 0.5, 0.86, 1.72, 0.9, 26)
    neck = [[0.42, 0.42, 1.98], [0.16, 0.62, 2.4], [-0.02, 0.5, 2.92], [0.0, 0.1, 3.3], [0.0, -0.34, 3.42]]
    points = [r3([1.52, 0.5, 0.72]), *body, *neck]
    count = len(points)
    radius = [round(0.08 + 0.25 * min(1.0, i / 7) - 0.085 * max(0.0, (i - 16) / (count - 17)), 4) for i in range(count)]
    crest = [{"cone": {"a": r3([p[0] * 1.0, p[1] + 0.2, p[2] + 0.08]), "b": r3([p[0] * 1.0, p[1] + 0.52, p[2] + 0.3]), "radius": 0.09, "radius_b": 0.012}}
             for p in neck[1:4]]
    parts = {
        "base": {"displace": {"amount": 0.02, "scale": 3.5, "octaves": 3, "seed": 5, "shape": {"union": [
            {"rotate": {"degrees": [0, 0, 6], "shape": {"box": {"centre": [0, 0, 0.17], "size": [3.7, 3.7, 0.34], "radius": 0.03}}}},
            {"rotate": {"degrees": [0, 0, 3], "shape": {"box": {"centre": [0, 0, 0.45], "size": [3.0, 3.0, 0.32], "radius": 0.03}}}},
        ]}}},
        "snake": {"sweep": {"points": points, "radius": radius}},
        "head": {"smooth_union": {"k": 0.07, "shapes": [
            {"ellipsoid": {"centre": [0, -0.5, 3.42], "radii": [0.25, 0.32, 0.18]}},
            {"ellipsoid": {"centre": [0, -0.8, 3.33], "radii": [0.16, 0.3, 0.11]}},
            {"ellipsoid": {"centre": [0, -0.68, 3.16], "radii": [0.13, 0.32, 0.055]}},
        ]}},
        "horns": {"mirror_x": {"sweep": {"points": [[0.14, -0.4, 3.52], [0.27, -0.12, 3.68], [0.33, 0.2, 3.7], [0.3, 0.48, 3.86]], "radius": [0.08, 0.068, 0.054, 0.034]}}},
        "fangs": {"mirror_x": {"sweep": {"points": [[0.09, -0.98, 3.27], [0.1, -1.0, 3.1], [0.1, -0.95, 2.97]], "radius": [0.035, 0.026, 0.008]}}},
        "eyes": {"mirror_x": {"sphere": {"centre": [0.175, -0.66, 3.47], "radius": 0.055}}},
        "crest": {"union": crest},
    }
    return {"shape": {"union": [{"ref": "base"}, {"smooth_union": {"k": 0.04, "shapes": [{"ref": k} for k in ("snake", "head", "horns", "fangs", "crest")]}}, {"ref": "eyes"}]},
            "parts": parts, "material": "serpent", "paint": {"stone": {"ref": "base"}, "eye": {"ref": "eyes"}}, "qa": 12000, "dim": 5.6}


def fang() -> dict:
    """Basalt split to seven flats that follow the bend of a tooth, a few long flakes off its sides, the point leaning in."""
    rng = random.Random(3)
    spine = [(0.0, 0.05, 0.62), (0.45, 0.2, 0.6), (1.35, 0.36, 0.53), (2.25, 0.3, 0.42), (3.05, 0.02, 0.29), (3.7, -0.4, 0.16), (4.2, -0.86, 0.0)]
    sections = [r3([z, r * rng.uniform(0.94, 1.08), r * rng.uniform(0.8, 0.92), y, rng.uniform(-0.03, 0.03)]) for z, y, r in spine]
    out: list = [{"loft": {"sections": sections}, "slot": "obsidian", "segments": 7}]
    # Slabs still standing against it where it has split.
    for x, y, h, w, lean, t in ((-0.42, 0.05, 1.9, 0.3, 7, 20), (0.44, 0.3, 1.45, 0.34, -9, -15), (0.1, 0.78, 1.1, 0.4, 2, 80), (-0.3, -0.36, 0.8, 0.3, 6, 50)):
        slab = [[z * h, r3([w * k])[0], r3([w * 0.55 * k])[0], 0.0, 0.0] for z, k in ((0.0, 1.0), (0.45, 0.95), (0.8, 0.7), (1.0, 0.25))]
        out.append({"loft": {"sections": [r3(q) for q in slab]}, "slot": "obsidian", "segments": 5, "rotate": [0, lean, t],
                    "at": r3([x, y, w * math.sin(math.radians(abs(lean))) + 0.012])})
    # The outermost (turn 0) lie square, or the bevel moves the middle of the footprint.
    for x, y, s, turn in ((0.85, -0.25, 0.42, 25), (-0.95, -0.35, 0.5, 0), (-0.72, 0.8, 0.44, 65), (0.7, 1.1, 0.5, 0), (0.15, -0.72, 0.34, 40),
                          (-0.25, -0.98, 0.22, 0), (1.2, 0.35, 0.26, 0)):
        out.append(tumbled(x, y, [s, s * 0.7, s * 0.4], 10 if turn else 0, turn, rng) | {"slot": "obsidian"})
    return {"pieces": out, "slots": ["obsidian"], "qa": 1500, "dim": 5.0, "bevel": 0.015}


BUILT = {"terrace_wall": terrace_wall, "shield_rack": shield_rack, "shield_fallen": shield_fallen, "awning": awning, "scale_hut": scale_hut, "fang": fang}
CUT = {"serpent_idol": serpent_idol}


def write(name: str, generator: str, params: dict, materials: dict, made: dict, place: str = "coast") -> None:
    spec = {
        "spec_version": 1,
        "id": f"prop_{place}_{name}",
        "generator": generator,
        "textures": {"texels_per_metre": 300 if made["dim"] > 5 else 400, "max_size": 512 if generator == "prop.assembly" else 1024},
        "params": params,
        "materials": materials,
        "qa": {
            "max_triangles": made["qa"],
            "require_uvs": True,
            "require_manifold": True,
            "require_origin_at_base": True,
            "max_dimension_m": made["dim"],
        },
    }
    path = ROOT / "assets" / "specs" / f"prop_{place}_{name}.json"
    path.write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8")
    print(path.relative_to(ROOT))


def main() -> int:
    for name, make in BUILT.items():
        made = make()
        params = {"pieces": [few(p) for p in made["pieces"]], "settle": True}
        if "bevel" in made:
            params["bevel"] = made["bevel"]
        write(name, "prop.assembly", params, {slot: SLOTS[slot] for slot in made["slots"]}, made)
    for name, make in CUT.items():
        made = make()
        params = {"parts": made["parts"], "shape": made["shape"], "base_slot": made["material"], "paint": made["paint"],
                  "max_triangles": int(made["qa"] * 0.95)}
        write(name, "organic.sculpt", params, {slot: SCULPT[slot] for slot in (made["material"], *made["paint"])}, made)
    return 0


if __name__ == "__main__":
    sys.exit(main())
