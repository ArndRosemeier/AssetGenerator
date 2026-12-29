"""Writes the household of a late-Victorian glass palace: its silver, china, copper and
linen, the kitchen range and cabinets, gilt furniture, lanterns, and the capitals and
bases of its etched glass columns.

    python tools/props/palace.py      # writes assets/specs/palace_*.json

Coordinates: metres, Z up, front -Y. What hangs (`settle: false`) has its origin at the
hook. Furniture that stands against a wall has its back near y = 0. The slots in `SHARED` are
left plain on purpose: a game lays one gilding, one etched glass, one cloth and one
walnut over all of them, instead of keeping three maps for every piece.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from console import EBONY, IRON, PAPER, SPECS, WALNUT, spec  # noqa: E402
from hall import BOOKS, LEATHER, SOIL  # noqa: E402

TAU = math.tau


def mat(rgb, rough, metal=0.0, layers=None, **more):
    m = {"base_color": [*rgb, 1], "roughness": rough, "metallic": metal, **more}
    if layers:
        m["pattern"] = {"layers": layers}
    return m


def mottle(rgb, scale, coverage, seed=0, **more):
    return {"mottle": {"color": rgb, "scale": scale, "coverage": coverage, "contrast": 1.6, "seed": seed, **more}}


def cavities(rgb, radius=0.012, **more):
    return {"cavities": {"color": rgb, "radius": radius, **more}}


def edges(rgb, radius=0.004, amount=0.7, **more):
    return {"edges": {"color": rgb, "radius": radius, "breakup": 0.5, "amount": amount, **more}}


GILT = mat([0.78, 0.53, 0.2], 0.28, 1.0, [
    mottle([0.7, 0.46, 0.16], 9, 0.4, roughness=0.36),
    cavities([0.2, 0.11, 0.04], 0.012, roughness=0.6),
    edges([0.95, 0.76, 0.42], 0.004, 0.8, roughness=0.16)])
SILVER = mat([0.66, 0.65, 0.62], 0.2, 1.0, [
    mottle([0.58, 0.56, 0.52], 7, 0.4, roughness=0.27),
    cavities([0.08, 0.07, 0.06], 0.012, roughness=0.6),
    edges([0.86, 0.85, 0.82], 0.004, 0.8, roughness=0.12)])
COPPER = mat([0.72, 0.29, 0.14], 0.27, 1.0, [
    {"cells": {"size": 0.022, "width": 0.004, "color": [0.55, 0.2, 0.09], "amount": 0.45, "relief": -0.0004}},
    mottle([0.56, 0.21, 0.1], 11, 0.35, roughness=0.36),
    mottle([0.4, 0.15, 0.08], 5, 0.2, seed=4, stretch=[1, 1, 0.5], roughness=0.45),
    cavities([0.08, 0.04, 0.02], 0.015, roughness=0.7),
    edges([0.92, 0.5, 0.29], 0.005, 0.8, roughness=0.18)])
TIN = mat([0.5, 0.5, 0.49], 0.42, 1.0, [mottle([0.33, 0.32, 0.3], 20, 0.4, roughness=0.6)])
CHINA = mat([0.8, 0.75, 0.64], 0.16, 0.0, [
    mottle([0.72, 0.65, 0.52], 9, 0.35),
    {"cells": {"size": 0.03, "width": 0.0012, "color": [0.55, 0.47, 0.36], "amount": 0.35}},
    cavities([0.45, 0.36, 0.24], 0.01)])
LEAF = mat([0.12, 0.23, 0.07], 0.5, 0.0, [
    mottle([0.05, 0.12, 0.03], 40, 0.4), edges([0.3, 0.36, 0.14], 0.003, 0.5)])
SAGE = mat([0.24, 0.29, 0.17], 0.8, 0.0, [
    mottle([0.12, 0.15, 0.07], 40, 0.45), mottle([0.42, 0.42, 0.26], 25, 0.2, seed=3)])
STEM = mat([0.25, 0.24, 0.11], 0.8, 0.0, [mottle([0.13, 0.12, 0.05], 50, 0.4)])
LAVENDER = mat([0.2, 0.09, 0.32], 0.85, 0.0, [mottle([0.38, 0.22, 0.5], 60, 0.45), mottle([0.09, 0.04, 0.15], 70, 0.3, seed=2)])
TWINE = mat([0.46, 0.34, 0.2], 0.9, 0.0, [{"grain": {"spacing": 0.004, "axis": "z", "color": [0.24, 0.16, 0.08], "amount": 0.6}}])
WAX = mat([0.86, 0.76, 0.56], 0.42, 0.0, [mottle([0.94, 0.86, 0.68], 25, 0.4)])
FLAME = mat([1.0, 0.56, 0.16], 0.5, 0.0, emission=6)
LAMPLIGHT = mat([1.0, 0.68, 0.32], 0.4, 0.0, [mottle([1.0, 0.82, 0.52], 14, 0.4)], emission=2.4)
EMBER = mat([1.0, 0.3, 0.05], 0.6, 0.0, [mottle([0.3, 0.05, 0.01], 26, 0.45)], emission=3)
CRYSTAL = mat([0.88, 0.92, 0.93], 0.04, 0.0, alpha=0.3)
WATER = mat([0.7, 0.8, 0.76], 0.05, 0.0, alpha=0.3)
WINE = mat([0.2, 0.012, 0.03], 0.08, 0.0)
LINEN = mat([0.7, 0.64, 0.52], 0.9, 0.0, [
    {"grain": {"spacing": 0.006, "axis": "x", "color": [0.55, 0.48, 0.36], "amount": 0.35}},
    mottle([0.8, 0.75, 0.64], 12, 0.4), cavities([0.36, 0.3, 0.2], 0.01)])
RED_LINEN = mat([0.36, 0.05, 0.05], 0.9, 0.0, [
    {"grain": {"spacing": 0.006, "axis": "x", "color": [0.2, 0.025, 0.025], "amount": 0.4}}])
OLIVEWOOD = mat([0.34, 0.17, 0.07], 0.55, 0.0, [
    {"grain": {"spacing": 0.007, "axis": "x", "warp": 2, "color": [0.17, 0.075, 0.03], "amount": 0.7}},
    edges([0.52, 0.31, 0.15], 0.004, 0.5), cavities([0.08, 0.04, 0.015])])
ENAMEL = mat([0.055, 0.075, 0.12], 0.3, 0.1, [
    mottle([0.035, 0.045, 0.075], 7, 0.45, roughness=0.42),
    edges([0.24, 0.27, 0.33], 0.005, 0.7), cavities([0.012, 0.014, 0.02], 0.02)])
CAST = mat([0.05, 0.05, 0.054], 0.42, 0.75, [
    mottle([0.09, 0.075, 0.065], 14, 0.35, roughness=0.6),
    cavities([0.012, 0.01, 0.008], 0.02), edges([0.3, 0.3, 0.32], 0.005, 0.8, roughness=0.28)])
ONION = mat([0.24, 0.06, 0.12], 0.35, 0.0, [
    {"grain": {"spacing": 0.007, "axis": "radial", "color": [0.42, 0.18, 0.22], "amount": 0.4}},
    mottle([0.46, 0.24, 0.2], 18, 0.3)])
ROSY = mat([0.8, 0.42, 0.33], 0.5, 0.0, [mottle([0.86, 0.6, 0.26], 9, 0.4)])
DAMASK = mat([0.62, 0.55, 0.43], 0.72)
ETCHED = mat([0.4, 0.52, 0.6], 0.2)


def lathe(profile, slot, sides=36, **more):
    return {"lathe": {"profile": [list(p) for p in profile]}, "slot": slot, "segments": sides, "bevel": False, **more}


def ring(r, z, t, slot="gilt", **more):
    return {"torus": {"centre": [0, 0, z], "radius": r, "thickness": t, "axis": "z"}, "slot": slot, "bevel": False, **more}


def tube(path, r, slot, **more):
    return {"tube": {"path": [list(p) for p in path], "radius": r}, "slot": slot, "bevel": False, **more}


def ball(c, r, slot, sides=16, **more):
    return {"sphere": {"centre": list(c), "radius": r}, "slot": slot, "segments": sides, "bevel": False, **more}


def box(lo, hi, slot, **more):
    return {"box": {"lower": list(lo), "upper": list(hi)}, "slot": slot, **more}


def soft(profile, times=2):
    """`profile` with its corners cut off twice, so that a turned belly is a curve."""
    for _ in range(times):
        out = [profile[0]]
        for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
            out += [(0.75 * r0 + 0.25 * r1, 0.75 * z0 + 0.25 * z1), (0.25 * r0 + 0.75 * r1, 0.25 * z0 + 0.75 * z1)]
        profile = [*out, profile[-1]]
    return [(round(r, 5), round(z, 5)) for r, z in profile]


def thin(path, r, slot, sides=5, **more):
    """A straight-sided wire: few triangles, for what is repeated by the hundred."""
    return {"tube": {"path": [list(p) for p in path], "radius": r, "smooth": False}, "slot": slot, "bevel": False, "segments": sides, **more}


def radius_at(profile, z):
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if min(z0, z1) <= z <= max(z0, z1) and z0 != z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return profile[-1][0]


def spray(profile, z0, z1, count, scale=1.0, bloom="rosy"):
    """Painted sprays laid on a turned body: a gilt stem that climbs and curls, leaves and a
    flower, `count` times round. Raised a hair so they catch the light as enamel does."""
    def on(a, z, off=0.0004):
        r = radius_at(profile, z) + off * scale
        return [r * math.sin(a), -r * math.cos(a), z]
    h = z1 - z0
    out = [thin([on(0.34 * math.sin(t * 2.6), z0 + h * t) for t in [i / 7 for i in range(8)]], 0.0011 * scale, "gilt")]
    for i, t in enumerate((0.2, 0.42, 0.62, 0.8)):
        side = 1 if i % 2 else -1
        a = 0.34 * math.sin(t * 2.6)
        z = z0 + h * t
        out.append(thin([on(a, z), on(a + side * 0.1, z + h * 0.09), on(a + side * 0.2, z + h * 0.06)], 0.0008 * scale, "gilt", 4))
        p = on(a + side * 0.22, z + h * 0.06)
        out.append(ball([0, 0, 0], 0.0062 * scale, "leaf", 8, scale=[1, 0.32, 0.55],
                        rotate=[0, side * -35, math.degrees(a + side * 0.22)], at=p))
    a, z = 0.34 * math.sin(2.6), z1
    for k in range(5):
        b = TAU * k / 5
        p = on(a + 0.0062 * scale * math.sin(b) / max(radius_at(profile, z), 0.02), z + 0.0062 * scale * math.cos(b))
        out.append(ball([0, 0, 0], 0.0046 * scale, bloom, 8, scale=[1, 0.4, 1], rotate=[0, 0, math.degrees(a)], at=p))
    out.append(ball([0, 0, 0], 0.0032 * scale, "gilt", 8, scale=[1, 0.7, 1], rotate=[0, 0, math.degrees(a)], at=on(a, z, 0.0016)))
    return {"group": out, "repeat": {"around": count}}


ALL = []


SHARED = {"gilt", "brass", "silver", "copper", "steel", "tin", "iron", "cast", "enamel", "etched",
          "china", "walnut", "wood", "ebony", "linen", "damask"}


def asset(name, pieces, mats, tri, dim, hangs=False, **more):
    mats = {slot: {k: v for k, v in m.items() if k != "pattern" or slot not in SHARED} for slot, m in mats.items()}
    made = spec(f"palace_{name}", pieces, mats, max_tri=tri, max_dim=dim, base=not hangs, **more)
    ALL.append({**made, "textures": {"texels_per_metre": 1024, "max_size": 256}})


# ---------------------------------------------------------------- china, silver and glass

def tureen():
    body = soft([(0.075, 0.034), (0.1, 0.045), (0.15, 0.085), (0.172, 0.13), (0.165, 0.175), (0.152, 0.2), (0.166, 0.215)])
    lid = [(0.168, 0.215), *soft([(0.168, 0.224), (0.15, 0.24), (0.11, 0.266), (0.06, 0.284), (0.022, 0.29), (0.014, 0.3), (0.012, 0.306)])]
    handle = [[0.158, 0, 0.115], [0.2, 0, 0.1], [0.238, 0, 0.128], [0.24, 0, 0.172], [0.21, 0, 0.196], [0.175, 0, 0.186], [0.158, 0, 0.19]]
    p = [
        lathe([(0.098, 0), (0.1, 0.008), (0.088, 0.014), (0.062, 0.022), (0.056, 0.03), (0.076, 0.038)], "china", 40),
        lathe(body, "china", 48), lathe(lid, "china", 48),
        ring(0.1, 0.006, 0.0035), ring(0.0585, 0.026, 0.004), ring(0.1665, 0.2135, 0.0042), ring(0.1525, 0.2005, 0.0025),
        ring(0.1505, 0.2405, 0.0022), ring(0.1665, 0.226, 0.002),
        tube(handle, 0.0085, "gilt", mirror="x"),
        ball([0.24, 0, 0.17], 0.012, "gilt", 12, mirror="x"), ball([0.158, 0, 0.115], 0.013, "gilt", 12, mirror="x"),
        lathe([(0.01, 0.3), (0.02, 0.306), (0.012, 0.312), (0.02, 0.322), (0.024, 0.333), (0.016, 0.345), (0.005, 0.352)], "gilt", 20),
        spray(body, 0.06, 0.175, 6, 1.7), spray(lid, 0.23, 0.272, 6, 1.1, "gilt"),
        {"group": [lathe([(0.012, 0), (0.007, 0.006), (0.0, 0.03)], "gilt", 8, rotate=[78, 0, 0], at=[0, -0.06, 0.036])], "repeat": {"around": 14}},
    ]
    asset("tureen", p, {"china": CHINA, "gilt": GILT, "leaf": LEAF, "rosy": ROSY}, 30000, 0.6)


def teapot():
    body = soft([(0.05, 0.012), (0.075, 0.022), (0.105, 0.06), (0.108, 0.09), (0.09, 0.125), (0.062, 0.145), (0.052, 0.15)])
    p = [
        lathe([(0.055, 0), (0.057, 0.006), (0.045, 0.012), (0.052, 0.018)], "china", 32), lathe(body, "china", 40),
        lathe([(0.055, 0.15), (0.055, 0.155), (0.045, 0.166), (0.02, 0.176), (0.008, 0.18)], "china", 32),
        ball([0, 0, 0.187], 0.012, "gilt"), ring(0.0545, 0.152, 0.003), ring(0.056, 0.004, 0.0025), ring(0.0475, 0.166, 0.0014),
        {"tube": {"path": [[0.09, 0, 0.055], [0.135, 0, 0.07], [0.16, 0, 0.11], [0.19, 0, 0.145]], "radius": 0.0135}, "slot": "china", "bevel": False, "segments": 14},
        {"torus": {"centre": [0, 0, 0], "radius": 0.0135, "thickness": 0.0025, "axis": "z"}, "slot": "gilt", "bevel": False, "rotate": [0, 45, 0], "at": [0.189, 0, 0.1445]},
        ball([0.095, 0, 0.056], 0.021, "china", 14),
        tube([[-0.092, 0, 0.12], [-0.135, 0, 0.14], [-0.165, 0, 0.11], [-0.155, 0, 0.065], [-0.1, 0, 0.05]], 0.0065, "gilt"),
        spray(body, 0.04, 0.12, 5, 1.25),
    ]
    asset("teapot", p, {"china": CHINA, "gilt": GILT, "leaf": LEAF, "rosy": ROSY}, 24000, 0.45)


def cup():
    saucer = [(0.04, 0.0), (0.042, 0.004), (0.065, 0.007), (0.092, 0.017), (0.0935, 0.0195), (0.09, 0.0195), (0.064, 0.0105), (0.03, 0.009)]
    body = [(0.026, 0.009), (0.028, 0.013), *soft([(0.022, 0.018), (0.036, 0.028), (0.05, 0.05), (0.055, 0.078)])]
    p = [
        lathe(saucer, "china", 40), lathe([*body, (0.057, 0.0805), *soft([(0.0525, 0.0795), (0.047, 0.052), (0.032, 0.03), (0.0, 0.027)], 1)], "china", 36),
        ring(0.0925, 0.0188, 0.0018), ring(0.0549, 0.0797, 0.0017), ring(0.0272, 0.0125, 0.0014),
        tube([[0.053, 0, 0.069], [0.076, 0, 0.074], [0.084, 0, 0.058], [0.07, 0, 0.041], [0.046, 0, 0.04]], 0.0033, "gilt"),
        lathe([(0.049, 0.064), (0.0, 0.0655)], "tea", 28), spray(body, 0.032, 0.066, 4, 0.75),
    ]
    asset("cup", p, {"china": CHINA, "gilt": GILT, "leaf": LEAF, "rosy": ROSY, "tea": mat([0.16, 0.055, 0.015], 0.06)}, 16000, 0.2)


def napkin(at, turn=0):
    """A rolled linen napkin drawn through a gilt ring."""
    return {"group": [
        {"loft": {"sections": [[-0.085, 0.012, 0.03], [-0.05, 0.016, 0.026], [-0.012, 0.016, 0.018], [0.012, 0.016, 0.018], [0.05, 0.017, 0.029], [0.09, 0.009, 0.041]], "power": 2.6},
         "slot": "linen", "bevel": False, "segments": 24},
        {"loft": {"sections": [[-0.07, 0.007, 0.018], [0.0, 0.01, 0.013], [0.08, 0.006, 0.026]], "power": 2.4}, "slot": "linen", "bevel": False, "segments": 18, "at": [0.004, -0.012, 0]},
        {"torus": {"centre": [0, 0, 0], "radius": 0.02, "thickness": 0.0042, "axis": "z"}, "slot": "gilt", "bevel": False, "scale": [1.05, 0.98, 2.2]},
    ], "rotate": [90, 0, 90 + turn], "at": at}


def fork(x, y=0.0):
    tines = [{"cylinder": {"a": [-0.0085 + 0.0057 * i, 0.05, 0.004], "b": [-0.0085 + 0.0057 * i, 0.098, 0.0065], "radius": 0.0016, "radius_b": 0.0011},
              "slot": "silver", "bevel": False, "segments": 6} for i in range(4)]
    return {"group": [{"loft": {"sections": [[-0.1, 0.0016, 0.0085], [-0.085, 0.002, 0.0095], [-0.03, 0.002, 0.0038], [0.02, 0.002, 0.0036], [0.04, 0.0018, 0.0105], [0.053, 0.0015, 0.011]],
                                "power": 2.4}, "slot": "silver", "bevel": False, "segments": 12, "rotate": [-90, 0, 0], "at": [0, 0, 0.0035]}, *tines], "at": [x, y, 0]}


def knife(x, y=0.0):
    return {"group": [
        {"loft": {"sections": [[-0.11, 0.003, 0.007], [-0.1, 0.004, 0.0095], [-0.03, 0.0035, 0.0065], [-0.01, 0.003, 0.0055]], "power": 2.4}, "slot": "silver", "bevel": False,
         "segments": 12, "rotate": [-90, 0, 0], "at": [0, 0, 0.004]},
        {"extrude": {"outline": [[-0.006, -0.01], [0.007, -0.01], [0.01, 0.05], [0.007, 0.098], [-0.001, 0.108], [-0.006, 0.09]], "height": 0.0016}, "slot": "silver", "at": [0, 0, 0.003]}],
        "at": [x, y, 0]}


PLATE = [(0.07, 0.0), (0.072, 0.004), (0.098, 0.008), (0.138, 0.019), (0.1395, 0.0215), (0.136, 0.0215), (0.096, 0.0125), (0.03, 0.0095)]


def plates():
    dinner = [lathe(PLATE, "china", 48), ring(0.1382, 0.0208, 0.0019), ring(0.0965, 0.0127, 0.0009),
              {"group": [ball([0, -0.118, 0.0168], 0.0052, "leaf", 8, scale=1, rotate=[0, 0, 0])], "scale": [1, 1, 1], "repeat": {"around": 12}}]
    dinner = dinner[:3] + [{"group": [
        tube([[-0.018, -0.114, 0.0163], [0.0, -0.121, 0.0182], [0.018, -0.114, 0.0163]], 0.0009, "gilt", segments=5),
        ball([0, 0, 0], 0.006, "leaf", 8, scale=[1, 0.55, 0.2], rotate=[0, 0, 25], at=[0.011, -0.111, 0.0158]),
        ball([0, 0, 0], 0.0045, "rosy", 8, scale=[1, 1, 0.3], at=[-0.003, -0.112, 0.016])], "repeat": {"around": 10}}]
    mats = {"china": CHINA, "gilt": GILT, "leaf": LEAF, "rosy": ROSY}
    asset("setting", [*dinner, napkin([0, 0.0, 0.031], 12), fork(-0.175), knife(0.172)], {**mats, "linen": LINEN, "silver": SILVER}, 24000, 0.45)
    stack = []
    for i in range(9):
        turn, dx = (i * 47) % 360, 0.003 * math.sin(i * 2.1)
        stack.append({"group": [lathe(PLATE, "china", 32), ring(0.1382, 0.0208, 0.0019, segments=32)], "rotate": [0, 0, turn], "at": [dx, 0.002 * math.cos(i * 3), 0.0118 * i]})
    asset("plates", stack, {"china": CHINA, "gilt": GILT}, 40000, 0.4)


def goblet():
    cut = [(0.026, 0.09), (0.036, 0.105), (0.041, 0.13), (0.0425, 0.172), (0.0425, 0.18), (0.0395, 0.18), (0.0375, 0.13), (0.031, 0.108), (0.0, 0.1)]
    facets = {"group": [ball([0, 0, 0], 0.009, "crystal", 6, scale=[0.7, 0.35, 1.5], at=[0, -0.0385, 0.128])], "repeat": {"around": 14}}
    p = [lathe([(0.036, 0), (0.0365, 0.003), (0.012, 0.009), (0.0065, 0.018), (0.0055, 0.04), (0.011, 0.052), (0.0055, 0.064), (0.007, 0.084), (0.018, 0.0925)], "crystal", 12),
         lathe(cut, "crystal", 28), facets,
         {"group": [ball([0, 0, 0], 0.007, "crystal", 6, scale=[0.7, 0.35, 1.4], at=[0, -0.036, 0.109])], "repeat": {"around": 14, "start": 12.9}},
         ring(0.041, 0.1802, 0.0011), lathe([(0.0365, 0.118), (0.037, 0.146), (0.0, 0.147)], "wine", 24)]
    asset("goblet", p, {"crystal": CRYSTAL, "gilt": GILT, "wine": WINE}, 12000, 0.25)


def tray():
    w, d = 0.41, 0.25
    base = [[w * math.copysign(abs(math.cos(a)) ** 0.55, math.cos(a)), d * math.copysign(abs(math.sin(a)) ** 0.55, math.sin(a))] for a in [TAU * i / 56 for i in range(56)]]
    rim = [[x, y, 0.03] for x, y in base]
    p = [{"extrude": {"outline": base, "height": 0.007}, "slot": "silver", "at": [0, 0, 0.012]},
         {"extrude": {"outline": [[x * 0.94, y * 0.9] for x, y in base], "height": 0.0012}, "slot": "silver", "at": [0, 0, 0.0187]}]
    # The gallery: a pierced rim of little arches between two rails.
    n = len(base)
    for i in range(n):
        a, b = base[i], base[(i + 1) % n]
        m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
        p.append(thin([[a[0], a[1], 0.016], [m[0] * 1.012, m[1] * 1.02, 0.032], [b[0], b[1], 0.016]], 0.0016, "silver"))
    p.append(thin([[x * 1.012, y * 1.02, 0.034] for x, y in base] + [[rim[0][0] * 1.012, rim[0][1] * 1.02, 0.034]], 0.0042, "silver", 8))
    p.append(thin([[x, y, 0.014] for x, y in base] + [[base[0][0], base[0][1], 0.014]], 0.0055, "silver", 8))
    p.append(tube([[w * 0.99, -0.085, 0.03], [w + 0.03, -0.09, 0.05], [w + 0.055, -0.05, 0.068], [w + 0.06, 0, 0.072], [w + 0.055, 0.05, 0.068], [w + 0.03, 0.09, 0.05], [w * 0.99, 0.085, 0.03]], 0.0075, "silver", mirror="x"))
    for y in (-0.05, 0.0, 0.05):
        p.append(ball([w + 0.057, y, 0.07], 0.0115, "silver", 10, mirror="x"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(lathe([(0.013, 0), (0.016, 0.006), (0.009, 0.013)], "silver", 12, at=[sx * 0.3, sy * 0.17, 0]))
    asset("tray", p, {"silver": SILVER}, 40000, 1.1)


def candles():
    stick = [(0.055, 0), (0.057, 0.006), (0.05, 0.011), (0.03, 0.018), (0.016, 0.03), (0.011, 0.045), (0.017, 0.056), (0.01, 0.068), (0.0085, 0.11),
             (0.014, 0.125), (0.0095, 0.137), (0.012, 0.15), (0.024, 0.158), (0.025, 0.163), (0.014, 0.166)]

    def light(z, h, r=0.0115):
        return [lathe([(r, z), (r * 0.98, z + h * 0.94), (r * 0.8, z + h), (0.004, z + h - 0.002)], "wax", 16),
                tube([[r * 0.95, 0, z + h * 0.93], [r * 1.08, 0, z + h * 0.8], [r * 1.02, 0, z + h * 0.66]], 0.0028, "wax", segments=6),
                {"cylinder": {"a": [0, 0, z + h - 0.003], "b": [0.001, 0, z + h + 0.009], "radius": 0.0011}, "slot": "wick", "segments": 5, "bevel": False},
                lathe([(0.0, z + h + 0.004), (0.0055, z + h + 0.012), (0.0062, z + h + 0.019), (0.0035, z + h + 0.033), (0.0, z + h + 0.047)], "flame", 10)]
    mats = {"gilt": GILT, "wax": WAX, "wick": EBONY, "flame": FLAME}
    asset("candlestick", [lathe(stick, "gilt", 28), *light(0.163, 0.19)], mats, 8000, 0.5)
    p = [lathe([(0.085, 0), (0.088, 0.01), (0.07, 0.018), (0.035, 0.035), (0.02, 0.06), (0.028, 0.08), (0.014, 0.1), (0.012, 0.22), (0.022, 0.24), (0.013, 0.26), (0.018, 0.33), (0.03, 0.34), (0.014, 0.346)], "gilt", 28),
         {"group": light(0.342, 0.17)}]
    arm = [tube([[0.012, 0, 0.245], [0.05, 0, 0.21], [0.1, 0, 0.215], [0.13, 0, 0.255], [0.135, 0, 0.285]], 0.005, "gilt"),
           tube([[0.05, 0, 0.212], [0.062, 0, 0.24], [0.045, 0, 0.255], [0.035, 0, 0.24]], 0.003, "gilt", segments=6),
           lathe([(0.008, 0.283), (0.026, 0.292), (0.027, 0.297), (0.012, 0.3)], "gilt", 16, at=[0.135, 0, 0]),
           {"group": light(0.297, 0.14, 0.0105), "at": [0.135, 0, 0]}]
    p.append({"group": arm, "repeat": {"around": 4, "start": 0}})
    asset("candelabrum", p, mats, 24000, 0.7)


def cloche_and_decanter():
    dome = soft([(0.165, 0.016), (0.166, 0.03), (0.158, 0.07), (0.13, 0.115), (0.085, 0.145), (0.03, 0.158), (0.012, 0.162)])
    p = [lathe([(0.12, 0), (0.125, 0.004), (0.19, 0.012), (0.205, 0.018), (0.2, 0.02), (0.12, 0.014)], "silver", 48), lathe(dome, "silver", 48),
         ring(0.1655, 0.021, 0.004, "silver"), ring(0.2, 0.0185, 0.004, "silver"), ring(0.1585, 0.069, 0.002, "silver"),
         lathe([(0.01, 0.16), (0.018, 0.166), (0.009, 0.174), (0.02, 0.188), (0.014, 0.202), (0.004, 0.208)], "gilt", 20),
         {"group": [ball([0, 0, 0], 0.011, "silver", 8, scale=[1, 0.5, 0.6], at=[0, -0.203, 0.018])], "repeat": {"around": 24}}]
    asset("cloche", p, {"silver": SILVER, "gilt": GILT}, 20000, 0.5)
    p = [lathe([(0.055, 0), *soft([(0.06, 0.006), (0.062, 0.05), (0.055, 0.1), (0.03, 0.135), (0.016, 0.155), (0.0145, 0.2), (0.024, 0.212)], 1)], "crystal", 24),
         lathe([(0.052, 0.008), (0.054, 0.05), (0.048, 0.085), (0.0, 0.086)], "wine", 24),
         lathe([(0.012, 0.2), (0.014, 0.214), (0.008, 0.22), (0.024, 0.24), (0.018, 0.265), (0.0, 0.275)], "crystal", 8), ring(0.0155, 0.156, 0.003),
         {"group": [ball([0, 0, 0], 0.012, "crystal", 6, scale=[0.75, 0.3, 1.5], at=[0, -0.06, 0.04])], "repeat": {"around": 14}}]
    asset("decanter", p, {"crystal": CRYSTAL, "wine": WINE, "gilt": GILT}, 8000, 0.4)


# ---------------------------------------------------------------- copper, bread, herbs and the kitchen

def copperware():
    def handle(length):
        """A flat iron handle with a ring, riveted on, going up from z = 0 to the hook."""
        return [{"extrude": {"outline": [[-0.013, 0], [0.013, 0], [0.0075, 0.06], [0.009, length - 0.03], [0.012, length - 0.01], [-0.012, length - 0.01], [-0.009, length - 0.03], [-0.0075, 0.06]], "height": 0.006},
                 "slot": "iron", "rotate": [90, 0, 0]},
                {"torus": {"centre": [0, -0.003, length + 0.004], "radius": 0.013, "thickness": 0.0035, "axis": "y"}, "slot": "iron", "bevel": False}]
    # Hanging pans: the hook is the origin, the mouth of the pan looks forward.
    for name, r, deep, length in (("saucepan", 0.13, 0.115, 0.2), ("frying_pan", 0.165, 0.05, 0.22), ("sauteuse", 0.105, 0.085, 0.18)):
        body = [(r * 0.86, 0), (r * 0.93, 0.004), (r * 0.97, 0.014), (r, deep * 0.9), (r * 1.035, deep), (r * 1.03, deep + 0.0035), (r * 0.965, deep * 0.9), (r * 0.94, 0.017), (r * 0.8, 0.0085)]
        top = -length - 0.006
        p = [{"group": [lathe(body, "copper", 48), lathe([(r * 0.93, 0.0168), (r * 0.8, 0.0092)][::-1], "tin", 40),
               ring(r * 1.032, deep + 0.0015, 0.004, "copper")], "rotate": [90, 0, 0], "at": [0, 0, top - r * 0.98]},
             {"group": handle(length), "at": [0, -deep * 0.6, top - 0.004]},
             {"group": [ball([0, -0.0065, 0], 0.0052, "copper", 8, at=[x, 0, z]) for x, z in ((-0.007, 0.012), (0.007, 0.012), (0, 0.03))], "at": [0, -deep * 0.6, top - 0.004]}]
        asset(name, p, {"copper": COPPER, "tin": TIN, "iron": IRON}, 12000, 0.75, hangs=True)
    r, h = 0.185, 0.24
    p = [lathe([(r * 0.96, 0), (r, 0.008), (r, h), (r * 1.03, h + 0.004), (r * 1.03, h + 0.01), (r * 0.9, h + 0.01)], "copper", 56),
         ring(r, 0.03, 0.003, "copper"), ring(r * 1.03, h + 0.007, 0.0055, "copper"),
         lathe([(r * 1.0, h + 0.009), (r * 0.99, h + 0.016), (r * 0.8, h + 0.028), (r * 0.35, h + 0.045), (0.02, h + 0.05)], "copper", 56),
         tube([[-0.035, 0, h + 0.048], [-0.035, 0, h + 0.07], [-0.015, 0, h + 0.083], [0.015, 0, h + 0.083], [0.035, 0, h + 0.07], [0.035, 0, h + 0.048]], 0.0055, "brass"),
         tube([[r * 0.99, -0.05, h * 0.74], [r + 0.04, -0.05, h * 0.75], [r + 0.052, 0, h * 0.75], [r + 0.04, 0.05, h * 0.75], [r * 0.99, 0.05, h * 0.74]], 0.0085, "brass", mirror="x"),
         *[ball([r * math.cos(a), r * math.sin(a), h * 0.74 + dz], 0.007, "brass", 8, mirror="x") for a in (-0.27, 0.27) for dz in (-0.016, 0.016)]]
    asset("stockpot", p, {"copper": COPPER, "brass": GILT}, 16000, 0.7)
    p = [lathe([(0.075, 0), *soft([(0.08, 0.006), (0.105, 0.05), (0.108, 0.09), (0.085, 0.15), (0.055, 0.19), (0.052, 0.21), (0.068, 0.24)]), (0.065, 0.243), (0.047, 0.212), (0.05, 0.19), (0.0, 0.18)], "copper", 36),
         ring(0.0665, 0.241, 0.0035, "brass"), ring(0.0545, 0.197, 0.004, "brass"), ring(0.0795, 0.006, 0.004, "brass"),
         tube([[-0.062, 0, 0.232], [-0.11, 0, 0.245], [-0.145, 0, 0.2], [-0.14, 0, 0.13], [-0.1, 0, 0.085]], 0.0075, "brass"),
         {"loft": {"sections": [[0, 0.018, 0.02], [0.03, 0.022, 0.032]], "power": 2}, "slot": "copper", "rotate": [0, 40, 0], "at": [0.05, 0, 0.215], "bevel": False}]
    asset("jug", p, {"copper": COPPER, "brass": GILT}, 12000, 0.4)
    p = [lathe([(0.1, 0), (0.12, 0.006), (0.165, 0.05), (0.18, 0.09), (0.186, 0.1), (0.182, 0.103), (0.158, 0.054), (0.1, 0.012)], "copper", 48), ring(0.184, 0.1015, 0.0045, "brass")]
    for i, (x, y, z, s) in enumerate(((-0.07, -0.05, 0.075, 1), (0.03, -0.085, 0.07, 1.1), (0.095, 0.0, 0.075, 0.95), (0.02, 0.07, 0.08, 1.15), (-0.085, 0.045, 0.078, 1.0), (0.005, -0.005, 0.12, 1.05))):
        k = 0.045 * s
        p.append({"group": [lathe([(0.0, -0.9 * k), (0.55 * k, -0.78 * k), (1.0 * k, -0.1 * k), (0.86 * k, 0.45 * k), (0.4 * k, 0.8 * k), (0.12 * k, 1.05 * k), (0.07 * k, 1.35 * k)], "onion", 20),
                            tube([[0, 0, 1.25 * k], [0.1 * k, 0, 1.55 * k], [0.3 * k, 0, 1.75 * k]], 0.0022, "stem", segments=5)],
                  "rotate": [(i * 37) % 50 - 25, (i * 53) % 60 - 30, i * 70], "at": [x, y, z]})
    asset("onions", p, {"copper": COPPER, "brass": GILT, "onion": ONION, "stem": TWINE}, 16000, 0.5)


def herbs():
    for name, tip, count in (("lavender", "lavender", 26), ("sage", "sage", 16)):
        p = [ring(0.019, -0.121, 0.004, "twine", segments=12), ring(0.0205, -0.113, 0.0042, "twine", segments=12),
             tube([[0, 0, 0], [0.006, 0, -0.05], [0, 0, -0.12]], 0.0022, "twine", segments=5)]
        for i in range(count):
            a, f = i * 2.39996, math.sqrt((i + 0.5) / count)
            ux, uy = math.cos(a), math.sin(a)
            low = 0.34 + 0.09 * math.sin(i * 5.3)
            spread = 0.095 * f
            path = [[ux * 0.022 * f, uy * 0.022 * f, -0.045 + 0.02 * math.sin(i * 3)], [ux * 0.014 * f, uy * 0.014 * f, -0.117], [ux * spread * 0.6, uy * spread * 0.6, -low * 0.7], [ux * spread, uy * spread, -low]]
            path.append([ux * spread * 1.09, uy * spread * 1.09, -low * 1.13])
            p.append(thin(path, 0.0017, "stem", 4))
            lean = [-math.degrees(math.atan2(-uy * spread * 0.4, low * 0.3)), -math.degrees(math.atan2(ux * spread * 0.4, low * 0.3)), 0]
            if name == "lavender":
                for k in range(5):
                    t = k / 4
                    q = [path[3][0] * (0.87 + 0.22 * t), path[3][1] * (0.87 + 0.22 * t), -low * (0.83 + 0.3 * t)]
                    p.append(ball([0, 0, 0], 0.0115 - 0.005 * t, "lavender", 6, scale=[1, 1, 1.35], rotate=[k * 40, k * 25, 0], at=q))
            else:
                for k in range(5):
                    t = k / 4
                    q = [path[2][0] + (path[3][0] - path[2][0]) * t, path[2][1] + (path[3][1] - path[2][1]) * t, path[2][2] + (path[3][2] - path[2][2]) * t]
                    p.append({"blade": {"stations": [[0, 0.002, 0.002, 0.0015], [0.018, 0.0095, 0.0095, 0.0022], [0.04, 0.007, 0.007, 0.0018], [0.055, 0, 0, 0.001]], "grind": 1, "edge": 0.0008},
                              "slot": "sage", "bevel": False, "rotate": [180 - 48 + lean[0] * 0.3, 0, (k * 137 + i * 60) % 360], "at": q})
        asset(f"herbs_{name}", p, {"twine": TWINE, "stem": STEM, tip: LAVENDER if name == "lavender" else SAGE}, 24000, 0.6, hangs=True)


def kitchen_things():
    p = [{"loft": {"sections": [[0, 0.006, 0.0075], [0.12, 0.0065, 0.0065], [0.2, 0.006, 0.0075], [0.235, 0.0075, 0.022], [0.27, 0.008, 0.03], [0.3, 0.0065, 0.026], [0.318, 0.003, 0.012]], "power": 2.2},
          "slot": "wood", "bevel": False, "segments": 20, "rotate": [-90, 0, 0], "at": [0, -0.16, 0.0085],
          "cut": [{"sphere": {"centre": [0, 0.108, 0.052], "radius": 0.047}, "slot": "wood", "segments": 24}]}]
    asset("spoon", p, {"wood": OLIVEWOOD}, 4000, 0.4)

    def drape(x0, x1, slot, t=0.0045):
        """A towel over a worktop's edge: across the top, over the edge and down, in soft folds."""
        line = [(0.2, 0.004), (0.13, 0.009), (0.07, 0.004), (0.012, 0.0055), (-0.004, 0.0), (-0.009, -0.016), (-0.013, -0.09), (-0.007, -0.16), (-0.014, -0.23), (-0.01, -0.285)]
        n = 14
        pieces = []
        for i in range(n):
            a = x0 + (x1 - x0) * i / n
            b = x0 + (x1 - x0) * (i + 1) / n + 0.0004
            pieces.append((a, b))
        out = []
        outline = [[y, z + t] for y, z in line] + [[y + (0.0 if z > -0.002 else t), z + (0 if z > -0.002 else 0)] for y, z in reversed(line)]
        out.append({"extrude": {"outline": outline, "height": x1 - x0}, "slot": slot, "rotate": [90, 0, 90], "at": [x0, 0, 0], "bevel": False})
        return out
    p = []
    for x0, x1, slot in ((-0.15, -0.115, "linen"), (-0.115, -0.1, "red"), (-0.1, -0.09, "linen"), (-0.09, -0.083, "red"), (-0.083, 0.083, "linen"),
                         (0.083, 0.09, "red"), (0.09, 0.1, "linen"), (0.1, 0.115, "red"), (0.115, 0.15, "linen")):
        p += drape(x0, x1, slot)
    asset("towel", p, {"linen": LINEN, "red": RED_LINEN}, 4000, 0.6, hangs=True)

    # A canister and a glass jar of preserves.
    body = [(0.062, 0), (0.066, 0.006), (0.07, 0.03), (0.07, 0.13), (0.064, 0.15), (0.058, 0.156)]
    asset("canister", [lathe(body, "china", 36), lathe([(0.062, 0.155), (0.063, 0.166), (0.04, 0.18), (0.012, 0.186)], "gilt", 32), ball([0, 0, 0.195], 0.012, "gilt"),
                       ring(0.07, 0.03, 0.0022), ring(0.07, 0.13, 0.0022), spray(body, 0.04, 0.115, 4, 1.1)],
          {"china": CHINA, "gilt": GILT, "leaf": LEAF, "rosy": ROSY}, 16000, 0.3)
    fruit = [ball([0, 0, 0], 0.0145, "fruit", 9, at=[0.032 * math.cos(i * 2.4) * (0.4 + 0.6 * ((i * 7) % 5) / 4), 0.032 * math.sin(i * 2.4) * (0.4 + 0.6 * ((i * 7) % 5) / 4), 0.018 + 0.0052 * i]) for i in range(20)]
    asset("preserve", [lathe([(0.046, 0), (0.05, 0.005), (0.052, 0.02), (0.052, 0.12), (0.04, 0.14), (0.04, 0.15)], "crystal", 24), *fruit,
                       lathe([(0.044, 0.146), (0.045, 0.164), (0.03, 0.168)], "cloth", 24), ring(0.0445, 0.15, 0.003, "twine")],
          {"crystal": CRYSTAL, "fruit": mat([0.42, 0.05, 0.03], 0.25, 0, [mottle([0.6, 0.22, 0.05], 30, 0.3)]), "cloth": RED_LINEN, "twine": TWINE}, 12000, 0.3)


