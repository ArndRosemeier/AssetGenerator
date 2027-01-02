"""The fittings of a port hall, its streets and its shops: writes their specs (self-made models, no sources).

    python tools/props/port.py [parts of names] [--list]   # assets/specs/port_*.json

A freight counter with its desks, seats for those who wait, parcels on a platform scale, a bench, clay pots,
and shelves of goods for small shops. Fronts look to -Y, they stand on z = 0.
"""

from __future__ import annotations

import math
import random

from hangar import GREEN, MATS, asset, big, box, label, rod, run, worn
from market import mat, mottle

CREAM = mat([0.5, 0.47, 0.39], 0.5, mottle([0.58, 0.55, 0.47], 1.5, 0.45, 0.5), mottle([0.36, 0.32, 0.25], 2.6, 0.35, 0.45, seed=3),
            {"gradient": {"color": [0.2, 0.165, 0.12], "axis": "z", "from": 0.35, "to": 0.0, "breakup": 0.6, "amount": 0.7}},
            {"edges": {"color": [0.3, 0.27, 0.22], "radius": 0.008, "amount": 0.6, "breakup": 0.6}})  # fmt: skip
TOP = mat([0.2, 0.112, 0.055], 0.34, {"grain": {"color": [0.1, 0.05, 0.022], "spacing": 0.016, "axis": "x", "warp": 1.4, "sharpness": 3, "amount": 0.55}},
          mottle([0.29, 0.175, 0.09], 2.2, 0.4, 0.5), mottle([0.09, 0.05, 0.03], 9, 0.1, 0.5, seed=5, roughness=0.6))  # fmt: skip
SCREEN = {"base_color": [0.16, 0.42, 0.55, 1], "roughness": 0.2, "metallic": 0.0, "emission": 0.9}
GLOW = {"base_color": [1.0, 0.72, 0.42, 1], "roughness": 0.4, "metallic": 0.0, "emission": 2.2}
CARD = mat([0.34, 0.225, 0.125], 0.85, mottle([0.27, 0.17, 0.09], 4, 0.4, 0.5), {"grain": {"color": [0.25, 0.155, 0.08], "spacing": 0.008, "axis": "z", "warp": 0.1, "sharpness": 3, "amount": 0.3}})
CLAY = mat([0.34, 0.14, 0.075], 0.85, mottle([0.48, 0.3, 0.2], 6, 0.35, 0.6), mottle([0.2, 0.15, 0.08], 4, 0.3, 0.5, seed=5))
SOIL = mat([0.05, 0.034, 0.02], 0.95, mottle([0.09, 0.065, 0.04], 40, 0.45, 0.8))
PORT = MATS | {"cream": CREAM, "top": TOP, "screen": SCREEN, "glow": GLOW, "card": CARD, "clay": CLAY, "soil": SOIL,
               "blue": worn([0.05, 0.1, 0.17], rust=0.02), "jar": mat([0.2, 0.26, 0.2], 0.08, mottle([0.3, 0.22, 0.1], 7, 0.45, 0.8)),
               "cloth": mat([0.32, 0.1, 0.06], 0.95, mottle([0.42, 0.17, 0.1], 14, 0.4, 0.5)), "linen": mat([0.5, 0.46, 0.36], 0.95, mottle([0.4, 0.36, 0.27], 14, 0.4, 0.5)),
               "orange": worn([0.55, 0.15, 0.025], rust=0.03), "green": GREEN}  # fmt: skip


def made(name, p, size, most, rate, far, texture=1024, bevel=0.003):
    s = asset(name, p, PORT, size, most, rate, far, bevel, texture)
    s["id"] = f"port_{name}"
    return s


def screen(x, y, z, turn, w=0.5, h=0.32):
    """A flat display on its foot; it looks to -Y before it is turned."""
    g = [box([-w / 2, -0.012, 0.16], [w / 2, 0.014, 0.16 + h], "dark"), box([-w / 2 + 0.014, -0.0145, 0.178], [w / 2 - 0.014, -0.011, 0.146 + h], "screen", False),
         box([-0.03, 0.0, 0.01], [0.03, 0.03, 0.3], "dark"), box([-0.11, -0.07, 0.0], [0.11, 0.08, 0.014], "dark")]
    for k in range(6):  # lines of a list on it
        a = 0.16 + h - 0.055 - k * 0.04
        g.append(box([-w / 2 + 0.035, -0.0155, a], [-w / 2 + 0.035 + w * (0.5 + 0.35 * math.sin(k * 2.3)), -0.014, a + 0.012], "label", False))
    return {"group": g, "rotate": [0, 0, turn], "at": [x, y, z]}


