"""A founders' memorial for a town square: pieces of a ship's hull set on end in a block of rough stone.

    python tools/props/founders.py [parts of names] [--list]   # assets/specs/port_founders_*.json

Two assets that stand on one spot: `base` (three round steps, the hewn block with its polished band, what
people laid down) and `hull` (the three pieces of hull in their shoes). The band is left bare, for a game's
own lettering: it looks to -Y, its face BAND metres from the middle. They stand on z = 0.
"""

from __future__ import annotations

import math
import random

from hangar import MATS, asset, big, box, rod, run, worn
from market import mat, mottle

STEPS = [(6.0, 0.17), (5.2, 0.34), (4.4, 0.51)]
BLOCK, TOP = 3.45, 1.4
BAND = 3.56
#: Where each piece of hull stands (degrees about Z, 0 looks to -Y), its height, its half width in degrees.
SHELLS = [(8, 9.6, 36), (128, 8.0, 35), (-113, 6.9, 37)]

SCORCH = [0.022, 0.019, 0.017]
HULL = mat([0.135, 0.15, 0.09], 0.6,
           mottle([0.185, 0.195, 0.125], 1.3, 0.5, 0.6), mottle([0.09, 0.102, 0.06], 4, 0.4, 0.6, seed=3),
           {"mottle": {"color": [0.25, 0.245, 0.2], "scale": 16, "coverage": 0.12, "contrast": 9, "octaves": 5, "seed": 6, "amount": 0.7}},
           {"mottle": {"color": [0.12, 0.055, 0.026], "scale": 8, "coverage": 0.27, "contrast": 5, "octaves": 5, "stretch": [1, 1, 9], "seed": 8, "amount": 0.75, "roughness": 0.92}},
           {"mottle": {"color": [0.19, 0.08, 0.032], "scale": 30, "coverage": 0.13, "contrast": 8, "octaves": 4, "stretch": [1, 1, 3], "seed": 12, "amount": 0.8, "roughness": 0.95}},
           {"mottle": {"color": [0.04, 0.028, 0.019], "scale": 14, "coverage": 0.2, "contrast": 5, "octaves": 5, "stretch": [1, 1, 12], "seed": 9, "amount": 0.7}},
           {"gradient": {"color": SCORCH, "axis": "z", "from": 9.2, "to": 4.6, "breakup": 1.0, "amount": 0.95, "roughness": 0.85}},
           {"gradient": {"color": [0.055, 0.08, 0.024], "axis": "z", "from": 1.3, "to": 2.6, "breakup": 1.0, "amount": 0.7, "roughness": 0.95}},
           {"edges": {"color": [0.25, 0.22, 0.19], "radius": 0.014, "amount": 0.65, "breakup": 0.6}})  # fmt: skip
RIB = mat([0.1, 0.1, 0.075], 0.7, mottle([0.15, 0.068, 0.028], 3.5, 0.45, 0.85, roughness=0.92), mottle([0.045, 0.036, 0.028], 6, 0.4, 0.7, seed=4),
          {"gradient": {"color": SCORCH, "axis": "z", "from": 8.6, "to": 4.5, "breakup": 0.9, "amount": 0.85}})  # fmt: skip
SHOE = mat([0.075, 0.06, 0.05], 0.6, mottle([0.16, 0.07, 0.03], 7, 0.45, 0.8, roughness=0.92), {"edges": {"color": [0.24, 0.2, 0.17], "radius": 0.01, "amount": 0.6, "breakup": 0.5}})
BASALT = mat([0.042, 0.042, 0.043], 0.86, mottle([0.075, 0.073, 0.07], 3, 0.45, 0.6), mottle([0.018, 0.018, 0.019], 9, 0.4, 0.7, seed=3), mottle([0.12, 0.115, 0.1], 26, 0.12, 0.6, seed=7),
             {"gradient": {"color": [0.05, 0.068, 0.02], "axis": "z", "from": 0.5, "to": 0.95, "breakup": 0.95, "amount": 0.7}},
             {"edges": {"color": [0.15, 0.145, 0.135], "radius": 0.03, "amount": 0.55, "breakup": 0.6}})  # fmt: skip
