"""What the fire wyrm of the Ember Terraces leaves behind, written out as prop.assembly specs.

    python tools/props/husk.py        # writes assets/specs/prop_wyrm_*.json

- `prop_wyrm_husk_1` to `_4`: its shed skin, 27 m long and 5 m high, torn open so that one walks through.
  Four parts from tail to head, made in one place: set them down with the same place and heading.
- `prop_wyrm_scales`: a few loose scales, for the ground round it and along its way.
- `prop_wyrm_nest_1` to `_3`: a plundered nest of black rock and charred branches, 6 m wide, with three cold eggs,
  the shells of nobody, two empty hollows and the gap a sledge runner broke through its rim (at -Y).

Metres, Z up, front -Y, feet at the origin. The husk lies along X, its head at +X.
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from war import ROOT, mottle, r3

ROWS, ACROSS = 78, 26
LENGTH = 27.0


def between(points: list, t: float) -> float:
    """A smooth line through [[t, value], ...]."""
    for (t0, a), (t1, b) in zip(points, points[1:], strict=False):
        if t <= t1:
            k = (t - t0) / (t1 - t0)
            k = k * k * (3 - 2 * k)
            return a + (b - a) * k
    return points[-1][1]


HIGH = [[0, 0.5], [0.12, 1.3], [0.3, 3.6], [0.5, 4.9], [0.68, 4.3], [0.8, 3.0], [0.89, 3.9], [1, 2.7]]
WIDE = [[0, 0.45], [0.12, 1.1], [0.3, 2.7], [0.5, 3.6], [0.68, 3.2], [0.8, 2.0], [0.89, 2.8], [1, 1.6]]


def spine(t: float) -> tuple[float, float]:
    """Where its middle lies: the tail curls away, the neck swings back."""
    return (t - 0.5) * LENGTH, 3.4 * math.exp(-((t / 0.2) ** 2)) * 1.4 + 1.1 * math.sin(t * 5.2) - 0.8


PARTS = (0, 24, 42, 58, ROWS)


def husk() -> list:
    """Four props that stand at the same place, so that each has a small texture of its own."""
    rng = random.Random(41)
    rows = []
    sag = [rng.uniform(-1, 1) for _ in range(40)]
    for i in range(ROWS + 1):
        t = i / ROWS
        x, y = spine(t)
        x1, y1 = spine(min(t + 0.01, 1.0))
        x0, y0 = spine(max(t - 0.01, 0.0))
        d = math.hypot(x1 - x0, y1 - y0)
        across = (-(y1 - y0) / d, (x1 - x0) / d)
        s = t * LENGTH
        # Folds: a rib stands at every fourth row and the dry skin sinks between two.
        rib = abs(math.sin(math.pi * i / 4)) ** 0.8
        row = []
        for j in range(ACROSS + 1):
            a = math.pi * (j / ACROSS)
            pull = 1.0 - 0.14 * rib * (0.3 + 0.7 * math.sin(a)) * (1 + 0.5 * sag[(i // 4 + j // 5) % 40])
            wave = 0.02 * math.sin(s * 2.1 + j * 0.9 + sag[j % 40]) + 0.016 * sag[(i * 7 + j * 3) % 40]
            r = pull + wave
            # Its flanks bulge over the ground and turn in below, as an emptied skin does.
            out = math.cos(a) * (1.0 + 0.12 * math.sin(a * 2) ** 2) * r
            up = math.sin(a) ** 0.82 * r * (1 - 0.05 * sag[(i // 4) % 40] * (1 if i % 4 else 0.4))
            w, h = between(WIDE, t) * out, between(HIGH, t) * up
            row.append(r3([x + across[0] * w + rng.uniform(-0.03, 0.03), y + across[1] * w, h - 0.12]))
        rows.append(row)
    away = tears(rng)
    fray(rows, away, rng)
    out: list = []
    # What was thick stays: hoops of belly plate, the crest along the back, the horns.
    for i in range(4, ROWS - 2, 4):
        # A hoop bridges the small tears, never the door.
        gone = [j for j in range(ACROSS) if door(i, j) or i > ROWS - 5 and (i, j) in away]
        for part in arcs(gone):
            path = [rows[i][j] for j in range(part[0], part[1] + 1, 2)]
            if len(path) >= 3:
                out.append({"tube": {"path": path, "radius": round(0.05 + 0.055 * between(HIGH, i / ROWS) / 4.9, 3), "smooth": False}, "slot": "rib", "segments": 6})
    top = ACROSS // 2
    for i in range(3, ROWS - 3, 3):
        if (i, top) in away or (i, top - 1) in away or (i - 1, top) in away or (i - 1, top - 1) in away:
            continue
        p = rows[i][top]
        size = 0.16 + 0.42 * math.sin(math.pi * i / ROWS)
        tip = [p[0] - size * 0.75, p[1], p[2] + size]
        out.append({"cylinder": {"a": [p[0], p[1], p[2] - 0.1], "b": r3(tip), "radius": round(size * 0.24, 3), "radius_b": 0.012}, "slot": "rib", "segments": 7})
    head = rows[ROWS - 8]
    for j, way in ((top - 5, 1), (top + 5, -1)):
        p = head[j]
        q = head[top]
        side = [p[0] - q[0], p[1] - q[1]]
        path = [p, [p[0] - 0.9, p[1] + side[1] * 0.4, p[2] + 0.7], [p[0] - 2.2, p[1] + side[1] * 0.75, p[2] + 0.9], [p[0] - 3.3, p[1] + side[1] * 0.7, p[2] + 1.6]]
        for k, (a, b) in enumerate(zip(path, path[1:], strict=False)):
            radii = [0.24, 0.17, 0.1, 0.012]
            out.append({"cylinder": {"a": r3(a), "b": r3(b), "radius": radii[k], "radius_b": radii[k + 1]}, "slot": "rib", "segments": 9})
            out.append({"sphere": {"centre": r3(a), "radius": radii[k]}, "slot": "rib", "segments": 7})
    for _ in range(26):
        s, off = rng.uniform(-11, 12), rng.choice((-1, 1)) * rng.uniform(0.2, 5.2)
        out.append(scale(rng, [s, off, 0.03], rng.uniform(0.35, 0.8)))
    made = []
    for a, b in zip(PARTS, PARTS[1:], strict=False):
        cells = [[i - a, j] for i, j in sorted(away) if a <= i < b]
        lo, hi = rows[a][ACROSS // 2][0], rows[b][ACROSS // 2][0]
        own = [p for p in out if (a == 0 or lo <= middle(p)) and (b == ROWS or middle(p) < hi)]
        skin = {"skin": {"rows": rows[a : b + 1], "thickness": 0.035, "open": cells}, "slot": "skin"}
        made.append({"pieces": [skin, *own], "slots": ["skin", "rib", "scale"], "qa": 7000, "dim": 16.0})
    return made


def middle(piece: dict) -> float:
    """How far along the husk a piece sits."""
    if "tube" in piece:
        return sum(p[0] for p in piece["tube"]["path"]) / len(piece["tube"]["path"])
    if "cylinder" in piece:
        return piece["cylinder"]["a"][0]
    return piece["sphere"]["centre"][0] if "sphere" in piece else piece["at"][0]


def fray(rows: list, away: set, rng: random.Random) -> None:
    """Torn edges run in curves with a few tongues, not in the steps of the grid."""

    def held(i: int, j: int) -> bool:
        return 0 <= i < ROWS and 0 <= j < ACROSS and (i, j) not in away

    edge = {}
    for i in range(ROWS + 1):
        for j in range(1, ACROSS):
            here = [held(a, b) for a, b in ((i - 1, j - 1), (i - 1, j), (i, j), (i, j - 1))]
            if any(here) and not all(here):
                beside = []
                for (a, b), (x, y) in (((i - 1, j), (0, 1)), ((i + 1, j), (3, 2)), ((i, j - 1), (0, 3)), ((i, j + 1), (1, 2))):
                    if here[x] != here[y]:  # the edge between those two is torn
                        beside.append((a, b))
                edge[(i, j)] = beside
    for _ in range(4):
        moved = {}
        for (i, j), beside in edge.items():
            around = [rows[a][b] for a, b in beside if 0 <= a <= ROWS]
            if len(around) == 2:
                moved[(i, j)] = [0.4 * rows[i][j][k] + 0.3 * (around[0][k] + around[1][k]) for k in range(3)]
        for (i, j), p in moved.items():
            rows[i][j] = r3(p)
    for i, j in edge:
        rows[i][j] = r3([v + rng.uniform(-0.09, 0.09) for v in rows[i][j]])


def door(i: int, j: int) -> bool:
    """The great slit in its right flank, where one walks in."""
    return math.hypot((i - 33) / 8.5, (j + 0.5 - 1.0) / 9.6) < 1.15


def tears(rng: random.Random) -> set:
    """What the wind and the way out have torn: the great slit it left by, the tail's end, some holes."""
    away: set = set()

    def hole(row: float, column: float, long: float, wide: float) -> None:
        for i in range(ROWS):
            for j in range(ACROSS):
                far = math.hypot((i + 0.5 - row) / long, (j + 0.5 - column) / wide)
                if far < 1 + 0.14 * math.sin(i * 1.9 + j * 1.3):
                    away.add((i, j))

    hole(33, 1.0, 7.5, 8.5)  # the door in its right flank
    hole(47, ACROSS - 5, 3.2, 3.4)
    hole(22, 15, 2.6, 2.4)
    hole(60, 9, 2.2, 2.6)
    hole(41, 14.5, 1.7, 2.6)
    hole(66, ACROSS - 2, 2.4, 3.6)
    for j in range(ACROSS):  # its mouth hangs in shreds
        for i in range(ROWS - 1 - (j * 5 % 4), ROWS):
            away.add((i, j))
    # No two torn cells may touch at a corner alone.
    changed = True
    while changed:
        changed = False
        for i in range(1, ROWS):
            for j in range(1, ACROSS):
                a, b, c, d = ((q in away) for q in ((i - 1, j - 1), (i - 1, j), (i, j), (i, j - 1)))
                if a and c and not b and not d:
                    away.add((i - 1, j))
                    changed = True
                elif b and d and not a and not c:
                    away.add((i - 1, j - 1))
                    changed = True
    return away


