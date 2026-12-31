#!/usr/bin/env python3
"""The Half House of the Sundered Coast (Solvane docs/overland/the_sundered_coast_shattered_shoals.md): what is
left of a villa of the Silver Concord after the cliff broke off through its dining hall.

    python tools/props/half_house.py        write the specs prop_half_house_* and prop_guest_*

The parts share one plan: X along the front, the front at y = 0 facing -Y, the hall behind it, the sea at
y = 8. Each part's own origin is given in PLACE, so that a game sets it there."""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

SPECS = Path(__file__).resolve().parents[2] / "assets" / "specs"
THICK = 0.6
# Where the parts stand in the plan (x, y), for whoever puts the house together.
PLACE = {"prop_half_house_window": (-3.3, 0), "prop_half_house_door": (0, 0), "prop_half_house_arch": (3.55, 0),
         "prop_half_house_floor_west": (-2.6, 4.2), "prop_half_house_floor_east": (2.6, 4.2), "prop_half_house_stair": (4.2, 1.4),
         "prop_guest_table": (-0.6, 5.0)}


def upright(outline: list, depth: float, front: float, slot: str, **more) -> dict:
    """An outline in X and Z, `depth` thick, its front face at y = `front`."""
    return {"extrude": {"outline": [[round(a, 4), round(b, 4)] for a, b in outline], "height": depth}, "rotate": [90, 0, 0], "at": [0, front + depth, 0], "slot": slot, **more}


def box(lower, upper, slot, **more) -> dict:
    return {"box": {"lower": [round(v, 4) for v in lower], "upper": [round(v, 4) for v in upper]}, "slot": slot, **more}


def lump(size, at, turn, slot) -> dict:
    return {"box": {"size": [round(v, 3) for v in size]}, "rotate": [round(v, 1) for v in turn], "at": [round(v, 3) for v in at], "slot": slot}


def lathe(profile, slot, at=(0, 0, 0), sides=14, **more) -> dict:
    return {"lathe": {"profile": [[round(r, 4), round(z, 4)] for r, z in profile]}, "slot": slot, "segments": sides, "bevel": False, "at": list(at), **more}


def arch(x: float, z: float, r: float, legs: float, steps: int = 12) -> list:
    """An opening with a round head: its middle at x, its foot at z."""
    head = [[x + r * math.cos(a), z + legs + r * math.sin(a)] for a in (math.pi * i / steps for i in range(steps + 1))]
    return [[x - r, z], [x + r, z], *head]


def broken(rng, points: list, rough: float = 0.16) -> list:
    """A broken top: steps of stone between the heights, not a ramp."""
    out = []
    for (x0, z0), (x1, z1) in zip(points, points[1:]):
        n = max(1, int(abs(x1 - x0) / 0.4))
        for i in range(n):
            a, b = i / n, (i + 1) / n
            z = z0 + (z1 - z0) * a + rng.uniform(-rough, rough) * 0.5
            out += [[x0 + (x1 - x0) * a, z], [x0 + (x1 - x0) * (b - 0.03), z - rng.uniform(0, rough)]]
    return [*out, list(points[-1])]


def rubble(rng, n, xs, ys, slots=("marble", "core"), big=0.4) -> list:
    out = []
    for i in range(n):
        s = rng.uniform(0.1, big)
        out.append(lump([s, s * rng.uniform(0.55, 0.9), s * rng.uniform(0.4, 0.7)], [rng.uniform(*xs), rng.uniform(*ys), s * 0.18],
                        [rng.uniform(-24, 24), rng.uniform(-24, 24), rng.uniform(0, 180)], slots[i % len(slots)]))
    return out


def core(rng, top: list, n: int) -> list:
    """Rubble stones that stick out of a broken top."""
    out = []
    for _ in range(n):
        k = rng.randrange(len(top) - 1)
        t = rng.random()
        x, z = top[k][0] + (top[k + 1][0] - top[k][0]) * t, min(top[k][1], top[k + 1][1])
        s = rng.uniform(0.16, 0.32)
        out.append(lump([s, s * rng.uniform(0.9, 1.3), s * 0.7], [x, rng.uniform(0.12, THICK - 0.12), z - s * 0.1], [rng.uniform(-14, 14), rng.uniform(-14, 14), rng.uniform(0, 90)], "core"))
    return out


