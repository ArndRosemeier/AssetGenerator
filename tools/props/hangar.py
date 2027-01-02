"""The gear of a hangar and a landing field: writes their specs (self-made models, no sources).

    python tools/props/hangar.py [parts of names] [--list]   # assets/specs/hangar_*.json

Crates, cases, drums, freight containers, gas bottles, a workbench, racks, platforms, a hose cart and a
drive under repair. All are `prop.assembly`; their fronts look to -Y and they stand on z = 0. The freight
containers are pale, so that a game can tint them.
"""

from __future__ import annotations

import argparse
import json
import math
import random

from market import SPECS, board, cavities, light, mat, mottle


def worn(colour, rough=0.5, rust=0.16, size=1.0, metal=0.0, chips=0.7):
    """Painted steel that has been in use: faded, chipped at its edges, rust where the paint went."""
    return mat(
        colour, rough,
        mottle([c * 0.8 for c in colour], 1.7 / size, 0.45, 0.55),
        mottle([min(1, c * 1.12 + 0.015) for c in colour], 6 / size, 0.3, 0.35, seed=3),
        {"grain": {"color": [c * 0.55 + 0.02 for c in colour], "spacing": 0.11 * size, "axis": "z", "warp": 0.9, "sharpness": 6, "amount": 0.28}},
        mottle([0.15, 0.065, 0.028], 21 / size, rust * 0.09, 0.85, seed=4, roughness=0.92),
        {"edges": {"color": [0.3, 0.26, 0.22], "radius": 0.007 * size, "amount": chips, "breakup": 0.6}},
        metal=metal,
    )  # fmt: skip


OIL = mottle([0.018, 0.016, 0.014], 5, 0.3, 0.75, seed=11, roughness=0.3)
STEEL = mat([0.34, 0.34, 0.33], 0.42, mottle([0.2, 0.195, 0.185], 12, 0.45, 0.7, roughness=0.6), mottle([0.16, 0.08, 0.035], 18, 0.1, 0.7, seed=4, roughness=0.9), metal=1.0)
DARK = mat([0.045, 0.047, 0.048], 0.6, mottle([0.085, 0.085, 0.08], 9, 0.4, 0.6), {"edges": {"color": [0.24, 0.23, 0.21], "radius": 0.006, "amount": 0.6, "breakup": 0.6}}, metal=0.3)
RUBBER = mat([0.022, 0.022, 0.023], 0.85, mottle([0.06, 0.056, 0.05], 10, 0.4, 0.7))
YELLOW = worn([0.62, 0.36, 0.025])
ORANGE = worn([0.55, 0.15, 0.025])
GREEN = worn([0.055, 0.12, 0.062])
OLIVE = worn([0.115, 0.13, 0.065])
WHITE = worn([0.58, 0.56, 0.5], chips=0.6)
RED = worn([0.42, 0.018, 0.014], 0.34, rust=0.05)
LABEL = mat([0.66, 0.62, 0.52], 0.7, mottle([0.42, 0.36, 0.26], 20, 0.35, 0.6))
INK = mat([0.03, 0.032, 0.035], 0.7)


def box(lo, hi, slot, bevel=True, **more):
    return {"box": {"lower": [min(a, b) for a, b in zip(lo, hi)], "upper": [max(a, b) for a, b in zip(lo, hi)]}, "slot": slot, "bevel": bevel, **more}


def rod(a, b, r, slot, n=10, **more):
    return {"cylinder": {"a": list(a), "b": list(b), "radius": r}, "slot": slot, "segments": n, "bevel": False, **more}


def bolt(at, slot="steel", r=0.012, axis="y", high=0.008):
    a, b = list(at), list(at)
    a["xyz".index(axis)] += high * 0.8
    b["xyz".index(axis)] -= high
    return rod(a, b, r, slot, 6)


def label(x, y, z, w, h, seed=0):
    """A freight note: paper with printed lines and bars, no letters."""
    rng = random.Random(seed)
    out = [box([x - w / 2, y - 0.0025, z - h / 2], [x + w / 2, y + 0.004, z + h / 2], "label", False)]
    top = z + h * 0.4
    for k in range(4):
        out.append(box([x - w * 0.42, y - 0.0035, top - h * 0.06], [x - w * 0.42 + w * rng.uniform(0.3, 0.84), y, top], "ink", False))
        top -= h * 0.12
    s = x - w * 0.42
    while s < x + w * 0.38:
        b = w * rng.choice([0.012, 0.02, 0.035])
        out.append(box([s, y - 0.0035, z - h * 0.42], [s + b, y, z - h * 0.12], "ink", False))
        s += b + w * rng.choice([0.015, 0.025])
    return out