def arcs(gone: list) -> list:
    """The runs of columns that are still there."""
    runs, start = [], 0
    for j in range(ACROSS + 1):
        if j in gone or j == ACROSS:
            if j - start >= 3:
                runs.append((start, j))
            start = j + 1
    return runs


def scale(rng: random.Random, at: list, size: float) -> dict:
    """One shed scale: a dished shield, a little curled."""
    n, cells = 6, []
    for i in range(n + 1):
        u = i / n
        half = size * 0.44 * math.sin(math.pi * min(u * 0.9 + 0.1, 0.985)) ** 0.6
        cells.append([r3([(u - 0.5) * size * 1.25, half * (j / 2 - 1), size * (0.2 * (2 * u - 1) ** 2 + 0.16 * (j / 2 - 1) ** 2)]) for j in range(5)])
    return {"skin": {"rows": cells, "thickness": 0.022}, "slot": "scale",
            "rotate": [round(rng.uniform(-9, 9), 1), round(rng.uniform(-9, 9), 1), round(rng.uniform(0, 360), 1)], "at": r3(at)}


def scales() -> dict:
    rng = random.Random(7)
    out = [scale(rng, [rng.uniform(-0.9, 0.9), rng.uniform(-0.8, 0.8), 0.02 + 0.03 * k], rng.uniform(0.32, 0.75)) for k in range(6)]
    return {"pieces": out, "slots": ["scale"], "qa": 1500, "dim": 3.0, "more": {"settle": True}}