def window(far: bool) -> list:
    rng = random.Random(3)
    top = broken(rng, [[1.62, 4.9], [0.7, 4.75], [-0.1, 4.2], [-0.9, 3.05], [-1.62, 1.9]])
    outline = [[-1.62, 0], [1.62, 0], *top]
    hole = arch(0.25, 1.05, 0.62, 1.55, 6 if far else 12)
    wall = {"boolean": {"op": "cut", "base": upright(outline, THICK, 0, "marble"), "tools": [upright(hole, 1.2, -0.3, "marble")]}, "slot": "marble", "bevel": False}
    out = [wall, box([-1.7, -0.1, -0.05], [1.6, THICK + 0.05, 0.42], "marble"), box([-0.62, -0.14, 0.93], [1.12, 0.2, 1.065], "marble")]
    if far:
        return out
    ring = {"boolean": {"op": "cut", "base": upright(arch(0.25, 1.05, 0.78, 1.55), 0.1, -0.06, "gilt"), "tools": [upright(arch(0.25, 0.95, 0.64, 1.65), 0.5, -0.3, "gilt")]}, "slot": "gilt"}
    out += [ring, box([-1.6, -0.06, 0.42], [1.59, 0.06, 0.5], "gilt"), box([0.95, -0.05, 4.28], [1.59, 0.05, 4.4], "gilt")]
    out += [box([0.215, 0.25, 1.04], [0.285, 0.32, 3.2], "bronze"), box([-0.37, 0.24, 1.72], [0.87, 0.305, 1.78], "bronze")]
    return out + core(rng, top, 14) + rubble(rng, 12, (-2.1, -0.3), (-0.9, 1.3))


def door(far: bool) -> list:
    hole = [[-1.2, 0.32], [1.2, 0.32], [1.2, 3.3], [-1.2, 3.3]]
    rng = random.Random(5)
    top = broken(rng, [[1.75, 5.05], [0.4, 5.1], [-1.75, 4.95]], 0.09)
    wall = {"boolean": {"op": "cut", "base": upright([[-1.75, 0], [1.75, 0], *top], THICK, 0, "marble"), "tools": [upright(hole, 1.2, -0.3, "marble")]}, "slot": "marble", "bevel": False}
    out = [wall]
    for i in range(2):  # two steps up to the sill; the sill itself is the wall's
        out.append(box([-1.95 + 0.17 * i, -0.95 + 0.36 * i, -0.1 - 0.02 * i], [1.95 - 0.17 * i, 0.07 + 0.03 * i, 0.16 * (i + 1) - 0.004], "marble"))
    for s in (-1, 1):
        a, b = sorted((s * 1.25, s * 1.6))
        out += [box([a, -0.17, 0.3], [b, 0.04, 3.45], "marble")]
    out += [box([-1.72, -0.24, 3.45], [1.72, 0.05, 3.68], "marble"),
            upright([[-1.85, 3.68], [1.85, 3.68], [1.85, 3.76], [0, 4.5], [-1.85, 3.76]], 0.34, -0.3, "marble")]
    # The leaf on the left is shut, the one on the right stands open into the hall.
    leaf = [box([0, 0, 0], [1.19, 0.09, 2.96], "bronze")]
    if not far:
        for row in range(4):
            for col in range(2):
                x, z = 0.13 + col * 0.5, 0.14 + row * 0.71
                leaf.append(box([x, -0.025, z], [x + 0.42, 0.115, z + 0.6], "bronze"))
                leaf.append({"sphere": {"centre": [x + 0.21, -0.03, z + 0.3], "radius": 0.07}, "scale": [1, 0.4, 1], "slot": "gilt", "segments": 10, "bevel": False})
        leaf.append({"torus": {"centre": [1.05, -0.06, 1.42], "radius": 0.075, "thickness": 0.014, "axis": "y"}, "slot": "gilt", "segments": 14, "bevel": False})
        for s in (-1, 1):
            a, b = sorted((s * 1.31, s * 1.54))
            out += [box([a, -0.195, 0.62], [b, -0.1, 3.2], "gilt"), box([a - 0.09, -0.24, 0.27], [b + 0.09, 0.03, 0.55], "marble"), box([a - 0.08, -0.25, 3.27], [b + 0.08, 0.05, 3.44], "gilt")]
        out += [upright([[-1.45, 3.79], [1.45, 3.79], [0, 4.34]], 0.1, -0.34, "gilt"), box([-1.76, -0.28, 3.56], [1.76, -0.1, 3.62], "gilt"),
                {"sphere": {"centre": [0, -0.33, 3.98], "radius": 0.15}, "slot": "marble", "segments": 12, "bevel": False}]
        out += core(rng, top, 10)
    out.append({"group": leaf, "at": [-1.2, 0.2, 0.33]})
    out.append({"group": leaf, "rotate": [0, 0, 104], "at": [1.16, 0.62, 0.33]})
    return out


