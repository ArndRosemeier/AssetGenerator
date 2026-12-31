"""What lies in Duskhollow Fen, written out as prop.assembly specs.

    python tools/props/fen.py        # writes assets/specs/prop_fen_*.json

- `prop_fen_ferry_hull` and `_deck`: a flat river ferry that sank at its landing, 8.4 m long. Two parts made in
  one place: set them down with the same place, heading and tilt. The bow with its ramp is at -Y.
- `prop_fen_jetty`: the rotten landing, 7 m, its far end (-Y) lower and half gone.
- `prop_fen_bell_post`: the ferryman's bell.
- `prop_fen_table_head` and `_foot`: a banquet table for twenty, in two halves of 4.4 m that meet at y = 0, where it
  broke (the head runs to -Y, the foot sinks), laid with pewter and burnt-down candles.
- `prop_fen_chair`: one of its high-backed chairs.
- `prop_fen_canopy`: four leaning poles and what is left of the cloth over the head of the table.

Metres, Z up, front -Y, feet at the origin. Concepts: Solvane, calibration/fen_sights.
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from war import ROOT, mottle, r3


def box(size: list, at: list, slot: str, rotate: list | None = None) -> dict:
    piece = {"box": {"size": r3(size)}, "at": r3(at), "slot": slot}
    if rotate:
        piece["rotate"] = r3(rotate)
    return piece


def rod(a: list, b: list, radius: float, slot: str, thin: float | None = None) -> dict:
    return {"cylinder": {"a": r3(a), "b": r3(b), "radius": radius, "radius_b": thin or radius}, "slot": slot, "segments": 9}


def rope(points: list, radius: float = 0.022) -> dict:
    return {"tube": {"path": [r3(p) for p in points], "radius": radius}, "slot": "rope", "segments": 6}


def sag(a: list, b: list, down: float, n: int = 6) -> list:
    return [[a[k] + (b[k] - a[k]) * i / n - (down * 4 * (i / n) * (1 - i / n) if k == 2 else 0) for k in range(3)] for i in range(n + 1)]


def splinter(rng: random.Random, length: float, wide: float, thick: float, at: list, slot: str, turn: list) -> dict:
    """A plank along X that broke off at its +X end, in a jagged line."""
    ends = [[length / 2 + rng.uniform(-0.16, 0.05), -wide / 2 + wide * i / 4] for i in range(5)]
    outline = [[-length / 2, -wide / 2], *ends, [-length / 2, wide / 2]]
    return {"extrude": {"outline": [[round(x, 4), round(y, 4)] for x, y in outline], "height": thick}, "at": r3(at), "rotate": r3(turn), "slot": slot}


LONG, BEAM = 8.4, 3.3


def beam_at(y: float) -> float:
    """Half her breadth: she narrows a little to both ramps."""
    t = abs(y) / (LONG / 2)
    return BEAM / 2 * (1 - 0.16 * t**2.5)


def floor_at(y: float) -> float:
    """Her bottom sweeps up to both ends."""
    t = abs(y) / (LONG / 2)
    return 0.62 * max(0.0, t - 0.45) ** 1.6 / 0.55**1.6


def ferry_hull() -> list:
    rng = random.Random(11)
    out = []
    stations = [-LONG / 2 + LONG * i / 10 for i in range(11)]
    for side in (-1, 1):
        for row in range(4):
            for a, b in zip(stations, stations[1:]):
                gone = side > 0 and row == 3 and -0.6 < (a + b) / 2 < 2.2 or rng.random() < 0.05
                if gone:
                    continue
                low = [floor_at(y) + (0.98 - floor_at(y)) * row / 4 for y in (a, b)]
                tall = (0.98 - floor_at((a + b) / 2)) / 4 + 0.03
                xs = [side * (beam_at(y) + 0.03 * (row % 2) + 0.05 * row / 4 + 0.009 * (stations.index(a) % 2)) for y in (a, b)]
                along = math.hypot(b - a, xs[1] - xs[0]) - 0.008
                yaw = -math.degrees(math.atan2(xs[1] - xs[0], b - a)) + rng.uniform(-0.8, 0.8)
                pitch = math.degrees(math.atan2(low[1] - low[0], b - a))
                out.append(box([0.055, along, tall], [sum(xs) / 2, (a + b) / 2, sum(low) / 2 + tall / 2], "hull", [pitch, 0, yaw]))
        # Her ribs stick out above the rail where that is gone.
        for y in stations[1:-1]:
            top = 1.12 + rng.uniform(-0.05, 0.1) + (0.18 if side > 0 and -0.6 < y < 2.2 else 0)
            out.append(box([0.11, 0.13, top - floor_at(y)], [side * (beam_at(y) - 0.055), y + rng.uniform(-0.04, 0.04), (top + floor_at(y)) / 2], "hull", [0, side * rng.uniform(1, 5), rng.uniform(-6, 6)]))
        out.append(box([0.16, LONG * 0.5, 0.08], [side * (beam_at(-2) + 0.02), -2.05, 1.03], "hull", [0.6, 0, -side * 1.4]))
    for a, b in zip(stations, stations[1:]):
        for k in range(4):
            x = (k - 1.5) * BEAM * 0.235
            pitch = math.degrees(math.atan2(floor_at(b) - floor_at(a), b - a))
            out.append(box([BEAM * 0.228, math.hypot(b - a, floor_at(b) - floor_at(a)) - 0.008, 0.06], [x, (a + b) / 2, (floor_at(a) + floor_at(b)) / 2 + 0.03 + 0.012 * (stations.index(a) % 2) + 0.004 * k], "hull", [pitch, 0, 0]))
    for y in (-LONG / 2, LONG / 2):
        out.append(box([BEAM * 0.86, 0.16, 0.42], [0, y * 0.985, 0.82], "hull", [0, 0, rng.uniform(-1, 1)]))
    return out


def ferry_deck() -> list:
    rng = random.Random(23)
    out = []
    for i in range(33):
        y = -3.95 + 7.9 * i / 32
        wide = 2 * beam_at(y) - 0.16
        if i in (13, 14, 21, 22, 23, 29) or rng.random() < 0.06:
            continue
        turn = [rng.uniform(-3, 3), rng.uniform(-1.5, 1.5), rng.uniform(-2.2, 2.2)]
        if i in (12, 15, 20, 24, 28) or rng.random() < 0.14:
            part = wide * rng.uniform(0.35, 0.7)
            side = rng.choice([-1, 1])
            out.append(splinter(rng, part, 0.215, 0.05, [-side * (wide - part) / 2, y, 0.93], "deck", [turn[0], turn[1] + rng.uniform(0, 5), turn[2] + (0 if side > 0 else 180)]))
        else:
            out.append(box([wide, 0.215 + rng.uniform(-0.02, 0.015), 0.05], [rng.uniform(-0.05, 0.05), y, 0.95 + rng.uniform(-0.012, 0.012)], "deck", turn))
    for y in (-3, -1.1, 0.9, 2.9):
        out.append(box([BEAM * 0.9, 0.14, 0.16], [0, y, 0.84], "deck", [0, rng.uniform(-2, 2), rng.uniform(-2, 2)]))
    # The ramp at the bow, half lowered, and its battens.
    for k in range(9):
        x = (k - 4) * 0.3
        long = 1.7 - (0.75 if k in (6, 7) else rng.uniform(0, 0.18))
        up = math.radians(33)
        out.append(box([0.285, long, 0.055], [x, -LONG / 2 - math.cos(up) * long / 2, 0.98 + math.sin(up) * long / 2], "deck", [-33 + rng.uniform(-2.5, 2.5), rng.uniform(-3, 3), rng.uniform(-1, 1)]))
    for far in (0.35, 1.05):
        up = math.radians(33)
        out.append(box([2.6 if far < 0.5 else 1.9, 0.1, 0.06], [0 if far < 0.5 else -0.35, -LONG / 2 - math.cos(up) * far, 1.04 + math.sin(up) * far], "deck", [-33, 0, rng.uniform(-2, 2)]))
    # Posts of the rail, a rope that still hangs between them, and the pole for the towline.
    posts = [[-1.42, y, 0.9 + rng.uniform(0.75, 0.95)] for y in (-3.2, -1.5, 0.3, 2.1)]
    for x, y, top in posts:
        out.append(rod([x, y, 0.75], [x - rng.uniform(0, 0.16), y + rng.uniform(-0.1, 0.1), top], 0.055, "deck", 0.045))
    for a, b in zip(posts[:3], posts[1:]):
        out.append(rope(sag([a[0] - 0.06, a[1], a[2] - 0.1], [b[0] - 0.06, b[1], b[2] - 0.1], 0.32)))
    out.append(rod([1.42, -2.2, 0.75], [1.36, -2.25, 1.62], 0.05, "deck", 0.04))
    out.append(rod([0.35, 1.5, 0.3], [-0.5, 2.5, 4.9], 0.085, "deck", 0.045))
    out.append(rope([[-0.5, 2.5, 4.75], [-0.52, 2.35, 3.9], [-0.42, 2.2, 3.1], [-0.55, 2.25, 2.4]], 0.018))
    out.append(rope(sag([-0.48, 2.48, 4.6], [-1.4, -1.5, 1.5], 0.35, 9), 0.018))
    out.append({"torus": {"centre": [0.8, -2.6, 1.02], "radius": 0.2, "thickness": 0.026, "axis": "z"}, "slot": "rope", "segments": 14})
    out.append({"torus": {"centre": [0.83, -2.57, 1.06], "radius": 0.16, "thickness": 0.026, "axis": "z"}, "slot": "rope", "segments": 14})
    return out


def jetty() -> list:
    rng = random.Random(5)
    out = []
    pairs = [2.9, 1.3, -0.4, -2.0, -3.5]
    high = [0.95, 0.93, 0.86, 0.7, 0.42]
    tops = {}
    for y, h in zip(pairs, high):
        for side in (-1, 1):
            top = h + (rng.uniform(0.5, 0.95) if rng.random() < 0.7 else rng.uniform(0.02, 0.2))
            lean = [side * rng.uniform(0.02, 0.2), rng.uniform(-0.18, 0.12)]
            out.append(rod([side * 0.92, y, -2.2], [side * 0.92 + lean[0], y + lean[1], top], 0.115, "pile", 0.085))
            tops[side, y] = [side * 0.92 + lean[0], y + lean[1], top]
        out.append(box([2.15, 0.15, 0.16], [0, y, h - 0.13], "deck", [0, rng.uniform(-3, 3) - (4 if h < 0.5 else 0), rng.uniform(-3, 3)]))
    for x in (-0.6, 0.62):
        for (a, b), (ha, hb) in zip(zip(pairs, pairs[1:]), zip(high, high[1:])):
            out.append(box([0.13, a - b + 0.25, 0.12], [x, (a + b) / 2, (ha + hb) / 2 - 0.02], "deck", [math.degrees(math.atan2(ha - hb, a - b)), 0, rng.uniform(-1.5, 1.5)]))
    i, y = 0, 3.3
    while y > -3.75:
        h = next((hb + (ha - hb) * (y - b) / (a - b) for (a, b), (ha, hb) in zip(zip(pairs, pairs[1:]), zip(high, high[1:])) if b <= y <= a), high[0] if y > 0 else high[-1])
        slope = 0 if y > 0 else 7 if y > -2 else 11
        turn = [slope + rng.uniform(-3, 3), rng.uniform(-3, 3), rng.uniform(-4, 4)]
        if i not in (9, 15, 16, 20, 23, 24, 27):
            if i in (8, 14, 19, 22, 26) or rng.random() < 0.12:
                part = rng.uniform(0.9, 1.4)
                side = rng.choice([-1, 1])
                out.append(splinter(rng, part, 0.2, 0.055, [-side * (1.95 - part) / 2, y, h + 0.05], "deck", [*turn[:2], turn[2] + (0 if side > 0 else 180)]))
            else:
                out.append(box([1.95 + rng.uniform(-0.12, 0.16), 0.2, 0.055], [rng.uniform(-0.07, 0.07), y, h + 0.075], "deck", turn))
        i, y = i + 1, y - 0.235
    # The mooring rope, wound round the first post and hanging to the next ones.
    first = tops[-1, 2.9]
    for k in range(4):
        out.append({"torus": {"centre": r3([first[0] - 0.01 * k, first[1], first[2] - 0.2 - 0.05 * k]), "radius": 0.112, "thickness": 0.024, "axis": "z"}, "slot": "rope", "segments": 12})
    out.append(rope(sag([first[0], first[1] - 0.1, first[2] - 0.25], [tops[-1, 1.3][0], tops[-1, 1.3][1], min(tops[-1, 1.3][2] - 0.05, 1.2)], 0.3)))
    out.append(rope(sag([tops[-1, 1.3][0] - 0.1, tops[-1, 1.3][1], min(tops[-1, 1.3][2] - 0.05, 1.2)], [-1.25, -0.9, -0.1], 0.1)))
    return out


def bell_post() -> list:
    out = [rod([0, 0, -0.7], [0.18, 0.05, 3.7], 0.1, "pile", 0.07), rod([0.12, 0.03, 3.25], [0.9, 0.0, 3.5], 0.05, "deck", 0.045),
           rod([0.1, 0.03, 2.6], [0.62, 0.01, 3.36], 0.035, "deck")]
    bell = [[0.0, 0.36], [0.05, 0.36], [0.085, 0.34], [0.11, 0.28], [0.125, 0.16], [0.15, 0.07], [0.195, 0.0], [0.18, -0.005], [0.135, 0.06], [0.11, 0.15], [0.095, 0.27], [0.0, 0.31]]
    out += [{"lathe": {"profile": bell}, "at": [0.8, 0.0, 2.96], "rotate": [6, -9, 0], "slot": "bronze", "segments": 18},
            {"torus": {"centre": [0.79, 0.0, 3.37], "radius": 0.045, "thickness": 0.012, "axis": "y"}, "slot": "iron"},
            {"sphere": {"centre": [0.8, 0.01, 2.93], "radius": 0.035}, "slot": "iron", "segments": 8},
            rope([[0.8, 0.01, 2.92], [0.82, 0.02, 2.5], [0.76, 0.0, 2.0], [0.84, 0.03, 1.55]], 0.013)]
    out += [{"torus": {"centre": [0.13, 0.03, z], "radius": 0.085, "thickness": 0.016, "axis": "z"}, "slot": "iron", "segments": 12} for z in (3.18, 2.62)]
    # The stones that hold it.
    rng = random.Random(3)
    for k in range(7):
        a = k * 0.9 + rng.uniform(-0.2, 0.2)
        s = rng.uniform(0.2, 0.36)
        out.append(box([s * 1.3, s, s * 0.8], [0.3 * math.cos(a), 0.3 * math.sin(a), 0.06], "stone", [rng.uniform(-20, 20), rng.uniform(-20, 20), rng.uniform(0, 90)]))
    return out


PLATE = [[0.0, 0.004], [0.085, 0.004], [0.1, 0.014], [0.15, 0.022], [0.152, 0.028], [0.1, 0.021], [0.083, 0.012], [0.0, 0.012]]
CUP = [[0.0, 0.0], [0.045, 0.0], [0.047, 0.008], [0.014, 0.022], [0.012, 0.075], [0.03, 0.095], [0.046, 0.125], [0.05, 0.18], [0.045, 0.18], [0.04, 0.13], [0.024, 0.105], [0.0, 0.102]]


def candle(at: list, tall: float) -> list:
    return [rod(at, [at[0], at[1], at[2] + tall], 0.021, "wax", 0.018), {"sphere": {"centre": r3([at[0] + 0.012, at[1], at[2] + 0.02]), "radius": 0.026}, "slot": "wax", "segments": 7}]


def candelabrum(at: list, turn: float, rng: random.Random) -> list:
    foot = [[0.0, 0.0], [0.095, 0.0], [0.1, 0.015], [0.05, 0.04], [0.02, 0.06], [0.028, 0.12], [0.016, 0.16], [0.02, 0.27], [0.03, 0.3], [0.0, 0.31]]
    cup = [[0.0, 0.0], [0.016, 0.0], [0.04, 0.022], [0.042, 0.032], [0.0, 0.034]]
    out = [{"lathe": {"profile": foot}, "slot": "silver", "segments": 12}]
    for side in (-1, 0, 1):
        top = [side * 0.19, 0, 0.36 if side else 0.42]
        if side:
            out.append({"tube": {"path": [[0, 0, 0.26], [side * 0.08, 0, 0.2], [side * 0.17, 0, 0.25], top], "radius": 0.011}, "slot": "silver", "segments": 6})
        else:
            out.append(rod([0, 0, 0.29], top, 0.012, "silver"))
        out.append({"lathe": {"profile": cup}, "at": top, "slot": "silver", "segments": 10})
        out += candle([top[0], 0, top[2] + 0.03], rng.uniform(0.04, 0.17))
    return [{"group": out, "at": r3(at), "rotate": [rng.uniform(-3, 3), rng.uniform(-3, 3), turn]}]


def table(head: bool) -> list:
    """Half of the table, from y = 0 to -Y for the head, to +Y for the foot."""
    rng = random.Random(41 if head else 42)
    way = -1 if head else 1
    out = []
    long, wide, top = 4.4, 1.3, 0.92
    for k in range(5):
        x = (k - 2) * wide / 5
        end = rng.uniform(-0.05, 0.03) - (0.5 if not head and k == 4 else 0)
        out.append(box([wide / 5 - 0.008, long + end, 0.085], [x, way * (long + end) / 2, top - 0.045 + rng.uniform(-0.006, 0.006)], "oak", [0, rng.uniform(-0.8, 0.8), rng.uniform(-0.15, 0.15)]))
    for side in (-1, 1):
        out.append(box([0.06, long - 0.5, 0.13], [side * (wide / 2 - 0.14), way * (long / 2 - 0.1), top - 0.15], "oak"))
    # Two carved trestles and the stretcher through them.
    leg = [[-0.42, 0], [0.42, 0], [0.42, 0.09], [0.3, 0.13], [0.2, 0.3], [0.24, 0.45], [0.36, 0.6], [0.45, 0.66], [0.45, 0.8], [-0.45, 0.8], [-0.45, 0.66], [-0.36, 0.6], [-0.24, 0.45], [-0.2, 0.3], [-0.3, 0.13], [-0.42, 0.09]]
    hole = [[0.09 * math.cos(a) * (1.0 if i % 2 else 0.6), 0.42 + 0.13 * math.sin(a) * (1.0 if i % 2 else 0.6)] for i, a in enumerate(math.tau * j / 8 for j in range(8))]
    for y in (0.75, 3.55):
        out.append({"extrude": {"outline": leg, "holes": [[[round(a, 4), round(b, 4)] for a, b in hole]], "height": 0.12}, "rotate": [90, 0, 0], "at": r3([0, way * y + 0.06, 0.03]), "slot": "oak"})
    out.append(box([0.09, 3.3, 0.13], [0, way * 2.15, 0.27], "oak"))
    on = top - 0.007
    seats = [0.55, 1.35, 2.15, 2.95, 3.75]
    for side in (-1, 1):
        for y in seats:
            if rng.random() < 0.16 or not head and side > 0 and y > 3:  # where its board broke off
                continue
            x = side * (0.43 + rng.uniform(-0.04, 0.04))
            yy = way * (y + rng.uniform(-0.1, 0.1))
            out.append({"lathe": {"profile": PLATE}, "at": r3([x, yy, on]), "rotate": [rng.uniform(-3, 3), rng.uniform(-3, 3), 0], "slot": "pewter", "segments": 14})
            at = [x - side * 0.19, yy + rng.uniform(0.08, 0.16), on]
            if rng.random() < 0.35:
                out.append({"lathe": {"profile": CUP}, "at": r3([at[0], at[1], on + 0.046]), "rotate": [90, 0, rng.uniform(0, 360)], "slot": "pewter", "segments": 10})
            else:
                out.append({"lathe": {"profile": CUP}, "at": r3(at), "slot": "pewter", "segments": 10})
            if rng.random() < 0.7:
                out.append(box([0.018, 0.2, 0.006], [x + side * 0.02, yy - 0.2, on + 0.006], "pewter", [0, 0, rng.uniform(-30, 30)]))
    for y in ((0.9, 2.5, 3.9) if head else (0.3, 1.8, 3.3)):
        out += candelabrum([rng.uniform(-0.06, 0.06), way * y, on], rng.uniform(60, 120), rng)
    # What was served: a platter with bones on it, and mould that ate the bread.
    dish = 1.7 if head else 2.5
    out.append({"lathe": {"profile": [[r * 1.9, z * 1.3] for r, z in PLATE]}, "at": r3([0.02, way * dish, on]), "scale": [0.8, 1.35, 1], "slot": "silver", "segments": 18})
    for k in range(7):
        a = rng.uniform(-0.6, 0.6)
        out.append(rod([rng.uniform(-0.1, 0.1), way * dish - 0.18 + 0.05 * k, on + 0.02], [0.16 * math.cos(a), way * dish - 0.18 + 0.05 * k + 0.1 * math.sin(a), on + 0.1 + rng.uniform(0, 0.03)], 0.012, "bone", 0.008))
    for y in (1.2, 3.2):
        for _ in range(3):
            out.append({"sphere": {"centre": [0, 0, 0], "radius": 0.07}, "scale": [rng.uniform(0.8, 1.3), 1.0, 0.5], "at": r3([rng.uniform(-0.2, 0.2), way * y + rng.uniform(-0.18, 0.18), on + 0.03]), "slot": "mould", "segments": 8})
    # A runner that rotted down over the end.
    rows = []
    for i in range(9):
        t = i / 8
        y, z = (long - 0.75 + t * 1.5, on + 0.008) if t < 0.5 else (long + 0.02 + 0.05 * math.sin(t * 9), on + 0.008 - (t - 0.5) * 1.25)
        rows.append([r3([(j / 6 - 0.5) * 0.52 * (1 + 0.06 * math.sin(3 * i + j)), way * y, z + 0.006 * math.sin(2.1 * i + 1.7 * j)]) for j in range(7)])
    if way > 0:
        rows = [row[::-1] for row in rows]
    out.append({"skin": {"rows": rows, "thickness": 0.008, "open": [[7, 1], [6, 4], [7, 4]]}, "slot": "cloth"})
    return out


def chair() -> list:
    out = []
    for x in (-0.25, 0.25):
        out.append({"extrude": {"outline": [[-0.035, 0], [0.035, 0], [0.035, 1.74], [0, 1.84], [-0.035, 1.74]], "height": 0.07}, "rotate": [90, 0, 0], "at": [x, 0.27, 0], "slot": "oak"})
        out.append(box([0.065, 0.065, 0.48], [x, -0.22, 0.24], "oak"))
        out.append({"sphere": {"centre": [x, 0.235, 1.87], "radius": 0.045}, "slot": "oak", "segments": 8})
        out.append(box([0.05, 0.44, 0.05], [x, 0.0, 0.2], "oak"))
        out.append(box([0.055, 0.5, 0.045], [x, 0.0, 0.72], "oak", [-3, 0, 0]))
        out.append(box([0.05, 0.05, 0.24], [x, -0.2, 0.6], "oak"))
    out += [box([0.56, 0.52, 0.055], [0, 0, 0.485], "oak"), box([0.5, 0.05, 0.06], [0, -0.22, 0.2], "oak"), box([0.46, 0.45, 0.05], [0, -0.01, 0.53], "cloth", [1, 1, 0])]
    # The back: three pointed arches cut through, under a gable.
    arches = []
    for k in range(3):
        x = (k - 1) * 0.14
        arches.append([[x - 0.045, 0.2], [x + 0.045, 0.2], [x + 0.045, 0.62], [x + 0.03, 0.7], [x, 0.77], [x - 0.03, 0.7], [x - 0.045, 0.62]])
    rose = [[0.06 * math.cos(math.tau * i / 10), 0.94 + 0.06 * math.sin(math.tau * i / 10)] for i in range(10)]
    back = [[-0.23, 0.06], [0.23, 0.06], [0.23, 1.0], [0.15, 1.08], [0.08, 1.1], [0, 1.24], [-0.08, 1.1], [-0.15, 1.08], [-0.23, 1.0]]
    out.append({"extrude": {"outline": back, "holes": [[[round(a, 4), round(b, 4)] for a, b in h] for h in [*arches, rose]], "height": 0.045}, "rotate": [90, 0, 0], "at": [0, 0.26, 0.52], "slot": "oak"})
    return [{"group": out, "at": [0, -0.01, 0]}]


def canopy() -> list:
    rng = random.Random(9)
    out = []
    feet = {(-1, -1): [-1.35, -1.5], (1, -1): [1.35, -1.55], (-1, 1): [-1.3, 1.5], (1, 1): [1.4, 1.45]}
    lean = {(-1, -1): [-0.12, -0.2, 3.5], (1, -1): [0.3, -0.1, 3.25], (-1, 1): [0.1, 0.12, 3.6], (1, 1): [0.32, 0.4, 2.95]}
    tops = {k: [feet[k][0] + lean[k][0], feet[k][1] + lean[k][1], lean[k][2]] for k in feet}
    for k, (x, y) in feet.items():
        dx, dy, h = lean[k]
        s = 1.1
        out.append(rod([x, y, -0.5], [x + dx * s, y + dy * s, h * s], 0.062, "pile", 0.042))
        out.append({"torus": {"centre": r3(tops[k]), "radius": 0.06, "thickness": 0.016, "axis": "z"}, "slot": "rope", "segments": 10})
    n, m = 23, 23

    def cloth(v: float, u: float) -> list:
        a, b, c, d = tops[-1, -1], tops[1, -1], tops[-1, 1], tops[1, 1]
        p = [(a[q] * (1 - u) + b[q] * u) * (1 - v) + (c[q] * (1 - u) + d[q] * u) * v for q in range(3)]
        hang = 0.62 * 16 * u * (1 - u) * v * (1 - v) + 0.2 * 4 * (u * (1 - u) + v * (1 - v)) * 0.5
        p[2] -= hang + 0.05 * math.sin(7 * u + 3 * v) * math.sin(5 * v + 1) - 0.02
        return r3(p)

    # Torn holes: the cloth's own squares, with their corners drawn onto a ragged outline.
    centre = [(6, 14, 2.4), (13, 7, 3.3), (15, 17, 1.7)]

    def edge(i: float, j: float, hole: tuple) -> float:
        """How far out (i, j) lies, 1 on the hole's outline."""
        a, b, r = hole
        x, y = i - a, (j - b) * 1.3 + 0.5 * (i - a)
        turn = math.atan2(y, x)
        return math.hypot(x, y) / (r * (1 + 0.2 * math.sin(3 * turn + a) + 0.1 * math.sin(7 * turn + b)))

    gone = [[i, j] for i in range(n - 1) for j in range(m - 1) if any(edge(i + 0.5, j + 0.5, h) < 1 for h in centre)]
    # Two open cells may not touch at a corner alone.
    cells = {tuple(c) for c in gone}
    changed = True
    while changed:
        changed = False
        for i, j in sorted(cells):
            for a, b in ((1, 1), (1, -1)):
                if (i + a, j + b) in cells and (i + a, j) not in cells and (i, j + b) not in cells:
                    cells.add((i + a, j))
                    changed = True
    rows = []
    for i in range(n):
        row = []
        for j in range(m):
            around = [(a, b) in cells for a in (i - 1, i) for b in (j - 1, j)]
            at = [float(i), float(j)]
            if any(around) and not all(around):
                a, b, r = hole = min(centre, key=lambda h: abs(edge(i, j, h) - 1))
                # (Not farther than half a square, or squares fold over each other.)
                k = 1 / max(edge(i, j, hole), 0.2)
                go = [(a - i) * (1 - k), (b - j) * (1 - k)]
                far = max(1.0, math.hypot(*go) / 0.48)
                at = [i + go[0] / far, j + go[1] / far]
            row.append(cloth(at[0] / (n - 1), at[1] / (m - 1)))
        rows.append(row)
    out.append({"skin": {"rows": rows, "thickness": 0.012, "open": sorted([list(c) for c in cells])}, "slot": "cloth"})
    # Strips that hang from its edges, narrower downwards.
    for side in range(4):
        for k in range(9):
            t = (k + 0.5) / 9
            i, j = [(0, round(t * (m - 1))), (n - 1, round(t * (m - 1))), (round(t * (n - 1)), 0), (round(t * (n - 1)), m - 1)][side]
            x, y, z = rows[i][j]
            long, wide = rng.uniform(0.25, 1.15), rng.uniform(0.1, 0.24)
            strip = []
            for s in range(6):
                f = s / 5
                w = wide * (1 - 0.65 * f) / 2
                sway = 0.05 * math.sin(4 * f + k)
                strip.append([r3([x + (e * w if side < 2 else sway), y + (sway if side < 2 else e * w), z + 0.01 - long * f]) for e in (-1, 0, 1)])
            out.append({"skin": {"rows": strip, "thickness": 0.01}, "slot": "cloth"})
    return out