def parcel(x, y, z, w, d, h, seed, turn=0.0, slot="card"):
    g = [box([-w / 2, -d / 2, 0], [w / 2, d / 2, h], slot), box([-0.028, -d / 2 - 0.0015, -0.001 + 0.002], [0.028, d / 2 + 0.0015, h + 0.0015], "label", False)]
    g += label(w * 0.22, -d / 2 - 0.001, h * 0.55, min(0.13, w * 0.36), min(0.1, h * 0.6), seed)
    return {"group": g, "rotate": [0, 0, turn], "at": [x, y, z]}


def counter():
    """Seven metres of desk: panels in a frame, a wooden top with a light under its lip, two places to be served."""
    rng = random.Random(3)
    p = [box([-3.39, -0.36, 0.09], [3.39, 0.4, 0.875], "cream", False), box([-3.36, -0.3, 0.0], [3.36, 0.36, 0.1], "dark", False),
         box([-3.55, -0.5, 0.885], [3.55, 0.5, 0.94], "top"), box([-3.42, -0.42, 0.862], [3.42, 0.42, 0.886], "dark", False), box([-3.35, -0.415, 0.845], [3.35, -0.395, 0.863], "glow", False)]
    for k in range(6):  # panels of slats
        a = -3.4 + k * 6.8 / 6
        b = a + 6.8 / 6
        p += [box([a + 0.0, -0.385, 0.1], [a + 0.05, -0.35, 0.862], "dark"), box([a + 0.05, -0.38, 0.78], [b, -0.35, 0.84], "top"), box([a + 0.05, -0.38, 0.1], [b, -0.35, 0.16], "top")]
        n = 9
        for i in range(n):
            q = a + 0.06 + i * (b - a - 0.07) / n
            p.append(box([q, -0.377, 0.165], [q + (b - a - 0.07) / n - 0.018, -0.352, 0.775], "top"))
    p.append(box([3.35, -0.385, 0.1], [3.4, -0.35, 0.862], "dark"))
    p.append(rod([-3.3, -0.47, 0.19], [3.3, -0.47, 0.19], 0.02, "steel", 12))  # a rail for feet
    for k in range(7):
        x = -3.2 + k * 6.4 / 6
        p.append(box([x - 0.012, -0.47, 0.175], [x + 0.012, -0.35, 0.205], "steel", False))
    z = 0.94
    p += [screen(-1.35, 0.1, z, 200), screen(1.35, 0.12, z, 165), screen(-0.85, -0.16, z, -12, 0.26, 0.18), screen(1.95, -0.18, z, 10, 0.26, 0.18)]
    for x in (-1.3, 1.3):  # keys before who serves
        p.append({"group": [box([-0.2, -0.07, 0], [0.2, 0.07, 0.016], "dark")] + [box([-0.185 + i * 0.0375, -0.055 + j * 0.03, 0.014], [-0.155 + i * 0.0375, -0.031 + j * 0.03, 0.021], "cream", False) for i in range(10) for j in range(4)], "rotate": [0, 0, rng.uniform(-6, 6)], "at": [x, 0.37, z]})
    # A letter scale with a parcel, forms in trays, stamps, a lamp, a pen on its chain, a bell.
    p += [box([-2.62, -0.22, z], [-2.1, 0.22, z + 0.06], "dark"), box([-2.66, -0.25, z + 0.07], [-2.06, 0.25, z + 0.085], "steel"), rod([-2.36, 0, z + 0.05], [-2.36, 0, z + 0.075], 0.05, "steel"), box([-2.5, -0.235, z + 0.015], [-2.3, -0.217, z + 0.048], "screen", False),
          parcel(-2.38, 0.02, z + 0.085, 0.36, 0.28, 0.22, 7, 12), parcel(-2.95, 0.05, z, 0.42, 0.34, 0.3, 8, -8), parcel(-2.98, 0.06, z + 0.3, 0.3, 0.22, 0.14, 9, 14, "linen")]
    for k in range(3):
        p += [box([2.35, -0.02, z + k * 0.07], [2.72, 0.26, z + k * 0.07 + 0.008], "steel", False), box([2.37, 0.0, z + 0.008 + k * 0.07], [2.69, 0.23, z + 0.014 + k * 0.07 + 0.012 * (k + 1)], "label", False)]
        p += [box([2.35, 0.25, z + k * 0.07], [2.72, 0.258, z + k * 0.07 + 0.05], "steel", False)]
    for x in (2.36, 2.71):
        p.append(rod([x, 0.24, z], [x, 0.24, z + 0.2], 0.005, "steel", 6))
    for k, x in enumerate((0.3, 0.38, 0.46)):
        p += [rod([x, 0.14, z], [x, 0.14, z + 0.022], 0.024, "dark", 12), {"lathe": {"profile": [[0.011, 0.02], [0.013, 0.05], [0.02, 0.066], [0.016, 0.082], [0.006, 0.088]]}, "at": [x, 0.14, z], "slot": ["orange", "top", "green"][k], "segments": 14}]
    p += [{"lathe": {"profile": [[0.05, 0], [0.05, 0.006], [0.042, 0.02], [0.03, 0.034], [0.012, 0.042], [0.006, 0.052]]}, "at": [0.02, -0.28, z], "slot": "steel", "segments": 20},
          box([-0.5, -0.36, z], [-0.2, -0.14, z + 0.004], "green", False), {"box": {"size": [0.21, 0.28, 0.003]}, "rotate": [0, 0, 78], "at": [-0.35, -0.25, z + 0.005], "slot": "label", "bevel": False}, rod([-0.38, -0.3, z + 0.0105], [-0.25, -0.24, z + 0.0105], 0.0045, "blue", 8)]
    p += [{"lathe": {"profile": [[0.09, 0], [0.09, 0.012], [0.02, 0.02]]}, "at": [0.75, 0.25, z], "slot": "dark", "segments": 20},
          {"tube": {"path": [[0.75, 0.25, z + 0.01], [0.75, 0.25, z + 0.34], [0.74, 0.18, z + 0.42], [0.72, 0.05, z + 0.43]], "radius": 0.008}, "slot": "steel", "segments": 8},
          {"lathe": {"profile": [[0.03, 0.05], [0.04, 0.045], [0.085, 0.0], [0.078, 0.0], [0.03, 0.035]]}, "at": [0.72, 0.03, z + 0.39], "slot": "green", "segments": 22}]
    # Behind it: drawers and a shelf with folders.
    for k in range(4):
        x = -2.9 + k * 1.6
        for j in range(3):
            p += [box([x, 0.395, 0.16 + j * 0.22], [x + 0.55, 0.418, 0.36 + j * 0.22], "top"), box([x + 0.2, 0.415, 0.3 + j * 0.22], [x + 0.35, 0.432, 0.312 + j * 0.22], "steel", False)]
    return made("counter", p, 7.2, 30000, 260, (big(p, 0.03), 9000), 2048)