def kitchen_range():
    w, d, h = 0.97, 0.62, 0.86
    p = [box([-w, -d, 0.1], [w, 0, h], "cast"), box([-w - 0.03, -d - 0.045, h], [w + 0.03, 0.0, h + 0.035], "cast"),
         box([-w - 0.012, -d - 0.012, 0.09], [w + 0.012, 0.004, 0.13], "brass"),
         box([-w - 0.018, -0.05, h + 0.03], [w + 0.018, -0.006, h + 0.34], "cast"),
         box([-w - 0.045, -0.17, h + 0.33], [w + 0.045, 0.004, h + 0.355], "cast")]
    for x in (-w + 0.09, w - 0.09):
        for y in (-d + 0.08, -0.08):
            p.append(lathe([(0.03, 0), (0.042, 0.02), (0.022, 0.05), (0.045, 0.105)], "brass", 16, at=[x, y, 0]))
    # Hot plates with their rings.
    for x in (-0.66, -0.2, 0.26, 0.7):
        p += [lathe([(0.16, h + 0.034), (0.158, h + 0.041), (0.12, h + 0.0415), (0.118, h + 0.039), (0.09, h + 0.039), (0.088, h + 0.0425), (0.0, h + 0.0425)], "cast", 36, at=[x, -0.33, 0])]
    # Doors: the firebox glows through its bars, the ovens have panels and hinges.
    def door(x0, x1, z0, z1):
        y = -d
        return [box([x0, y - 0.022, z0], [x1, y + 0.01, z1], "cast"), box([x0 + 0.035, y - 0.032, z0 + 0.035], [x1 - 0.035, y - 0.01, z1 - 0.035], "cast"),
                {"torus": {"centre": [(x0 + x1) / 2, y - 0.033, (z0 + z1) / 2], "radius": min(x1 - x0, z1 - z0) * 0.22, "thickness": 0.006, "axis": "y"}, "slot": "brass", "bevel": False},
                ball([(x0 + x1) / 2, y - 0.032, (z0 + z1) / 2], 0.022, "brass", 12, scale=1),
                {"cylinder": {"a": [x0 + 0.012, y - 0.026, z0 + 0.05], "b": [x0 + 0.012, y - 0.026, z0 + 0.12], "radius": 0.011}, "slot": "brass"},
                {"cylinder": {"a": [x0 + 0.012, y - 0.026, z1 - 0.12], "b": [x0 + 0.012, y - 0.026, z1 - 0.05], "radius": 0.011}, "slot": "brass"},
                tube([[x1 - 0.03, y - 0.02, z1 - 0.07], [x1 - 0.03, y - 0.06, z1 - 0.08], [x1 - 0.03, y - 0.065, z1 - 0.2], [x1 - 0.03, y - 0.02, z1 - 0.21]], 0.0075, "brass")]
    p += door(-0.9, -0.3, 0.17, 0.72) + door(0.34, 0.9, 0.17, 0.72)
    p += [box([-0.25, -d - 0.016, 0.17], [0.29, -d + 0.01, 0.72], "cast"), box([-0.19, -d - 0.02, 0.36], [0.23, -d - 0.012, 0.65], "ember", bevel=False)]
    for i in range(8):
        x = -0.175 + 0.056 * i
        p.append({"cylinder": {"a": [x, -d - 0.03, 0.34], "b": [x, -d - 0.03, 0.67], "radius": 0.0085}, "slot": "cast"})
    p += [box([-0.21, -d - 0.036, 0.655], [0.25, -d - 0.014, 0.685], "brass"), box([-0.21, -d - 0.036, 0.325], [0.25, -d - 0.014, 0.355], "brass"),
          box([-0.19, -d - 0.03, 0.2], [0.23, -d - 0.012, 0.3], "cast"), ball([0.02, -d - 0.045, 0.25], 0.016, "brass", 12)]
    # The towel rail and the knobs.
    p += [{"cylinder": {"a": [-w + 0.02, -d - 0.09, 0.79], "b": [w - 0.02, -d - 0.09, 0.79], "radius": 0.013}, "slot": "brass", "segments": 16}]
    for x in (-w + 0.05, 0, w - 0.05):
        p.append(tube([[x, -d + 0.01, 0.77], [x, -d - 0.06, 0.765], [x, -d - 0.09, 0.79]], 0.01, "brass"))
        p.append(ball([x, -d - 0.09, 0.79], 0.021, "brass", 12))
    for i in range(6):
        p.append(box([-0.78 + 0.29 * i, -0.058, h + 0.09], [-0.56 + 0.29 * i, -0.045, h + 0.28], "tile"))
    p.append({"group": [ball([0, -d - 0.0135, 0.11], 0.009, "brass", 8)], "at": [-w + 0.04, 0, 0], "repeat": {"count": 20, "step": [0.0995, 0, 0]}})
    asset("range", p, {"cast": CAST, "brass": GILT, "ember": EMBER, "tile": mat([0.12, 0.25, 0.34], 0.12, 0, [mottle([0.2, 0.38, 0.45], 10, 0.4), edges([0.5, 0.6, 0.62], 0.004)])}, 40000, 2.2)