def arched(far: bool) -> list:
    """The arch into the next room. There is no next room; the arch stops on its way over."""
    rng = random.Random(8)
    top = broken(rng, [[1.55, 2.2], [1.3, 3.3], [0.55, 4.35], [-0.5, 4.8], [-1.8, 5.0]], 0.14)
    outline = [[-1.8, 0], [1.75, 0], [1.75, 1.7], *top]
    hole = arch(0.05, -0.2, 1.12, 2.7, 7 if far else 16)
    wall = {"boolean": {"op": "cut", "base": upright(outline, THICK, 0, "marble"), "tools": [upright(hole, 1.4, -0.4, "marble")]}, "slot": "marble", "bevel": False}
    out = [wall]
    if far:
        return out
    crown = 2.5
    for i in range(1, 9):  # the coffers of the head, gilt, as far as they still hang
        a = math.pi * (1.02 - i / 11.5)
        for y in (0.15, 0.45):
            out.append({"box": {"size": [0.05, 0.2, 0.2]}, "rotate": [0, round(-math.degrees(a), 1), 0], "at": [round(0.05 + 1.1 * math.cos(a), 3), y, round(crown + 1.1 * math.sin(a), 3)], "slot": "gilt"})
    ring = {"boolean": {"op": "cut", "base": upright([p for p in arch(0.05, 0.0, 1.27, 2.5, 16)], 0.1, -0.07, "marble"),
                        "tools": [upright(arch(0.05, -0.3, 1.13, 2.8, 16), 0.6, -0.3, "marble"), box([0.9, -1, 2.3], [2, 1, 4], "marble")]}, "slot": "marble"}
    out += [ring, box([-1.35, -0.13, 2.34], [-1.02, THICK + 0.08, 2.5], "gilt"), box([1.14, -0.13, 1.9], [1.5, THICK + 0.08, 2.04], "gilt"),
            box([-1.4, -0.12, -0.05], [-1.03, THICK + 0.08, 0.4], "marble"), box([1.13, -0.12, -0.05], [1.78, THICK + 0.08, 0.4], "marble")]
    return out + core(rng, top, 16) + rubble(rng, 14, (0.9, 2.6), (-1.3, 1.6))


def floor(east: bool, far: bool) -> list:
    """Marble tiles on a bed of rubble, broken off toward the sea."""
    rng = random.Random(21 if east else 20)
    size, out, nx, ny = 0.65, [], 8, 13
    edge = [6.6 + 1.6 * math.sin(i * 1.7 + (2 if east else 0)) * 0.5 + rng.uniform(-0.35, 0.35) for i in range(nx)]
    for i in range(nx):
        x = -2.6 + size * i
        deep = edge[i]
        out.append(box([x, -3.6, -0.5], [x + size, -3.6 + deep - 0.12, -0.02], "core", bevel=False))
        if far:
            for j in range(0, int(deep / size)):
                out.append(box([x + 0.01, -3.6 + size * j, -0.03], [x + size - 0.01, -3.6 + size * (j + 1) - 0.01, 0.03], "marble" if (i + j) % 2 else "black", bevel=False))
            continue
        for j in range(ny):
            y = -3.6 + size * j
            if y + size * 0.6 > -3.6 + deep:
                break
            last = y + size * 1.7 > -3.6 + deep
            if rng.random() < (0.3 if last else 0.045):
                continue
            tilt = (rng.uniform(-7, 2), rng.uniform(-5, 5)) if last else (rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9))
            slot = "marble" if (i + j) % 2 else "black"
            up = rng.uniform(-0.012, 0.006)
            if rng.random() < 0.22:  # a tile that broke across
                cut = rng.uniform(0.25, 0.42)
                for a, b in ((0, cut), (cut + 0.012, size - 0.014)):
                    out.append(lump([b - a, size - 0.014, 0.07], [x + (a + b) / 2, y + size / 2, up], [rng.uniform(-1.6, 1.6), rng.uniform(-1.6, 1.6), 0], slot))
            else:
                out.append(lump([size - 0.014, size - 0.014, 0.07], [x + size / 2, y + size / 2, up], [tilt[0], tilt[1], rng.uniform(-0.6, 0.6)], slot))
    if not far:
        for i in range(nx):
            for _ in range(3):
                s = rng.uniform(0.16, 0.4)
                out.append(lump([s, s * 1.1, s * 0.7], [-2.6 + size * (i + rng.random()), -3.6 + edge[i] - rng.uniform(0.02, 0.3), rng.uniform(-0.5, -0.15)], [rng.uniform(-20, 20), rng.uniform(-20, 20), rng.uniform(0, 90)], "core"))
        out += rubble(rng, 9, (-2.3, 2.3), (-3.2, 2.2), ("marble", "black"), 0.17)
    return out