def seats():
    """Four moulded seats on one beam, a small table at the end."""
    p = [box([-1.35, 0.0, 0.3], [1.35, 0.07, 0.37], "dark")]
    for x in (-1.0, 0.95):
        p += [box([x - 0.03, -0.02, 0.03], [x + 0.03, 0.09, 0.31], "dark"), box([x - 0.03, -0.28, 0.0], [x + 0.03, 0.34, 0.035], "steel")]
    for k in range(4):
        x = -1.06 + k * 0.58
        prof = [(-0.245, 0.425), (-0.21, 0.452), (-0.05, 0.43), (0.12, 0.425), (0.19, 0.46), (0.235, 0.58), (0.29, 0.84), (0.305, 0.862)]
        ring = prof + [(y + 0.016, z - 0.012) for y, z in reversed(prof)]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))
        pts = [list(q) for q in (ring if area > 0 else ring[::-1])]
        p.append({"extrude": {"outline": pts, "height": 0.5}, "rotate": [90, 0, 90], "at": [x - 0.25, 0, 0], "slot": "top" if k % 2 else "top", "bevel": False})
        p.append(box([x - 0.06, -0.06, 0.365], [x + 0.06, 0.12, 0.43], "dark", False))
        for s in (-1, 1):
            p.append({"tube": {"path": [[x + s * 0.27, 0.03, 0.36], [x + s * 0.27, 0.1, 0.62], [x + s * 0.27, -0.16, 0.64]], "radius": 0.012}, "slot": "steel", "segments": 8})
    p += [box([1.1, -0.2, 0.43], [1.5, 0.2, 0.455], "top"), box([1.24, 0.006, 0.33], [1.32, 0.064, 0.432], "dark", False)]
    return made("seats", p, 3, 9000, 300, (big(p, 0.03), 2500))