POLISH = mat([0.012, 0.012, 0.013], 0.12, mottle([0.028, 0.028, 0.03], 30, 0.3, 0.6))
STONE = mat([0.43, 0.38, 0.29], 0.85, mottle([0.54, 0.49, 0.39], 1.6, 0.45, 0.6), mottle([0.33, 0.285, 0.21], 9, 0.35, 0.5, seed=3), mottle([0.3, 0.26, 0.19], 45, 0.25, 0.5, seed=5),
            {"mottle": {"color": [0.1, 0.115, 0.05], "scale": 2.2, "coverage": 0.1, "contrast": 4, "octaves": 5, "seed": 9, "amount": 0.55}},
            {"edges": {"color": [0.6, 0.55, 0.45], "radius": 0.014, "amount": 0.5, "breakup": 0.6}})  # fmt: skip
CLAY = mat([0.3, 0.13, 0.07], 0.85, mottle([0.42, 0.26, 0.17], 9, 0.35, 0.6))
WAX = mat([0.72, 0.64, 0.46], 0.5, mottle([0.55, 0.42, 0.25], 20, 0.3, 0.5))
PETAL = mat([0.85, 0.8, 0.64], 0.6, mottle([0.9, 0.6, 0.2], 40, 0.2, 0.5))
BLOOM = mat([0.72, 0.1, 0.06], 0.6, mottle([0.85, 0.3, 0.07], 30, 0.35, 0.6))
LEAF = mat([0.06, 0.17, 0.035], 0.5, mottle([0.11, 0.24, 0.05], 14, 0.4, 0.5))
MADE = MATS | {"hull": HULL, "rib": RIB, "shoe": SHOE, "basalt": BASALT, "polish": POLISH, "stone": STONE, "clay": CLAY, "wax": WAX, "petal": PETAL, "bloom": BLOOM, "leaf": LEAF}


def about(deg, r, z):
    a = math.radians(deg)
    return [round(r * math.sin(a), 4), round(-r * math.cos(a), 4), round(z, 4)]


def sector(a0, a1, r0, r1, z0, z1, slot, **more):
    """A stone cut to lie in a ring."""
    n = max(2, math.ceil((a1 - a0) / 7))
    line = [about(a0 + (a1 - a0) * i / n, r1, 0)[:2] for i in range(n + 1)] + [about(a1 - (a1 - a0) * i / n, r0, 0)[:2] for i in range(n + 1)]
    return {"extrude": {"outline": line, "height": round(z1 - z0, 4)}, "at": [0, 0, round(z0, 4)], "slot": slot, **more}


def out(z, high):
    """How far the hull stands from the middle at a height: a ship's bow, closing upwards."""
    t = max(0.0, min(1.0, (z - TOP) / high))
    return 2.55 * (1 - 0.62 * t**2.3)


def flower(x, y, z, r, slot, rng):
    p, turn = [], rng.uniform(0, 72)
    for k in range(5):
        a = math.radians(turn + 72 * k)
        p.append({"sphere": {"centre": [0, 0, 0], "radius": 1}, "scale": [r * 0.34, r * 0.56, r * 0.1], "rotate": [16, 0, turn + 72 * k], "at": [x - math.sin(a) * r * 0.5, y + math.cos(a) * r * 0.5, z], "slot": slot, "segments": 8, "bevel": False})
    return p


def bowl(x, y, z, r, slot, seed):
    rng = random.Random(seed)
    p = [{"lathe": {"profile": [[0, 0], [r * 0.5, 0], [r * 0.9, r * 0.3], [r, r * 0.55], [r * 0.93, r * 0.55], [r * 0.8, r * 0.3], [0, r * 0.28]]}, "at": [x, y, z], "slot": "clay", "segments": 24, "bevel": False}]
    for k in range(9):
        a, d = k * 2.4, r * 0.85 * math.sqrt((k + 0.4) / 9)
        p += flower(x + math.cos(a) * d, y + math.sin(a) * d, z + r * (0.62 - 0.12 * d / r) + rng.uniform(0, 0.015), 0.062 * rng.uniform(0.85, 1.15), slot, rng)
    for k in range(6):
        a = math.radians(60 * k + rng.uniform(0, 40))
        p.append({"sphere": {"centre": [0, 0, 0], "radius": 1}, "scale": [0.035, 0.11, 0.006], "rotate": [-14, 0, math.degrees(a) - 90], "at": [x + math.cos(a) * r * 1.02, y + math.sin(a) * r * 1.02, z + r * 0.56], "slot": "leaf", "segments": 8, "bevel": False})
    return p


