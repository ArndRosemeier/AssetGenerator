"""What drives and flies on a landing field: writes their specs (self-made models, no sources).

    python tools/props/field_craft.py [parts of names] [--list]   # assets/specs/field_*.json

A freight lighter of 24 m with its hold open and its ramp down, a truck with six wheels and a tanker on
the same chassis. Fronts look to -Y, they stand on z = 0. The lighter has no legs: its game puts them into
the four round wells in its belly (`WELLS`: across, along, as in the model).
"""

from __future__ import annotations

import math
import random

from hangar import DARK, GREEN, MATS, RUBBER, asset, big, bolt, box, case, crate, rod, run, worn
from market import cavities, light, mat, mottle

WELLS = [(1.95, -6.2), (-1.95, -6.2), (1.95, 8.4), (-1.95, 8.4)]
WELL = 0.86

PALE = [0.56, 0.545, 0.48]
HULL = mat(
    PALE, 0.5,
    mottle([0.66, 0.645, 0.58], 0.9, 0.45, 0.5),
    mottle([0.43, 0.41, 0.35], 1.6, 0.4, 0.5, seed=2),
    {"bricks": {"color": [0.2, 0.19, 0.165], "size": [1.5, 0.95], "mortar": 0.014, "amount": 0.75, "relief": -0.004}},
    {"grain": {"color": [0.3, 0.25, 0.18], "spacing": 0.3, "axis": "z", "warp": 0.7, "sharpness": 7, "amount": 0.3}},
    {"gradient": {"color": [0.24, 0.19, 0.125], "axis": "z", "from": 2.6, "to": 1.4, "breakup": 0.6, "amount": 0.6}},
    mottle([0.33, 0.24, 0.15], 3.5, 0.16, 0.45, seed=4, stretch=[1, 1, 0.3]),
    {"edges": {"color": [0.3, 0.28, 0.25], "radius": 0.02, "amount": 0.6, "breakup": 0.6}},
)  # fmt: skip
GLASS = mat([0.018, 0.024, 0.027], 0.07, mottle([0.06, 0.06, 0.05], 2.5, 0.25, 0.25, roughness=0.3))
HOLD = mat([0.2, 0.205, 0.19], 0.65, mottle([0.12, 0.12, 0.11], 2, 0.45, 0.6), mottle([0.3, 0.29, 0.25], 5, 0.25, 0.5, seed=5),
           {"bricks": {"color": [0.07, 0.07, 0.065], "size": [0.8, 0.6], "mortar": 0.012, "amount": 0.7}})  # fmt: skip
BURNT = mat([0.3, 0.23, 0.17], 0.4, mottle([0.13, 0.14, 0.21], 3, 0.45, 0.8), mottle([0.34, 0.2, 0.1], 6, 0.2, 0.5, seed=3), metal=1.0)
CRAFT = MATS | {
    "hull": HULL, "glass": GLASS, "hold": HOLD, "burnt": BURNT, "green": mat([0.03, 0.1, 0.055], 0.45, mottle([0.045, 0.125, 0.07], 1.3, 0.45, 0.5), mottle([0.02, 0.07, 0.04], 3, 0.35, 0.5, seed=3), mottle([0.12, 0.1, 0.07], 4, 0.14, 0.4, seed=6), {"edges": {"color": [0.3, 0.28, 0.24], "radius": 0.012, "amount": 0.6, "breakup": 0.6}}),
    "white": mat(PALE, 0.45, mottle([0.44, 0.42, 0.36], 1.4, 0.4, 0.5, seed=2), {"gradient": {"color": [0.22, 0.17, 0.11], "axis": "z", "from": 1.5, "to": 0.5, "breakup": 0.6, "amount": 0.75}},
                 {"edges": {"color": [0.3, 0.27, 0.23], "radius": 0.01, "amount": 0.6, "breakup": 0.6}}),
    "lamp": {"base_color": [1.0, 0.86, 0.66, 1], "roughness": 0.4, "metallic": 0.0, "emission": 3.0},
    "signal": {"base_color": [0.95, 0.26, 0.03, 1], "roughness": 0.35, "metallic": 0.0, "emission": 1.2},
}  # fmt: skip

# The lighter's hull: along (- is the front), half its height, half its width, its middle's height.
LINE = [
    (-12.0, 0.34, 0.75, 2.36), (-11.7, 0.62, 1.2, 2.42), (-11.0, 0.95, 1.68, 2.55), (-9.8, 1.28, 2.12, 2.75), (-8.4, 1.62, 2.5, 3.02),
    (-7.0, 1.92, 2.78, 3.3), (-5.4, 2.1, 2.96, 3.5), (-2.0, 2.16, 3.05, 3.56), (4.0, 2.16, 3.05, 3.56), (7.0, 2.08, 2.98, 3.62),
    (9.0, 1.86, 2.76, 3.74), (10.5, 1.5, 2.4, 3.92), (11.3, 1.1, 1.95, 4.05), (11.6, 0.8, 1.6, 4.1),
]  # fmt: skip


def along(sections, slot, power=3.2, n=48, **more):
    """A body along the craft: sections of (y, half height, half width, height of its middle)."""
    return {"loft": {"sections": [[-y, h, w, z] for y, h, w, z in reversed(sections)], "power": power}, "rotate": [90, 0, 0], "slot": slot, "segments": n, "bevel": False, **more}