def parcels():
    """A platform scale in the floor of the hall, goods on it, its column with a display."""
    p = [box([-0.8, -0.7, 0], [0.8, 0.7, 0.05], "dark"), box([-0.76, -0.66, 0.05], [0.76, 0.66, 0.075], "floor"), box([-0.8, -0.9, 0.0], [0.8, -0.7, 0.02], "yellow"),
         box([0.66, 0.56, 0.05], [0.76, 0.66, 1.15], "dark"), box([0.5, 0.52, 1.1], [0.92, 0.6, 1.36], "cream"), box([0.54, 0.513, 1.16], [0.88, 0.521, 1.31], "screen", False)]
    for a in ((-0.35, 0.1, 0.075, 0.62, 0.5, 0.44, 1, 3), (0.3, 0.12, 0.075, 0.5, 0.42, 0.5, 2, -5), (-0.38, 0.12, 0.515, 0.5, 0.42, 0.3, 3, -9), (0.28, 0.1, 0.575, 0.4, 0.34, 0.24, 4, 11), (-0.4, 0.12, 0.815, 0.34, 0.3, 0.2, 5, 20), (0.1, -0.42, 0.075, 0.5, 0.3, 0.24, 6, 6)):
        p.append(parcel(*a[:7], a[7], "linen" if a[6] in (3, 6) else "card"))
    return made("parcels", p, 2, 9000, 300, (big(p, 0.05), 2500))


def bench():
    """A bench of hardwood on cast legs."""
    p = []
    for k in range(5):
        p.append(box([-0.9, -0.24 + k * 0.092, 0.425 - 0.004 * abs(k - 2)], [0.9, -0.24 + k * 0.092 + 0.08, 0.458 - 0.004 * abs(k - 2)], "plank"))
    for k in range(3):
        p.append({"box": {"size": [1.8, 0.03, 0.085]}, "rotate": [-14, 0, 0], "at": [0, 0.255 + k * 0.026, 0.58 + k * 0.105], "slot": "plank", "bevel": True})
    for x in (-0.72, 0.72):
        leg = [[-0.25, 0.0], [-0.17, 0.0], [-0.15, 0.3], [-0.08, 0.37], [0.12, 0.37], [0.19, 0.28], [0.25, 0.0], [0.33, 0.0], [0.27, 0.4], [0.37, 0.84], [0.33, 0.85], [0.225, 0.43], [-0.24, 0.425], [-0.235, 0.2]]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(leg, leg[1:] + leg[:1]))
        p.append({"extrude": {"outline": leg if area > 0 else leg[::-1], "height": 0.05}, "rotate": [90, 0, 90], "at": [x - 0.025, 0, 0], "slot": "green", "bevel": False})
        for k in range(5):
            p.append(rod([x, -0.2 + k * 0.092, 0.45], [x, -0.2 + k * 0.092, 0.462], 0.009, "steel", 8))
        p.append({"tube": {"path": [[x, 0.28, 0.6], [x, 0.05, 0.66], [x, -0.18, 0.65], [x, -0.23, 0.56], [x, -0.22, 0.42]], "radius": 0.017}, "slot": "green", "segments": 9})
    return made("bench", p, 2, 5000, 340, (big(p, 0.03), 1500))