def cabinets():
    # A base cabinet 1.3 m long, set side by side under a worktop. The top is the game's.
    w, d, h = 0.65, 0.56, 0.82
    p = [box([-w, -d + 0.033, 0.09], [w, 0, h], "enamel"), box([-w + 0.01, -d + 0.08, 0], [w - 0.01, -0.02, 0.1], "cast")]
    for s in (0, 1):
        x0, x1 = (-w + 0.02, -0.01) if s == 0 else (0.01, w - 0.02)
        p += [box([x0, -d, 0.12], [x1, -d + 0.04, 0.59], "enamel"), box([x0, -d, 0.62], [x1, -d + 0.04, 0.795], "enamel"),
              box([x0 + 0.03, -d - 0.008, 0.65], [x1 - 0.03, -d + 0.01, 0.77], "enamel")]
        # A pointed panel, framed in gilt wire.
        cx, half = (x0 + x1) / 2, (x1 - x0) / 2 - 0.07
        arch = [[cx - half, 0.17], [cx - half, 0.4], [cx - half * 0.72, 0.49], [cx, 0.555], [cx + half * 0.72, 0.49], [cx + half, 0.4], [cx + half, 0.17]]
        p.append({"tube": {"path": [[x, -d - 0.003, z] for x, z in [*arch, arch[0]]], "radius": 0.006, "smooth": False}, "slot": "gilt", "bevel": False, "segments": 8})
        p.append(tube([[cx, -d - 0.003, 0.2], [cx, -d - 0.003, 0.36], [cx - half * 0.55, -d - 0.003, 0.45]], 0.0035, "gilt", segments=6))
        p.append(tube([[cx, -d - 0.003, 0.36], [cx + half * 0.55, -d - 0.003, 0.45]], 0.0035, "gilt", segments=6))
        for z in (0.25, 0.33):
            for k in (-1, 1):
                p.append(ball([0, 0, 0], 0.03, "gilt", 10, scale=[1, 0.12, 0.4], rotate=[0, -k * 40, 0], at=[cx + k * 0.032, -d - 0.002, z]))
        p += [ball([cx, -d - 0.028, 0.71], 0.016, "gilt", 14), lathe([(0.012, 0), (0.006, 0.02)], "gilt", 12, rotate=[90, 0, 0], at=[cx, -d - 0.004, 0.71]),
              ball([x1 - 0.035 if s == 0 else x0 + 0.035, -d - 0.01, 0.42], 0.013, "gilt", 12)]
    for x in (-w + 0.012, w - 0.012):
        p.append(lathe([(0.022, 0.1), (0.016, 0.14), (0.0145, 0.7), (0.022, 0.75), (0.024, 0.8)], "gilt", 14, at=[x, -d + 0.012, 0]))
    asset("cabinet", p, {"enamel": ENAMEL, "gilt": GILT, "cast": CAST}, 16000, 1.5)

    # A wall shelf on brackets, 1.6 m: jars and jugs stand on it.
    p = [box([-0.8, -0.24, 0.27], [0.8, 0, 0.3], "wood"), tube([[-0.78, -0.225, 0.345], [0.78, -0.225, 0.345]], 0.006, "gilt")]
    for x in (-0.7, 0.0, 0.7):
        p += [tube([[x, -0.01, 0.02], [x, -0.05, 0.12], [x, -0.12, 0.2], [x, -0.22, 0.265]], 0.01, "gilt"), tube([[x, -0.01, 0.0], [x, -0.012, 0.29]], 0.01, "gilt"),
              tube([[x, -0.02, 0.17], [x, -0.07, 0.19], [x, -0.075, 0.235], [x, -0.04, 0.235]], 0.006, "gilt"), {"cylinder": {"a": [x, -0.225, 0.3], "b": [x, -0.225, 0.345], "radius": 0.006}, "slot": "gilt"}]
    asset("wall_shelf", p, {"wood": WALNUT, "gilt": GILT}, 12000, 1.8, hangs=True)