def stair(far: bool) -> list:
    """Up to a first floor that is not there. y runs up the steps."""
    out, rise, tread, n, w = [], 0.178, 0.3, 16, 0.85
    rng = random.Random(9)
    side = [[0, 0], [tread * n, rise * n - 0.75], [tread * n, rise * n - 0.02], [0, 0.1]]
    for s in (-1, 1):  # the strings; under the upper half one looks through
        a, b = sorted((s * w, s * (w + 0.14)))
        out.append({"extrude": {"outline": [[0, -0.1], [2.3, -0.1], [2.55, 0.75], [4.8, 2.1], [4.8, 2.95], [0, 0.32]], "height": round(b - a, 3)}, "rotate": [90, 0, 90], "at": [round(a, 3), 0, 0], "slot": "marble"})
    for i in range(n):
        wide = w if i < n - 2 else w - 0.35 * (i - n + 3) * 0.6
        out.append(box([-w, tread * i, rise * i - (0.1 if far else 0.05)], [wide - 0.0, tread * (i + 1) + 0.03, rise * (i + 1)], "marble", bevel=not far))
        if not far and i < n - 1:
            out.append(box([-w + 0.02, tread * i + 0.02, rise * i - 0.16], [min(w, wide) - 0.02, tread * (i + 1) + 0.2, rise * i - 0.03], "core", bevel=False))
    for s in (-1, 1):
        x = s * (w + 0.07)
        length = n if s < 0 else 9
        if not far:
            for i in range(0, length):
                z = rise * i + 0.28
                out.append(lathe([[0.045, 0], [0.06, 0.05], [0.03, 0.12], [0.07, 0.3], [0.035, 0.52], [0.055, 0.6], [0.05, 0.66]], "marble", (x, round(tread * (i + 0.5), 3), round(z, 3)), 8))
        y1 = tread * length
        z1 = rise * length
        out.append({"extrude": {"outline": [[0, 0.92], [round(y1, 3), round(z1 + 0.92, 3)], [round(y1, 3), round(z1 + 1.04, 3)], [0, 1.04]], "height": 0.17}, "rotate": [90, 0, 90], "at": [round(x - 0.085, 3), 0, 0], "slot": "marble"})
        out += [box([x - 0.16, -0.3, -0.1], [x + 0.16, 0.02, 1.22], "marble"), box([x - 0.2, -0.34, 1.22], [x + 0.2, 0.06, 1.32], "gilt")]
    if not far:
        out += [lump([0.3, 0.36, 0.2], [rng.uniform(-0.6, 0.5), 4.75, 2.72], [12, 8, 30], "core"), *rubble(rng, 7, (-0.7, 0.7), (-1.1, -0.45), ("marble", "core"), 0.24)]
    return out


def plate(x, y, z, r=0.14) -> dict:
    return lathe([[0.02, 0], [r * 0.6, 0.004], [r, 0.02], [r * 0.98, 0.027], [r * 0.6, 0.012], [0.02, 0.01]], "china", (x, y, z), 12)


def goblet(x, y, z, **more) -> dict:
    return lathe([[0.038, 0], [0.04, 0.008], [0.009, 0.018], [0.008, 0.075], [0.03, 0.1], [0.042, 0.15], [0.04, 0.17], [0.034, 0.15], [0.01, 0.112]], "gilt", (x, y, z), 9, **more)