def pot(high, wide, name):
    r = wide / 2
    prof = [[r * 0.62, 0], [r * 0.66, 0.008], [r * 0.9, high * 0.55], [r * 0.95, high * 0.84], [r * 1.06, high * 0.86], [r * 1.08, high * 0.9], [r * 1.07, high * 0.985], [r * 1.02, high], [r * 0.93, high * 0.99], [r * 0.9, high * 0.86], [r * 0.02, high * 0.84], [r * 0.02, 0.0]]
    p = [{"lathe": {"profile": prof}, "slot": "clay", "segments": 36, "bevel": False}, {"lathe": {"profile": [[r * 0.9, high * 0.87], [r * 0.88, high * 0.905], [r * 0.5, high * 0.93], [0.0 + 0.02, high * 0.92]]}, "slot": "soil", "segments": 24, "bevel": False},
         {"lathe": {"profile": [[r * 0.85, 0.0], [r * 0.95, 0.005], [r * 1.0, 0.035], [r * 0.95, 0.036], [r * 0.9, 0.012]]}, "slot": "clay", "segments": 32, "bevel": False}]
    return made(name, p, 1, 2500, 400, None, 512)


def shelf(name, seed, kinds):
    """A metre of shelf with what a small shop sells."""
    rng = random.Random(seed)
    p = []
    for x in (-0.49, 0.46):
        for y in (-0.19, 0.16):
            p.append(box([x, y, 0], [x + 0.03, y + 0.03, 2.1], "post"))
    for lv in range(5):
        z = 0.14 + lv * 0.45
        p.append(box([-0.48, -0.2, z - 0.025], [0.48, 0.2, z], "wood"))
        if lv == 4:
            break
        x = -0.43
        while x < 0.36:
            kind = rng.choice(kinds)
            w = {"tin": 0.1, "jar": 0.11, "box": rng.uniform(0.16, 0.26), "cloth": 0.27, "bottle": 0.085, "sack": 0.24, "tool": 0.3}[kind]
            if x + w > 0.45:
                break
            m = x + w / 2
            if kind == "tin":
                slot = rng.choice(["red", "green", "yellow", "blue", "white"])
                for row in (0.06, -0.06):
                    for up in range(rng.randint(1, 3)):
                        p += [rod([m, row, z + up * 0.115], [m, row, z + up * 0.115 + 0.11], 0.044, slot, 16) | {"bevel": False}, rod([m, row, z + up * 0.115 + 0.102], [m, row, z + up * 0.115 + 0.114], 0.0455, "steel", 16) | {"bevel": False}]
            elif kind == "jar":
                p += [{"lathe": {"profile": [[0.045, 0], [0.05, 0.01], [0.05, 0.13], [0.036, 0.155], [0.036, 0.16]]}, "at": [m, -0.05, z], "slot": "jar", "segments": 18, "bevel": False}, {"lathe": {"profile": [[0.04, 0.155], [0.041, 0.16], [0.041, 0.178], [0.02, 0.182]]}, "at": [m, -0.05, z], "slot": "steel", "segments": 18, "bevel": False},
                      {"lathe": {"profile": [[0.045, 0], [0.05, 0.01], [0.05, 0.13], [0.036, 0.155], [0.036, 0.16]]}, "at": [m, 0.08, z], "slot": "jar", "segments": 14, "bevel": False}, {"lathe": {"profile": [[0.04, 0.155], [0.041, 0.178], [0.02, 0.182]]}, "at": [m, 0.08, z], "slot": "steel", "segments": 14, "bevel": False}]
            elif kind == "bottle":
                for row in (0.08, -0.06):
                    p.append({"lathe": {"profile": [[0.032, 0], [0.037, 0.008], [0.037, 0.16], [0.03, 0.19], [0.014, 0.225], [0.014, 0.265], [0.005, 0.268]]}, "at": [m, row, z], "slot": "jar", "segments": 16, "bevel": False})
                p.append({"lathe": {"profile": [[0.0375, 0.05], [0.0385, 0.052], [0.0385, 0.13], [0.0375, 0.132]]}, "at": [m, -0.06, z], "slot": "label", "segments": 16, "bevel": False})
            elif kind == "box":
                h = rng.uniform(0.12, 0.3)
                p.append(parcel(m, 0.0, z, w * 0.94, 0.3, h, rng.randrange(99), rng.uniform(-3, 3), rng.choice(["card", "card", "white", "blue"])))
            elif kind == "cloth":
                for up in range(rng.randint(3, 6)):
                    s = rng.choice(["cloth", "linen", "green", "linen"])
                    p.append(box([m - 0.125 + rng.uniform(0, 0.01), -0.16, z + up * 0.047], [m + 0.125 - rng.uniform(0, 0.01), 0.14, z + up * 0.047 + 0.0475], s, True))
            elif kind == "sack":
                p.append({"loft": {"sections": [[0, 0.1, 0.09], [0.03, 0.12, 0.11], [0.15, 0.115, 0.105], [0.24, 0.07, 0.07], [0.27, 0.03, 0.035], [0.31, 0.05, 0.055]], "power": 2.6}, "at": [m, 0, z], "slot": "linen", "segments": 20, "bevel": False})
            elif kind == "tool":
                p += [box([m - 0.14, -0.15, z], [m + 0.14, 0.1, z + 0.15], rng.choice(["red", "orange", "green"])), box([m - 0.145, -0.155, z + 0.1], [m + 0.145, 0.105, z + 0.107], "dark", False), {"tube": {"path": [[m - 0.07, -0.02, z + 0.15], [m - 0.06, -0.02, z + 0.19], [m + 0.06, -0.02, z + 0.19], [m + 0.07, -0.02, z + 0.15]], "radius": 0.007}, "slot": "steel", "segments": 7}]
            x += w + rng.uniform(0.01, 0.04)
    return made(name, p, 2.3, 16000, 300, (big(p, 0.045), 6000))