def asset(name, pieces, materials, size, most, rate=300, far=None, bevel=0.004, texture=1024, **params):
    used = {p["slot"] for p in flat(pieces)}
    lods = []
    if far is not None:
        lods.append({"max_triangles": far[1], "params": {"pieces": far[0], "bevel": 0, **params},
                     "textures": {"texels_per_metre": max(40, rate // 3), "max_size": texture // 2}})
    return {
        "spec_version": 1, "id": f"hangar_{name}", "generator": "prop.assembly",
        "params": {"pieces": pieces, "bevel": bevel, **params},
        "materials": {s: materials[s] for s in sorted(used)},
        "textures": {"texels_per_metre": rate, "max_size": texture}, "lods": lods,
        "qa": {"max_triangles": most, "require_uvs": True, "require_manifold": True, "require_origin_at_base": False, "max_dimension_m": size},
    }  # fmt: skip


def flat(pieces):
    for p in pieces:
        if "group" in p:
            yield from flat(p["group"])
        else:
            yield p
            # (What a tool cuts takes the tool's material.)
            tools = p["boolean"]["tools"] if "boolean" in p else []
            yield from ({"slot": t["slot"]} for t in (tools if isinstance(tools, list) else [tools]) if "slot" in t)


def big(pieces, least):
    """Only the pieces that still show from afar."""
    out = []
    for p in pieces:
        if "box" in p and "lower" in p["box"]:
            s = sorted(b - a for a, b in zip(p["box"]["lower"], p["box"]["upper"]))
            if s[1] < least or p["slot"] == "ink":
                continue
        if "box" in p and "size" in p["box"] and sorted(p["box"]["size"])[1] < least:
            continue
        if "cylinder" in p and (p["cylinder"]["radius"] < least * 0.3 or math.dist(p["cylinder"]["a"], p["cylinder"]["b"]) < least * 0.5):
            continue
        out.append({**p, "bevel": False})
    out = light(out, 0.5)
    # (Every material of an asset has to be used at every level.)
    there = {p["slot"] for p in flat(out)}
    for p in flat(pieces):
        if p["slot"] not in there:
            there.add(p["slot"])
            out.append({**p, "bevel": False})
    return out


MATS = {"wood": board("x"), "plank": board("y"), "post": board("x"), "steel": STEEL, "dark": DARK, "rubber": RUBBER,
        "yellow": YELLOW, "orange": ORANGE, "green": GREEN, "olive": OLIVE, "white": WHITE, "red": RED, "label": LABEL, "ink": INK,
        "floor": mat([0.16, 0.16, 0.155], 0.6, {"grain": {"color": [0.07, 0.07, 0.068], "spacing": 0.05, "axis": "x", "warp": 0.0, "sharpness": 5, "amount": 0.7}}, mottle([0.1, 0.07, 0.045], 6, 0.3, 0.6), metal=0.7)}  # fmt: skip


def crate(seed, w, d, h, x=0.0, y=0.0, z=0.0):
    """A nailed crate of planks on two runners, battens and steel corners outside."""
    rng = random.Random(seed)
    out, t, b = [], 0.02, 0.075
    for s in (-1, 1):
        out.append(box([x + s * w * 0.34 - 0.045, y - d / 2, z], [x + s * w * 0.34 + 0.045, y + d / 2, z + b], "plank"))
    lo, hi = z + b, z + h
    out.append(box([x - w / 2 + 0.024, y - d / 2 + 0.024, lo], [x + w / 2 - 0.024, y + d / 2 - 0.024, hi - 0.02], "wood", False))
    rows = max(3, round((h - b) / 0.13))
    each = (hi - lo) / rows
    for k in range(rows):
        a = lo + k * each
        for s in (-1, 1):
            e = rng.uniform(0, 0.004)
            out.append(box([x - w / 2 - 0.003, y + s * (d / 2 - t) - s * 0.012, a + 0.003], [x + w / 2 + 0.003, y + s * (d / 2 - e), a + each - 0.004], "plank"))
            out.append(box([x + s * (w / 2 - t) - s * 0.012, y - d / 2 + t, a + 0.003], [x + s * (w / 2 - e), y + d / 2 - t, a + each - 0.004], "plank"))
    lids = max(3, round(d / 0.14))
    for k in range(lids):
        a = y - d / 2 + k * d / lids
        out.append(box([x - w / 2 - 0.01, a + 0.002, hi - 0.003], [x + w / 2 + 0.01, a + d / lids - 0.004, hi + t - rng.uniform(0, 0.003)], "plank"))
    for s in (-1, 1):
        for e in (-1, 1):  # battens on the long sides, at both ends
            a = x + e * (w / 2 - 0.05)
            out.append(box([a - 0.048, y + s * d / 2, lo], [a + 0.048, y + s * (d / 2 + 0.022), hi - 0.002], "post"))
            for zz in (lo + 0.06, hi - 0.06):
                out.append(bolt([a, y + s * (d / 2 + 0.022), zz], r=0.008, high=0.004 * -s if s > 0 else 0.004))
            out.append(box([x + e * (w / 2 + 0.002), y + s * (d / 2 - 0.07), hi - 0.075], [x + e * (w / 2 + 0.007), y + s * (d / 2 + 0.002), hi + t + 0.004], "steel", False))
        n = math.degrees(math.atan2(hi - lo - 0.1, w - 0.38))
        if s < 0:  # a brace across the front
            out.append({"box": {"size": [math.hypot(hi - lo - 0.08, w - 0.36), 0.02, 0.085]}, "rotate": [0, -n, 0], "at": [x, y - d / 2 - 0.0105, (lo + hi) / 2], "slot": "plank", "bevel": True})
    return out


def crate_big():
    p = crate(3, 1.25, 0.85, 0.9) + label(0.33, -0.452, 0.68, 0.16, 0.2, 2)
    return asset("crate_big", p, MATS, 2, 12000, 380, (big(p, 0.06), 2500))


def crate_small():
    p = crate(8, 0.8, 0.55, 0.52) + label(-0.2, -0.302, 0.36, 0.12, 0.15, 5)
    return asset("crate_small", p, MATS, 2, 12000, 480, (big(p, 0.06), 2500))


def case(w, d, h, z=0.0, slot="olive", x=0.0, y=0.0):
    """A lidded case of pressed steel: ribs, catches, drop handles, stacking feet."""
    c = h * 0.72
    out = [
        {"loft": {"sections": [[z + a, d / 2 - i, w / 2 - i] for a, i in ((0.02, 0.022), (0.035, 0.008), (0.05, 0.0), (c - 0.012, 0.0), (c - 0.008, -0.01), (c, -0.01))], "power": 9}, "at": [x, y, 0], "slot": slot, "segments": 40, "bevel": False},
        {"loft": {"sections": [[z + a, d / 2 - i, w / 2 - i] for a, i in ((c + 0.003, -0.01), (c + 0.014, -0.01), (c + 0.02, 0.0), (h - 0.03, 0.0), (h - 0.01, 0.01), (h, 0.03))], "power": 9}, "at": [x, y, 0], "slot": slot, "segments": 40, "bevel": False},
    ]
    for s in (-1, 1):
        for k in range(3):
            a = x + (k - 1) * w * 0.3
            out.append(box([a - 0.03, y + s * (d / 2 - 0.006), z + 0.07], [a + 0.03, y + s * (d / 2 + 0.009), z + c - 0.03], slot))
        for e in (-1, 1):
            out.append(box([x + s * w * 0.36 - 0.05, y + e * d * 0.33 - 0.04, z], [x + s * w * 0.36 + 0.05, y + e * d * 0.33 + 0.04, z + 0.03], "dark"))
        # Handles at both ends.
        e = x + s * (w / 2 + 0.006)
        out += [box([e - 0.01, y - 0.1, z + c * 0.62], [e + 0.006, y + 0.1, z + c * 0.86], "dark"),
                {"tube": {"path": [[e + s * 0.008, y - 0.07, z + c * 0.78], [e + s * 0.02, y - 0.07, z + c * 0.66], [e + s * 0.024, y, z + c * 0.62], [e + s * 0.02, y + 0.07, z + c * 0.66], [e + s * 0.008, y + 0.07, z + c * 0.78]], "radius": 0.007}, "slot": "steel", "segments": 7}]
    for s in (-1, 1):  # catches
        a = x + s * w * 0.3
        f = y - d / 2
        out += [box([a + 0.045 - 0.02, f - 0.016, z + c - 0.07], [a + 0.045 + 0.02, f, z + c + 0.05], "steel"),
                rod([a + 0.02, f - 0.018, z + c + 0.03], [a + 0.07, f - 0.018, z + c + 0.03], 0.006, "steel", 7)]
    return out


def case_big():
    p = case(1.15, 0.62, 0.6) + label(0.0, -0.3235, 0.5, 0.15, 0.1, 4)
    return asset("case_big", p, MATS, 2, 9000, 420, (big(p, 0.05), 2500))


def case_stack():
    p = case(0.95, 0.56, 0.42) + case(0.95, 0.56, 0.42, 0.42, "white") + case(0.62, 0.4, 0.3, 0.84, "orange", -0.12, 0.03)
    return asset("case_stack", p, MATS, 2, 16000, 360, (big(p, 0.05), 5000))


def pallet(w=1.2, d=0.8, slot="plank"):
    out = []
    for k in range(3):
        y = (k - 1) * (d / 2 - 0.05)
        out.append(box([-w / 2, y - 0.045, 0], [w / 2, y + 0.045, 0.02], slot))
        for x in (-w / 2 + 0.07, 0, w / 2 - 0.07):
            out.append(box([x - 0.06, y - 0.045, 0.02], [x + 0.06, y + 0.045, 0.1], "post"))
    for x in (-w / 2 + 0.06, 0, w / 2 - 0.06):
        out.append(box([x - 0.055, -d / 2, 0.1], [x + 0.055, d / 2, 0.118], "wood"))
    n = 7
    for k in range(n):
        y = -d / 2 + (k + 0.5) * d / n
        out.append(box([-w / 2, y - 0.045, 0.118], [w / 2, y + 0.045, 0.138], slot))
    return out


def drum(x, y, z, slot, r=0.29, h=0.88):
    prof = [[r * 0.9, 0.012], [r * 0.96, 0.0], [r * 1.02, 0.004], [r * 1.02, 0.016], [r, 0.024]]
    for m in (h * 0.34, h * 0.66):
        prof += [[r, m - 0.02], [r * 1.045, m - 0.006], [r * 1.045, m + 0.006], [r, m + 0.02]]
    prof += [[r, h - 0.024], [r * 1.02, h - 0.016], [r * 1.02, h - 0.003], [r * 0.985, h], [r * 0.95, h - 0.004], [r * 0.94, h - 0.02]]
    return [{"lathe": {"profile": prof}, "at": [x, y, z], "slot": slot, "segments": 32},
            rod([x + r * 0.6, y, z + h - 0.022], [x + r * 0.6, y, z + h - 0.006], 0.036, "steel", 12),
            rod([x - r * 0.62, y + 0.05, z + h - 0.022], [x - r * 0.62, y + 0.05, z + h - 0.008], 0.02, "steel", 10)]  # fmt: skip


def drums():
    mats = MATS | {"blue": worn([0.035, 0.085, 0.16], rust=0.3), "rusty": worn([0.3, 0.12, 0.04], 0.7, rust=0.7)}
    p = pallet(1.25, 1.25)
    for x, y, s in ((-0.31, -0.31, "blue"), (0.31, -0.3, "rusty"), (-0.3, 0.31, "blue"), (0.315, 0.315, "blue")):
        p += drum(x, y, 0.138, s)
    p += label(-0.31, -0.604, 0.62, 0.15, 0.19, 9)
    return asset("drums", p, mats, 2, 14000, 300, (big(p, 0.05), 3500))


def load():
    """A pallet of boxes and cans under two straps."""
    mats = MATS | {"card": mat([0.33, 0.215, 0.115], 0.88, mottle([0.22, 0.135, 0.07], 4, 0.4, 0.5), {"edges": {"color": [0.45, 0.33, 0.2], "radius": 0.006, "amount": 0.5, "breakup": 0.6}}, cavities([0.08, 0.05, 0.03], 0.02, 0.6)),
                   "tape": mat([0.42, 0.33, 0.2], 0.35), "strap": mat([0.5, 0.2, 0.02], 0.8, mottle([0.25, 0.1, 0.02], 14, 0.4, 0.6))}  # fmt: skip
    rng = random.Random(6)
    p = pallet()
    for layer in range(3):
        z = 0.138 + layer * 0.3
        for i in range(3):
            for j in range(2):
                if layer == 2 and i == 2:
                    continue
                x, y = (i - 1) * 0.385 + rng.uniform(-0.006, 0.006), (j - 0.5) * 0.385 + rng.uniform(-0.006, 0.006)
                p.append(box([x - 0.186, y - 0.186, z + 0.001], [x + 0.186, y + 0.186, z + 0.296], "card"))
                p.append(box([x - 0.1875, y - 0.025, z + 0.2], [x + 0.1875, y + 0.025, z + 0.2975], "tape", False))
                if j == 0:
                    p += label(x + rng.uniform(-0.05, 0.05), y - 0.1875, z + 0.14, 0.1, 0.12, layer * 7 + i)
    for x, top in ((-0.385, 1.036), (0.0, 1.036), (0.385, 0.738)):
        p += [box([x - 0.022, -0.3885, 0.11], [x + 0.022, -0.3835, top + 0.003], "strap", False), box([x - 0.022, 0.3835, 0.11], [x + 0.022, 0.3885, top + 0.003], "strap", False),
              box([x - 0.022, -0.3885, top], [x + 0.022, 0.3885, top + 0.005], "strap", False), box([x - 0.03, -0.401, 0.45], [x + 0.03, -0.387, 0.54], "steel")]
    return asset("load", p, mats, 2, 9000, 320, (big(p, 0.04), 3000))


def container(long):
    """A freight container, 2.44 wide and 2.6 high, its doors to -Y: trapezoid walls in a frame, pale to be tinted."""
    w, h, e = 2.44, 2.59, 0.14
    paint = worn([0.62, 0.61, 0.58], 0.55, rust=0.3, size=2.2)
    paint["pattern"]["layers"].insert(2, {"grain": {"color": [0.42, 0.33, 0.24], "spacing": 0.17, "axis": "z", "warp": 0.35, "sharpness": 5, "amount": 0.45}})
    p = []
    y0, y1 = -long / 2, long / 2

    def wave(a, b, step=0.278):
        """Out and in along a wall: pairs of (along, out)."""
        n = max(1, round((b - a) / step))
        s = (b - a) / n
        line = []
        for k in range(n):
            q = a + k * s
            line += [(q, 0.0), (q + s * 0.25, 0.0), (q + s * 0.5, 0.036), (q + s * 0.75, 0.036)]
        return [*line, (b, 0.0)]

    lo, hi = 0.16, h - 0.1
    side = wave(y0 + 0.1, y1 - 0.1)
    for s in (-1, 1):
        x = s * (w / 2 - 0.05)
        outer = [[x + s * o, q] for q, o in side]
        inner = [[x + s * (o - 0.012), q] for q, o in side][::-1]
        ring = outer + inner
        p.append({"extrude": {"outline": ring if s > 0 else ring[::-1], "height": hi - lo}, "at": [0, 0, lo], "slot": "paint", "bevel": False})
        p.append(box([x - 0.045, y0 + 0.1, 0.02], [x + 0.045, y1 - 0.1, lo + 0.01], "paint"))
        p.append(box([x - 0.03, y0 + 0.1, hi - 0.01], [x + 0.045, y1 - 0.1, h - 0.02], "paint"))
    back = wave(-w / 2 + 0.1, w / 2 - 0.1)
    p.append({"extrude": {"outline": ([[q, y1 - 0.075 + o] for q, o in back] + [[q, y1 - 0.087 + o] for q, o in back][::-1])[::-1], "height": hi - lo}, "at": [0, 0, lo], "slot": "paint", "bevel": False})
    roof = wave(y0 + 0.14, y1 - 0.14, 0.42)
    p.append({"extrude": {"outline": ([[q, o * 0.5] for q, o in roof] + [[q, o * 0.5 - 0.01] for q, o in roof][::-1])[::-1], "height": w - 0.1}, "rotate": [90, 0, 90], "at": [-w / 2 + 0.05, 0, h - 0.045], "slot": "paint", "bevel": False})
    p.append(box([-w / 2 + 0.05, y0 + 0.1, 0.1], [w / 2 - 0.05, y1 - 0.1, 0.15], "dark", False))
    for y in (y0, y1):
        s = 1 if y < 0 else -1
        for x in (-1, 1):
            p.append(box([x * w / 2, y, 0.1], [x * (w / 2 - 0.1), y + s * 0.11, h - 0.1], "paint"))
            for z in (0, h - e):
                body = box([x * (w / 2 + 0.004), y - s * 0.004, z], [x * (w / 2 - 0.17), y + s * 0.17, z + e], "dark")
                hole = {"lathe": {"profile": [[0.033, -0.05], [0.033, 0.05]]}, "scale": [1, 1.5, 1], "rotate": [0, 90, 0], "at": [x * w / 2, y + s * 0.085, z + e / 2], "segments": 12}
                end = {"lathe": {"profile": [[0.033, -0.05], [0.033, 0.05]]}, "scale": [1, 1.5, 1], "rotate": [90, 90, 0], "at": [x * (w / 2 - 0.085), y, z + e / 2], "segments": 12}
                p.append({**body, "bevel": False, "cut": [hole, end]})
        p.append(box([-w / 2 + 0.1, y + s * 0.01, 0.02], [w / 2 - 0.1, y + s * 0.11, 0.17], "paint"))
        p.append(box([-w / 2 + 0.1, y + s * 0.01, h - 0.12], [w / 2 - 0.1, y + s * 0.11, h - 0.01], "paint"))
    for x in (-1, 1):  # two leaves, each with sunken panels, hinges and two locking bars
        a, b = x * 0.006, x * (w / 2 - 0.105)
        f = y0 + 0.045
        p.append(box([a, f, 0.18], [b, f + 0.04, h - 0.13], "paint"))
        for k in range(4):
            z = 0.26 + k * 0.53
            p.append(box([a + x * 0.07, f - 0.022, z], [b - x * 0.07, f + 0.01, z + 0.4], "paint"))
        for k in range(4):
            z = 0.36 + k * 0.6
            p.append(box([b - x * 0.02, f - 0.012, z], [b + x * 0.05, f + 0.02, z + 0.09], "dark"))
            p.append(rod([b + x * 0.012, f - 0.016, z - 0.01], [b + x * 0.012, f - 0.016, z + 0.1], 0.017, "dark", 8))
        for q in (0.3, 0.8):
            c = a + (b - a) * q
            p.append(rod([c, f - 0.055, 0.12], [c, f - 0.055, h - 0.06], 0.017, "steel", 8))
            for z in (0.14, 0.72, 1.3, 1.9, h - 0.11):
                p.append(box([c - 0.045, f - 0.075, z], [c + 0.045, f + 0.0, z + 0.055], "dark"))
            p.append(box([c - 0.02, f - 0.085, 1.07], [c - x * 0.22 * (1 if q > 0.5 else -1), f - 0.068, 1.11], "steel"))
    p += label(0.72, y0 + 0.0215, 2.02, 0.3, 0.24, long)
    far = [q for q in big(p, 0.09) if "cut" not in q or True]
    far = [{k: v for k, v in q.items() if k != "cut"} for q in far]
    return asset("container_6m" if long < 8 else "container_12m", p, MATS | {"paint": paint}, 13, 14000, 110, (far, 4600), 0.006, 2048)


def bottles():
    """Six gas bottles chained in a frame on the ground."""
    mats = MATS | {"bottle": worn([0.07, 0.17, 0.11], 0.4), "grey": worn([0.3, 0.3, 0.29], 0.45), "cap": worn([0.5, 0.45, 0.36], 0.5)}
    p = [box([-0.82, -0.3, 0], [0.82, 0.3, 0.05], "dark"), box([-0.8, 0.24, 0.05], [-0.75, 0.29, 1.25], "dark"), box([0.75, 0.24, 0.05], [0.8, 0.29, 1.25], "dark")]
    for z in (0.5, 1.15):
        p.append(box([-0.77, 0.25, z], [0.77, 0.28, z + 0.06], "dark"))
    for k in range(6):
        x = -0.625 + k * 0.25
        r, h = 0.11, 1.42 if k != 4 else 1.25
        prof = [[r * 0.8, 0], [r, 0.012], [r, h - 0.2], [r * 0.93, h - 0.13], [r * 0.7, h - 0.06], [r * 0.38, h - 0.02], [r * 0.34, h + 0.02]]
        p += [{"lathe": {"profile": prof}, "at": [x, 0.115, 0.05], "slot": "grey" if k in (2, 5) else "bottle", "segments": 24},
              rod([x, 0.115, h + 0.06], [x, 0.115, h + 0.16], 0.019, "steel", 8), rod([x, 0.115, h + 0.12], [x + 0.055, 0.1, h + 0.12], 0.012, "steel", 8),
              rod([x, 0.115, h + 0.155], [x, 0.115, h + 0.175], 0.034, "cap", 12)]
    for z in (0.56, 1.0):  # the chain, hanging a little
        for k in range(44):
            t = (k + 0.5) / 44
            p.append({"torus": {"centre": [0, 0, 0], "radius": 0.014, "thickness": 0.004, "axis": "z" if k % 2 else "y"}, "scale": [1.4, 1, 1], "at": [-0.77 + 1.54 * t, -0.012, z - 0.05 * 4 * t * (1 - t)], "slot": "steel", "segments": 7})
    return asset("bottles", p, mats, 2.5, 24000, 300, (big(p, 0.05), 3000))


def tools_on(rng, lo, hi, y, z, out):
    """Spanners, hammers, drivers hung in a row."""
    x = lo
    while x < hi:
        kind = rng.choice(["spanner", "spanner", "hammer", "driver", "pliers"])
        high = rng.uniform(0.18, 0.3)
        if kind == "spanner":
            out += [box([x - 0.009, y - 0.008, z - high], [x + 0.009, y - 0.002, z], "steel", False), rod([x, y - 0.011, z], [x, y + 0.0, z], 0.02, "steel", 9), rod([x, y - 0.011, z - high], [x, y + 0.0, z - high], 0.024, "steel", 6)]
        elif kind == "hammer":
            out += [rod([x, y - 0.018, z - high], [x, y - 0.018, z - 0.02], 0.012, "wood", 8), rod([x - 0.055, y - 0.018, z - 0.01], [x + 0.05, y - 0.018, z - 0.01], 0.017, "steel", 9)]
        elif kind == "driver":
            out += [rod([x, y - 0.014, z - high], [x, y - 0.014, z - 0.1], 0.004, "steel", 6), rod([x, y - 0.014, z - 0.1], [x, y - 0.014, z], 0.014, rng.choice(["red", "yellow", "dark"]), 8)]
        else:
            for s in (-1, 1):
                out.append({"tube": {"path": [[x + s * 0.005, y - 0.01, z], [x - s * 0.014, y - 0.01, z - 0.05], [x - s * 0.022, y - 0.01, z - 0.18]], "radius": 0.006}, "slot": "red", "segments": 6})
        x += rng.uniform(0.07, 0.12)


def workbench():
    """Three metres of bench against a wall: drawers, vice, a board of tools, a lamp."""
    rng = random.Random(21)
    p = []
    for x in (-1.45, -0.5, 1.45):
        for y in (-0.36, 0.32):
            p.append(box([x - 0.03, y - 0.03, 0], [x + 0.03, y + 0.03, 0.84], "green"))
    for k in range(4):
        y = -0.42 + k * 0.21
        p.append(box([-1.52, y + 0.001, 0.84], [1.52, y + 0.208, 0.895], "plank"))
    p += [box([-1.48, -0.38, 0.77], [1.48, -0.35, 0.84], "green"), box([-0.47, -0.36, 0.24], [1.42, 0.32, 0.262], "plank"), box([-1.47, 0.3, 0.24], [1.47, 0.33, 0.3], "green")]
    p.append(box([-1.41, -0.34, 0.08], [-0.54, 0.3, 0.77], "green"))
    for k in range(4):
        z = 0.11 + k * 0.165
        p += [box([-1.385, -0.358, z], [-0.565, -0.33, z + 0.15], "green"), box([-1.12, -0.378, z + 0.1], [-0.83, -0.353, z + 0.118], "steel")]
    # A vice.
    p += [box([-1.27, -0.4, 0.895], [-1.07, -0.14, 0.935], "dark"), box([-1.25, -0.3, 0.93], [-1.09, -0.18, 1.07], "dark"), box([-1.25, -0.43, 0.96], [-1.09, -0.35, 1.07], "dark"),
          rod([-1.17, -0.56, 0.985], [-1.17, -0.25, 0.985], 0.016, "steel"), rod([-1.27, -0.545, 0.985], [-1.07, -0.545, 0.985], 0.008, "steel", 8)]
    # The board with tools.
    p += [box([-1.5, 0.37, 0.95], [1.5, 0.39, 1.75], "white", False), box([-1.5, 0.35, 1.74], [1.5, 0.41, 1.78], "dark"), box([-1.5, 0.35, 0.92], [1.5, 0.41, 0.96], "dark")]
    for x in (-1.47, 1.47):
        p.append(box([x - 0.03, 0.36, 0.3], [x + 0.03, 0.41, 2.2], "dark"))
    for z in (1.66, 1.3):
        tools_on(rng, -1.34, 1.36, 0.37, z, p)
    # A hooded lamp over it.
    p += [box([-0.9, 0.0, 2.1], [0.9, 0.16, 2.16], "green"), box([-0.86, 0.02, 2.085], [0.86, 0.14, 2.1], "lamp", False), box([-1.47, 0.06, 2.16], [1.47, 0.1, 2.2], "dark"),
          box([-1.49, 0.06, 2.16], [-1.45, 0.4, 2.2], "dark"), box([1.45, 0.06, 2.16], [1.49, 0.4, 2.2], "dark")]
    # What lies on it: a bearing, cans, a toolbox, a part on a rag, a grinder.
    p += [{"torus": {"centre": [-0.05, -0.1, 0.918], "radius": 0.085, "thickness": 0.022}, "slot": "steel", "segments": 24}, {"torus": {"centre": [-0.05, -0.1, 0.918], "radius": 0.05, "thickness": 0.013}, "slot": "steel", "segments": 18}]
    for x, y, r, h, s in ((0.28, 0.12, 0.05, 0.13, "red"), (0.41, 0.15, 0.045, 0.17, "yellow"), (0.34, 0.02, 0.035, 0.1, "white"), (-0.42, 0.18, 0.055, 0.15, "green")):
        p.append({"lathe": {"profile": [[r * 0.95, 0], [r, 0.005], [r, h - 0.01], [r * 1.05, h - 0.006], [r * 1.05, h], [r * 0.9, h - 0.006]]}, "at": [x, y, 0.895], "slot": s, "segments": 18})
    p += [{"loft": {"sections": [[0.0, 0.1, 0.22], [0.12, 0.1, 0.22], [0.16, 0.085, 0.21], [0.19, 0.03, 0.2]], "power": 12}, "rotate": [0, 0, 8], "at": [0.85, 0.05, 0.896], "slot": "red", "segments": 24},
          {"tube": {"path": [[0.72, 0.035, 1.08], [0.74, 0.037, 1.13], [0.96, 0.067, 1.13], [0.98, 0.07, 1.08]], "radius": 0.009}, "slot": "steel", "segments": 8},
          rod([0.28, -0.24, 0.94], [0.52, -0.2, 0.94], 0.042, "orange", 14), rod([0.52, -0.2, 0.94], [0.575, -0.19, 0.94], 0.06, "dark", 16), rod([1.25, -0.14, 0.895], [1.25, -0.14, 1.02], 0.07, "steel", 20), rod([1.25, -0.14, 1.02], [1.25, -0.14, 1.09], 0.035, "steel", 14)]
    for k, (x, w, h, s) in enumerate(((-0.2, 0.36, 0.2, "olive"), (0.25, 0.3, 0.26, "orange"), (0.72, 0.42, 0.18, "dark"), (1.18, 0.34, 0.28, "white"))):
        p.append(box([x - w / 2, -0.25, 0.263], [x + w / 2, 0.18, 0.263 + h], s))
    mats = MATS | {"lamp": {"base_color": [0.95, 0.88, 0.72, 1], "roughness": 0.5, "metallic": 0, "emission": 4.0}}
    return asset("workbench", p, mats, 3.3, 24000, 260, (big(p, 0.07), 7400), 0.003, 2048)


def rack():
    """An orange rack, four shelves of boxes, cases and parts."""
    rng = random.Random(33)
    p = []
    for x in (-1.2, 1.2):
        for y in (-0.4, 0.4):
            p += [box([x - 0.04, y - 0.035, 0], [x + 0.04, y + 0.035, 2.9], "frame"), box([x - 0.07, y - 0.065, 0], [x + 0.07, y + 0.065, 0.012], "dark", False)]
        for k in range(5):
            a, b = (-0.37, 0.37) if k % 2 else (0.37, -0.37)
            p.append(rod([x, a, 0.25 + k * 0.52], [x, b, 0.25 + (k + 1) * 0.52], 0.014, "dark", 7))
    for z in (0.3, 1.0, 1.72, 2.42):
        for y in (-0.4, 0.4):
            p.append(box([-1.16, y - 0.025, z - 0.1], [1.16, y + 0.025, z], "orange"))
        for k in range(5):
            y = -0.34 + k * 0.17
            p.append(box([-1.17, y - 0.075, z], [1.17, y + 0.075, z + 0.02], "plank"))
        x = -1.1
        while True:
            w, h, d = rng.uniform(0.26, 0.55), rng.uniform(0.2, 0.5), rng.uniform(0.5, 0.66)
            if x + w > 1.12:
                break
            kind = rng.choice(["card", "card", "olive", "drum", "white", "reel"])
            top = z + 0.021
            if kind == "drum":
                r = min(w / 2, 0.17)
                p += drum(x + r, rng.uniform(-0.1, 0.05), top, rng.choice(["red", "yellow", "green"]), r, h)
                w = 2 * r + 0.02
            elif kind == "reel":
                r = 0.17
                p += [{"torus": {"centre": [x + r, -0.05, top + 0.03 + 0.045 * i], "radius": r - 0.03, "thickness": 0.022}, "slot": "rubber", "segments": 22} for i in range(4)]
                w = 2 * r
            else:
                p.append(box([x, -d / 2 - 0.02, top], [x + w, d / 2 - 0.02, top + h], kind))
                if kind == "card":
                    p += label(x + w / 2, -d / 2 - 0.021, top + h * 0.6, 0.1, 0.09, int(x * 100))
            x += w + rng.uniform(0.02, 0.1)
    mats = MATS | {"frame": worn([0.06, 0.11, 0.2]), "card": mat([0.33, 0.215, 0.115], 0.88, mottle([0.22, 0.135, 0.07], 4, 0.4, 0.5), cavities([0.08, 0.05, 0.03], 0.02, 0.6))}
    return asset("rack", p, mats, 3.2, 24000, 230, (big(p, 0.07), 6000), 0.003, 2048)


def cabinet():
    """A tool cabinet on castors, one drawer left open."""
    p = [box([-0.42, -0.25, 0.14], [0.42, 0.25, 0.98], "red"), box([-0.43, -0.26, 0.98], [0.43, 0.26, 1.01], "rubber"), box([-0.43, -0.262, 0.12], [0.43, 0.26, 0.16], "dark")]
    z = 0.18
    for k, h in enumerate((0.2, 0.16, 0.12, 0.09, 0.09, 0.08)):
        out = 0.24 if k == 3 else 0.0
        p += [box([-0.4, -0.272 - out, z], [0.4, -0.24 - out, z + h - 0.008], "red"), box([-0.3, -0.29 - out, z + h - 0.035], [0.3, -0.27 - out, z + h - 0.02], "steel")]
        if out:
            p += [box([-0.38, -0.27 - out, z + 0.005], [0.38, -0.245, z + 0.015], "steel", False)]
            p += [box([s * 0.385, -0.27 - out, z + 0.005], [s * 0.375, -0.244, z + h - 0.02], "steel", False) for s in (-1, 1)]
            p += [rod([-0.3 + i * 0.06, -0.46, z + 0.03], [-0.3 + i * 0.06, -0.3, z + 0.03], 0.009 + 0.0012 * i, "steel", 8) for i in range(11)]
        z += h
    for x in (-0.34, 0.34):
        for y in (-0.19, 0.19):
            p += [rod([x - 0.02, y, 0.055], [x + 0.02, y, 0.055], 0.055, "rubber", 18), rod([x - 0.022, y, 0.055], [x + 0.022, y, 0.055], 0.022, "steel", 10), box([x - 0.035, y - 0.02, 0.055], [x + 0.035, y + 0.02, 0.125], "dark")]
    p.append({"tube": {"path": [[0.43, -0.2, 0.86], [0.49, -0.2, 0.86], [0.49, 0.2, 0.86], [0.43, 0.2, 0.86]], "radius": 0.012, "smooth": False}, "slot": "steel", "segments": 8})
    p += [rod([-0.2, 0.05, 1.01], [-0.2, 0.05, 1.19], 0.04, "yellow", 14), rod([-0.2, 0.05, 1.19], [-0.2, 0.05, 1.23], 0.012, "dark", 8), box([0.0, -0.12, 1.01], [0.28, 0.08, 1.06], "dark")]
    return asset("cabinet", p, MATS, 1.6, 9000, 480, (big(p, 0.06), 2500), 0.004)


def platform():
    """A work platform with stairs, 1.9 m high, on wheels: one climbs it from -Y."""
    p, high = [], 1.9
    for x in (-0.55, 0.55):
        for y in (0.05, 1.35):
            p += [box([x - 0.03, y - 0.03, 0.12], [x + 0.03, y + 0.03, high], "yellow"), rod([x - 0.03, y, 0.09], [x + 0.03, y, 0.09], 0.09, "rubber", 20), rod([x - 0.033, y, 0.09], [x + 0.033, y, 0.09], 0.035, "steel", 10)]
        p += [box([x - 0.022, 0.05, 0.304], [x + 0.022, 1.35, 0.356], "yellow"), rod([x, 0.05, 0.36], [x, 1.35, high - 0.1], 0.018, "yellow", 8), rod([x, 1.35, 0.36], [x, 0.05, high - 0.1], 0.018, "yellow", 8)]
        # The stairs' cheeks and their rail.
        long = math.hypot(1.45, high)
        p.append({"box": {"size": [0.03, 0.16, long]}, "rotate": [-math.degrees(math.atan2(1.45, high)), 0, 0], "at": [x, -0.7, high / 2], "slot": "yellow", "bevel": True})
        rail = [[x, -1.4, 0.9], [x, -1.33, 0.98], [x, 0.0, high + 1.0], [x, 0.1, high + 1.05], [x, 1.36, high + 1.05]]
        p.append({"tube": {"path": rail, "radius": 0.019, "smooth": False}, "slot": "yellow", "segments": 9})
        p.append({"tube": {"path": [[x, 0.05, high + 0.55], [x, 1.36, high + 0.55]], "radius": 0.014}, "slot": "yellow", "segments": 8})
        for y, a, b in ((-1.38, 0.12, 0.95), (-0.68, 1.0, 1.9), (0.05, high, high + 1.05), (0.7, high, high + 1.05), (1.35, high, high + 1.05)):
            p.append(rod([x, y, a], [x, y, b], 0.016, "yellow", 8))
        p.append(box([x - 0.006, 0.05, high + 0.03], [x + 0.006, 1.37, high + 0.13], "yellow", False))
    for z in (high + 0.55, high + 1.05):
        p.append(rod([-0.55, 1.36, z], [0.55, 1.36, z], 0.016, "yellow", 8))
    p += [box([-0.56, 0.02, high - 0.05], [0.56, 1.4, high + 0.03], "floor"), box([-0.56, 1.355, high + 0.03], [0.56, 1.367, high + 0.13], "yellow", False), box([-0.55, 0.02, 0.3], [0.55, 0.08, 0.36], "yellow"), box([-0.55, 1.32, 0.3], [0.55, 1.38, 0.36], "yellow")]
    for k in range(8):
        t = (k + 1) / 9
        p.append(box([-0.54, -1.52 + 1.45 * t, high * t - 0.015], [0.54, -1.52 + 1.45 * t + 0.22, high * t + 0.015], "floor"))
    return asset("platform", p, MATS, 3.4, 14000, 230, (big(p, 0.05), 5000), 0.003)


def extinguishers():
    """Two fire extinguishers on a board on the wall."""
    p = [box([-0.34, 0.0, 0.3], [0.34, 0.025, 1.5], "white"), box([-0.3, -0.006, 1.17], [0.3, 0.0, 1.46], "red", False), box([-0.05, -0.01, 1.22], [0.05, -0.004, 1.41], "white", False)]
    for x in (-0.16, 0.16):
        r = 0.085
        p += [{"lathe": {"profile": [[r * 0.9, 0], [r, 0.01], [r, 0.46], [r * 0.9, 0.52], [r * 0.5, 0.57], [r * 0.3, 0.58], [r * 0.3, 0.61]]}, "at": [x, -0.1, 0.42], "slot": "red", "segments": 24},
              box([x - 0.02, -0.14, 1.03], [x + 0.02, -0.06, 1.06], "dark"), box([x - 0.012, -0.21, 1.075], [x + 0.012, -0.07, 1.09], "steel"), rod([x - 0.03, -0.1, 1.045], [x - 0.06, -0.1, 1.045], 0.018, "steel", 10),
              {"tube": {"path": [[x + 0.02, -0.12, 1.045], [x + 0.11, -0.14, 1.03], [x + 0.115, -0.13, 0.8], [x + 0.1, -0.12, 0.6]], "radius": 0.011}, "slot": "rubber", "segments": 8}, rod([x + 0.1, -0.12, 0.62], [x + 0.1, -0.12, 0.46], 0.018, "dark", 10),
              box([x - 0.09, -0.19, 0.62], [x + 0.09, -0.186, 0.82], "label", False), box([x - 0.1, -0.1, 0.9], [x + 0.1, 0.0, 0.925], "steel", False), box([x - 0.095, -0.19, 0.4], [x + 0.095, 0.01, 0.42], "steel", False)]  # fmt: skip
    return asset("extinguishers", p, MATS, 1.6, 7000, 420, (big(p, 0.05), 2500), 0.003)


def hose_cart():
    """A reel of fuel hose on a two-wheeled cart with its pump."""
    p = [box([-0.4, -0.5, 0.26], [0.4, 0.5, 0.31], "white"), box([-0.38, -0.04, 0.31], [0.38, 0.48, 0.86], "white"), box([-0.3, -0.047, 0.4], [0.3, -0.03, 0.76], "dark")]
    for k in range(6):
        p.append(box([-0.28, -0.056, 0.43 + k * 0.052], [0.28, -0.04, 0.455 + k * 0.052], "white"))
    for x in (-0.47, 0.47):
        p += [rod([x - 0.05, 0.2, 0.2], [x + 0.05, 0.2, 0.2], 0.2, "rubber", 28), rod([x - 0.054, 0.2, 0.2], [x + 0.054, 0.2, 0.2], 0.11, "yellow", 20), rod([x - 0.06, 0.2, 0.2], [x + 0.06, 0.2, 0.2], 0.035, "steel", 10)]
    p += [rod([-0.05, -0.4, 0.07], [0.05, -0.4, 0.07], 0.07, "rubber", 18), box([-0.07, -0.43, 0.07], [0.07, -0.37, 0.27], "dark")]
    for x in (-0.31, 0.31):  # the reel stands before the pump
        p += [{"torus": {"centre": [x, -0.34, 0.72], "radius": 0.33, "thickness": 0.014, "axis": "x"}, "slot": "yellow", "segments": 30}, rod([x - 0.006, -0.34, 0.72], [x + 0.006, -0.34, 0.72], 0.16, "yellow", 24)]
        for k in range(6):
            a = math.tau * k / 6
            p.append(rod([x, -0.34, 0.72], [x, -0.34 + 0.33 * math.cos(a), 0.72 + 0.33 * math.sin(a)], 0.011, "yellow", 7))
        p.append(box([x + 0.05 * (1 if x > 0 else -1) - 0.02, -0.38, 0.3], [x + 0.05 * (1 if x > 0 else -1) + 0.02, -0.3, 0.76], "dark"))
    for ring in range(2):
        for k in range(11):
            p.append({"torus": {"centre": [-0.27 + k * 0.054, -0.34, 0.72], "radius": 0.2 + ring * 0.05, "thickness": 0.026, "axis": "x"}, "slot": "rubber", "segments": 26})
    hose = [[0.27, -0.6, 0.72], [0.28, -0.63, 0.45], [0.3, -0.68, 0.14], [0.36, -0.8, 0.03], [0.55, -0.95, 0.028], [0.72, -0.85, 0.028], [0.66, -0.66, 0.028]]
    p += [{"tube": {"path": hose, "radius": 0.025}, "slot": "rubber", "segments": 10}, rod([0.66, -0.68, 0.032], [0.6, -0.5, 0.034], 0.032, "steel", 12)]
    p += [{"tube": {"path": [[-0.3, 0.46, 0.8], [-0.3, 0.72, 1.02], [0.3, 0.72, 1.02], [0.3, 0.46, 0.8]], "radius": 0.017, "smooth": False}, "slot": "dark", "segments": 8}]
    p += [rod([-0.2, 0.2, 0.86], [-0.2, 0.2, 0.89], 0.06, "steel", 16), rod([-0.02, 0.2, 0.86], [-0.02, 0.2, 0.89], 0.06, "steel", 16), rod([0.22, 0.25, 0.86], [0.22, 0.25, 0.98], 0.035, "red", 12)]
    return asset("hose_cart", p, MATS, 2, 30000, 360, (big(p, 0.06), 9200), 0.004)


def drive():
    """A ship's drive out of its housing, on a stand: casings, pipes, a throat of burnt metal. It looks to -Y."""
    mats = MATS | {"burnt": mat([0.3, 0.23, 0.17], 0.4, {"gradient": {"color": [0.12, 0.13, 0.2], "axis": "y", "from": -1.9, "to": -1.3, "breakup": 0.5, "amount": 0.8}}, mottle([0.38, 0.22, 0.09], 8, 0.4, 0.7), metal=1.0),
                   "copper": mat([0.55, 0.24, 0.12], 0.35, mottle([0.25, 0.13, 0.08], 14, 0.45, 0.7), metal=1.0), "pale": WHITE}  # fmt: skip
    z = 1.32
    turned = [
        ("steel", [[0.3, -0.95], [0.5, -0.92], [0.56, -0.86], [0.56, -0.74], [0.5, -0.7]], 40),
        ("pale", [[0.48, -0.71], [0.62, -0.69], [0.66, -0.64], [0.66, -0.14], [0.62, -0.1], [0.5, -0.09]], 40),
        ("dark", [[0.5, -0.1], [0.54, -0.09], [0.54, 0.16], [0.5, 0.18]], 40),
        ("steel", [[0.5, 0.15], [0.62, 0.17], [0.64, 0.2], [0.64, 0.3], [0.6, 0.33], [0.52, 0.34]], 40),
        ("steel", [[0.5, 0.33], [0.52, 0.36], [0.46, 0.7], [0.36, 0.86], [0.33, 0.96]], 40),
        ("dark", [[0.32, 0.95], [0.4, 0.96], [0.42, 0.98], [0.42, 1.04], [0.38, 1.07], [0.3, 1.07]], 36),
    ]
    p = [{"lathe": {"profile": prof}, "rotate": [-90, 0, 0], "at": [0, 0, z], "slot": s, "segments": n} for s, prof, n in turned]
    # The bell: thick, open to -Y.
    bell = [[0.3, 0.0], [0.33, 0.12], [0.43, 0.38], [0.52, 0.66], [0.57, 0.92], [0.55, 0.925], [0.5, 0.67], [0.41, 0.4], [0.31, 0.14], [0.25, 0.02], [0.05, 0.05], [0.05, 0.0]]
    p.append({"lathe": {"profile": bell}, "rotate": [90, 0, 0], "at": [0, -0.93, z], "slot": "burnt", "segments": 44})
    for y, r in ((-1.2, 0.395), (-1.45, 0.495), (-1.7, 0.56)):
        p.append({"torus": {"centre": [0, y, z], "radius": r, "thickness": 0.012, "axis": "y"}, "slot": "steel", "segments": 36})
    for k in range(20):  # flange bolts
        a = math.tau * k / 20
        p.append(rod([0.6 * math.cos(a), 0.14, z + 0.6 * math.sin(a)], [0.6 * math.cos(a), 0.36, z + 0.6 * math.sin(a)], 0.014, "steel", 6))
    for k in range(12):  # pipes along it
        a = math.tau * (k + 0.5) / 12
        c, s = math.cos(a), math.sin(a)
        slot = "copper" if k % 3 else "steel"
        r = 0.022 if k % 3 else 0.034
        p.append({"tube": {"path": [[q * c, y, z + q * s] for y, q in ((-0.88, 0.5), (-0.8, 0.66), (-0.66, 0.72), (-0.12, 0.72), (0.02, 0.62), (0.1, 0.56), (0.5, 0.57), (0.8, 0.47), (0.99, 0.4))], "radius": r}, "slot": slot, "segments": 9})
    for y in (-0.52, -0.26):
        p.append({"torus": {"centre": [0, y, z], "radius": 0.735, "thickness": 0.018, "axis": "y"}, "slot": "dark", "segments": 40})
    for a0, w, slot in ((50, 0.16, "dark"), (128, 0.2, "pale"), (200, 0.13, "yellow"), (335, 0.17, "dark")):  # boxes of controls on its sides
        a = math.radians(a0)
        p.append({"box": {"size": [0.13, 0.36, w * 1.6]}, "rotate": [0, -a0, 0], "at": [0.79 * math.cos(a), -0.39, z + 0.79 * math.sin(a)], "slot": slot, "bevel": True})
        p.append({"tube": {"path": [[0.8 * math.cos(a), -0.2, z + 0.8 * math.sin(a)], [0.78 * math.cos(a + 0.1), 0.0, z + 0.78 * math.sin(a + 0.1)], [0.66 * math.cos(a + 0.35), 0.25, z + 0.66 * math.sin(a + 0.35)], [0.5 * math.cos(a + 0.5), 0.62, z + 0.5 * math.sin(a + 0.5)]], "radius": 0.02}, "slot": "rubber", "segments": 8})
    # The stand.
    for y in (-0.38, 0.62):
        r = 0.76 if y < 0 else 0.6
        for s in (-1, 1):
            foot, top = [s * 0.85, y, 0.16], [s * r * 0.78, y, z - r * 0.62]
            p.append({"tube": {"path": [foot, top], "radius": 0.045}, "slot": "yellow", "segments": 10})
            p.append(box([s * r * 0.78 - 0.07, y - 0.07, z - r * 0.66], [s * r * 0.78 + 0.07, y + 0.07, z - r * 0.5], "rubber"))
            p += [rod([s * 0.85 - 0.05, y, 0.085], [s * 0.85 + 0.05, y, 0.085], 0.085, "rubber", 18), rod([s * 0.85 - 0.055, y, 0.085], [s * 0.85 + 0.055, y, 0.085], 0.035, "steel", 10)]
        p.append(box([-0.9, y - 0.05, 0.14], [0.9, y + 0.05, 0.22], "yellow"))
    for s in (-1, 1):
        p.append(box([s * 0.85 - 0.03, -0.37, 0.16], [s * 0.85 + 0.03, 0.61, 0.2], "yellow"))
    return asset("drive", p, mats, 3.2, 52000, 320, (big(p, 0.07), 16000), 0.004, 2048)


def tyres():
    """Spare wheels for a truck: a stack of three, one leaning on it."""
    def wheel(at, turn=(0, 0, 0)):
        tread = [[0.3, -0.13], [0.33, -0.15], [0.46, -0.16], [0.52, -0.14], [0.535, -0.1], [0.535, 0.1], [0.52, 0.14], [0.46, 0.16], [0.33, 0.15], [0.3, 0.13]]
        g = [{"lathe": {"profile": [*tread, [0.28, 0.11], [0.28, -0.11], [0.3, -0.13]][:-1]}, "slot": "rubber", "segments": 40}]
        g = [{"torus": {"centre": [0, 0, 0], "radius": 0.4, "section": [[r - 0.4, h] for r, h in tread], "axis": "z"}, "slot": "rubber", "segments": 40}]
        for k in range(28):
            a = 360 * k / 28
            for s in (-1, 1):
                g.append({"box": {"size": [0.03, 0.055, 0.12]}, "rotate": [0, 0, a + s * 3], "at": [0.535 * math.cos(math.radians(a + s * 3)), 0.535 * math.sin(math.radians(a + s * 3)), s * 0.07], "slot": "rubber", "bevel": False})
        return [{"group": g, "rotate": list(turn), "at": list(at)}]

    p = [*wheel((0, 0, 0.16)), *wheel((0.03, -0.02, 0.48)), *wheel((-0.02, 0.02, 0.8)), *wheel((0.93, 0.05, 0.565), (0, 74, 0))]
    far = [{**q, "group": [{**q["group"][0], "segments": 18}]} for q in p]
    return asset("tyres", p, MATS, 2.4, 14000, 260, (far, 3500), 0.004)


def ladder():
    """A ladder of four metres that leans on a wall behind it (+Y)."""
    p = []
    for x in (-0.22, 0.22):
        p.append({"box": {"size": [0.03, 0.07, 4.1]}, "rotate": [-14, 0, 0], "at": [x, 0.5, 2.0], "slot": "steel", "bevel": True})
        p.append({"box": {"size": [0.05, 0.1, 0.06]}, "at": [x, 0.01, 0.03], "slot": "rubber", "bevel": True})
    for k in range(13):
        t = 0.06 + k * 0.073
        z = 4.0 * t
        p.append(rod([-0.22, 0.01 + 0.98 * t, z], [0.22, 0.01 + 0.98 * t, z], 0.016, "steel", 8))
    return asset("ladder", p, MATS, 4.3, 3000, 200, (big(p, 0.03), 1200), 0.003)


def bollard():
    """A striped post that keeps trucks off."""
    p = [{"lathe": {"profile": [[0.19, 0], [0.19, 0.02], [0.17, 0.035], [0.1, 0.04]]}, "slot": "dark", "segments": 24}, {"lathe": {"profile": [[0.085, 0.03], [0.085, 0.98], [0.075, 1.02], [0.04, 1.045]]}, "slot": "yellow", "segments": 24}]
    for z in (0.55, 0.8):
        p.append({"lathe": {"profile": [[0.0862, z], [0.0872, z + 0.004], [0.0872, z + 0.116], [0.0862, z + 0.12]]}, "slot": "white", "segments": 24})
    return asset("bollard", p, MATS, 1.2, 1500, 400, None, 0.003, 512)


def cones():
    """Two traffic cones, one in the other, and one beside them."""
    p = []
    for x, y, z in ((0, 0, 0), (0.004, 0.003, 0.1), (0.52, -0.16, 0)):
        p += [box([x - 0.19, y - 0.19, z], [x + 0.19, y + 0.19, z + 0.028], "rubber"),
              {"lathe": {"profile": [[0.15, 0.027], [0.14, 0.05], [0.032, 0.68], [0.026, 0.7]]}, "at": [x, y, z], "slot": "cone", "segments": 24, "bevel": False},
              {"lathe": {"profile": [[0.0965, 0.32], [0.099, 0.321], [0.0785, 0.44], [0.0755, 0.441]]}, "at": [x, y, z], "slot": "label", "segments": 24, "bevel": False}]
    return asset("cones", p, MATS | {"cone": worn([0.62, 0.13, 0.02], 0.6, rust=0.0)}, 1.2, 3000, 360, None, 0.004, 512)


ALL = {"crate_big": crate_big, "crate_small": crate_small, "case_big": case_big, "case_stack": case_stack, "drums": drums, "load": load,
       "container_6m": lambda: container(6.06), "container_12m": lambda: container(12.19), "bottles": bottles, "workbench": workbench, "rack": rack,
       "cabinet": cabinet, "platform": platform, "extinguishers": extinguishers, "hose_cart": hose_cart, "drive": drive, "tyres": tyres,
       "ladder": ladder, "bollard": bollard, "cones": cones}  # fmt: skip


def run(every, prefix):
    """Writes the specs asked for on the command line."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("only", nargs="*", help="parts of names")
    args = ap.parse_args()
    for name, make in every.items():
        if args.only and not any(o in name for o in args.only):
            continue
        if not args.list:
            s = make()
            (SPECS / f"{s['id']}.json").write_text(json.dumps(s, indent=1) + "\n")
        print(f"{prefix}_{name}")


if __name__ == "__main__":
    run(ALL, "hangar")