def table(far: bool) -> list:
    """Laid for forty, of whom nineteen would find a chair. Runs along Y, broken at its far end."""
    rng = random.Random(14)
    long, half, high = 4.4, 0.55, 0.8
    n = 12 if far else 56
    cloth = []
    for i in range(n):  # the cloth's hem in folds
        t = i / n * 2 * (long + 2 * half)
        wave = (0.045 if i % 2 else -0.02) + rng.uniform(-0.012, 0.012)
        if t < long:
            cloth.append([half + wave, -long / 2 + t])
        elif t < long + 2 * half:
            cloth.append([half - (t - long), long / 2 + wave])
        elif t < 2 * long + 2 * half:
            cloth.append([-half - wave, long / 2 - (t - long - 2 * half)])
        else:
            cloth.append([-half + (t - 2 * long - 2 * half), -long / 2 - wave])
    top = {"extrude": {"outline": [[round(a, 3), round(b, 3)] for a, b in cloth], "height": 0.52}, "at": [0, 0, high - 0.52], "slot": "cloth", "bevel": False}
    # Broken off: the board splintered, the cloth torn, both a little lower.
    torn = [{"box": {"lower": [-2, long / 2 - 0.5, -1], "upper": [2, long, 2]}, "rotate": [0, 0, 7]}, {"box": {"lower": [-0.2, long / 2 - 0.95, -1], "upper": [0.22, long, 2]}, "rotate": [0, 0, -11]}]
    out = [{**top, "cut": torn}] if far else [{"boolean": {"op": "cut", "base": top, "tools": [{**t, "slot": "cloth"} for t in torn]}, "slot": "cloth", "bevel": False}]
    for x in (-0.36, 0.36):
        for y in (-long / 2 + 0.35, 0.55):
            out.append(box([x - 0.05, y - 0.05, 0], [x + 0.05, y + 0.05, 0.4], "gilt"))
    if far:
        return out + [box([-0.35, -1.9, high], [0.35, 1.1, high + 0.12], "gilt")]
    for i in range(5):
        x = -0.42 + i * 0.2
        out.append(lump([0.17, rng.uniform(0.5, 0.95), 0.045], [x, long / 2 - 0.62, high - 0.06], [rng.uniform(-6, -1), rng.uniform(-3, 3), rng.uniform(-4, 4)], "wood"))
    for i in range(5):
        y = -1.85 + i * 0.72
        for s in (-1, 1):
            if rng.random() < 0.9:
                out.append(plate(round(s * 0.36, 3), round(y + rng.uniform(-0.03, 0.03), 3), high + 0.003))
            fallen = rng.random() < 0.3
            out.append(goblet(round(s * 0.2, 3), round(y + 0.17, 3), high + (0.04 if fallen else 0.0), **({"rotate": [88, 0, rng.randrange(0, 180)]} if fallen else {})))
    out.append(lathe([[0.09, 0], [0.1, 0.02], [0.05, 0.05], [0.16, 0.12], [0.2, 0.2], [0.19, 0.24], [0.1, 0.3], [0.03, 0.33], [0.035, 0.36], [0.01, 0.39]], "gilt", (0, 0.35, high), 16))
    for y in (-1.15, 1.15):  # candelabra: a stem, five arms, candles burnt down to different heights
        out.append(lathe([[0.1, 0], [0.09, 0.03], [0.022, 0.06], [0.03, 0.2], [0.018, 0.3], [0.028, 0.42]], "gilt", (0, y, high), 10))
        for k in range(5):
            a = 2 * math.pi * k / 5 + 0.3
            r = 0.17
            px, py = r * math.cos(a), y + r * math.sin(a)
            out.append({"tube": {"path": [[0, y, high + 0.24], [round(px * 0.6, 3), round(y + (py - y) * 0.6, 3), high + 0.2], [round(px, 3), round(py, 3), high + 0.33]], "radius": 0.009}, "slot": "gilt", "segments": 6, "bevel": False})
            h = rng.uniform(0.03, 0.13)
            out += [lathe([[0.026, 0], [0.03, 0.014], [0.01, 0.018]], "gilt", (round(px, 3), round(py, 3), high + 0.33), 8),
                    lathe([[0.013, 0], [0.013, h], [0.004, h + 0.004]], "wax", (round(px, 3), round(py, 3), high + 0.342), 7)]
    return out