def desk():
    """A shop's own counter: a till, a roll of paper, a glass case."""
    p = [box([-0.9, -0.24, 0.08], [0.9, 0.24, 0.9], "wood", False), box([-0.96, -0.3, 0.9], [0.96, 0.3, 0.945], "top"), box([-0.86, -0.2, 0.0], [0.86, 0.2, 0.08], "dark", False)]
    for k in range(9):
        x = -0.9 + k * 0.2
        p.append(box([x + 0.004, -0.262, 0.1], [x + 0.196, -0.235, 0.89], "post"))
    p += [box([0.35, -0.1, 0.945], [0.72, 0.2, 1.06], "green"), {"box": {"size": [0.3, 0.02, 0.18]}, "rotate": [-25, 0, 0], "at": [0.53, 0.02, 1.13], "slot": "dark", "bevel": True}, {"box": {"size": [0.26, 0.01, 0.14]}, "rotate": [155, 0, 0], "at": [0.53, 0.034, 1.126], "slot": "screen", "bevel": False},
          rod([-0.7, 0.05, 1.0], [-0.3, 0.05, 1.0], 0.05, "card", 18), rod([-0.76, 0.05, 1.0], [-0.24, 0.05, 1.0], 0.012, "steel", 8), box([-0.75, 0.0, 0.945], [-0.735, 0.1, 1.03], "dark", False), box([-0.265, 0.0, 0.945], [-0.25, 0.1, 1.03], "dark", False)]
    return made("desk", p, 2.1, 6000, 300, (big(p, 0.03), 2000))


ALL = {"counter": counter, "seats": seats, "parcels": parcels, "bench": bench, "pot_large": lambda: pot(0.52, 0.52, "pot_large"), "pot_small": lambda: pot(0.36, 0.4, "pot_small"),
       "shelf_food": lambda: shelf("shelf_food", 2, ["tin", "jar", "box", "bottle", "sack", "tin"]), "shelf_cloth": lambda: shelf("shelf_cloth", 5, ["cloth", "cloth", "box", "sack"]),
       "shelf_tools": lambda: shelf("shelf_tools", 9, ["tool", "box", "tin", "tool", "bottle"]), "desk": desk,
       "shelf_food_b": lambda: shelf("shelf_food_b", 14, ["jar", "sack", "tin", "jar", "box", "bottle"]), "shelf_cloth_b": lambda: shelf("shelf_cloth_b", 23, ["cloth", "box", "cloth", "cloth", "sack"]),
       "shelf_tools_b": lambda: shelf("shelf_tools_b", 31, ["box", "tool", "tin", "bottle", "tool", "jar"])}  # fmt: skip

if __name__ == "__main__":
    run(ALL, "port")