EGG = [[0.0, 0.0], [0.17, 0.05], [0.3, 0.17], [0.37, 0.34], [0.375, 0.52], [0.33, 0.71], [0.245, 0.9], [0.13, 1.04], [0.0, 1.11]]


def nest() -> list:
    """Rim, branches and bed: three props that stand at the same place, each with a texture of its own."""
    rng = random.Random(23)
    hollows = [[1.05 * math.cos(a), 1.0 * math.sin(a)] for a in (0.5, 1.75, 2.9, 4.1, 5.35)]
    bed = {"loft": {"sections": [[0.0, 2.75, 2.7, 0.0, 0.0], [0.25, 2.6, 2.55, 0.03, -0.04], [0.55, 2.2, 2.15, 0.0, 0.0], [0.68, 1.8, 1.75, 0.0, 0.0]], "power": 2.2}, "slot": "ash", "segments": 26}
    dish = [{"sphere": {"centre": [0, 0, 0], "radius": 1.0}, "scale": [1.95, 1.9, 0.45], "at": [0, 0, 0.8], "slot": "ash", "segments": 18}]
    dish += [{"sphere": {"centre": [0, 0, 0], "radius": 1.0}, "scale": [0.45, 0.45, 0.24], "at": r3([x, y, 0.4]), "slot": "ash", "segments": 12} for x, y in hollows]
    out: list = [{"boolean": {"op": "cut", "base": bed, "tools": dish}}]

    def block(a: float, far: float, size: float, z: float, lean: float) -> dict:
        w, d, h = size * rng.uniform(0.8, 1.15), size * rng.uniform(0.7, 1.0), size * rng.uniform(0.9, 1.5)
        off = [rng.uniform(-0.08, 0.08) * size for _ in range(4)]
        return {"loft": {"sections": [[0.0, w * 0.5, d * 0.5, 0.0, 0.0], [h * 0.55, w * 0.55, d * 0.52, off[0], off[1]], [h, w * 0.3, d * 0.32, off[2], off[3]]], "power": 4.5},
                "slot": "basalt", "segments": 6, "rotate": [round(rng.uniform(-9, 9), 1), round(lean, 1), round(math.degrees(a) + rng.uniform(-14, 14), 1)],
                "at": r3([far * math.cos(a), far * math.sin(a), z])}

    def broken(a: float) -> bool:
        """Where the runner went through: a gap at -Y."""
        return abs((a - 1.5 * math.pi + math.pi) % (2 * math.pi) - math.pi) < 0.27

    for ring, (far, count, size, z) in enumerate(((2.55, 23, 0.72, -0.08), (2.15, 17, 0.5, 0.38))):
        for k in range(count):
            a = 2 * math.pi * (k + 0.5 * ring + rng.uniform(-0.15, 0.15)) / count
            if not broken(a):
                out.append(block(a, far + rng.uniform(-0.1, 0.1), size, z, rng.uniform(-14, 6)))
    for _ in range(15):  # what the runner broke lies in front
        a = 1.5 * math.pi + rng.uniform(-0.3, 0.3)
        out.append(block(a, rng.uniform(2.5, 3.6), rng.uniform(0.14, 0.36), 0.0, rng.uniform(-40, 40)))
    for k in range(46):  # branches laid along the rim, burnt black, some standing out
        a, far = 2 * math.pi * (k + rng.uniform(-0.4, 0.4)) / 46, rng.uniform(1.95, 2.65)
        if broken(a):
            continue
        turn, path = rng.uniform(0.5, 1.0) * rng.choice((-1, 1)), []
        z = rng.uniform(0.7, 1.05)
        for n in range(5):
            b, u = a + turn * (n / 4 - 0.5), n / 4
            r = far + rng.uniform(-0.12, 0.12) + 0.45 * max(0.0, u - 0.7)
            path.append(r3([r * math.cos(b), r * math.sin(b), z + rng.uniform(-0.07, 0.07) + 0.9 * max(0.0, u - 0.75)]))
        thick = rng.uniform(0.035, 0.08)
        out.append({"tube": {"path": path, "radius": round(thick, 3)}, "slot": "charred", "segments": 5})
        p, q = path[2], path[3]
        tip = [q[0] + rng.uniform(-0.3, 0.3), q[1] + rng.uniform(-0.3, 0.3), q[2] + rng.uniform(0.15, 0.45)]
        out.append({"cylinder": {"a": p, "b": r3(tip), "radius": round(thick * 0.6, 3), "radius_b": 0.006}, "slot": "charred", "segments": 4})
    for (x, y), way in zip([hollows[0], hollows[1], hollows[2]], ([12, -14, 20], [-10, 16, 80], [78, 6, 140]), strict=True):
        z = 0.2 if abs(way[0]) < 40 else 0.5
        out.append({"lathe": {"profile": EGG}, "slot": "egg", "segments": 20, "rotate": way, "at": r3([x, y, z])})
    for _ in range(12):  # shards of the two that broke on the way out
        a = 1.5 * math.pi + rng.uniform(-0.45, 0.45)
        far = rng.uniform(1.0, 3.0)
        shard = scale(rng, [far * math.cos(a), far * math.sin(a), 0.44 if far < 1.7 else 0.7 if far < 2.2 else 0.05], rng.uniform(0.12, 0.3))
        out.append({**shard, "slot": "egg"})
    made = []
    for slots in (["basalt"], ["charred"], ["ash", "egg"]):
        own = [p for p in out if p.get("slot", "ash") in slots]
        made.append({"pieces": own, "slots": slots, "qa": 8000, "dim": 7.4, "more": {"detail": 0.5}})
    return made