def hull(grow, slot="hull", n=48):
    return along([(y + (grow if y > 0 else -grow) * (1 if k in (0, len(LINE) - 1) else 0), h + grow, w + grow, z) for k, (y, h, w, z) in enumerate(LINE)], slot, n=n)


def skin(grow, tools, slot, n=48):
    """What lies on the hull within the tools: bands, windows, hatches."""
    on = {"boolean": {"op": "intersect", "base": hull(grow, slot, n), "tools": tools}, "slot": slot, "bevel": False}
    return {"boolean": {"op": "cut", "base": on, "tools": [room(slot, 0.05)]}, "slot": slot, "bevel": False} if slot in ("green", "hull") else on


def room(slot="hold", g=0.0):
    """The hold, empty."""
    return along([(-4.3 - g, 1.52 + g, 2.5 + g, 3.4), (5.2 + g, 1.52 + g, 2.5 + g, 3.4)], slot, 9, 32)


def side(outline, x0, x1, slot="green", **more):
    """An outline of (along, height) as a prism across the craft."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
    pts = [list(p) for p in (outline if area > 0 else outline[::-1])]
    return {"extrude": {"outline": pts, "height": x1 - x0}, "rotate": [90, 0, 90], "at": [x0, 0, 0], "slot": slot, "bevel": False, **more}


def shrunk(outline, by):
    """An outline drawn in by a distance."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
    out, n = [], len(outline)
    for i in range(n):
        (ax, ay), (bx, by_), (cx, cy) = outline[i - 1], outline[i], outline[(i + 1) % n]

        def normal(px, py, qx, qy):
            d = math.hypot(qx - px, qy - py)
            s = 1 if area > 0 else -1
            return -(qy - py) / d * s, (qx - px) / d * s

        (ux, uy), (vx, vy) = normal(ax, ay, bx, by_), normal(bx, by_, cx, cy)
        k = by / (1 + ux * vx + uy * vy)
        out.append([bx + (ux + vx) * k, by_ + (uy + vy) * k])
    return out


def pod(x, y, n):
    """An engine in its housing, its throat turned down and back."""
    s = 1 if x > 0 else -1
    z = 4.95
    body = [(y - 1.95, 0.72, 0.68, z), (y - 1.88, 0.86, 0.82, z), (y - 1.5, 0.98, 0.94, z), (y - 0.2, 1.02, 0.98, z + 0.02), (y + 1.0, 0.94, 0.9, z + 0.06), (y + 1.7, 0.7, 0.68, z + 0.12), (y + 1.95, 0.42, 0.42, z + 0.16)]
    mouth = along([(y - 2.3, 0.6, 0.56, z), (y - 1.3, 0.56, 0.52, z)], "dark", 3.6, n)
    lip = along([(y - 1.975, 0.74, 0.7, z), (y - 1.9, 0.885, 0.845, z), (y - 1.5, 1.0, 0.96, z), (y - 1.3, 1.004, 0.964, z)], "green", 3.6, n)
    at = lambda sec: {**sec, "at": [x, 0, 0]}  # noqa: E731
    out = [{"boolean": {"op": "cut", "base": at(along(body, "hull", 3.6, n)), "tools": at(mouth)}, "slot": "hull", "bevel": False},
           {"boolean": {"op": "cut", "base": at(lip), "tools": at(mouth)}, "slot": "green", "bevel": False}]
    for k in range(9):  # slats before the fan
        a = z - 0.48 + k * 0.12
        w = 0.5 * (1 - abs((a - z) / 0.66) ** 3.6) ** (1 / 3.6)
        out.append({"box": {"size": [2 * w + 0.06, 0.1, 0.022]}, "rotate": [28, 0, 0], "at": [x, y - 1.72, a], "slot": "steel", "bevel": False})
    for k in (-1, 0, 1):
        out.append(box([x + k * 0.26 - 0.014, y - 1.68, z - 0.56], [x + k * 0.26 + 0.014, y - 1.63, z + 0.56], "steel", False))
    # The throat and its ring.
    bell = [[0.5, 0.0], [0.56, 0.05], [0.56, 0.3], [0.52, 0.34], [0.55, 0.62], [0.6, 0.95], [0.58, 0.96], [0.53, 0.64], [0.46, 0.4], [0.4, 0.5], [0.05, 0.42], [0.05, 0.0]]
    out.append({"lathe": {"profile": bell}, "rotate": [208, 0, 0], "at": [x, y + 0.75, z - 0.62], "slot": "burnt", "segments": n})
    out.append({"lathe": {"profile": [[0.56, 0.1], [0.62, 0.11], [0.62, 0.25], [0.56, 0.26]]}, "rotate": [208, 0, 0], "at": [x, y + 0.75, z - 0.62], "slot": "dark", "segments": n})
    # Its arm, two hatches, the slots of its cooling.
    inner = x - s * 0.85
    out.append({"loft": {"sections": [[0, 0.95, 0.42, 0, 0], [0.9, 0.8, 0.36, 0, 0]], "power": 3.5}, "rotate": [0, -s * 90, 0], "at": [inner, y - 0.1, z - 0.05], "slot": "hull", "segments": 28, "bevel": False})
    face = x + s * 0.95
    for k in range(6):
        out.append({"box": {"size": [0.06, 0.52, 0.03]}, "rotate": [0, s * 30, 0], "at": [face + s * 0.01, y - 0.55, z - 0.2 + k * 0.08], "slot": "dark", "bevel": False})
    out.append(box([face - 0.05, y + 0.1, z - 0.25], [face + s * 0.045, y + 0.7, z + 0.25], "green", False))
    for a, b in ((0.16, -0.19), (0.64, -0.19), (0.16, 0.19), (0.64, 0.19)):
        out.append(bolt([face + s * 0.045, y + a, z + b], "steel", 0.016, "x", 0.012))
    out.append(box([x - 0.1, y - 0.5, z + 0.98], [x + 0.1, y + 0.5, z + 1.05], "dark", False))
    return out