# ---------------------------------------------------------------- furniture

def cabriole(x, y, top, bow, r=0.024, slot="walnut"):
    """A curved leg from the seat's corner to a small scrolled foot, bowed outward."""
    sx, sy = math.copysign(1, x), math.copysign(1, y)
    return [tube([[x, y, top], [x + sx * bow, y + sy * bow, top * 0.78], [x + sx * bow * 0.4, y + sy * bow * 0.4, top * 0.42], [x - sx * 0.006, y - sy * 0.006, top * 0.12], [x + sx * 0.012, y + sy * 0.012, 0.02]], r, slot),
            ball([x + sx * bow * 0.85, y + sy * bow * 0.85, top * 0.8], r * 1.45, slot, 14), ball([x + sx * 0.014, y + sy * 0.014, 0.022], r * 0.95, slot, 12),
            ring(r * 1.05, 0, 0.0045, "gilt", at=[x - sx * 0.004, y - sy * 0.004, top * 0.16]),
            ball([x + sx * bow * 1.35, y + sy * bow * 1.35, top * 0.82], 0.011, "gilt", 10)]


def seats():
    # Dining chair: faces -Y, the back at +Y.
    legs = []
    for x in (-0.22, 0.22):
        legs += cabriole(x, -0.21, 0.42, 0.028)
        legs += [tube([[x * 0.95, 0.2, 0.44], [x * 0.95, 0.215, 0.24], [x * 0.98, 0.25, 0.024]], 0.02, "walnut"), ball([x * 0.98, 0.25, 0.022], 0.0228, "walnut", 12),
                 tube([[x * 0.95, 0.2, 0.42], [x * 0.98, 0.225, 0.6], [x * 0.98, 0.262, 0.85], [x * 0.8, 0.29, 1.0], [x * 0.42, 0.302, 1.075], [0, 0.306, 1.09]], 0.021, "walnut")]
    rail = {"loft": {"sections": [[0.385, 0.235, 0.255], [0.44, 0.235, 0.26]], "power": 5}, "slot": "walnut", "segments": 32, "bevel": False}
    seat = {"loft": {"sections": [[0.435, 0.222, 0.246], [0.47, 0.231, 0.255], [0.497, 0.215, 0.238], [0.513, 0.16, 0.18], [0.519, 0.06, 0.07], [0.52, 0, 0]], "power": 4}, "slot": "damask", "segments": 40, "bevel": False}
    back = {"group": [{"loft": {"sections": [[0.0, 0.016, 0.1], [0.03, 0.024, 0.155], [0.14, 0.03, 0.178], [0.3, 0.031, 0.182], [0.4, 0.025, 0.155], [0.45, 0.018, 0.1], [0.462, 0.008, 0.04]], "power": 2.6}, "slot": "damask", "segments": 36, "bevel": False}],
            "rotate": [-9, 0, 0], "at": [0, 0.223, 0.58]}
    frame = {"group": [tube([[-0.1, -0.022, 0.0], [-0.165, -0.022, 0.05], [-0.187, -0.022, 0.18], [-0.186, -0.022, 0.32], [-0.15, -0.022, 0.42], [-0.07, -0.022, 0.462], [0, -0.022, 0.468],
                             [0.07, -0.022, 0.462], [0.15, -0.022, 0.42], [0.186, -0.022, 0.32], [0.187, -0.022, 0.18], [0.165, -0.022, 0.05], [0.1, -0.022, 0.0], [0, -0.022, -0.008], [-0.1, -0.022, 0.0]], 0.0075, "gilt")],
             "rotate": [-9, 0, 0], "at": [0, 0.223, 0.58]}
    crest = [ball([0, 0.3, 1.1], 0.028, "gilt", 14, scale=1), *[ball([0, 0, 0], 0.034, "gilt", 10, scale=[1, 0.3, 0.42], rotate=[0, -k * 24, 0], at=[k * 0.05, 0.3, 1.098]) for k in (-1, 1)],
             *[ball([0, 0, 0], 0.028, "gilt", 10, scale=[1, 0.3, 0.42], rotate=[0, k * 14, 0], at=[k * 0.1, 0.3, 1.078]) for k in (-1, 1)]]
    nails = {"group": [ball([0, -0.2365, 0.44], 0.0052, "gilt", 6)], "at": [-0.2, 0, 0], "repeat": {"count": 17, "step": [0.025, 0, 0]}}
    mats = {"walnut": WALNUT, "gilt": GILT, "damask": DAMASK}
    asset("chair", [*legs, rail, seat, back, frame, *crest, nails,
                    ball([0, 0, 0], 0.045, "gilt", 12, scale=[1, 0.2, 0.42], at=[0, -0.237, 0.412])], mats, 30000, 1.3)

    # Wing-backed armchair.
    p = []
    for x in (-0.31, 0.31):
        p += cabriole(x, -0.31, 0.27, 0.025, 0.028)
        p += [tube([[x, 0.3, 0.28], [x, 0.33, 0.12], [x, 0.36, 0.026]], 0.025, "walnut"), ball([x, 0.36, 0.022], 0.0266, "walnut", 12)]
    p += [{"loft": {"sections": [[0.25, 0.36, 0.38], [0.36, 0.365, 0.385]], "power": 5}, "slot": "damask", "segments": 36, "bevel": False},
          {"loft": {"sections": [[0.35, 0.3, 0.27], [0.4, 0.315, 0.285], [0.46, 0.31, 0.28], [0.495, 0.25, 0.225], [0.505, 0.1, 0.09], [0.507, 0, 0]], "power": 4, }, "at": [0, -0.055, 0], "slot": "damask", "segments": 40, "bevel": False},
          {"group": [{"loft": {"sections": [[0.0, 0.07, 0.31], [0.25, 0.085, 0.335], [0.55, 0.075, 0.33], [0.68, 0.06, 0.27], [0.735, 0.03, 0.13], [0.742, 0, 0]], "power": 3.4}, "slot": "damask", "segments": 40, "bevel": False}],
           "rotate": [-10, 0, 0], "at": [0, 0.27, 0.36]}]
    p.append({"group": [{"loft": {"sections": [[0.33, 0.33, 0.055], [0.55, 0.34, 0.058], [0.61, 0.33, 0.072], [0.655, 0.27, 0.05], [0.665, 0.1, 0.02]], "power": 3}, "slot": "damask", "segments": 32, "bevel": False, "at": [0.33, -0.01, 0]},
                        {"torus": {"centre": [0.33, -0.345, 0.605], "radius": 0.045, "thickness": 0.012, "axis": "y"}, "slot": "walnut", "bevel": False}, ball([0.33, -0.35, 0.605], 0.02, "gilt", 12),
                        tube([[0.33, -0.33, 0.27], [0.345, -0.352, 0.42], [0.33, -0.345, 0.56]], 0.022, "walnut"),
                        {"loft": {"sections": [[0.6, 0.12, 0.045], [0.85, 0.13, 0.05], [1.02, 0.09, 0.045], [1.075, 0.03, 0.02]], "power": 3}, "slot": "damask", "segments": 24, "bevel": False, "rotate": [-6, 0, 0], "at": [0.31, 0.27, 0]}], "mirror": "x"})
    for z in (0.62, 0.78, 0.94):
        for x in ((-0.16, 0, 0.16) if z != 0.78 else (-0.08, 0.08)):
            p.append(ball([x, 0.27 - 0.075 + (z - 0.36) * 0.176, z], 0.014, "gilt", 10))
    p.append({"group": [ball([0, -0.366, 0.3], 0.006, "gilt", 6)], "at": [-0.32, 0, 0], "repeat": {"count": 23, "step": [0.029, 0, 0]}})
    asset("armchair", p, mats, 30000, 1.4)