def mat(base: list, rough: float, *layers: dict, metal: float = 0.0) -> dict:
    return {"base_color": [*base, 1.0], "roughness": rough, "metallic": metal, "pattern": {"layers": list(layers)}}


MOSS = [0.075, 0.115, 0.028]


def moss(amount: float, seed: int) -> dict:
    return {"facing": {"color": MOSS, "direction": [0, 0, 1], "angle": 48, "soft": 24, "breakup": 0.75, "scale": 2.4, "amount": amount, "seed": seed, "roughness": 0.96, "relief": 0.003}}


def wood(base: list, axis: str, seed: int, green: float) -> dict:
    """Old wet wood that runs along `axis`: dark grain, pale worn ridges, black rot, moss on what looks up."""
    dark = [c * 0.32 for c in base]
    pale = [min(1.0, c * 2.0 + 0.02) for c in base]
    stretch = {"x": [6, 1, 1], "y": [1, 6, 1], "z": [1, 1, 6]}[axis]
    return mat(base, 0.72,
               {"grain": {"color": dark, "axis": {"x": "y", "y": "x", "z": "x"}[axis], "spacing": 0.035, "warp": 1.5, "sharpness": 2.6, "amount": 0.8, "relief": -0.004, "seed": seed}},
               mottle(pale, 3.2, 0.34, seed + 1, amount=0.55, stretch=stretch),
               mottle([0.02, 0.017, 0.013], 1.7, 0.32, seed + 2, amount=0.75),
               {"edges": {"color": pale, "radius": 0.02, "breakup": 0.5, "amount": 0.5}},
               moss(green, seed + 3),
               {"cavities": {"color": [0.012, 0.01, 0.008], "radius": 0.05, "amount": 0.75}})