def horn(base: list, rough: float, *layers: dict) -> dict:
    return {"base_color": [*base, 1.0], "roughness": rough, "metallic": 0.0, "pattern": {"layers": list(layers)}}


DARK = [0.055, 0.02, 0.009]
SLOTS = {
    # Dry horn, never a glow of its own: beside a low sun even a little emission looks like a lamp.
    # A part is up to 8 m long on one 512 texture, so the scales are half a metre and their gaps broad.
    "skin": horn([0.5, 0.17, 0.03], 0.55,
                 mottle([0.72, 0.34, 0.08], 0.9, 0.42, 5, amount=0.75),
                 mottle([0.13, 0.05, 0.02], 0.6, 0.36, 9, amount=0.8, stretch=[1.0, 1.0, 3.0]),
                 {"cells": {"color": [0.13, 0.045, 0.016], "size": 0.42, "width": 0.07, "fill": 0.5, "seed": 3, "relief": -0.02}},
                 mottle([0.78, 0.52, 0.27], 2.6, 0.2, 13, amount=0.55),
                 {"edges": {"color": [0.7, 0.46, 0.22], "radius": 0.08, "amount": 0.6, "breakup": 0.5}},
                 {"cavities": {"color": DARK, "radius": 0.16, "amount": 0.8}},
                 {"gradient": {"color": [0.04, 0.03, 0.025], "axis": "z", "from": -0.1, "to": 0.9, "breakup": 0.8, "amount": 0.85}}),
    "rib": horn([0.13, 0.055, 0.022], 0.6,
                {"grain": {"color": [0.045, 0.02, 0.01], "axis": "z", "spacing": 0.1, "warp": 1.4, "sharpness": 2.0, "relief": -0.004}},
                mottle([0.34, 0.18, 0.08], 4.0, 0.35, 4, amount=0.6)),
    "scale": horn([0.24, 0.095, 0.028], 0.45,
                  {"grain": {"color": [0.16, 0.05, 0.015], "axis": "x", "spacing": 0.05, "warp": 0.8, "sharpness": 1.8, "relief": -0.0015}},
                  mottle([0.36, 0.19, 0.075], 6.0, 0.35, 2, amount=0.6),
                  {"edges": {"color": [0.42, 0.27, 0.13], "radius": 0.03, "amount": 0.5, "breakup": 0.5}}),
    "basalt": horn([0.034, 0.03, 0.031], 0.82,
                   {"grain": {"color": [0.014, 0.012, 0.013], "axis": "z", "spacing": 0.16, "warp": 1.5, "sharpness": 2.5, "relief": -0.008}},
                   mottle([0.075, 0.062, 0.06], 5.0, 0.35, 3, amount=0.7),
                   mottle([0.085, 0.045, 0.03], 2.2, 0.14, 8, amount=0.45),
                   {"edges": {"color": [0.15, 0.125, 0.115], "radius": 0.05, "amount": 0.6, "breakup": 0.5}}),
    "ash": horn([0.07, 0.058, 0.052], 0.96,
                mottle([0.17, 0.15, 0.14], 3.0, 0.4, 6, amount=0.7),
                {"spots": {"color": [0.018, 0.014, 0.013], "size": 0.12, "spacing": 0.24, "density": 0.6, "softness": 0.6, "amount": 0.7}},
                {"cavities": {"color": [0.02, 0.016, 0.014], "radius": 0.2, "amount": 0.8}}),
    "charred": horn([0.014, 0.011, 0.01], 0.9,
                    {"cells": {"color": [0.004, 0.003, 0.003], "size": 0.08, "width": 0.012, "fill": 0.3, "relief": -0.005}},
                    mottle([0.07, 0.06, 0.055], 7.0, 0.32, 2, amount=0.6)),
    # Cold: the ember colour has gone out of them.
    "egg": horn([0.2, 0.175, 0.16], 0.5,
                {"cells": {"color": [0.06, 0.05, 0.047], "size": 0.13, "width": 0.018, "fill": 0.35, "seed": 9, "relief": -0.006}},
                mottle([0.34, 0.3, 0.27], 5.0, 0.36, 4, amount=0.7),
                {"gradient": {"color": [0.22, 0.075, 0.03], "axis": "z", "from": 0.35, "to": 0.75, "breakup": 0.6, "amount": 0.5}}),
}


def main() -> None:
    for name, made in [*((f"prop_wyrm_husk_{k}", m) for k, m in enumerate(husk(), 1)), ("prop_wyrm_scales", scales()), *((f"prop_wyrm_nest_{k}", m) for k, m in enumerate(nest(), 1))]:
        spec = {
            "spec_version": 1, "id": name, "generator": "prop.assembly",
            "params": {"pieces": made["pieces"], "sharp_angle": 55, "settle": False, **made.get("more", {})},
            "materials": {s: SLOTS[s] for s in made["slots"]},
            "textures": {"texels_per_metre": 300, "max_size": 512},
            "qa": {
                "max_triangles": made["qa"], "require_uvs": True, "require_manifold": True,
                # The parts of the husk and of the nest share one place, so none has its own foot at the origin.
                "require_origin_at_base": name == "prop_wyrm_scales", "max_dimension_m": made["dim"],
            },
        }
        (ROOT / "assets/specs" / f"{name}.json").write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