def base():
    rng = random.Random(4)
    p = []
    for k, (r, top) in enumerate(STEPS):
        n, start = (26, 22, 18)[k], rng.uniform(0, 12)
        cuts = [start + 360 / n * (i + rng.uniform(-0.12, 0.12)) for i in range(n)]
        cuts.append(cuts[0] + 360)
        for a, b in zip(cuts, cuts[1:]):
            gap = math.degrees(0.006 / r)
            sink = rng.uniform(0, 0.007)
            p.append(sector(a + gap, b - gap, r - 1.0, r - rng.uniform(0, 0.012), top - 0.2, top - sink, "stone"))
    # The block: hewn in flat blows, no two alike, a little wider at its foot.
    step, rows = 3, 8
    n = 360 // step
    rough = [[rng.uniform(-0.055, 0.035) for _ in range(n)] for _ in range(rows + 1)]
    grid = []
    for i in range(rows + 1):
        z = STEPS[-1][1] - 0.02 + (TOP - STEPS[-1][1] + 0.02) * i / rows
        flare = 0.06 * (1 - i / rows) - (0.05 if i == rows else 0)
        row = []
        for j in range(n + 1):
            a = -180 + j * step
            row.append(about(a + (rng.uniform(-0.7, 0.7) if 0 < j < n else 0), BLOCK + flare + rough[i][j % n], z + (0 if i in (0, rows) else rng.uniform(-0.03, 0.03))))
        row[-1] = row[0][:]
        row[-1][0] -= 0.004
        grid.append(row)
    p.append({"skin": {"rows": grid, "thickness": 0.05}, "slot": "basalt", "bevel": False})
    p.append({"lathe": {"profile": [[0, TOP - 0.3], [BLOCK - 0.08, TOP - 0.3], [BLOCK - 0.03, TOP - 0.02], [BLOCK - 0.1, TOP], [0, TOP]]}, "slot": "basalt", "segments": 60, "bevel": False})
    p.append(sector(-31, 31, BLOCK - 0.3, BAND, 0.66, 1.24, "polish"))
    for k, (x, r, slot) in enumerate([(-1.75, 0.24, "petal"), (-0.7, 0.19, "bloom"), (1.55, 0.21, "petal")]):
        p += bowl(x, -math.sqrt(3.98**2 - x * x), STEPS[2][1], r, slot, k)
    for k, (a, h) in enumerate([(-34, 0.1), (-20, 0.05), (-3, 0.12), (1, 0.07), (5, 0.04), (15, 0.09), (31, 0.06)]):
        x, y, z = about(a, 4.0 + 0.1 * (k % 3), STEPS[2][1])
        p += [rod([x, y, z - 0.004], [x, y, z + 0.018], 0.05, "clay", 14), rod([x, y, z + 0.01], [x, y, z + h], 0.027, "wax", 12), rod([x, y, z + h - 0.004], [x + 0.003, y, z + h + 0.014], 0.003, "ink", 5)]
    far = [q for q in big(p, 0.05) if q["slot"] in ("stone", "basalt", "polish", "clay")]
    far += [rod(about(-25, 4.0, 0.52), about(-25, 4.0, 0.64), 0.16, s, 7) for s in ("petal",)] + [rod(about(-10, 4.0, 0.52), about(-10, 4.0, 0.62), 0.13, "bloom", 7), rod(about(23, 4.0, 0.52), about(23, 4.0, 0.58), 0.18, "leaf", 7), rod(about(3, 4.0, 0.5), about(3, 4.0, 0.62), 0.03, "wax", 6), rod(about(4, 4.0, 0.5), about(4, 4.0, 0.52), 0.02, "ink", 5)]
    s = asset("x", p, MADE, 13, 60000, 260, (far, 9000), 0.012, 2048, settle=False)
    s["id"] = "port_founders_base"
    return s


