"""Writes the torn wagon cover and the cracked mud of the Bloodsteppe (Solvane): `python tools/props/steppe.py`.

`prop_torn_canvas`: the pale cover of a caravan wagon, still over its hoops on one side, torn and hanging down the
other. It lies over `prop_caravan_cart` (the same origin and heading). `prop_mud_plates`: a patch of dried mud,
2 m across, broken into plates that curl at their edges.
"""
import json
import math
import random
from pathlib import Path

SPECS = Path(__file__).resolve().parents[2] / "assets/specs"

CANVAS = {"base_color": [0.62, 0.53, 0.38, 1], "roughness": 0.95, "metallic": 0.0, "pattern": {"layers": [
    {"grain": {"color": [0.44, 0.35, 0.23], "axis": "y", "spacing": 0.03, "warp": 0.4, "amount": 0.35}},
    {"mottle": {"color": [0.36, 0.23, 0.13], "scale": 2.4, "coverage": 0.36, "contrast": 2.4, "seed": 5, "amount": 0.6}},
    {"mottle": {"color": [0.78, 0.70, 0.55], "scale": 5.0, "coverage": 0.35, "contrast": 2.0, "seed": 8, "amount": 0.5}},
    {"gradient": {"color": [0.36, 0.15, 0.07], "axis": "z", "from": -1.4, "to": 0.2, "breakup": 0.8, "amount": 0.6}}]}}
ROPE = {"base_color": [0.30, 0.22, 0.13, 1], "roughness": 0.95, "metallic": 0.0}
MUD = {"base_color": [0.50, 0.36, 0.25, 1], "roughness": 0.96, "metallic": 0.0, "pattern": {"layers": [
    {"mottle": {"color": [0.33, 0.20, 0.12], "scale": 3.0, "coverage": 0.4, "contrast": 1.8, "seed": 3, "amount": 0.5}},
    {"cells": {"color": [0.22, 0.12, 0.07], "size": 0.09, "width": 0.006, "seed": 4, "amount": 0.7, "relief": -0.003}},
    {"mottle": {"color": [0.64, 0.51, 0.38], "scale": 9.0, "coverage": 0.35, "contrast": 2.2, "seed": 6, "amount": 0.6}},
    {"edges": {"color": [0.66, 0.53, 0.40], "radius": 0.015, "breakup": 0.5, "amount": 0.6}}]}}


def spec(name, materials, pieces, triangles, size, bevel):
    body = {"spec_version": 1, "id": name, "generator": "prop.assembly",
            "textures": {"texels_per_metre": 300, "max_size": 512},
            "materials": materials, "params": {"pieces": pieces, "bevel": bevel, "settle": False},
            "qa": {"max_triangles": triangles, "require_uvs": True, "require_manifold": False,
                   "require_origin_at_base": False, "max_dimension_m": size}}
    (SPECS / f"{name}.json").write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    print(name, len(pieces), "pieces")


def torn_canvas():
    rng = random.Random(1612)
    along, across = 22, 26

    def at(i, s):
        """`i` 0 to 1 from the back to the front, `s` metres of cloth: 0 at the ridge, + down the torn side."""
        y = -1.5 + 2.7 * i
        over = 1.12 + 0.035 * math.cos(i * 4 * 2 * math.pi)  # it sags between the hoops
        a = s / over
        if abs(a) < 1.5:
            x, z = over * math.sin(a), 1.32 + over * math.cos(a)
        else:
            down = abs(s) - 1.5 * over
            fold = 0.13 * math.sin(i * 19 + down * 1.7) * min(1, down * 1.6)
            x, z = math.copysign(over * math.sin(1.5) + 0.10 + fold - 0.10 * down, a), 1.32 + over * math.cos(1.5) - down
        return [round(x, 3), round(y + 0.05 * math.sin(s * 3 + i * 5), 3), round(z, 3)]

    rows, ends = [], []
    for i in range(along + 1):
        u = i / along
        # How far it hangs: long rags with tears between them.
        rag = 2.6 + 1.1 * math.sin(u * 7.5 + 0.6) + 0.45 * math.sin(u * 23) + rng.uniform(-0.12, 0.12)
        ends.append(rag)
        low = -1.75 + 0.25 * math.sin(u * 11)
        rows.append([at(u, low + (rag - low) * j / across) for j in range(across + 1)])
    open_cells = [[4, j] for j in range(17, across)] + [[13, j] for j in range(14, across)] + [[9, j] for j in range(6, 9)] + [[10, 7]]
    pieces = [{"skin": {"rows": rows, "thickness": 0.012, "open": open_cells}, "slot": "canvas"}]
    for y in (-1.3, -0.15, 0.95):
        hoop = [[round(1.17 * math.sin(a), 3), y, round(1.32 + 1.17 * math.cos(a), 3)] for a in [k * 0.24 - 1.68 for k in range(15)]]
        pieces.append({"tube": {"path": hoop, "radius": 0.022, "smooth": False}, "slot": "rope", "segments": 5, "bevel": False})
    spec("prop_torn_canvas", {"canvas": CANVAS, "rope": ROPE}, pieces, 6000, 6.0, 0)


def clip(shape, middle, other):
    """The part of a polygon that lies nearer to `middle` than to `other`."""
    n = [other[0] - middle[0], other[1] - middle[1]]
    half = [(other[0] + middle[0]) / 2, (other[1] + middle[1]) / 2]
    side = [(p[0] - half[0]) * n[0] + (p[1] - half[1]) * n[1] for p in shape]
    out = []
    for k, p in enumerate(shape):
        q, a, b = shape[(k + 1) % len(shape)], side[k], side[(k + 1) % len(shape)]
        if a <= 0:
            out.append(p)
        if a * b < 0:
            t = a / (a - b)
            out.append([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t])
    return out


def mud_plates():
    rng = random.Random(77)
    step = 0.27
    points = [[(i + 0.5 * (j % 2) + rng.uniform(-0.28, 0.28)) * step, (j + rng.uniform(-0.28, 0.28)) * step * 0.87]
              for i in range(-6, 7) for j in range(-7, 8)]
    pieces = []
    for p in points:
        away = math.hypot(*p)
        if away > 0.9 + rng.uniform(-0.12, 0.12):
            continue
        shape = [[p[0] - 0.4, p[1] - 0.4], [p[0] + 0.4, p[1] - 0.4], [p[0] + 0.4, p[1] + 0.4], [p[0] - 0.4, p[1] + 0.4]]
        for q in points:
            if q is not p and math.dist(p, q) < 0.8:
                shape = clip(shape, p, q)
        shrink = rng.uniform(0.86, 0.92)
        low = [[round((x - p[0]) * shrink, 3), round((y - p[1]) * shrink, 3)] for x, y in shape]
        low = [a for k, a in enumerate(low) if math.dist(a, low[k - 1]) > 0.025]
        turn = 7 if away > 0.7 else 3.5
        pieces.append({"extrude": {"outline": low, "height": 0.05}, "slot": "mud",
                       "rotate": [round(rng.uniform(-turn, turn), 1), round(rng.uniform(-turn, turn), 1), 0],
                       "at": [round(p[0], 3), round(p[1], 3), round(rng.uniform(-0.035, -0.02), 3)]})
    spec("prop_mud_plates", {"mud": MUD}, pieces, 3600, 2.6, 0.006)


if __name__ == "__main__":
    torn_canvas()
    mud_plates()