def tables():
    # A gilt console against a wall: 1.5 m long.
    w, d, h = 0.75, 0.46, 0.86
    p = [box([-w - 0.03, -d - 0.03, h - 0.035], [w + 0.03, 0, h], "etched"), box([-w - 0.02, -d - 0.02, h - 0.052], [w + 0.02, -0.004, h - 0.0335], "gilt"),
         box([-w, -d, h - 0.17], [w, -0.01, h - 0.05], "walnut")]
    for x in (-w + 0.06, 0.0, w - 0.06):
        for y in (-d + 0.05, -0.06):
            if x == 0 and y == -0.06:
                continue
            p.append(lathe([(0.026, 0), (0.034, 0.015), (0.022, 0.04), (0.016, 0.07), (0.021, 0.2), (0.027, 0.42), (0.018, 0.47), (0.032, 0.5), (0.018, 0.53), (0.023, 0.62), (0.03, 0.66), (0.03, h - 0.16)], "gilt", 20, at=[x, y, 0]))
    p += [tube([[-w + 0.06, -d + 0.05, 0.14], [0, -d + 0.05, 0.14], [w - 0.06, -d + 0.05, 0.14]], 0.011, "gilt"), tube([[w - 0.06, -d + 0.05, 0.14], [w - 0.06, -0.06, 0.14]], 0.011, "gilt", mirror="x")]
    leaf = [ball([0, 0, 0], 0.05, "gilt", 10, scale=[1, 0.12, 0.34], rotate=[0, a, 0], at=[x, -d - 0.004, h - 0.11 + dz]) for x, a, dz in ((-0.07, 28, 0.0), (0.07, -28, 0), (-0.15, -18, 0.004), (0.15, 18, 0.004))]
    for cx in (-0.35, 0.35):
        p.append({"group": [*leaf, ball([0, -d - 0.006, h - 0.11], 0.024, "gilt", 12)], "at": [cx, 0, 0]})
    asset("console", p, {"etched": ETCHED, "gilt": GILT, "walnut": WALNUT}, 20000, 1.7)

    # The foot of the supper table: a turned column on three scrolled legs, 0.74 m high.
    p = [lathe([(0.05, 0.12), (0.075, 0.16), (0.06, 0.22), (0.035, 0.3), (0.05, 0.42), (0.062, 0.48), (0.034, 0.56), (0.045, 0.68), (0.13, 0.72), (0.13, 0.74)], "walnut", 28), ring(0.066, 0.2, 0.006), ring(0.06, 0.47, 0.005), ring(0.05, 0.66, 0.005)]
    p.append({"group": [tube([[0.04, 0, 0.2], [0.14, 0, 0.21], [0.24, 0, 0.12], [0.31, 0, 0.03], [0.36, 0, 0.026]], 0.025, "walnut"), ball([0.36, 0, 0.026], 0.026, "gilt", 12)], "repeat": {"around": 3, "start": 90}})
    asset("table_foot", p, {"walnut": WALNUT, "gilt": GILT}, 12000, 0.9)


def bedroom():
    # A half-tester bed, head at +Y.
    w, l = 0.95, 2.15
    p = [box([-w, -l, 0.3], [w, 0, 0.42], "walnut"), box([-w - 0.02, -l - 0.02, 0.36], [w + 0.02, 0.02, 0.385], "gilt")]
    for x, y, h in ((-w, 0, 2.7), (w, 0, 2.7), (-w, -l, 1.15), (w, -l, 1.15)):
        k = h / 2.7
        p += [lathe([(0.05, 0), (0.06, 0.03), (0.035, 0.09), (0.05, 0.26), (0.05, 0.46), (0.032, 0.52), (0.044, 0.6), (0.028, 0.66), (0.026, h * 0.6 + 0.4 * (1 - k)), (0.038, h - 0.14), (0.026, h - 0.1), (0.044, h - 0.05), (0.02, h - 0.01), (0.0, h + 0.05)], "walnut", 20, at=[x, y, 0]),
              ring(0.042, 0.56, 0.007, at=[x, y, 0]), ball([x, y, h + 0.02], 0.045, "gilt", 14)]
    p += [{"loft": {"sections": [[0.41, l / 2 - 0.03, w - 0.02], [0.5, l / 2 - 0.01, w], [0.6, l / 2 - 0.02, w - 0.01], [0.655, l / 2 - 0.1, w - 0.09], [0.665, 0.3, 0.3], [0.666, 0, 0]], "power": 6}, "slot": "damask", "segments": 48, "bevel": False, "at": [0, -l / 2, 0]},
          {"loft": {"sections": [[0.655, 0.07, w - 0.06], [0.68, 0.085, w - 0.04], [0.697, 0.06, w - 0.07]], "power": 4}, "slot": "linen", "segments": 32, "bevel": False, "at": [0, -0.72, 0]}]
    for x in (-0.45, 0.45):
        p.append({"loft": {"sections": [[-0.09, 0.14, 0.27], [-0.05, 0.21, 0.36], [0.02, 0.22, 0.375], [0.07, 0.17, 0.32], [0.09, 0.05, 0.12]], "power": 3}, "slot": "linen", "segments": 32, "bevel": False, "rotate": [24, 0, 0], "at": [x, -0.33, 0.77]})
    # The headboard: a pointed arch padded in damask.
    arch = [[-w + 0.04, 0.4], [w - 0.04, 0.4], [w - 0.04, 1.15], [0.62, 1.42], [0.3, 1.62], [0, 1.78], [-0.3, 1.62], [-0.62, 1.42], [-w + 0.04, 1.15]]
    p += [{"extrude": {"outline": arch, "height": 0.05}, "slot": "damask", "rotate": [90, 0, 0], "at": [0, 0.025, 0]},
          {"tube": {"path": [[x, -0.02, z] for x, z in arch[2:]], "radius": 0.026, "smooth": False}, "slot": "walnut", "bevel": False},
          {"tube": {"path": [[x * 0.93, -0.03, z * 0.965] for x, z in arch[2:]], "radius": 0.009, "smooth": False}, "slot": "gilt", "bevel": False},
          {"extrude": {"outline": [[-w, 0.42], [w, 0.42], [w, 0.8], [0.4, 0.92], [0, 0.98], [-0.4, 0.92], [-w, 0.8]], "height": 0.045}, "slot": "walnut", "rotate": [90, 0, 0], "at": [0, -l + 0.02, 0]},
          ball([0, 0, 1.83], 0.05, "gilt", 14)]
    # The tester: a gilt cornice with curtains gathered to the posts.
    p += [box([-w - 0.05, -0.75, 2.62], [w + 0.05, 0.05, 2.7], "walnut"), box([-w - 0.07, -0.77, 2.6], [w + 0.07, 0.07, 2.625], "gilt")]
    for i in range(9):
        t = i / 8
        for s in (-1, 1):
            x, y = s * (w - 0.0), -0.72 + 0.66 * t
            p.append(tube([[x, y, 2.61], [x + s * 0.01, y + 0.02, 2.0], [x, y * 0.45 - 0.05, 1.42], [x, y * 0.38 - 0.05, 1.3], [x + s * 0.01, y * 0.6 - 0.05, 0.8], [x + s * 0.02, y * 0.75 - 0.04, 0.06]], 0.045, "damask"))
    for s in (-1, 1):
        p.append({"torus": {"centre": [0, 0, 0], "radius": 0.1, "thickness": 0.014, "axis": "z"}, "slot": "gilt", "bevel": False, "scale": [0.75, 1.75, 1], "at": [s * w, -0.2, 1.34]})
    for i in range(16):
        x = -w + 0.06 + (2 * w - 0.12) * i / 15
        p.append(tube([[x, -0.755, 2.61], [x + 0.01, -0.765, 2.5], [x, -0.755, 2.38 - 0.05 * math.sin(i / 15 * math.pi * 3) ** 2]], 0.055, "damask"))
    asset("bed", p, {"walnut": WALNUT, "gilt": GILT, "damask": DAMASK, "linen": LINEN}, 50000, 3.0)

    # A wardrobe with a looking-glass door.
    w, d, h = 0.7, 0.62, 2.35
    p = [box([-w, -d, 0.12], [w, 0, h], "walnut"), box([-w - 0.04, -d - 0.04, 0], [w + 0.04, -0.008, 0.13], "walnut"), box([-w - 0.05, -d - 0.05, h - 0.02], [w + 0.05, -0.008, h + 0.07], "walnut"),
         box([-w - 0.03, -d - 0.03, h - 0.045], [w + 0.03, -0.004, h - 0.0185], "gilt")]
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.012, s * (w - 0.05)))
        cx = (x0 + x1) / 2
        arch = [[x0 + 0.07, 0.3], [x1 - 0.07, 0.3], [x1 - 0.07, 1.75], [cx + 0.13, 1.93], [cx, 2.06], [cx - 0.13, 1.93], [x0 + 0.07, 1.75]]
        p += [box([x0, -d - 0.025, 0.18], [x1, -d + 0.01, h - 0.08], "walnut"),
              {"extrude": {"outline": arch, "height": 0.012}, "slot": "mirror", "rotate": [90, 0, 0], "at": [0, -d - 0.02, 0], "bevel": False},
              {"tube": {"path": [[x, -d - 0.0315, z] for x, z in [*arch, arch[0]]], "radius": 0.013, "smooth": False}, "slot": "gilt", "bevel": False},
              ball([s * 0.045, -d - 0.045, 1.1], 0.018, "gilt", 12)]
        p.append(lathe([(0.04, 0.13), (0.03, 0.2), (0.026, 0.3), (0.03, 1.2), (0.024, 2.1), (0.04, 2.2), (0.04, 2.33)], "walnut", 18, at=[s * (w - 0.01), -d + 0.01, 0]))
    p += [{"extrude": {"outline": [[-0.5, 0], [0.5, 0], [0.32, 0.12], [0.12, 0.2], [0, 0.29], [-0.12, 0.2], [-0.32, 0.12]], "height": 0.05}, "slot": "walnut", "rotate": [90, 0, 0], "at": [0, -d + 0.06, h + 0.05]},
          ball([0, -d + 0.02, h + 0.17], 0.045, "gilt", 14)]
    asset("wardrobe", p, {"walnut": WALNUT, "gilt": GILT, "mirror": mat([0.75, 0.8, 0.82], 0.05, 1.0)}, 16000, 3.0)

    # A dressmaker's form in damask on a turned foot.
    p = [{"loft": {"sections": [[0.92, 0.09, 0.13], [1.0, 0.115, 0.165], [1.1, 0.1, 0.14], [1.2, 0.09, 0.118], [1.32, 0.11, 0.142], [1.42, 0.115, 0.165], [1.5, 0.08, 0.17], [1.545, 0.055, 0.1], [1.57, 0.045, 0.052], [1.63, 0.043, 0.048], [1.635, 0.01, 0.01]], "power": 2.2}, "slot": "damask", "segments": 40, "bevel": False},
         lathe([(0.05, 1.63), (0.052, 1.64), (0.02, 1.655), (0.016, 1.67), (0.025, 1.69), (0.0, 1.715)], "walnut", 20),
         lathe([(0.12, 0.9), (0.12, 0.925), (0.05, 0.93)], "walnut", 28),
         lathe([(0.03, 0.18), (0.045, 0.24), (0.02, 0.3), (0.018, 0.7), (0.032, 0.78), (0.018, 0.85), (0.03, 0.905)], "walnut", 20),
         {"group": [tube([[0.02, 0, 0.24], [0.12, 0, 0.22], [0.21, 0, 0.09], [0.29, 0, 0.022]], 0.018, "walnut"), ball([0.29, 0, 0.022], 0.022, "gilt", 12)], "repeat": {"around": 3, "start": 30}},
         {"torus": {"centre": [0, 0, 0], "radius": 0.1, "thickness": 0.007, "axis": "z"}, "slot": "sash", "bevel": False, "scale": [1.2, 0.92, 2.6], "at": [0, 0, 1.2]}]
    asset("dress_form", p, {"walnut": WALNUT, "gilt": GILT, "damask": DAMASK, "sash": mat([0.2, 0.05, 0.12], 0.6)}, 16000, 1.8)