def chair(far: bool) -> list:
    """Faces -Y. High in the back, gilt, white once."""
    legs = [box([sx * 0.2 - 0.024, sy * 0.19 - 0.024, 0], [sx * 0.2 + 0.024, sy * 0.19 + 0.024, 0.44], "gilt") for sx in (-1, 1) for sy in (-1, 1)]
    out = [*legs, box([-0.258, -0.24, 0.4], [0.258, 0.236, 0.455], "gilt"), box([-0.225, -0.225, 0.45], [0.225, 0.19, 0.53], "cloth")]
    out += [{"group": [box([-0.25, 0, 0], [-0.2, 0.05, 0.92], "gilt"), box([0.2, 0, 0], [0.25, 0.05, 0.92], "gilt"), box([-0.205, -0.012, 0.1], [0.205, 0.062, 0.85], "cloth"),
                       upright([[-0.256, 0.84], [0.256, 0.84], [0.256, 0.93], [0.12, 1.0], [0, 1.06], [-0.12, 1.0], [-0.256, 0.93]], 0.057, -0.004, "gilt")], "rotate": [-5, 0, 0], "at": [0, 0.19, 0.44]}]
    return out


def lamp(far: bool) -> list:
    """A lamp post by the door. The lantern's glass is whole on three sides."""
    s = 7 if far else 14
    out = [box([-0.26, -0.26, 0], [0.26, 0.26, 0.5], "marble"), box([-0.3, -0.3, 0.5], [0.3, 0.3, 0.58], "marble"),
           lathe([[0.17, 0.58], [0.19, 0.64], [0.09, 0.74], [0.06, 0.9], [0.085, 1.0], [0.045, 1.12], [0.04, 1.9], [0.07, 1.96], [0.04, 2.04], [0.1, 2.14]], "bronze", (0, 0, 0), s),
           lathe([[0.17, 2.14], [0.19, 2.17], [0.1, 2.19]], "gilt", (0, 0, 0), 6),
           lathe([[0.21, 2.6], [0.22, 2.63], [0.1, 2.76], [0.03, 2.82], [0.045, 2.87], [0.005, 2.93]], "gilt", (0, 0, 0), 6)]
    for i in range(6):
        a = math.pi / 3 * i
        x, y = math.cos(a), math.sin(a)
        out.append({"tube": {"path": [[round(0.155 * x, 3), round(0.155 * y, 3), 2.17], [round(0.195 * x, 3), round(0.195 * y, 3), 2.61]], "radius": 0.011}, "slot": "bronze", "segments": 5, "bevel": False})
    return out + [lathe([[0.03, 2.19], [0.028, 2.36], [0.006, 2.4]], "wax", (0, 0, 0), 7)]


def look(colour, rough=0.6, metallic=0.0, *layers):
    return {"base_color": [*colour, 1], "roughness": rough, "metallic": metallic, **({"pattern": {"layers": list(layers)}} if layers else {})}


GRIME = [{"mottle": {"color": [0.3, 0.29, 0.22], "scale": 3.2, "coverage": 0.34, "contrast": 3.0, "stretch": [1, 1, 5], "amount": 0.55, "seed": 5}},
         {"mottle": {"color": [0.42, 0.36, 0.2], "scale": 9, "coverage": 0.16, "contrast": 6, "amount": 0.7, "seed": 12, "relief": 0.002}},
         {"gradient": {"color": [0.2, 0.21, 0.13], "axis": "z", "from": 0.0, "to": 0.9, "breakup": 0.9, "amount": 0.55}}]