def shell(turn, high, half, seed, near=True):
    """One piece of hull: its skin torn at the top, straps and rivets outside, ribs, stringers and pipes inside."""
    rng = random.Random(seed)
    cols, rows = (30, 22) if near else (12, 9)
    wave = [rng.uniform(0, 6.3) for _ in range(3)]

    def tear(u):
        """How much of the height is left at a place across (-1 to 1)."""
        t = 0.84 + 0.1 * math.cos(u * 1.9 + wave[0] * 0.3) + 0.05 * math.sin(u * 7 + wave[1]) + 0.03 * math.sin(u * 17 + wave[2])
        return t - 0.34 * math.exp(-(((u - 0.62 * (1 if seed % 2 else -1)) / 0.24) ** 2))

    jag = [tear(-1 + 2 * j / cols) + (rng.uniform(-0.035, 0.035) if near else 0) for j in range(cols + 1)]

    def at(u, z, off=0.0):
        """A place on the hull, or `off` metres out from it, square to its skin."""
        lean = math.atan((out(z - 0.01, high) - out(z + 0.01, high)) / 0.02)
        return about(turn + half * u, out(z, high) + off * math.cos(lean), z + off * math.sin(lean))

    def strip(u0, u1, z0, z1, off, thick, slot, nu, nz=1):
        return {"skin": {"rows": [[at(u0 + (u1 - u0) * j / nu, z0 + (z1 - z0) * i / nz, off) for j in range(nu + 1)] for i in range(nz + 1)], "thickness": thick}, "slot": slot, "bevel": False}

    def left(u):
        return TOP + high * tear(u)

    foot = TOP - 0.05
    grid = []
    for i in range(rows + 1):
        row = []
        for j in range(cols + 1):
            u = -1 + 2 * j / cols
            top = TOP + high * jag[j]
            z = top if i == rows else top - 0.13 if i == rows - 1 else foot + (top - 0.3 - foot) * i / (rows - 2)
            # Near the tear the metal is bent out and in.
            bend = [0.36, 0.12][rows - i] * (math.sin(u * 9 + wave[1]) + 0.25) if near and i >= rows - 1 else 0
            row.append(at(u, z, bend))
        grid.append(row)
    p = [{"skin": {"rows": grid, "thickness": 0.05}, "slot": "hull", "bevel": False}]
    gap = 1.12
    levels = [TOP + 0.55 + gap * k for k in range(int(high / gap))]
    for z in levels:
        # A strap and a rib run where the skin still stands, in one or more stretches.
        n = 24 if near else 8
        ok = [left(-1 + 2 * j / n) > z + 0.3 for j in range(n + 1)]
        j = 0
        while j < n:
            if not (ok[j] and ok[j + 1]):
                j += 1
                continue
            e = j
            while e < n and ok[e + 1]:
                e += 1
            u0, u1 = -1 + 2 * j / n, -1 + 2 * e / n
            nu = max(1, e - j)
            # Each layer ends a little before the one it lies on.
            u0, u1 = u0 + 0.008, u1 - 0.008
            p.append(strip(u0, u1, z - 0.085, z + 0.085, 0.034, 0.022, "hull", nu))
            web = [[about(turn + half * (u0 + (u1 - u0) * i / nu), out(z, high) - d, z) for i in range(nu + 1)] for d in (0.02, 0.236)]
            p.append({"skin": {"rows": web, "thickness": 0.022}, "slot": "rib", "bevel": False})
            if near:
                p.append(strip(u0 + 0.008, u1 - 0.008, z - 0.06, z + 0.06, -0.24, 0.02, "rib", nu))
                for m in range(int((u1 - u0) * 11)):
                    u = u0 + (m + 0.5) / 11
                    for d in (-0.05, 0.05):
                        p.append(rod(at(u, z + d, 0.03), at(u, z + d, 0.058), 0.014, "hull", 6))
            j = e
    for k, u in enumerate((-0.97, -0.5, 0.0, 0.5, 0.97)):
        top = left(u) - 0.35
        nz = 14 if near else 5
        w = 0.055
        p.append(strip(u - w, u + w, foot, top, 0.046, 0.02, "hull", 1, nz))
        # Some stringers outlast the skin and stand bent above it.
        over = top + (rng.uniform(0.5, 1.1) if near else 0.3)
        web = [[at(u, foot + (over - foot) * i / nz, -d + (0.0 if foot + (over - foot) * i / nz < top else -0.25 * ((foot + (over - foot) * i / nz - top) ** 2))) for i in range(nz + 1)] for d in (0.03, 0.17)]
        p.append({"skin": {"rows": web, "thickness": 0.02}, "slot": "rib", "bevel": False})
        if near:
            z = foot + 0.3
            while z < top - 0.1:
                if min(abs(z - h) for h in levels) > 0.12:
                    p.append(rod(at(u, z, 0.04), at(u, z, 0.07), 0.014, "hull", 6))
                z += 0.17
    if near:
        for u, r in ((-0.72, 0.045), (-0.66, 0.03), (0.28, 0.055)):
            end = left(u) - rng.uniform(0.2, 1.2)
            path = [at(u + 0.02 * math.sin(z), z, -0.3) for z in [foot + (end - foot) * i / 9 for i in range(10)]]
            path.append(about(turn + half * (u + 0.1), out(end, high) - 0.62, end + 0.28))
            p.append({"tube": {"path": path, "radius": r}, "slot": "rib", "segments": 10, "bevel": False})
        # A hatch with its frame, and a torn hose out of the wall.
        z = TOP + 2.35
        p += [strip(-0.36, -0.14, z - 0.42, z + 0.42, 0.045, 0.03, "hull", 4, 3), strip(-0.33, -0.17, z - 0.35, z + 0.35, 0.066, 0.03, "hull", 4, 3)]
    for u in (-0.72, 0.72):
        a = turn + half * u
        r = out(TOP, high)
        turned = {"rotate": [0, 0, a], "slot": "shoe"}
        x, y, _ = about(a, r, 0)
        plate = {"box": {"lower": [-0.3, -0.52, 0], "upper": [0.3, 0.5, 0.05]}}
        p.append({**plate, **turned, "at": [x, y, TOP - 0.004]})
        for s in (-1, 1):
            p.append({"box": {"lower": [-0.27, -0.045, 0], "upper": [0.27, 0.045, 0.62]}, **turned, "at": [*about(a, r + s * 0.095, 0)[:2], TOP + 0.03]})
            for q in (-0.17, 0.17):
                # A gusset: a plate cut aslant, across the cheek.
                line = [[0, 0], [0.34, 0], [0.34, 0.06], [0.05, 0.52], [0, 0.52]]
                g = {"extrude": {"outline": line, "height": 0.035}, "rotate": [90, 0, 90], "at": [-0.0175, 0, 0], "slot": "shoe", "bevel": False}
                b = about(a, r + s * 0.13, 0)
                side = math.radians(a)
                p.append({"group": [g], "rotate": [0, 0, a + (180 if s > 0 else 0)], "at": [b[0] + math.cos(side) * q, b[1] + math.sin(side) * q, TOP + 0.04], "slot": "shoe"})
        if near:
            side = math.radians(a)
            for q in (-0.2, 0.0, 0.2):
                for z in (0.24, 0.48):
                    lo, hi = about(a, r - 0.17, TOP + z), about(a, r + 0.17, TOP + z)
                    off = [math.cos(side) * q, math.sin(side) * q, 0]
                    if q == 0.0:
                        p.append(rod([c + o for c, o in zip(lo, off)], [c + o for c, o in zip(hi, off)], 0.04, "steel", 6))
            for q in (-0.24, 0.24):
                for d in (-0.44, 0.42):
                    c = about(a, r + (-d), 0)
                    c = [c[0] + math.cos(side) * q, c[1] + math.sin(side) * q]
                    p.append(rod([*c, TOP + 0.03], [*c, TOP + 0.085], 0.032, "steel", 6))
        else:
            p.append(rod(about(a, r - 0.17, TOP + 0.3), about(a, r + 0.17, TOP + 0.3), 0.05, "steel", 5))
    return p


def hull():
    near = [q for k, s in enumerate(SHELLS) for q in shell(*s, k + 1)]
    far = [q for k, s in enumerate(SHELLS) for q in shell(*s, k + 1, False)]
    s = asset("x", near, MADE, 13, 70000, 240, (far, 7000), 0.006, 4096, settle=False)
    s["id"] = "port_founders_hull"
    return s


ALL = {"base": base, "hull": hull}

if __name__ == "__main__":
    run(ALL, "port_founders")