def linen_room():
    # Folded sheets: a stack with rounded folds at the front, tied with ribbon.
    p, z = [], 0.0
    for i in range(7):
        t = 0.028 + 0.008 * ((i * 5) % 3)
        w, d = 0.2 - 0.004 * ((i * 3) % 4), 0.14 - 0.003 * ((i * 7) % 3)
        o = [[-d, 0.0], [d, 0.0], [d, t], [-d, t], [-d - t * 0.32, t * 0.8], [-d - t * 0.42, t * 0.5], [-d - t * 0.32, t * 0.2]]
        p.append({"extrude": {"outline": [[y, zz + 0.0006] for y, zz in o], "height": 2 * w}, "slot": ("linen", "blue", "linen", "linen", "rose", "linen", "linen")[i], "rotate": [90, 0, 90], "at": [-w, 0, z], "bevel": False})
        z += t + 0.001
    asset("linen", p, {"linen": LINEN, "blue": mat([0.25, 0.36, 0.48], 0.9, 0, [{"grain": {"spacing": 0.006, "axis": "x", "color": [0.17, 0.25, 0.36], "amount": 0.4}}]), "rose": mat([0.5, 0.27, 0.27], 0.9, 0, [{"grain": {"spacing": 0.006, "axis": "x", "color": [0.36, 0.17, 0.18], "amount": 0.4}}])}, 2000, 0.6)
    # A wicker basket with washing in it.
    p = [lathe([(0.2, 0), (0.21, 0.01), (0.2, 0.02), (0.0, 0.021)], "wicker", 32)]
    for i in range(11):
        p.append(ring(0.205 + 0.045 * (i / 10) ** 0.8, 0.018 + 0.029 * i, 0.0145, "wicker", segments=32))
    p += [{"group": [{"cylinder": {"a": [0.208, 0, 0.01], "b": [0.256, 0, 0.32], "radius": 0.009}, "slot": "wicker", "segments": 7, "bevel": False}], "repeat": {"around": 20}},
          tube([[0.25, -0.06, 0.3], [0.285, -0.05, 0.37], [0.29, 0, 0.39], [0.285, 0.05, 0.37], [0.25, 0.06, 0.3]], 0.011, "wicker", mirror="x"), ring(0.254, 0.325, 0.019, "wicker", segments=32)]
    for i, (x, y, r, turn) in enumerate(((-0.08, -0.06, 0.13, 20), (0.09, -0.05, 0.12, 70), (0.02, 0.09, 0.14, 120), (-0.1, 0.07, 0.11, 160), (0.0, -0.01, 0.13, 40))):
        p.append({"loft": {"sections": [[-0.06, r * 0.7, r * 0.9], [0.0, r, r * 1.05], [0.045, r * 0.7, r * 0.85], [0.07, r * 0.25, r * 0.5]], "power": 2.3}, "slot": "linen" if i % 3 else "blue", "segments": 24, "bevel": False, "rotate": [12 * (i - 2), 9 * (2 - i), turn], "at": [x, y, 0.3 + 0.03 * (i == 4)]})
    asset("basket", p, {"wicker": mat([0.38, 0.23, 0.1], 0.7, 0, [{"grain": {"spacing": 0.012, "axis": "x", "color": [0.2, 0.11, 0.04], "amount": 0.6}}, cavities([0.08, 0.04, 0.015]), edges([0.56, 0.38, 0.2])]),
                         "linen": LINEN, "blue": mat([0.25, 0.36, 0.48], 0.9)}, 30000, 0.8)
    # A travelling trunk, and a pair of hat boxes.
    p = [box([-0.45, -0.27, 0.02], [0.45, 0.27, 0.36], "leather"), {"loft": {"sections": [[0.36, 0.272, 0.452], [0.42, 0.272, 0.452], [0.47, 0.235, 0.452], [0.49, 0.12, 0.452], [0.492, 0.02, 0.45]], "power": 7}, "slot": "leather", "segments": 40, "bevel": False}]
    p[1]["scale"] = [1.004, 1.004, 1]
    for x in (-0.3, 0.3):
        p += [box([x - 0.024, -0.279, 0.012], [x + 0.024, 0.279, 0.36], "walnut"), tube([[x, -0.279, 0.36], [x, -0.277, 0.43], [x, -0.225, 0.483], [x, -0.1, 0.502], [x, 0.1, 0.502], [x, 0.225, 0.483], [x, 0.277, 0.43], [x, 0.279, 0.36]], 0.014, "walnut")]
    for x in (-0.45, 0.45):
        for y in (-0.27, 0.27):
            p.append(box([x - 0.03, y - 0.03, 0.0], [x + 0.03, y + 0.03, 0.07], "brass"))
            p.append(box([x - 0.028, y - 0.028, 0.31], [x + 0.028, y + 0.028, 0.35], "brass"))
    p += [box([-0.05, -0.288, 0.29], [0.05, -0.265, 0.41], "brass"), {"torus": {"centre": [0, -0.29, 0.31], "radius": 0.022, "thickness": 0.005, "axis": "y"}, "slot": "brass", "bevel": False},
          tube([[0.455, -0.08, 0.24], [0.485, -0.07, 0.2], [0.49, 0, 0.18], [0.485, 0.07, 0.2], [0.455, 0.08, 0.24]], 0.011, "brass", mirror="x"),
          {"group": [ball([0, -0.271, 0.345], 0.008, "brass", 7)], "at": [-0.42, 0, 0], "repeat": {"count": 12, "step": [0.0764, 0, 0]}}]
    asset("trunk", p, {"leather": LEATHER, "walnut": WALNUT, "brass": GILT}, 16000, 1.1)
    stripe = mat([0.42, 0.5, 0.56], 0.8, 0, [{"grain": {"spacing": 0.03, "axis": "x", "sharpness": 1.2, "warp": 0, "color": [0.7, 0.66, 0.56], "amount": 0.9}}, edges([0.8, 0.76, 0.66], 0.005)])
    p = [lathe([(0.19, 0), (0.192, 0.004), (0.192, 0.16), (0.19, 0.162)], "paper", 40), lathe([(0.199, 0.12), (0.2, 0.19), (0.195, 0.196), (0.0, 0.198)], "band", 40),
         {"group": [lathe([(0.15, 0), (0.152, 0.004), (0.152, 0.13), (0.15, 0.132)], "band", 36), lathe([(0.158, 0.1), (0.159, 0.158), (0.154, 0.163), (0.0, 0.165)], "paper", 36),
                    *[{"loft": {"sections": [[-0.05, 0.012, 0.004], [-0.03, 0.016, 0.02], [0.0, 0.008, 0.008]], "power": 2}, "slot": "sash", "bevel": False, "rotate": [0, k * 80, 20], "at": [0, 0, 0.18]} for k in (-1, 1)]], "at": [0.03, 0.01, 0.198]}]
    asset("hatboxes", p, {"paper": stripe, "band": mat([0.5, 0.36, 0.38], 0.8, 0, [mottle([0.62, 0.5, 0.48], 14, 0.4)]), "sash": mat([0.24, 0.05, 0.12], 0.5)}, 8000, 0.5)


def library():
    for v in range(4):
        p, x, k = [], -0.5, 911 + 377 * v
        slots = ["book_red", "book_green", "book_blue", "book_tan", "vellum"]
        while True:
            k = (k * 1103515245 + 12345) & 0x7FFFFFFF
            w, h, d = 0.03 + (k % 29) / 29 * 0.034, 0.25 + ((k >> 5) % 19) / 19 * 0.13, 0.19 + ((k >> 11) % 7) * 0.008
            if x + w > 0.5:
                break
            slot = slots[(k >> 3) % 5]
            if v == 1 and 0.05 < x < 0.12:   # a few lie flat, with a paper weight
                z = 0.0
                for j in range(4):
                    p.append(box([x + 0.004 * j, -0.225 + 0.006 * j, z], [x + 0.29 + 0.003 * j, -0.02 - 0.005 * (j % 3), z + 0.04 + 0.008 * (j % 2)], slots[(j + v) % 5]))
                    z += 0.0405 + 0.008 * (j % 2)
                p.append(ball([x + 0.14, -0.12, z + 0.034], 0.036, "gilt", 16))
                x += 0.31
                continue
            lean = 0
            r = w * 0.5
            # A round spine, raised bands and gilt lines.
            p.append({"group": [
                {"extrude": {"outline": [[0.001, 0], [w - 0.001, 0], [w - 0.001, -d + 0.01], [w * 0.8, -d + 0.002], [w * 0.5, -d - 0.002], [w * 0.2, -d + 0.002], [0.001, -d + 0.01]], "height": h}, "slot": slot, "bevel": False},
                box([0.004, -d + 0.016, h - 0.006], [w - 0.004, -0.004, h + 0.0062], "page", bevel=False),
                *[thin([[0.0, -d + 0.011, z * h], [w * 0.2, -d + 0.001, z * h], [w * 0.5, -d - 0.0035, z * h], [w * 0.8, -d + 0.001, z * h], [w, -d + 0.011, z * h]], 0.0026, "gilt" if (k >> 7) % 2 else slot, 4) for z in (0.12, 0.3, 0.7, 0.88)],
                *([box([w * 0.22, -d - 0.004, h * 0.5], [w * 0.78, -d + 0.003, h * 0.62], "gilt", bevel=False)] if (k >> 8) % 3 else [])],
                "rotate": [0, lean, 0], "at": [x, -0.012 * ((k >> 13) % 3), 0]})
            x += w + 0.0008
        asset(f"books_{v + 1}", p, {**{b: m for b, m in BOOKS.items() if any(b in json.dumps(q) for q in p)}, "vellum": mat([0.55, 0.45, 0.29], 0.7, 0, [mottle([0.38, 0.28, 0.15], 18, 0.4), edges([0.7, 0.6, 0.42], 0.003)]), "gilt": GILT, "page": PAPER}, 16000, 1.2)
    # One book, lying shut on its side.
    w, h, d = 0.17, 0.24, 0.045
    p = [box([-w / 2, -h / 2, 0], [w / 2, h / 2, 0.005], "book_blue"), box([-w / 2, -h / 2, d - 0.005], [w / 2, h / 2, d], "book_blue"), box([-w / 2 + 0.004, -h / 2 + 0.006, 0.004], [w / 2 - 0.008, h / 2 - 0.006, d - 0.004], "page"),
         {"loft": {"sections": [[0.001, 0.007, h / 2 - 0.0005], [0.012, 0.011, h / 2 - 0.0005], [d - 0.012, 0.011, h / 2 - 0.0005], [d - 0.001, 0.007, h / 2 - 0.0005]], "power": 6}, "slot": "book_blue", "segments": 24, "bevel": False, "at": [-w / 2, 0, 0]},
         *[thin([[-w / 2 - 0.0115, y, 0.008], [-w / 2 - 0.0125, y, d / 2], [-w / 2 - 0.0115, y, d - 0.008]], 0.0022, "gilt", 6) for y in (-0.085, -0.04, 0.04, 0.085)],
         thin([[-w / 2 + 0.02, -h / 2 + 0.018, d + 0.0002], [w / 2 - 0.012, -h / 2 + 0.018, d + 0.0002], [w / 2 - 0.012, h / 2 - 0.018, d + 0.0002], [-w / 2 + 0.02, h / 2 - 0.018, d + 0.0002], [-w / 2 + 0.02, -h / 2 + 0.018, d + 0.0002]], 0.0012, "gilt", 6)]
    asset("book", p, {"book_blue": BOOKS["book_blue"], "gilt": GILT, "page": PAPER}, 6000, 0.4)
    # A lectern with an open book.
    p = [lathe([(0.24, 0), (0.25, 0.02), (0.2, 0.045), (0.09, 0.09), (0.06, 0.14), (0.045, 0.3), (0.062, 0.6), (0.045, 0.8), (0.075, 0.92), (0.05, 0.98)], "walnut", 28), ring(0.065, 0.14, 0.008), ring(0.063, 0.6, 0.007), ring(0.07, 0.915, 0.007),
         {"group": [box([-0.34, -0.25, 0], [0.34, 0.25, 0.028], "walnut"), box([-0.348, -0.27, -0.006], [0.348, -0.243, 0.065], "walnut"), tube([[-0.33, -0.262, 0.066], [0.33, -0.262, 0.066]], 0.006, "gilt"),
                    *[{"extrude": {"outline": [[0, 0], [s * 0.27, 0], [s * 0.275, 0.018], [s * 0.2, 0.034], [s * 0.1, 0.042], [s * 0.03, 0.036], [0, 0.014]][:: s], "height": 0.38}, "slot": "page", "rotate": [90, 0, 0], "at": [0, 0.17, 0.034], "bevel": False} for s in (1, -1)],
                    box([-0.29, -0.222, 0.028], [0.29, 0.184, 0.0365], "book_red"), tube([[0.02, 0.18, 0.06], [0.03, 0.0, 0.0755], [0.02, -0.22, 0.058], [0.022, -0.3, 0.0]], 0.0035, "sash", segments=6)], "rotate": [32, 0, 0], "at": [0, 0, 1.03]}]
    asset("lectern", p, {"walnut": WALNUT, "gilt": GILT, "page": PAPER, "book_red": BOOKS["book_red"], "sash": mat([0.35, 0.03, 0.06], 0.6)}, 16000, 1.5)
    # A library ladder on brass wheels, leaning back: 3.4 m.
    p = [tube([[x, -0.62, 0.05], [x, -0.05, 3.4]], 0.026, "walnut") for x in (-0.24, 0.24)]
    for i in range(1, 12):
        t = i / 12
        p.append(box([-0.24, -0.62 + 0.57 * t - 0.055, 0.05 + 3.35 * t - 0.012], [0.24, -0.62 + 0.57 * t + 0.045, 0.05 + 3.35 * t + 0.012], "walnut"))
    for x in (-0.24, 0.24):
        p += [{"torus": {"centre": [x, -0.625, 0.045], "radius": 0.033, "thickness": 0.012, "axis": "x"}, "slot": "gilt", "bevel": False}, ball([x, -0.625, 0.045], 0.018, "gilt", 10), tube([[x, -0.05, 3.38], [x, 0.0, 3.46], [x, 0.03, 3.4]], 0.014, "gilt")]
    asset("ladder", p, {"walnut": WALNUT, "gilt": GILT}, 8000, 3.6)


# ---------------------------------------------------------------- instruments and lamps

def lantern():
    """Hangs from its ring: a six-sided gilt cage round honey glass, with a pierced crown."""
    p = [{"torus": {"centre": [0, 0, -0.03], "radius": 0.03, "thickness": 0.007, "axis": "y"}, "slot": "gilt", "bevel": False},
         lathe([(0.012, -0.16), (0.03, -0.14), (0.014, -0.11), (0.022, -0.085), (0.008, -0.06)], "gilt", 14),
         lathe([(0.21, -0.31), (0.215, -0.295), (0.17, -0.275), (0.1, -0.22), (0.05, -0.17), (0.02, -0.155)], "gilt", 6),
         lathe([(0.02, -0.86), (0.05, -0.83), (0.1, -0.81), (0.14, -0.79), (0.145, -0.77), (0.13, -0.765)], "gilt", 6),
         lathe([(0.0, -0.97), (0.012, -0.95), (0.022, -0.925), (0.01, -0.9), (0.03, -0.87), (0.018, -0.85)], "gilt", 14),
         lathe([(0.118, -0.768), (0.172, -0.36), (0.182, -0.305), (0.0, -0.3)], "light", 6)]
    side = [tube([[0.135, 0, -0.775], [0.19, 0, -0.37], [0.205, 0, -0.3]], 0.0085, "gilt", segments=8), tube([[0.205, 0, -0.3], [0.245, 0, -0.27], [0.235, 0, -0.225], [0.205, 0, -0.235]], 0.0065, "gilt", segments=8),
            ball([0.19, 0, -0.37], 0.014, "gilt", 8), ball([0.215, 0, -0.262], 0.013, "gilt", 8),
            tube([[0.14, 0, -0.78], [0.165, 0, -0.81], [0.145, 0, -0.835], [0.125, 0, -0.82]], 0.0055, "gilt", segments=6)]
    p.append({"group": side, "repeat": {"around": 6}})
    # Tracery on each pane: a pointed arch and a crossbar.
    c = math.cos(math.pi / 6)
    pane = [{"tube": {"path": [[-0.075, -0.172 * c - 0.003, -0.4], [-0.045, -0.176 * c - 0.003, -0.345], [0, -0.18 * c - 0.003, -0.318], [0.045, -0.176 * c - 0.003, -0.345], [0.075, -0.172 * c - 0.003, -0.4]], "radius": 0.0048}, "slot": "gilt", "bevel": False, "segments": 6},
            tube([[-0.074, -0.162 * c - 0.002, -0.43], [0.074, -0.162 * c - 0.002, -0.43]], 0.0048, "gilt", segments=6),
            tube([[0, -0.12 * c - 0.002, -0.765], [0, -0.163 * c - 0.002, -0.43]], 0.004, "gilt", segments=6),
            tube([[-0.062, -0.13 * c - 0.002, -0.69], [0.062, -0.13 * c - 0.002, -0.69]], 0.0045, "gilt", segments=6)]
    p.append({"group": pane, "repeat": {"around": 6, "start": 0}})
    asset("lantern", p, {"gilt": GILT, "light": LAMPLIGHT}, 20000, 1.1, hangs=True)