SLOTS = {
    "hull": wood([0.07, 0.052, 0.036], "y", 3, 0.5),
    "deck": wood([0.115, 0.09, 0.064], "x", 13, 0.45),
    "pile": wood([0.085, 0.066, 0.048], "z", 23, 0.6),
    "oak": wood([0.085, 0.056, 0.034], "z", 33, 0.2),
    "rope": mat([0.2, 0.16, 0.1], 0.95, {"grain": {"color": [0.07, 0.055, 0.035], "axis": "z", "spacing": 0.02, "warp": 0.7, "sharpness": 2.5, "amount": 0.7, "relief": -0.002}}, mottle(MOSS, 4.0, 0.36, 4, amount=0.6)),
    "iron": mat([0.07, 0.055, 0.046], 0.75, mottle([0.24, 0.09, 0.03], 9.0, 0.5, 6, amount=0.8), metal=0.5),
    "bronze": mat([0.2, 0.14, 0.06], 0.5, mottle([0.09, 0.19, 0.14], 7.0, 0.5, 8, amount=0.85), {"cavities": {"color": [0.05, 0.12, 0.09], "radius": 0.04, "amount": 0.7}}, {"edges": {"color": [0.42, 0.3, 0.13], "radius": 0.015, "amount": 0.5}}, metal=0.6),
    "stone": mat([0.14, 0.135, 0.12], 0.9, mottle([0.06, 0.058, 0.05], 6.0, 0.4, 2, amount=0.7), moss(0.8, 5)),
    "pewter": mat([0.24, 0.24, 0.23], 0.45, mottle([0.06, 0.07, 0.05], 9.0, 0.45, 7, amount=0.75), {"edges": {"color": [0.5, 0.5, 0.48], "radius": 0.01, "amount": 0.5}}, metal=0.6),
    "silver": mat([0.3, 0.29, 0.27], 0.4, mottle([0.045, 0.045, 0.04], 11.0, 0.5, 9, amount=0.8), {"edges": {"color": [0.7, 0.69, 0.65], "radius": 0.008, "amount": 0.6}}, metal=0.7),
    "wax": mat([0.62, 0.56, 0.42], 0.6, mottle([0.3, 0.25, 0.16], 14.0, 0.4, 3, amount=0.6)),
    "bone": mat([0.5, 0.44, 0.32], 0.8, mottle([0.2, 0.16, 0.09], 12.0, 0.45, 5, amount=0.7)),
    "mould": mat([0.13, 0.15, 0.1], 0.98, mottle([0.42, 0.45, 0.36], 16.0, 0.42, 6, amount=0.8), mottle([0.03, 0.04, 0.02], 9.0, 0.35, 8, amount=0.8)),
    "cloth": mat([0.085, 0.088, 0.078], 0.95, mottle([0.19, 0.19, 0.165], 2.6, 0.36, 2, amount=0.6), mottle([0.03, 0.03, 0.024], 1.6, 0.36, 7, amount=0.75), mottle([0.13, 0.035, 0.03], 1.1, 0.28, 12, amount=0.45),
                 {"grain": {"color": [0.03, 0.03, 0.025], "axis": "z", "spacing": 0.05, "warp": 1.0, "amount": 0.35}}, mottle(MOSS, 1.9, 0.26, 15, amount=0.6)),
}