MATERIALS = {
    "marble": look([0.72, 0.7, 0.66], 0.55, 0.0,
                   {"cells": {"color": [0.36, 0.36, 0.37], "size": 0.75, "width": 0.02, "fill": 0.0, "amount": 0.6, "relief": -0.002}},
                   {"mottle": {"color": [0.5, 0.49, 0.47], "scale": 1.7, "coverage": 0.5, "contrast": 1.6, "amount": 0.6, "seed": 2}}, *GRIME,
                   {"edges": {"color": [0.84, 0.82, 0.78], "radius": 0.02, "breakup": 0.6}}),
    "black": look([0.035, 0.036, 0.042], 0.4, 0.0,
                  {"cells": {"color": [0.42, 0.42, 0.42], "size": 0.42, "width": 0.012, "fill": 0.0, "amount": 0.55}},
                  {"mottle": {"color": [0.16, 0.15, 0.12], "scale": 5, "coverage": 0.4, "contrast": 2.4, "amount": 0.7, "seed": 7}},
                  {"edges": {"color": [0.3, 0.3, 0.3], "radius": 0.015, "breakup": 0.6}}),
    "core": look([0.44, 0.41, 0.34], 0.95, 0.0,
                 {"mottle": {"color": [0.22, 0.2, 0.15], "scale": 7, "coverage": 0.5, "contrast": 2, "amount": 0.75, "relief": -0.008}},
                 {"mottle": {"color": [0.64, 0.61, 0.54], "scale": 13, "coverage": 0.35, "contrast": 4, "amount": 0.7, "seed": 4, "relief": 0.004}}),
    "gilt": look([0.62, 0.4, 0.13], 0.42, 0.75,
                 {"mottle": {"color": [0.34, 0.27, 0.17], "scale": 11, "coverage": 0.42, "contrast": 3.5, "amount": 0.75}}),
    "bronze": look([0.16, 0.115, 0.06], 0.55, 0.5,
                   {"mottle": {"color": [0.13, 0.22, 0.17], "scale": 6, "coverage": 0.42, "contrast": 3, "stretch": [1, 1, 4], "amount": 0.75}},
                   {"edges": {"color": [0.42, 0.3, 0.14], "radius": 0.012, "breakup": 0.5}}),
    "cloth": look([0.6, 0.56, 0.47], 0.95, 0.0,
                  {"mottle": {"color": [0.36, 0.3, 0.2], "scale": 4, "coverage": 0.42, "contrast": 2, "stretch": [1, 1, 3], "amount": 0.65}},
                  {"gradient": {"color": [0.25, 0.22, 0.14], "axis": "z", "from": 0.3, "to": 0.62, "breakup": 0.8, "amount": 0.7}},
                  {"cavities": {"color": [0.22, 0.19, 0.13], "radius": 0.05, "amount": 0.8}}),
    "china": look([0.74, 0.72, 0.68], 0.3, 0.0, {"mottle": {"color": [0.34, 0.29, 0.2], "scale": 16, "coverage": 0.38, "contrast": 2.5, "amount": 0.7}}),
    "wood": look([0.24, 0.16, 0.09], 0.85, 0.0, {"grain": {"color": [0.11, 0.07, 0.04], "spacing": 0.03, "axis": "x", "warp": 0.4, "sharpness": 2, "amount": 0.8}}),
    "wax": look([0.66, 0.58, 0.42], 0.6),
}
# What to write: the maker, how fine the maps are, the most triangles near and far, whether it stands on its lowest point.
PARTS = {
    "prop_half_house_window": (window, 170, 5000, 1500), "prop_half_house_door": (door, 170, 6000, 1500), "prop_half_house_arch": (arched, 170, 6500, 1500),
    "prop_half_house_floor_west": (lambda far: floor(False, far), 130, 9000, 3000), "prop_half_house_floor_east": (lambda far: floor(True, far), 130, 9000, 3000),
    "prop_half_house_stair": (stair, 170, 9000, 2500), "prop_guest_table": (table, 260, 12000, 1500), "prop_guest_chair": (chair, 400, 1500, 700), "prop_guest_lamp": (lamp, 300, 2500, 1000)}


def used(*lists) -> dict:
    said = json.dumps(lists)
    return {k: v for k, v in MATERIALS.items() if f'"slot": "{k}"' in said}


def main() -> None:
    for name, (make, fine, most, few) in PARTS.items():
        near, far = make(False), make(True)
        for slot in used(near):  # a level has to use every material: the first piece of each that it left out
            if slot not in used(far):
                far.append(next(p for p in near if list(used(p)) == [slot]))
        spec = {"spec_version": 1, "id": name, "generator": "prop.assembly", "params": {"settle": False, "bevel": 0.01, "pieces": near}, "materials": used(near, far),
                "textures": {"texels_per_metre": fine, "max_size": 1024},
                "qa": {"max_triangles": most, "require_uvs": True, "require_manifold": True, "require_origin_at_base": False, "max_dimension_m": 9.0},
                "lods": [{"max_triangles": few, "params": {"bevel": 0, "detail": 0.5, "pieces": far}}]}
        (SPECS / f"{name}.json").write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8")
        print(name, len(near), len(far))


if __name__ == "__main__":
    main()