def chandelier():
    """Eight arms, honey globes and crystal drops; hangs from its ring, 2.4 m across."""
    p = [{"torus": {"centre": [0, 0, -0.06], "radius": 0.06, "thickness": 0.014, "axis": "y"}, "slot": "gilt", "bevel": False},
         lathe([(0.02, -1.62), (0.06, -1.57), (0.13, -1.5), (0.16, -1.42), (0.1, -1.33), (0.05, -1.28), (0.07, -1.18), (0.12, -1.1), (0.06, -1.02), (0.035, -0.9), (0.05, -0.75), (0.09, -0.68), (0.04, -0.6), (0.03, -0.35), (0.06, -0.28), (0.03, -0.2), (0.02, -0.11)], "gilt", 28),
         lathe([(0.0, -1.95), (0.055, -1.86), (0.085, -1.76), (0.05, -1.66), (0.03, -1.6)], "crystal", 10), ring(0.62, -1.08, 0.014), ring(0.38, -0.62, 0.011)]
    arm = [tube([[0.1, 0, -1.4], [0.35, 0, -1.55], [0.75, 0, -1.5], [1.05, 0, -1.28], [1.13, 0, -1.1]], 0.02, "gilt"), tube([[0.62, 0, -1.53], [0.72, 0, -1.36], [0.6, 0, -1.28], [0.52, 0, -1.36], [0.58, 0, -1.42]], 0.011, "gilt"),
           tube([[0.04, 0, -0.62], [0.3, 0, -0.55], [0.55, 0, -0.8], [0.62, 0, -1.08]], 0.011, "gilt"), tube([[0.62, 0, -1.08], [0.8, 0, -1.1], [0.95, 0, -1.33]], 0.009, "gilt"),
           lathe([(0.02, -1.12), (0.09, -1.08), (0.1, -1.05), (0.06, -1.03)], "gilt", 18, at=[1.13, 0, 0]), lathe([(0.055, -1.035), (0.1, -0.97), (0.115, -0.88), (0.095, -0.79), (0.06, -0.745), (0.066, -0.72)], "light", 18, at=[1.13, 0, 0]),
           ring(0.066, -0.722, 0.008, at=[1.13, 0, 0])]
    for r, z in ((1.13, -1.125), (0.62, -1.085), (0.36, -1.553), (0.8, -1.488)):
        arm += [ball([r, 0, z - 0.025], 0.014, "crystal", 6), lathe([(0.0, z - 0.17), (0.018, z - 0.11), (0.01, z - 0.045), (0.0, z - 0.035)], "crystal", 6, at=[r, 0, 0])]
    p.append({"group": arm, "repeat": {"around": 8}})
    for i in range(24):
        a = TAU * (i + 0.5) / 24
        p.append({"group": [ball([0, 0, -0.03 - 0.032 * j], 0.0125, "crystal", 6) for j in range(4)] + [lathe([(0.0, -0.21), (0.014, -0.175), (0.0, -0.14)], "crystal", 6)], "at": [0.62 * math.cos(a), 0.62 * math.sin(a), -1.08]})
    asset("chandelier", p, {"gilt": GILT, "crystal": mat([0.8, 0.9, 0.95], 0.05, 0.0, alpha=0.55), "light": LAMPLIGHT}, 60000, 2.6, hangs=True)


def weather_works():
    # The weather engine: a glass globe with a cloud in it, on a brass column with dials.
    # A heaped cloud with a level foot, and a stroke of lightning under it.
    cloud = []
    for i in range(34):
        a, f = i * 2.4, math.sqrt((i + 0.5) / 34)
        r = 0.074 - 0.044 * f + 0.008 * math.sin(i * 5.1)
        cloud.append(ball([0.17 * f * math.cos(a), 0.13 * f * math.sin(a), (1.4 + (0.1 * (1 - f) + 0.02 * math.sin(i * 3.3)) * (i % 3) / 2 + r * 0.4) / 0.82], r, "cloud", 12, scale=[1, 1, 0.82]))
    cloud.append(tube([[0.02, 0, 1.38], [0.055, 0.01, 1.31], [0.015, 0.0, 1.29], [0.05, -0.01, 1.21], [0.02, 0, 1.19], [0.035, 0, 1.13]], 0.0045, "light", segments=6))
    p = [lathe([(0.42, 0), (0.43, 0.04), (0.38, 0.07), (0.3, 0.1), (0.28, 0.14)], "walnut", 40), lathe([(0.2, 0.13), (0.22, 0.17), (0.15, 0.24), (0.13, 0.7), (0.19, 0.8), (0.2, 0.86), (0.12, 0.92), (0.15, 1.02), (0.22, 1.08)], "gilt", 36),
         {"sphere": {"centre": [0, 0, 1.38], "radius": 0.33}, "slot": "crystal", "segments": 36, "bevel": False}, *cloud,
         *[{"torus": {"centre": [0, 0, 1.38], "radius": 0.342, "thickness": 0.011, "axis": ax}, "slot": "gilt", "bevel": False} for ax in ("x", "y", "z")],
         lathe([(0.05, 1.7), (0.07, 1.73), (0.03, 1.78), (0.045, 1.82), (0.0, 1.95)], "gilt", 20)]
    for a in (0, 120, 240):
        p.append({"group": [lathe([(0.1, 0), (0.105, 0.02), (0.09, 0.03), (0.085, 0.02)], "gilt", 28), lathe([(0.086, 0.024), (0.0, 0.0245)], "face", 28), {"extrude": {"outline": [[-0.004, -0.02], [0.004, -0.02], [0.0015, 0.068], [-0.0015, 0.068]], "height": 0.003}, "slot": "ebony", "rotate": [0, 0, a * 0.6 + 40], "at": [0, 0, 0.0285]},
                            *[box([0.066 * math.cos(b) - 0.0025, 0.066 * math.sin(b) - 0.0025, 0.0245], [0.066 * math.cos(b) + 0.0025, 0.066 * math.sin(b) + 0.0025, 0.0258], "ebony", bevel=False) for b in [TAU * j / 13 for j in range(13)]]],
                  "rotate": [90, 0, 0], "at": [0, -0.122, 0.48]} if a == 0 else
                 {"group": [tube([[0.1, 0, 0.3], [0.26, 0, 0.32], [0.33, 0, 0.6], [0.3, 0, 1.0], [0.2, 0, 1.1]], 0.022, "copper"), ring(0.03, 0, 0.007, at=[0.33, 0, 0.6]), ball([0.27, 0, 0.33], 0.035, "copper", 12)], "rotate": [0, 0, a - 60]})
    asset("weather_engine", p, {"walnut": WALNUT, "gilt": GILT, "copper": COPPER, "crystal": mat([0.75, 0.88, 0.95], 0.04, alpha=0.22), "cloud": mat([0.72, 0.76, 0.84], 0.95, 0, [mottle([0.4, 0.45, 0.58], 9, 0.45)]), "face": PAPER, "ebony": EBONY, "light": LAMPLIGHT}, 40000, 2.1)
    # Glassware of the laboratory on a brass stand.
    blue, amber = mat([0.05, 0.25, 0.5], 0.08), mat([0.6, 0.25, 0.04], 0.08)
    p = [{"group": [lathe([(0.055, 0), (0.06, 0.006), (0.052, 0.045), (0.016, 0.13), (0.015, 0.17), (0.02, 0.175)], "crystal", 24), lathe([(0.053, 0.006), (0.046, 0.045), (0.036, 0.066), (0.0, 0.0665)], "blue", 24)], "at": [-0.2, -0.02, 0]},
         {"group": [ball([0, 0, 0.21], 0.07, "crystal", 24), lathe([(0.014, 0.27), (0.013, 0.36), (0.019, 0.365)], "crystal", 16), lathe([(0.0, 0.147), (0.045, 0.165), (0.0655, 0.21), (0.0, 0.2105)], "amber", 24),
                    ring(0.05, 0.15, 0.005), {"group": [tube([[0.05, 0, 0.15], [0.07, 0, 0.0]], 0.005, "gilt")], "repeat": {"around": 3}}, lathe([(0.03, 0), (0.032, 0.03), (0.012, 0.05), (0.01, 0.075)], "gilt", 16), lathe([(0.0, 0.07), (0.009, 0.092), (0.0, 0.125)], "flame", 10)]},
         tube([[0.0, 0, 0.36], [0.02, 0, 0.42], [0.09, 0, 0.42], [0.15, 0, 0.32], [0.19, 0, 0.2]], 0.007, "crystal"),
         {"group": [lathe([(0.045, 0), (0.05, 0.006), (0.05, 0.12), (0.03, 0.15), (0.017, 0.16), (0.017, 0.19), (0.024, 0.195)], "crystal", 24), lathe([(0.044, 0.006), (0.044, 0.05), (0.0, 0.0505)], "amber", 24)], "at": [0.19, 0, 0]}]
    asset("glassware", p, {"crystal": CRYSTAL, "blue": blue, "amber": amber, "gilt": GILT, "flame": FLAME}, 16000, 0.6)
    # A wheel barometer for a wall: hangs from its ring.
    p = [{"extrude": {"outline": [list(q) for q in soft([(0, -0.96), (0.07, -0.93), (0.05, -0.88), (0.15, -0.82), (0.17, -0.7), (0.13, -0.57), (0.055, -0.48), (0.05, -0.25), (0.085, -0.15), (0.045, -0.08), (0, -0.02), (-0.045, -0.08), (-0.085, -0.15), (-0.05, -0.25), (-0.055, -0.48), (-0.13, -0.57), (-0.17, -0.7), (-0.15, -0.82), (-0.05, -0.88), (-0.07, -0.93), (0, -0.96)])[:-1]], "height": 0.035}, "slot": "walnut", "rotate": [90, 0, 0], "at": [0, 0, 0]},
         {"group": [lathe([(0.13, 0), (0.132, 0.02), (0.115, 0.028), (0.11, 0.016)], "gilt", 40), lathe([(0.112, 0.02), (0.0, 0.0205)], "face", 36), {"extrude": {"outline": [[-0.005, -0.03], [0.005, -0.03], [0.0015, 0.09], [-0.0015, 0.09]], "height": 0.003}, "slot": "ebony", "rotate": [0, 0, 50], "at": [0, 0, 0.0225]}, ball([0, 0, 0.024], 0.008, "gilt", 10)], "rotate": [90, 0, 0], "at": [0, -0.034, -0.7]},
         box([-0.02, -0.043, -0.42], [0.02, -0.032, -0.2], "face"), {"cylinder": {"a": [0, -0.046, -0.41], "b": [0, -0.046, -0.25], "radius": 0.004}, "slot": "sash", "segments": 8}, {"torus": {"centre": [0, -0.017, -0.013], "radius": 0.02, "thickness": 0.005, "axis": "y"}, "slot": "gilt", "bevel": False}]
    asset("barometer", p, {"walnut": WALNUT, "gilt": GILT, "face": PAPER, "ebony": EBONY, "sash": mat([0.5, 0.03, 0.03], 0.3)}, 12000, 1.2, hangs=True)


def clockwork():
    """Three gears of a great clock, each flat to the wall with its axle at the origin."""
    for name, teeth, r, spokes in (("large", 52, 1.1, 6), ("middle", 30, 0.64, 5), ("small", 16, 0.34, 4)):
        depth = 0.075 * (0.7 + 0.3 * r)
        outline = []
        for i in range(teeth):
            for f, rr in ((0.0, r - depth), (0.2, r - depth), (0.32, r), (0.58, r), (0.7, r - depth)):
                a = TAU * (i + f) / teeth
                outline.append([rr * math.cos(a), rr * math.sin(a)])
        inner, hub = r * 0.76, r * 0.2
        holes = []
        for s in range(spokes):
            a0, a1 = TAU * s / spokes + 0.16, TAU * (s + 1) / spokes - 0.16
            arc = [[inner * math.cos(a0 + (a1 - a0) * t / 9), inner * math.sin(a0 + (a1 - a0) * t / 9)] for t in range(10)]
            b0, b1 = TAU * s / spokes + 0.42, TAU * (s + 1) / spokes - 0.42
            back = [[hub * 1.35 * math.cos(b1 + (b0 - b1) * t / 4), hub * 1.35 * math.sin(b1 + (b0 - b1) * t / 4)] for t in range(5)]
            holes.append(arc + back)
        p = [{"group": [{"extrude": {"outline": outline, "height": 0.06, "holes": holes}, "slot": "gilt"}, lathe([(hub, 0.055), (hub * 0.96, 0.085), (hub * 0.6, 0.1), (hub * 0.5, 0.15), (hub * 0.3, 0.17)], "gilt", 32),
                        lathe([(hub * 0.24, 0.16), (hub * 0.22, 0.2), (0.0, 0.21)], "steel", 20), {"torus": {"centre": [0, 0, 0.062], "radius": r * 0.83, "thickness": 0.012, "axis": "z"}, "slot": "gilt", "bevel": False, "segments": 64},
                        {"group": [ball([r * 0.83, 0, 0.066], 0.02, "steel", 8)], "repeat": {"around": spokes * 2}}], "rotate": [90, 0, 0]}]
        asset(f"gear_{name}", p, {"gilt": GILT, "steel": mat([0.3, 0.32, 0.36], 0.25, 1.0)}, 24000, 2.4, hangs=True)