# Its pieces, the most triangles it may have, its size, and whether it is its own foot.
# How the ferry lies on the bed: her stern deep, one side higher. Both parts alike, for a place cannot say it.
SUNK = [-5, 7, 0]


def lying(pieces: list, turn: list) -> list:
    return [{"group": pieces, "rotate": turn}]


PROPS = {
    "ferry_hull": (lambda: lying(ferry_hull(), SUNK), 6000, 9.5), "ferry_deck": (lambda: lying(ferry_deck(), SUNK), 6000, 10.5), "jetty": (jetty, 5000, 8.0), "bell_post": (bell_post, 2600, 5.0),
    "table_head": (lambda: table(True), 12000, 5.2), "table_foot": (lambda: lying(table(False), [-3.5, 2, 1]), 12000, 5.2), "chair": (chair, 1800, 2.2), "canopy": (canopy, 6000, 5.0),
}


def slots(pieces: list) -> set:
    found = set()
    for p in pieces:
        found |= {p["slot"]} if "slot" in p else slots(p["group"])
    return found


def main() -> None:
    for name, (make, most, size) in PROPS.items():
        pieces = make()
        spec = {
            "spec_version": 1, "id": f"prop_fen_{name}", "generator": "prop.assembly",
            "params": {"pieces": pieces, "sharp_angle": 40, "settle": False},
            "materials": {s: SLOTS[s] for s in sorted(slots(pieces))},
            "textures": {"texels_per_metre": 300, "max_size": 512},
            "qa": {"max_triangles": most, "require_uvs": True, "require_manifold": True, "require_origin_at_base": name == "chair", "max_dimension_m": size},
        }
        (ROOT / "assets/specs" / f"prop_fen_{name}.json").write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