def lighter_pieces(n=56):
    rng = random.Random(5)
    door = [(-3.3, 1.86), (0.9, 1.86), (0.9, 4.75), (0.6, 5.0), (-3.0, 5.0), (-3.3, 4.75)]
    wells = [rod([x, y, 0.4], [x * 1.0, y, 3.3], WELL, "dark", 28) for x, y in WELLS]
    gate = side(door, 2.0, 3.6, "hold")
    p = [{"boolean": {"op": "cut", "base": hull(0, n=n), "tools": [room(), gate, *wells]}, "slot": "hull", "bevel": False}]
    # Bands of green round the waist and under the nose, broken by the door.
    band = [(-12.6, 2.2), (-9.5, 2.3), (-7.2, 2.72), (12.2, 2.72), (12.2, 3.28), (-7.4, 3.28), (-9.7, 2.86), (-12.6, 2.62)]
    hole = side(door, 2.0, 3.8, "green")
    p.append({"boolean": {"op": "cut", "base": skin(0.016, side(band, -4, 4), "green", n), "tools": [hole]}, "slot": "green", "bevel": False})
    # The cockpit's windows in their frames.
    sides = [[(-9.55, 3.42), (-8.15, 4.48), (-6.9, 4.86), (-6.5, 4.8), (-6.55, 3.72), (-8.2, 3.4)]]
    for pane in sides:
        for s in (-1, 1):
            lo, hi = (1.5, 3.5) if s > 0 else (-3.5, -1.5)
            p.append({"boolean": {"op": "cut", "base": skin(0.05, side(pane, lo, hi), "dark", n), "tools": [side(shrunk(pane, 0.09), lo - 0.1, hi + 0.1, "dark")]}, "slot": "dark", "bevel": False})
            p.append(skin(0.02, side(shrunk(pane, 0.07), lo, hi), "glass", n))
            p.append(skin(0.055, side([(-7.62, 3.45), (-7.5, 3.45), (-7.3, 4.75), (-7.42, 4.75)], lo, hi), "dark", n))
    for s in (-1, 1):  # two panes ahead, seen from above
        pane = [(s * 0.07, -9.75), (s * 1.42, -9.5), (s * 1.62, -7.3), (s * 0.07, -7.45)]
        pts = [list(q) for q in (pane if s > 0 else pane[::-1])]
        top = lambda q, slot: {"extrude": {"outline": [list(v) for v in q], "height": 2.5}, "at": [0, 0, 3.3], "slot": slot, "bevel": False}  # noqa: E731
        p.append({"boolean": {"op": "cut", "base": skin(0.05, top(pts, "dark"), "dark", n), "tools": [top(shrunk(pts, 0.09), "dark")]}, "slot": "dark", "bevel": False})
        p.append(skin(0.02, top(shrunk(pts, 0.07), "glass"), "glass", n))
        p.append({"tube": {"path": [[s * 0.5, -10.0, 3.8], [s * 0.62, -9.4, 4.22], [s * 0.95, -8.7, 4.55]], "radius": 0.014}, "slot": "rubber", "segments": 7})
    # Hatches, vents and steps along the sides.
    flats = [(-5.9, 3.5, 0.9, 1.5, "hull"), (-4.6, 3.55, 0.55, 0.5, "hull"), (-4.6, 4.4, 0.55, 0.45, "dark"), (2.1, 3.7, 0.9, 0.6, "hull"), (3.5, 3.6, 0.7, 0.9, "hull"), (5.0, 3.55, 0.9, 0.5, "dark"), (6.5, 3.7, 0.6, 0.8, "hull"), (4.4, 2.2, 1.2, 0.4, "green"), (-5.0, 2.2, 0.7, 0.35, "green"), (9.3, 3.7, 0.7, 0.6, "hull")]
    for y, z, l, h, slot in flats:
        for s in (-1, 1):
            if s > 0 and -3.6 < y < 1.2:
                continue
            lo, hi = (1.6, 3.5) if s > 0 else (-3.5, -1.6)
            r = [(y - l / 2, z), (y + l / 2, z), (y + l / 2, z + h), (y - l / 2, z + h)]
            p.append(skin(0.024, side(r, lo, hi), slot, n))
            if slot == "dark":
                for k in range(5):
                    a = z + h * (k + 0.5) / 5
                    p.append(skin(0.05, side([(y - l / 2 + 0.03, a - 0.018), (y + l / 2 - 0.03, a - 0.018), (y + l / 2 - 0.03, a + 0.018), (y - l / 2 + 0.03, a + 0.018)], lo, hi), "steel", n))
    for s in (-1, 1):  # grips beside the crew's door, lamps
        x = s * 2.98
        p.append({"tube": {"path": [[x - s * 0.1, -5.25, 3.7], [x + s * 0.06, -5.25, 3.74], [x + s * 0.07, -5.25, 4.5], [x - s * 0.1, -5.25, 4.54]], "radius": 0.02}, "slot": "steel", "segments": 8})
        p += [box([s * 2.86, -3.9, 3.95], [s * 3.09, -3.76, 4.05], "signal"), box([s * 2.7, 8.3, 3.95], [s * 2.92, 8.44, 4.05], "signal"),
              rod([s * 1.15, -11.35, 2.2], [s * 1.18, -11.86, 2.18], 0.13, "steel", 18), rod([s * 1.17, -11.7, 2.185], [s * 1.18, -11.872, 2.179], 0.1, "lamp", 18)]
    # The hold: ribs, a deck, lamps, freight.
    for y in (-3.9, -2.95, 1.3, 2.6, 3.9, 5.0):
        for s in (-1, 1):
            p.append(box([s * 2.3, y - 0.07, 1.95], [s * 2.49, y + 0.07, 4.8], "hull", False))
        p.append(box([-2.4, y - 0.07, 4.72], [2.4, y + 0.07, 4.9], "hull", False))
    p.append(box([-2.42, -4.25, 1.87], [2.42, 5.15, 1.95], "floor", False))
    p.append(box([2.35, -3.28, 1.8], [3.06, 0.88, 1.956], "floor", False))
    for x in (-1.1, 1.1):
        p += [box([x - 0.09, -3.6, 4.74], [x + 0.09, 4.6, 4.86], "dark", False), box([x - 0.06, -3.5, 4.72], [x + 0.06, 4.5, 4.745], "lamp", False)]
    for a in ({"pieces": crate(5, 1.3, 1.0, 1.1), "at": [-1.4, 2.4, 1.95]}, {"pieces": crate(6, 1.2, 0.9, 0.9), "at": [0.3, 3.9, 1.95]}, {"pieces": case(1.15, 0.62, 0.6), "at": [-1.5, -3.4, 1.95]}):
        p.append({"group": [{**q, "bevel": False} for q in a["pieces"]], "at": a["at"]})
    # The door has run back along the hull, on two rails.
    leaf = [(1.05, 1.9), (5.15, 1.9), (5.15, 4.7), (4.85, 4.95), (1.35, 4.95), (1.05, 4.7)]
    outer = {"boolean": {"op": "cut", "base": skin(0.2, side(leaf, 2.0, 3.8), "hull", n), "tools": [hull(0.1, "hold", n)]}, "slot": "hull", "bevel": False}
    p.append(outer)
    for z in (1.82, 5.06):
        p.append({"boolean": {"op": "cut", "base": skin(0.13, side([(-3.4, z - 0.045), (5.3, z - 0.045), (5.3, z + 0.045), (-3.4, z + 0.045)], 1.6, 3.6), "steel", n), "tools": [hull(-0.03, "steel", n)]}, "slot": "steel", "bevel": False})
    # A black frame round the opening.
    p.append({"boolean": {"op": "cut", "base": skin(0.035, side(shrunk(door, -0.11), 2.0, 3.6), "dark", n), "tools": [side(door, 1.9, 3.8, "dark"), hull(-0.05, "dark", n)]}, "slot": "dark", "bevel": False})
    # The ramp, with its bars and its two rams.
    a, b = (3.0, 1.88), (6.3, 0.07)
    for y0, y1 in ((-3.05, -1.25), (-1.17, 0.63)):
        ramp = [[a[0], -a[1]], [a[0], -a[1] + 0.12], [b[0] - 0.15, -b[1] + 0.05], [b[0], -b[1] + 0.06], [b[0], -b[1] + 0.03], [b[0] - 0.1, -b[1]]]
        # (An outline across the craft: rotated so that it runs along y.)
        p.append({"extrude": {"outline": [[x, z] for x, z in ramp], "height": y1 - y0}, "rotate": [-90, 0, 0], "at": [0, y0, 0], "slot": "floor", "bevel": False})
        for k in range(11):
            t = (k + 0.5) / 11
            x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            p.append(rod([x, y0 + 0.08, z + 0.004], [x, y1 - 0.08, z + 0.004], 0.022, "steel", 6))
    for y in (-3.12, 0.7):
        p += [rod([2.95, y, 3.1], [4.0, y, 2.15], 0.05, "dark", 12), rod([3.95, y, 2.195], [4.75, y, 0.98], 0.028, "steel", 10), box([4.66, min(y, y * 0.9), 0.86], [4.84, max(y, y * 0.9), 1.02], "yellow", False)]
    # The back: a spine of machines, hatches, an aerial, lamps.
    p += [along([(-4.2, 0.02, 0.5, 5.66), (-3.6, 0.2, 0.75, 5.72), (2.4, 0.22, 0.8, 5.74), (3.2, 0.02, 0.5, 5.66)], "hull", 4, 24),
          {"lathe": {"profile": [[0.62, -0.3], [0.62, 0.06], [0.55, 0.1], [0.05, 0.11]]}, "at": [0, -5.6, 5.6], "slot": "dark", "segments": 32},
          {"torus": {"centre": [0, -5.6, 5.69], "radius": 0.36, "thickness": 0.025}, "slot": "steel", "segments": 24},
          rod([0.9, 5.2, 5.4], [0.9, 5.5, 7.1], 0.03, "steel", 8), rod([-0.9, 5.2, 5.4], [-0.9, 5.2, 6.1], 0.045, "dark", 10), {"sphere": {"centre": [-0.9, 5.2, 6.12], "radius": 0.13}, "slot": "hull", "segments": 16},
          box([-0.06, 4.2, 5.6], [0.06, 4.34, 5.82], "signal")]  # fmt: skip
    for y in (-2.6, -1.4, -0.2, 1.0):
        p.append(box([-0.5, y, 5.85], [0.5, y + 0.8, 5.99], "dark", False))
        for k in range(6):
            p.append(box([-0.46, y + 0.08 + k * 0.12, 5.97], [0.46, y + 0.12 + k * 0.12, 6.005], "steel", False))
    # The stern: a grille and the light of the field.
    p += [{"loft": {"sections": [[0, 0.62, 1.35], [0.1, 0.55, 1.28]], "power": 4}, "rotate": [-90, 0, 0], "at": [0, 11.56, 4.1], "slot": "dark", "segments": 32, "bevel": False}]
    for k in range(7):
        p.append(box([-1.1, 11.6, 3.72 + k * 0.12], [1.1, 11.69, 3.75 + k * 0.12], "steel", False))
    for x, y in ((4.05, -3.9 - 1.6), (-4.05, -5.5), (4.2, 6.6), (-4.2, 6.6)):
        p += pod(x, y, max(20, n // 2 + 4))
    # Small things, sown over the hull where nothing else is: thrusters, caps, rings to lash it by.
    for y, z in ((-10.3, 3.2), (-6.9, 2.35), (6.0, 2.35), (10.2, 3.2), (7.6, 4.7)):
        for s in (-1, 1):
            k = next(i for i in range(len(LINE) - 1) if LINE[i + 1][0] >= y)
            (a0, h0, w0, c0), (a1, h1, w1, c1) = LINE[k], LINE[k + 1]
            t = (y - a0) / (a1 - a0)
            h, w, c = h0 + (h1 - h0) * t, w0 + (w1 - w0) * t, c0 + (c1 - c0) * t
            x = s * w * max(0.0, 1 - abs((z - c) / h) ** 3.2) ** (1 / 3.2)
            p += [rod([x - s * 0.1, y, z], [x + s * 0.025, y, z], rng.uniform(0.09, 0.12), "dark", 18), {"torus": {"centre": [x + s * 0.025, y, z], "radius": 0.105, "thickness": 0.016, "axis": "x"}, "slot": "steel", "segments": 18}]
    return p


def lighter():
    far = light(big([{**q, "group": big(q["group"], 0.1)} if "group" in q else q for q in lighter_pieces(28)], 0.12), 0.7)
    return craft("lighter", lighter_pieces(), 27, 90000, 90, (far, 24000), 4096)


def craft(name, p, size, most, rate, far, texture):
    s = asset(name, p, CRAFT, size, most, rate, far, 0.006, texture, settle=False)
    s["id"] = f"field_{name}"
    return s


def wheel(x, y, n=40):
    """A wheel with lugs on its tread, its hub outwards."""
    s = 1 if x > 0 else -1
    r, w = 0.53, 0.17
    tread = [(0.3, -w * 0.75), (0.34, -w), (r - 0.05, -w * 1.02), (r - 0.012, -w * 0.9), (r - 0.012, w * 0.9), (r - 0.05, w * 1.02), (0.34, w), (0.3, w * 0.75)]
    g = [{"torus": {"centre": [0, 0, 0], "radius": 0.4, "section": [[a - 0.4, h] for a, h in tread], "axis": "z"}, "slot": "rubber", "segments": n},
         {"lathe": {"profile": [[0.31, -0.12], [0.31, 0.13], [0.285, 0.14], [0.26, 0.05], [0.16, 0.02], [0.13, 0.09], [0.05, 0.1]]}, "slot": "green", "segments": max(16, n * 3 // 4)},
         {"lathe": {"profile": [[0.095, 0.08], [0.095, 0.15], [0.07, 0.175], [0.03, 0.178]]}, "slot": "dark", "segments": 18}]  # fmt: skip
    if n > 30:
        for k in range(26):
            a = 360 * k / 26
            for e in (-1, 1):
                g.append({"box": {"size": [0.05, 0.055, w * 0.98]}, "rotate": [e * 24, 0, 0], "at": [r - 0.012, 0, e * w * 0.47], "slot": "rubber", "bevel": False, "repeat": {"around": 1, "start": a + (7 if e > 0 else 0)}})
        for k in range(8):
            a = math.tau * k / 8
            g.append(rod([0.2 * math.cos(a), 0.2 * math.sin(a), 0.02], [0.2 * math.cos(a), 0.2 * math.sin(a), 0.055], 0.016, "steel", 6))
    return {"group": g, "rotate": [0, s * 90, 0], "at": [x, y, r]}


def chassis(n=40):
    p = [wheel(s * 1.05, y, n) for s in (-1, 1) for y in (-2.45, 1.55, 2.75)]
    for s in (-1, 1):
        p.append(box([s * 0.38, -3.2, 0.62], [s * 0.5, 3.75, 0.86], "dark"))
    for y in (-2.45, 1.55, 2.75):
        p += [rod([-0.95, y, 0.53], [0.95, y, 0.53], 0.075, "dark", 12), {"sphere": {"centre": [0, y, 0.53], "radius": 0.19}, "slot": "dark", "segments": 14}]
    p.append(rod([0, -1.9, 0.62], [0, 2.7, 0.55], 0.05, "steel", 10))
    # Between the axles: a tank, a box of batteries, steps.
    p += [{"loft": {"sections": [[-0.62, 0.24, 0.24], [-0.6, 0.27, 0.27], [0.6, 0.27, 0.27], [0.62, 0.24, 0.24]], "power": 4}, "rotate": [90, 0, 0], "at": [0.86, -0.1, 0.68], "slot": "steel", "segments": 28, "bevel": False},
          box([-1.13, -0.75, 0.44], [-0.6, 0.35, 0.92], "dark")]
    for y in (-0.5, 0.3):
        p.append(box([0.57, y - 0.03, 0.4], [1.145, y + 0.03, 0.965], "dark", False))
    for s in (-1, 1):  # mudguards over the wheels at the back
        pts = [(2.15 - 1.28 * math.cos(math.pi * t / 10), 0.78 + 0.42 * min(1, 1.9 * math.sin(math.pi * t / 10))) for t in range(11)]
        ring = pts + [(y, z - 0.03) for y, z in reversed(pts)]
        p.append(side(ring, *((0.84, 1.24) if s > 0 else (-1.24, -0.84)), "dark"))
        p.append(box([s * 0.9, 3.42, 0.3], [s * 1.2, 3.445, 0.78], "rubber", False))
        p += [box([s * 0.72, 3.74, 0.74], [s * 1.12, 3.8, 0.9], "dark"), box([s * 0.76, 3.79, 0.77], [s * 0.9, 3.815, 0.87], "signal", False), box([s * 0.94, 3.79, 0.77], [s * 1.08, 3.815, 0.87], "red", False)]
    p.append(box([-1.15, 3.68, 0.72], [1.15, 3.76, 0.92], "dark"))
    return p


def cab():
    """Two rows of seats behind a steep windscreen."""
    w = 1.13
    body = [(-3.62, 0.72), (-3.66, 1.35), (-3.5, 1.62), (-3.08, 2.52), (-2.9, 2.64), (-1.2, 2.66), (-1.05, 2.56), (-1.02, 0.86), (-1.72, 0.86), (-1.78, 1.12), (-2.06, 1.3), (-2.84, 1.3), (-3.12, 1.12), (-3.18, 0.72)]
    p = [side(body, -w, w, "white", bevel=True)]
    # Panes, each in a black seal.
    for s in (-1, 1):
        for pane in ([(-3.32, 1.72), (-2.98, 2.42), (-2.3, 2.42), (-2.3, 1.66)], [(-2.16, 1.66), (-2.16, 2.42), (-1.26, 2.42), (-1.26, 1.66)]):
            p.append(side(shrunk(pane, -0.03), *((w - 0.02, w + 0.006) if s > 0 else (-w - 0.006, -w + 0.02)), "rubber"))
            p.append(side(pane, *((w - 0.03, w + 0.013) if s > 0 else (-w - 0.013, -w + 0.03)), "glass"))
        x = s * (w + 0.002)
        for y in (-3.2, -2.23, -1.14):  # the gaps of the doors
            p.append(box([x - 0.01, y - 0.006, 1.36 if y < -1.8 else 0.95], [x + 0.004, y + 0.006, 2.5], "dark", False))
        for y in (-2.36, -1.32):
            p.append(box([x - 0.01, y - 0.09, 1.5], [x + s * 0.03, y + 0.03, 1.55], "dark"))
        p.append(side([(-3.28, 1.05), (-3.16, 1.24), (-2.86, 1.4), (-2.04, 1.4), (-1.74, 1.24), (-1.62, 0.95), (-1.72, 0.95), (-1.82, 1.16), (-2.08, 1.29), (-2.82, 1.29), (-3.08, 1.16), (-3.18, 0.98)], *((w - 0.1, w + 0.09) if s > 0 else (-w - 0.09, -w + 0.1)), "dark"))
        p += [box([s * 0.9, -1.66, 0.42], [s * 1.2, -1.1, 0.47], "dark"), box([s * 0.9, -1.66, 0.68], [s * 1.18, -1.1, 0.73], "dark"), box([s * 0.9, -1.68, 0.4], [s * 0.94, -1.08, 0.88], "dark", False)]
        # Mirrors on their arms.
        m = s * (w + 0.2)
        p += [{"tube": {"path": [[s * (w - 0.02), -3.22, 1.78], [m, -3.4, 1.86], [m, -3.4, 2.46], [s * (w - 0.05), -3.02, 2.48]], "radius": 0.014, "smooth": False}, "slot": "dark", "segments": 8},
              box([m - 0.1, -3.45, 1.94], [m + 0.1, -3.36, 2.36], "dark"), box([m - 0.085, -3.362, 1.96], [m + 0.085, -3.354, 2.34], "glass", False)]
        # Lamps in dark housings, blinkers, the guard under them.
        p += [box([s * 0.66, -3.69, 1.02], [s * 1.1, -3.6, 1.3], "dark"), rod([s * 0.8, -3.66, 1.16], [s * 0.8, -3.7, 1.16], 0.085, "lamp", 18), rod([s * 0.985, -3.66, 1.16], [s * 0.985, -3.7, 1.16], 0.065, "lamp", 16), box([s * 1.07, -3.67, 1.02], [s * 1.15, -3.5, 1.28], "signal")]
    # The windscreen lies on the slope between (-3.5, 1.62) and (-3.08, 2.52).
    a, b = (-3.47, 1.69), (-3.115, 2.45)
    nx, nz = -0.906, 0.423
    for grow, out, slot in ((0.035, 0.006, "rubber"), (0.0, 0.012, "glass")):
        ring = [(a[0] - grow * 0.42 + nx * out, a[1] - grow * 0.9 + nz * out), (b[0] + grow * 0.42 + nx * out, b[1] + grow * 0.9 + nz * out), (b[0] + grow * 0.42 - nx * 0.03, b[1] + grow * 0.9 - nz * 0.03), (a[0] - grow * 0.42 - nx * 0.03, a[1] - grow * 0.9 - nz * 0.03)]
        p.append(side(ring, -1.02 - grow, 1.02 + grow, slot))
    for x in (-0.55, 0.35):
        p.append(rod([x, -3.535, 1.665], [x + 0.6, -3.34, 2.06], 0.011, "rubber", 6))
    p += [box([-0.62, -3.685, 1.06], [0.62, -3.62, 1.26], "dark"), box([-1.16, -3.78, 0.5], [1.16, -3.5, 0.86], "green"), box([-0.5, -3.79, 0.56], [0.5, -3.7, 0.72], "dark"),
          box([-0.3, -3.8, 0.76], [0.3, -3.765, 0.84], "label", False)]
    for k in range(4):
        p.append(box([-0.6, -3.7, 1.085 + k * 0.045], [0.6, -3.68, 1.1 + k * 0.045], "steel", False))
    for s in (-1, 1):
        p += [rod([s * 0.8, -3.76, 0.66], [s * 0.8, -3.795, 0.66], 0.06, "lamp", 14), {"torus": {"centre": [s * 0.42, -3.8, 0.55], "radius": 0.05, "thickness": 0.014, "axis": "x"}, "slot": "steel", "segments": 14}]
    for x in (-0.8, 0, 0.8):
        p.append(box([x - 0.07, -2.98, 2.62], [x + 0.07, -2.86, 2.69], "signal"))
    p += [box([-0.9, -2.5, 2.64], [0.9, -2.44, 2.72], "dark", False), box([-0.9, -1.6, 2.64], [0.9, -1.54, 2.72], "dark", False), rod([-0.95, -2.7, 2.6], [-0.98, -2.5, 3.3], 0.008, "rubber", 6)]
    p.append({"tube": {"path": [[-0.95, -0.86, 0.8], [-0.95, -0.86, 2.5], [-0.95, -0.8, 2.72]], "radius": 0.055}, "slot": "steel", "segments": 12})
    return p


def bed():
    p = [box([-1.2, -0.72, 1.2], [1.2, 3.72, 1.26], "floor"), box([-1.2, -0.72, 1.08], [1.2, -0.6, 1.2], "dark"), box([-0.5, -0.7, 0.86], [-0.38, 3.7, 1.2], "dark", False), box([0.38, -0.7, 0.86], [0.5, 3.7, 1.2], "dark", False)]
    for k in range(9):
        y = -0.5 + k * 0.5
        p.append(box([-1.18, y, 1.1], [1.18, y + 0.07, 1.2], "dark", False))
    for s in (-1, 1):
        for k in range(3):  # boards of steel with pressed beads
            a, b = -0.7 + k * 1.475, -0.7 + (k + 1) * 1.475 - 0.03
            x = s * 1.215
            p.append(box([x - 0.02, a, 1.22], [x + 0.02, b, 1.74], "green"))
            for z in (1.33, 1.48, 1.63):
                p.append(box([x - 0.005, a + 0.06, z - 0.03], [x + s * 0.034, b - 0.06, z + 0.03], "green"))
            p.append(box([x - 0.03, b - 0.01, 1.2], [x + 0.045 * s, b + 0.04, 1.78], "dark"))
            p.append(box([x, (a + b) / 2 - 0.05, 1.14], [x + s * 0.05, (a + b) / 2 + 0.05, 1.27], "steel", False))
    p += [box([-1.2, 3.69, 1.22], [1.2, 3.73, 1.74], "green"), box([-1.2, -0.74, 1.22], [1.2, -0.7, 2.3], "green")]
    for z in (1.34, 1.6):
        p.append(box([-1.1, 3.7, z - 0.04], [1.1, 3.748, z + 0.04], "green"))
    for x in (-0.8, 0, 0.8):
        p.append(box([x - 0.03, -0.765, 1.2], [x + 0.03, -0.675, 2.3], "dark", False))
    return p


def freight():
    p = crate(11, 1.5, 1.1, 1.15, -0.3, 0.05, 1.26) + crate(12, 1.1, 1.0, 0.85, 0.5, 3.0, 1.26) + case(1.15, 0.62, 0.6, 1.26, "olive", -0.55, 2.2) + case(1.15, 0.62, 0.6, 1.86, "white", -0.55, 2.2) + case(0.95, 0.56, 0.42, 1.26, "orange", -0.6, 3.1)
    p += crate(13, 1.0, 0.95, 0.95, 0.55, 1.45, 1.26)
    p += [rod([0.95, -0.35, 1.27], [0.95, -0.35, 2.15], 0.29, "red", 24), rod([0.95, -0.35, 1.7], [0.95, -0.35, 1.73], 0.3, "red", 24)]
    for y, h, x0, x1 in ((-0.25, 2.447, -1.07, 0.47), (0.35, 2.447, -1.07, 0.47)):  # straps
        path = [[-1.24, y, 1.5], [x0, y, h], [x1, y, h], [1.24, y, 1.5]]
        for a, b in zip(path, path[1:]):
            d = math.hypot(b[0] - a[0], b[2] - a[2])
            p.append({"box": {"size": [d + 0.02, 0.05, 0.008]}, "rotate": [0, -math.degrees(math.atan2(b[2] - a[2], b[0] - a[0])), 0], "at": [(a[0] + b[0]) / 2, y, (a[2] + b[2]) / 2], "slot": "yellow", "bevel": False})
    return p


def tank():
    z, n = 2.02, 48
    p = [along([(-0.72, 0.5, 0.72, z), (-0.68, 0.66, 0.96, z), (-0.56, 0.76, 1.12, z), (3.5, 0.76, 1.12, z), (3.62, 0.66, 0.96, z), (3.66, 0.5, 0.72, z)], "white", 2.5, n)]
    for y in (-0.35, 0.65, 1.55, 2.45, 3.3):
        p.append(along([(y - 0.035, 0.775, 1.135, z), (y + 0.035, 0.775, 1.135, z)], "steel", 2.5, n))
    p.append(along([(0.9, 0.772, 1.132, z), (1.3, 0.772, 1.132, z)], "green", 2.5, n))
    p += [box([-0.95, -0.5, 1.0], [0.95, 3.45, 1.36], "dark", False), box([-0.34, -0.3, 2.77], [0.34, 3.3, 2.82], "floor", False)]
    for y in (0.2, 1.5, 2.8):
        p += [rod([0, y, 2.74], [0, y, 2.92], 0.24, "steel", 24), rod([0, y, 2.9], [0, y, 2.95], 0.27, "dark", 24), box([-0.03, y - 0.28, 2.94], [0.03, y + 0.28, 2.97], "steel", False)]
    for s in (-1, 1):  # a rail on the top, boxes of valves at the sides
        p.append({"tube": {"path": [[s * 0.42, -0.25, 2.72], [s * 0.42, -0.25, 3.12], [s * 0.42, 3.25, 3.12], [s * 0.42, 3.25, 2.72]], "radius": 0.018, "smooth": False}, "slot": "yellow", "segments": 8})
        p.append(box([s * 0.72, 0.42, 0.95], [s * 1.16, 1.0, 1.42], "dark"))
        for k in range(3):
            p += [rod([s * 1.14, 0.53 + k * 0.18, 1.2], [s * 1.23, 0.53 + k * 0.18, 1.2], 0.05, "steel", 14), {"torus": {"centre": [s * 1.2, 0.53 + k * 0.18, 1.34], "radius": 0.045, "thickness": 0.009, "axis": "x"}, "slot": "red", "segments": 14}]
    for k in range(7):  # the ladder at the back
        p.append(rod([-0.2, 3.74, 1.2 + k * 0.25], [0.2, 3.74, 1.2 + k * 0.25], 0.014, "steel", 7))
    for x in (-0.2, 0.2):
        p.append({"tube": {"path": [[x, 3.74, 0.98], [x, 3.74, 2.8], [x, 3.4, 2.98], [x, 3.2, 2.84]], "radius": 0.018}, "slot": "steel", "segments": 8})
    # A reel with its hose, behind the cab on the left.
    p += [{"torus": {"centre": [0.86, 3.78 - 0.0, 1.5], "radius": 0.24, "thickness": 0.05, "axis": "y"}, "slot": "rubber", "segments": 28}, {"torus": {"centre": [0.86, 3.86, 1.5], "radius": 0.2, "thickness": 0.05, "axis": "y"}, "slot": "rubber", "segments": 28}, rod([0.86, 3.6, 1.5], [0.86, 3.93, 1.5], 0.07, "steel", 14)]
    return p


def truck():
    p = chassis() + cab() + bed() + freight()
    far = big(chassis(18) + cab() + bed() + freight(), 0.07)
    return craft("truck", p, 8, 62000, 220, (far, 14000), 2048)


def tanker():
    p = chassis() + cab() + tank()
    far = big(chassis(18) + cab() + tank(), 0.07)
    return craft("tanker", p, 8, 62000, 220, (far, 14000), 2048)


ALL = {"lighter": lighter, "truck": truck, "tanker": tanker}

if __name__ == "__main__":
    run(ALL, "field")