def columns():
    """The turned base and the leafed capital of an etched glass column (0.32 m shaft)."""
    # The capital's origin is the top of the shaft; it reaches 0.95 m up to a square abacus.
    p = [lathe([(0.335, -0.06), (0.375, -0.03), (0.375, 0.0), (0.33, 0.03), (0.32, 0.2), (0.36, 0.45), (0.46, 0.66), (0.6, 0.78), (0.62, 0.8)], "etched", 24),
         ring(0.352, -0.05, 0.022), ring(0.342, 0.05, 0.015), box([-0.68, -0.68, 0.8], [0.68, 0.68, 0.87], "etched"), box([-0.73, -0.73, 0.875], [0.73, 0.73, 0.95], "etched"), box([-0.7, -0.7, 0.862], [0.7, 0.7, 0.883], "gilt")]

    def leaf(h, r0, out, w, slot, start, n):
        mid = {"tube": {"path": [[0, -r0, 0.0], [0, -r0 - out * 0.12, h * 0.5], [0, -r0 - out * 0.55, h * 0.85], [0, -r0 - out, h * 0.93], [0, -r0 - out * 1.05, h * 0.8]], "radius": 0.02}, "slot": slot, "bevel": False}
        lobes = []
        for t, ww, y, z in ((0.2, 0.75, 0.03, 0.22), (0.45, 1.0, 0.1, 0.46), (0.68, 0.92, 0.28, 0.67), (0.88, 0.7, 0.62, 0.84)):
            for s in (-1, 1):
                lobes.append(ball([0, 0, 0], w * 0.62 * ww, slot, 10, scale=[0.95, 0.15, 0.72], rotate=[-8 - 45 * t * t, s * -34, s * 14], at=[s * w * 0.3 * ww, -r0 - out * y + 0.012 + 0.009 * (s > 0), h * z]))
        return {"group": [mid, *lobes], "at": [0, 0, 0.05], "repeat": {"around": n, "start": start}}
    p += [leaf(0.42, 0.335, 0.2, 0.22, "etched", 0, 7), leaf(0.72, 0.34, 0.34, 0.24, "etched", 360 / 14, 7)]
    # Gilt volutes under the corners.
    p.append({"group": [tube([[0, -0.42, 0.45], [0, -0.62, 0.72], [0, -0.82, 0.76], [0, -0.88, 0.67], [0, -0.81, 0.6], [0, -0.75, 0.65], [0, -0.79, 0.69]], 0.026, "gilt"), ball([0, -0.8, 0.67], 0.045, "gilt", 10)], "repeat": {"around": 4, "start": 45}})
    p.append({"group": [ball([0, -0.72, 0.84], 0.055, "gilt", 12), *[ball([0, 0, 0], 0.05, "gilt", 10, scale=[1, 0.35, 0.45], rotate=[0, k, 0], at=[0.07 * (1 if k < 0 else -1), -0.72, 0.84]) for k in (-20, 20)]], "repeat": {"around": 4}})
    asset("capital", p, {"etched": ETCHED, "gilt": GILT}, 40000, 1.9, hangs=True)
    p = [{"extrude": {"outline": [[0.72 * math.cos(TAU * (i + 0.5) / 8), 0.72 * math.sin(TAU * (i + 0.5) / 8)] for i in range(8)], "height": 0.16}, "slot": "etched", "bevel": True},
         {"extrude": {"outline": [[0.64 * math.cos(TAU * (i + 0.5) / 8), 0.64 * math.sin(TAU * (i + 0.5) / 8)] for i in range(8)], "height": 0.62}, "slot": "etched", "at": [0, 0, 0.15]},
         {"extrude": {"outline": [[0.7 * math.cos(TAU * (i + 0.5) / 8), 0.7 * math.sin(TAU * (i + 0.5) / 8)] for i in range(8)], "height": 0.09}, "slot": "etched", "at": [0, 0, 0.76]},
         lathe([(0.56, 0.845), (0.585, 0.88), (0.56, 0.92), (0.46, 0.94), (0.44, 0.98), (0.48, 1.01), (0.47, 1.05), (0.36, 1.08), (0.325, 1.14)], "etched", 32), ring(0.445, 0.965, 0.018), ring(0.365, 1.085, 0.02)]
    c = 0.64 * math.cos(math.pi / 8)
    panel = [[-0.17, 0.24], [-0.17, 0.52], [-0.09, 0.62], [0, 0.69], [0.09, 0.62], [0.17, 0.52], [0.17, 0.24], [-0.17, 0.24]]
    p.append({"group": [{"tube": {"path": [[x, -c - 0.004, z] for x, z in panel], "radius": 0.0125, "smooth": False}, "slot": "gilt", "bevel": False, "segments": 8},
                        tube([[0, -c - 0.003, 0.27], [0, -c - 0.003, 0.48], [0, -c - 0.003, 0.6]], 0.008, "etched", segments=6),
                        *[ball([0, 0, 0], 0.055, "etched", 10, scale=[1, 0.2, 0.42], rotate=[0, -k * 42, 0], at=[k * 0.055, -c - 0.002, z]) for z in (0.34, 0.44, 0.53) for k in (-1, 1)]], "repeat": {"around": 8}})
    p.append({"extrude": {"outline": [[0.728 * math.cos(TAU * (i + 0.5) / 8), 0.728 * math.sin(TAU * (i + 0.5) / 8)] for i in range(8)], "height": 0.014}, "slot": "gilt", "at": [0, 0, 0.13]})
    asset("plinth", p, {"etched": ETCHED, "gilt": GILT}, 24000, 1.7)


def flowers_and_pots():
    # A cut-glass vase with its water and stems: the flowers are sculpts of their own.
    p = [lathe([(0.04, 0), *soft([(0.045, 0.006), (0.03, 0.02), (0.05, 0.055), (0.057, 0.09), (0.04, 0.135), (0.034, 0.16), (0.052, 0.19)], 1), (0.049, 0.19), (0.031, 0.16), (0.036, 0.135), (0.05, 0.09), (0.0, 0.03)], "crystal", 20),
         {"group": [ball([0, 0, 0], 0.014, "crystal", 6, scale=[0.7, 0.3, 1.4], at=[0, -0.0555, 0.082])], "repeat": {"around": 12}}, ring(0.0505, 0.19, 0.0018)]
    for i in range(7):
        a = i * 2.4
        p.append(tube([[0.014 * math.cos(a + 2), 0.014 * math.sin(a + 2), 0.036], [0.008 * math.cos(a), 0.008 * math.sin(a), 0.14], [0.055 * math.cos(a), 0.055 * math.sin(a), 0.24]], 0.0026, "stem", segments=6))
        p.append({"blade": {"stations": [[0, 0.003, 0.003, 0.002], [0.02, 0.015, 0.015, 0.0026], [0.045, 0.012, 0.012, 0.002], [0.07, 0, 0, 0.001]], "grind": 0.9, "edge": 0.0008}, "slot": "leaf", "bevel": False,
                  "rotate": [-35 - 9 * (i % 4), 0, math.degrees(a) + 90 + 20], "at": [0.042 * math.cos(a), 0.042 * math.sin(a), 0.19 + 0.006 * (i % 3)]})
    asset("vase", p, {"crystal": CRYSTAL, "gilt": GILT, "stem": STEM, "leaf": LEAF}, 12000, 0.4)
    # A great planter for the conservatory: etched glass banded with gilt, filled with earth.
    p = [lathe([(0.4, 0), (0.43, 0.03), (0.4, 0.07), *soft([(0.33, 0.12), (0.36, 0.17), (0.5, 0.3), (0.6, 0.52), (0.62, 0.72), (0.58, 0.8)]), (0.66, 0.86), (0.67, 0.9), (0.6, 0.905), (0.55, 0.8), (0.0, 0.78)], "etched", 48),
         lathe([(0.56, 0.78), (0.45, 0.83), (0.2, 0.855), (0.0, 0.86)], "soil", 32), ring(0.42, 0.035, 0.018), ring(0.335, 0.125, 0.016), ring(0.585, 0.79, 0.015), ring(0.665, 0.885, 0.018),
         {"group": [ball([0, 0, 0], 0.17, "etched", 14, scale=[0.6, 0.2, 1.05], rotate=[39, 0, 0], at=[0, -0.462, 0.292]), tube([[0, -0.53, 0.36], [0.02, -0.605, 0.52], [0.09, -0.625, 0.62], [0.13, -0.605, 0.56], [0.1, -0.605, 0.51]], 0.01, "gilt", segments=6)], "repeat": {"around": 12}},
         {"group": [tube([[0.61, 0, 0.72], [0.72, 0, 0.74], [0.77, 0, 0.62], [0.7, 0, 0.48], [0.58, 0, 0.45]], 0.026, "gilt"), ball([0.77, 0, 0.62], 0.04, "gilt", 12)], "mirror": "x"}]
    asset("planter", p, {"etched": ETCHED, "gilt": GILT, "soil": SOIL}, 24000, 1.7)


def blooms():
    """Flowers for the vases, their stems' ends at the origin: roses petal by petal, and a
    hydrangea of many small ones."""
    def petal(high, wide, curl, lean, turn, slot, foot=0.004):
        return {"blade": {"stations": [[0, 0.003, 0.003, 0.0014], [high * 0.3, wide * 0.78, wide * 0.78, 0.0016], [high * 0.65, wide, wide, 0.0015], [high * 0.9, wide * 0.72, wide * 0.72, 0.0012], [high, wide * 0.3, wide * 0.3, 0.001]],
                          "grind": 1, "edge": 0.0009, "round": True, "curl": curl}, "slot": slot, "bevel": False, "rotate": [0, -lean, turn], "at": [-foot * math.cos(math.radians(turn)), -foot * math.sin(math.radians(turn)), 0.05]}
    for name, rgb, heart in (("cream", [0.86, 0.79, 0.62], [0.85, 0.62, 0.3]), ("plum", [0.24, 0.02, 0.09], [0.13, 0.008, 0.04])):
        p = [thin([[0, 0, 0], [0.001, 0, 0.03], [0, 0, 0.052]], 0.0026, "leaf", 6), lathe([(0.003, 0.046), (0.0075, 0.052), (0.006, 0.058), (0.0, 0.06)], "leaf", 10),
             lathe([(0.004, 0.055), (0.0095, 0.066), (0.0075, 0.08), (0.0, 0.085)], "petal", 10)]
        for n, high, wide, curl, lean, foot in ((3, 0.032, 0.012, 0.011, 3, 0.007), (4, 0.034, 0.016, 0.015, 13, 0.0075), (5, 0.035, 0.019, 0.02, 27, 0.007), (6, 0.034, 0.02, 0.028, 47, 0.006)):
            p += [petal(high, wide, curl, lean + 3 * (k % 2), 360 * k / n + n * 17, "petal", foot) for k in range(n)]
        p += [{"blade": {"stations": [[0, 0.002, 0.002, 0.001], [0.012, 0.004, 0.004, 0.0014], [0.03, 0, 0, 0.0008]], "grind": 1, "edge": 0.0006}, "slot": "leaf", "bevel": False, "rotate": [0, -96, 72 * k], "at": [0, 0, 0.051]} for k in range(5)]
        asset(f"rose_{name}", p, {"leaf": LEAF, "petal": mat(rgb, 0.65, 0, [{"gradient": {"color": heart, "axis": "z", "from": 0.05, "to": 0.075, "amount": 0.7}}, edges([min(1, c * 1.25 + 0.03) for c in rgb], 0.002, 0.5)])}, 12000, 0.2, hangs=True)
    p = [thin([[0, 0, 0], [0, 0, 0.06]], 0.0035, "leaf", 6), ball([0, 0, 0.1], 0.047, "leaf", 12)]
    count = 74
    for i in range(count):
        z = 1 - 1.72 * (i + 0.5) / count
        r, a = math.sqrt(1 - z * z), i * 2.39996
        size = 0.0125 + 0.002 * math.sin(i * 7.7)
        q = [0.055 * r * math.cos(a), 0.055 * r * math.sin(a), 0.1 + 0.05 * z]
        p.append({"group": [ball([0, 0, 0], size * 0.75, "petal", 6, scale=[1, 0.85, 0.2], rotate=[0, -14, math.degrees(b)], at=[size * 0.72 * math.cos(b), size * 0.72 * math.sin(b), 0.002]) for b in (0, TAU / 4, TAU / 2, 3 * TAU / 4)]
                  + [ball([0, 0, 0.003], 0.0022, "heart", 5)], "rotate": [0, math.degrees(math.acos(z)), math.degrees(a)], "at": q})
    asset("hydrangea", p, {"leaf": LEAF, "petal": mat([0.8, 0.8, 0.72], 0.7, 0, [mottle([0.62, 0.72, 0.56], 30, 0.35), mottle([0.88, 0.72, 0.72], 22, 0.2, seed=6)]), "heart": mat([0.6, 0.5, 0.15], 0.7)}, 16000, 0.25, hangs=True)


def bread():
    """A slashed loaf with two slices off it, and the board it lies on."""
    crust = mat([0.4, 0.17, 0.05], 0.75, 0, [
        mottle([0.22, 0.075, 0.02], 22, 0.45), mottle([0.6, 0.34, 0.13], 14, 0.3, seed=4),
        {"facing": {"color": [0.8, 0.72, 0.56], "angle": 30, "soft": 25, "breakup": 0.8, "scale": 40, "amount": 0.55}}, cavities([0.62, 0.4, 0.18], 0.012)])
    crumb = mat([0.76, 0.6, 0.36], 0.9, 0, [{"spots": {"size": 0.006, "spacing": 0.011, "density": 0.6, "color": [0.55, 0.38, 0.18]}}, mottle([0.84, 0.72, 0.5], 20, 0.4)])

    def slab(x, lean, inner):
        k = 0.92 if inner else 1.0
        oval = {"ellipsoid": {"centre": [0, 0, 0.052], "radii": [0.6, 0.098 * k, 0.076 * k]}}
        cut = {"box": {"centre": [0, 0, 0.06], "size": [0.05 if inner else 0.015, 0.3, 0.3], "radius": 0.0 if inner else 0.003}}
        return {"move": {"by": [x, 0.004 * lean / 10, 0.0], "shape": {"rotate": {"degrees": [0, lean, 0], "about": [0, 0, 0], "shape": {"intersect": {"shapes": [oval, cut], "k": 0}}}}}}
    loaf = {"subtract": {"from": {"ellipsoid": {"centre": [-0.03, 0, 0.052], "radii": [0.175, 0.108, 0.084]}},
                         "cut": [*[{"capsule": {"a": [x - 0.028, -0.08, 0.142], "b": [x + 0.03, 0.08, 0.142], "radius": 0.013}} for x in (-0.115, -0.055, 0.005)],
                                 {"box": {"centre": [0.175, 0, 0.1], "size": [0.2, 0.4, 0.4]}}], "k": 0.006}}
    shape = {"above": {"height": 0.0, "shape": {"union": [{"displace": {"amount": 0.0035, "scale": 26.0, "seed": 5, "shape": loaf}}, slab(0.118, 58, False), slab(0.165, 74, False)]}}}
    ALL.append({"spec_version": 1, "id": "palace_bread", "generator": "organic.sculpt",
                "params": {"shape": shape, "base_slot": "crust", "paint": {"crumb": {"union": [{"box": {"centre": [0.075, 0, 0.05], "size": [0.008, 0.19, 0.142]}}, slab(0.118, 58, True), slab(0.165, 74, True)]}},
                           "max_triangles": 5000},
                "materials": {"crust": crust, "crumb": crumb}, "textures": {"texels_per_metre": 1024, "max_size": 256},
                "qa": {"max_triangles": 6000, "require_uvs": True, "require_manifold": True, "require_origin_at_base": True, "max_dimension_m": 0.5}})
    round_board = [[0.26 * math.cos(a), 0.17 * math.sin(a)] for a in [math.radians(18 + 324 * i / 30) for i in range(31)]]
    p = [{"extrude": {"outline": [*round_board, [0.3, -0.032], [0.37, -0.03], [0.385, 0.0], [0.37, 0.03], [0.3, 0.032]], "height": 0.024, "bevel": 0.004, "holes": [[[0.35 + 0.011 * math.cos(a), 0.011 * math.sin(a)] for a in [TAU * i / 12 for i in range(12)]]]}, "slot": "wood"}]
    asset("board", p, {"wood": OLIVEWOOD}, 4000, 0.8)


def main():
    for make in (tureen, teapot, cup, plates, goblet, tray, candles, cloche_and_decanter, copperware, herbs, kitchen_things, kitchen_range, cabinets, seats, tables, bedroom,
                 linen_room, library, lantern, chandelier, weather_works, clockwork, columns, flowers_and_pots, blooms, bread):
        make()
    for s in ALL:
        (SPECS / f"{s['id']}.json").write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
    print(f"{len(ALL)} specs")


if __name__ == "__main__":
    main()
