"""Writes the wells and the dew net of the Red Crags (Solvane): `python tools/props/clan_wells.py`.

The ground is z = 0; the lowest course goes 0.2 m into it, so they stand on a slope too.
`prop_clan_well`: a ring of worn red blocks round dark water, eleven notches in its rim, a tripod
with rope and bucket, a trough. `prop_shaft_lid`: a capped air shaft of an old water gallery, a collar
of pale fitted stone under a squat dome. `prop_shaft_open`: the same with its lid pushed off and broken.
`prop_dew_net`: a net of cords between two juniper poles that catches the fog of the sea, with a hollowed log
under it that drips into a jar. The net faces -y, where the fog comes from.
"""
import json
import math
import random
from pathlib import Path

SPECS = Path(__file__).resolve().parents[2] / "assets/specs"


def stone(base, dust, dark, seed):
    """Weathered block: tint per patch, dust on top, dirt in the joints, chips along the edges."""
    return {
        "base_color": [*base, 1], "roughness": 0.92, "metallic": 0.0,
        "pattern": {"layers": [
            {"mottle": {"color": dark, "scale": 2.2, "coverage": 0.45, "contrast": 1.6, "seed": seed, "amount": 0.55}},
            {"mottle": {"color": dust, "scale": 9, "coverage": 0.4, "contrast": 2.2, "seed": seed + 1, "amount": 0.4}},
            {"grain": {"color": dark, "spacing": 0.06, "axis": "z", "warp": 1.6, "sharpness": 3, "seed": seed + 2, "amount": 0.35, "relief": -0.003}},
            {"spots": {"color": dark, "size": 0.022, "spacing": 0.07, "density": 0.5, "softness": 0.6, "seed": seed + 3, "amount": 0.6, "relief": -0.004}},
            {"facing": {"color": dust, "direction": [0, 0, 1], "angle": 30, "breakup": 0.7, "scale": 5, "seed": seed + 4, "amount": 0.45}},
            {"gradient": {"color": dust, "axis": "z", "from": 0.0, "to": 0.3, "breakup": 0.7, "amount": 0.55}},
            {"cavities": {"color": [0.03, 0.018, 0.012], "radius": 0.03, "amount": 0.7}},
            {"edges": {"color": [min(1, c * 1.6) for c in base], "radius": 0.03, "breakup": 0.6, "amount": 0.45}},
        ]},
    }


RED = stone([0.36, 0.125, 0.062], [0.47, 0.22, 0.115], [0.19, 0.06, 0.034], 11)
PALE = stone([0.52, 0.40, 0.27], [0.52, 0.27, 0.15], [0.30, 0.21, 0.13], 23)
WOOD = {
    "base_color": [0.17, 0.105, 0.06, 1], "roughness": 0.9, "metallic": 0.0,
    "pattern": {"layers": [
        {"mottle": {"color": [0.07, 0.042, 0.025], "scale": 9, "stretch": [1, 1, 7], "coverage": 0.5, "relief": -0.003}},
        {"mottle": {"color": [0.33, 0.25, 0.17], "scale": 6, "stretch": [1, 1, 5], "coverage": 0.3, "seed": 5, "amount": 0.6}},
    ]},
}
ROPE = {"base_color": [0.30, 0.21, 0.115, 1], "roughness": 0.95, "metallic": 0.0,
        "pattern": {"layers": [{"grain": {"color": [0.12, 0.075, 0.04], "spacing": 0.018, "axis": "z", "warp": 0.4, "relief": -0.003}}]}}
HIDE = {"base_color": [0.15, 0.075, 0.04, 1], "roughness": 0.75, "metallic": 0.0,
        "pattern": {"layers": [{"mottle": {"color": [0.05, 0.026, 0.016], "scale": 9, "coverage": 0.5}}]}}
WATER = {"base_color": [0.012, 0.014, 0.012, 1], "roughness": 0.04, "metallic": 0.0}
DARK = {"base_color": [0.002, 0.0015, 0.001, 1], "roughness": 1.0, "metallic": 0.0}


def ring(rng, inner, outer, z, height, count, slot, turn=0.0, slack=0.012, notch=(), lean=0.8):
    """One course of wedge blocks lying in a circle, no two alike. `lean` 0 for the one everything stands on."""
    cuts = [turn + 360 * (i + rng.uniform(-0.16, 0.16)) / count for i in range(count)]
    out = []
    for i, a in enumerate(cuts):
        b = cuts[(i + 1) % count] + (360 if i == count - 1 else 0)
        gap = math.degrees(slack / outer)
        a, b, r = a + gap, b - gap, outer + rng.uniform(-0.035, 0.035)
        steps = 4
        arc = [math.radians(a + (b - a) * k / steps) for k in range(steps + 1)]
        line = [[r * math.cos(t), r * math.sin(t)] for t in arc] + [[inner * math.cos(t), inner * math.sin(t)] for t in reversed(arc)]
        block = {"extrude": {"outline": [[round(x, 4), round(y, 4)] for x, y in line], "height": round(height + rng.uniform(-0.025, 0.02), 4)},
                 "slot": slot, "rotate": [rng.uniform(-lean, lean), rng.uniform(-lean, lean), 0], "at": [0, 0, z]}
        cut = [{"box": {"size": [0.34, 0.045, 0.12]}, "rotate": [0, 0, n], "at": [r * math.cos(math.radians(n)), r * math.sin(math.radians(n)), z + height]}
               for n in notch if a + 2 < n < b - 2]
        if cut:
            block["cut"] = cut
        out.append(block)
    return out


def dome(rng, radius, rise, z, slot, thick=0.16, only=lambda course, i: True):
    """Courses of slabs leaning in to a cap stone. `only` leaves some out (a broken lid)."""
    out, courses = [], [(0.0, 0.30, 14), (0.30, 0.56, 11), (0.56, 0.79, 7)]
    # The cap of a sphere: from the angle at the collar up to the pole.
    ball = (radius ** 2 + rise ** 2) / (2 * rise)
    foot = math.asin(min(1, radius / ball))
    for c, (lo, hi, count) in enumerate(courses):
        turn = rng.uniform(0, 360 / count)
        for i in range(count):
            if not only(c, i):
                continue
            mid = foot * (1 - (lo + hi) / 2)
            r, up = ball * math.sin(mid), ball * math.cos(mid) - (ball - rise)
            long = ball * foot * (hi - lo) - 0.012
            low = ball * math.sin(foot * (1 - lo))
            top = ball * math.sin(foot * (1 - hi))
            wide = [2 * math.pi * q / count - 0.014 for q in (low, top)]
            a = turn + 360 * i / count
            out.append({
                "extrude": {"outline": [[long / 2, -wide[0] / 2], [long / 2, wide[0] / 2], [-long / 2, wide[1] / 2], [-long / 2, -wide[1] / 2]],
                            "height": thick + rng.uniform(-0.02, 0.02)},
                "slot": slot, "rotate": [0, math.degrees(mid) + rng.uniform(-1.2, 1.2), a],
                "at": [r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z + up - thick]})
    if only(3, 0):
        # The mortar bed under the slabs: no light comes through the joints.
        if only(0, count - 1) and only(0, 13):
            bed = [[ball * math.sin(foot * t / 8), z + ball * math.cos(foot * t / 8) - (ball - rise) - 0.05] for t in range(8, 0, -1)]
            out.append({"lathe": {"profile": [[0.0, z - 0.1], [bed[0][0] - 0.05, z - 0.1], *bed, [0.0, z + rise - 0.05]]}, "slot": slot, "segments": 20, "bevel": False})
        out.append({"cylinder": {"a": [0, 0, z + rise - 0.2], "b": [0, 0, z + rise + 0.045], "radius": ball * math.sin(foot * 0.215), "radius_b": ball * math.sin(foot * 0.17)}, "slot": slot, "segments": 9})
        out.append({"torus": {"centre": [0, 0, z + rise + 0.07], "radius": 0.13, "thickness": 0.02, "axis": "y"}, "slot": "iron"})
    return out


IRON = {"base_color": [0.10, 0.055, 0.035, 1], "roughness": 0.8, "metallic": 0.6,
        "pattern": {"layers": [{"mottle": {"color": [0.24, 0.09, 0.035], "scale": 14, "coverage": 0.55, "roughness": 0.95}}]}}


def spec(name, materials, pieces, triangles, bevel):
    path = SPECS / f"{name}.json"
    body = {"spec_version": 1, "id": name, "generator": "prop.assembly",
            "textures": {"texels_per_metre": 256, "max_size": 2048},
            "materials": materials, "params": {"pieces": pieces, "bevel": bevel, "settle": False},
            "qa": {"max_triangles": triangles, "require_uvs": True, "require_manifold": False, "require_origin_at_base": False, "max_dimension_m": 8.0}}
    path.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    print(path.name, len(pieces), "pieces")


def clan_well():
    rng = random.Random(1111)
    notches = [200 + 13.5 * i for i in range(11)]
    pieces = ring(rng, 1.02, 1.52, -0.2, 0.5, 13, "red", lean=0) + ring(rng, 0.98, 1.44, 0.29, 0.36, 11, "red", 14)
    pieces += ring(rng, 0.92, 1.50, 0.64, 0.17, 9, "red", 5, notch=notches)
    pieces.append({"cylinder": {"a": [0, 0, 0.02], "b": [0, 0, 0.30], "radius": 1.06}, "slot": "water", "segments": 24, "bevel": False})
    # A tripod over the shaft, its feet in the sand outside the ring.
    head = [0.03, -0.02, 2.95]
    for a in (35, 158, 275):
        foot = [1.78 * math.cos(math.radians(a)), 1.78 * math.sin(math.radians(a)), -0.1]
        past = [head[k] + (head[k] - foot[k]) * 0.09 for k in range(3)]
        pieces.append({"cylinder": {"a": foot, "b": past, "radius": 0.078, "radius_b": 0.058}, "slot": "wood", "segments": 9})
    for dz in (-0.05, 0.0, 0.05):
        pieces.append({"torus": {"centre": [0.02, -0.01, 2.9 + dz], "radius": 0.125 - abs(dz) * 0.2, "thickness": 0.024, "axis": "z"}, "slot": "rope"})
    pieces.append({"tube": {"path": [[0.02, -0.01, 2.85], [0.03, 0.0, 2.1], [0.02, 0.01, 1.62]], "radius": 0.016}, "slot": "rope"})
    pieces.append({"torus": {"centre": [0.02, 0.01, 1.47], "radius": 0.155, "thickness": 0.012, "axis": "y"}, "slot": "iron"})
    pieces.append({"lathe": {"profile": [[0.0, 0], [0.125, 0.0], [0.15, 0.14], [0.17, 0.33], [0.18, 0.335], [0.165, 0.30], [0.12, 0.03], [0.0, 0.03]]},
                   "at": [0.02, 0.01, 1.14], "slot": "hide", "segments": 14, "bevel": False})
    # A trough cut from one block, with what the last bucket left in it.
    trough = {"box": {"lower": [-1.0, -0.34, 0], "upper": [1.0, 0.34, 0.46]}, "slot": "red",
              "cut": [{"box": {"lower": [-0.86, -0.21, 0.12], "upper": [0.86, 0.21, 0.6]}}]}
    pieces.append({"group": [trough, {"box": {"lower": [-0.87, -0.22, 0.1], "upper": [0.87, 0.22, 0.30]}, "slot": "water", "bevel": False}],
                   "rotate": [0, 1.2, 22], "at": [2.25, -1.55, -0.13]})
    for x, y, s, t in ((-1.85, 0.75, 0.36, 20), (-1.55, -1.35, 0.28, 55), (0.5, 1.95, 0.3, 80)):
        pieces.append({"box": {"size": [s * 1.5, s, s * 0.8]}, "slot": "red", "rotate": [6, -8, t], "at": [x, y, s * 0.4 - 0.16]})
    spec("prop_clan_well", {"red": RED, "wood": WOOD, "rope": ROPE, "iron": IRON, "hide": HIDE, "water": WATER}, pieces, 12000, 0.022)


def collar(rng):
    return ring(rng, 0.86, 1.30, -0.2, 0.5, 12, "pale", lean=0) + ring(rng, 0.84, 1.24, 0.29, 0.30, 10, "pale", 11) + ring(rng, 0.80, 1.36, 0.58, 0.14, 8, "pale", 3)


def shaft_lid():
    rng = random.Random(1850)
    spec("prop_shaft_lid", {"pale": PALE, "iron": IRON}, collar(rng) + dome(rng, 1.24, 0.52, 0.70, "pale"), 7000, 0.018)


def shaft_open():
    rng = random.Random(1851)
    pieces = collar(rng)
    pieces.append({"cylinder": {"a": [0, 0, 0.0], "b": [0, 0, 0.06], "radius": 0.92}, "slot": "dark", "segments": 24, "bevel": False})
    # Half of the lid leans on the collar, the rest lies round it.
    half = dome(rng, 1.24, 0.52, 0.0, "pale", only=lambda c, i: c < 3 and i < (14, 11, 7)[c] // 2 or c == 3)
    pieces.append({"group": half, "rotate": [0, 38, 205], "at": [-1.86, -1.02, 0.80]})
    for x, y, a, t in ((-2.55, 0.35, 12, 40), (-1.75, 1.05, 80, 10), (-2.9, -0.75, -9, 75), (-1.2, -2.0, 14, 120), (-0.6, 1.75, -12, 200)):
        pieces.append({"box": {"size": [0.52, 0.42, 0.17]}, "slot": "pale", "rotate": [a, 7, t], "at": [x, y, -0.03 if abs(a) < 45 else 0.09]})
    spec("prop_shaft_open", {"pale": PALE, "iron": IRON, "dark": DARK}, pieces, 8000, 0.018)


NET = {"base_color": [0.075, 0.062, 0.045, 1], "roughness": 0.7, "metallic": 0.0,
       "pattern": {"layers": [{"mottle": {"color": [0.16, 0.135, 0.10], "scale": 7, "coverage": 0.4}}]}}
CLAY = {"base_color": [0.27, 0.115, 0.06, 1], "roughness": 0.8, "metallic": 0.0,
        "pattern": {"layers": [
            {"mottle": {"color": [0.13, 0.055, 0.03], "scale": 5, "coverage": 0.45, "amount": 0.7}},
            {"grain": {"color": [0.17, 0.075, 0.04], "spacing": 0.03, "axis": "z", "warp": 0.3, "relief": -0.002}},
            {"gradient": {"color": [0.10, 0.045, 0.025], "axis": "z", "from": 0.35, "to": 0.0, "breakup": 0.6, "amount": 0.7}}]}}


def rag(base, seed):
    return {"base_color": [*base, 1], "roughness": 0.95, "metallic": 0.0,
            "pattern": {"layers": [{"mottle": {"color": [c * 0.45 for c in base], "scale": 11, "coverage": 0.45, "seed": seed}}]}}


def dew_net():
    rng = random.Random(777)
    half, top, low = 1.3, 3.05, 0.62

    def hung(u, v):
        """A point of the net: `u` -1 to 1 from pole to pole, `v` 0 at the beam to 1 at its lower edge."""
        sag = (1 - u * u) * (0.10 + 0.22 * v)
        return [u * half * (1 - 0.10 * v * (1 - v) * 4 * abs(u)), -0.10 - 0.62 * v ** 2.2 - 0.18 * math.sin(math.pi * v) * (1 - u * u), top - (top - low) * v - sag * 0.6]

    pieces = []
    for side in (-1, 1):
        x = side * (half + 0.1)
        # A crooked stem with a fork at its head, in which the beam lies.
        pieces.append({"tube": {"path": [[x + 0.05 * side, 0.03, -0.3], [x - 0.03, -0.02, 0.9], [x + 0.045 * side, 0.03, 1.9], [x, 0, 3.0], [x + 0.03, -0.09, 3.42]], "radius": 0.085}, "slot": "wood", "segments": 9})
        pieces.append({"cylinder": {"a": [x, 0.0, 2.85], "b": [x - 0.03, 0.17, 3.46], "radius": 0.06, "radius_b": 0.045}, "slot": "wood", "segments": 8})
        for z in (0.95, 1.0, 2.94, 2.99, 3.04):
            pieces.append({"torus": {"centre": [x + 0.02 * side, 0.0, z], "radius": 0.098, "thickness": 0.019, "axis": "z"}, "slot": "rope", "segments": 12})
        # Guy ropes to stones before and behind.
        for y in (-1.75, 1.6):
            foot = [x + side * 0.95, y, 0.12]
            pieces.append({"tube": {"path": [[x, 0.0, 3.0], [(x + foot[0]) / 2, y / 2, 1.48], foot], "radius": 0.014, "smooth": False}, "slot": "rope", "segments": 5, "bevel": False})
            for k, z in enumerate((-0.03, 0.12, 0.22)):
                w = 0.36 - 0.07 * k
                pieces.append({"box": {"size": [w, w * 0.8, 0.15 if k < 2 else 0.09]}, "slot": "red", "rotate": [rng.uniform(-5, 5), rng.uniform(-5, 5), rng.uniform(0, 90)], "at": [foot[0], foot[1], z]})
    pieces.append({"tube": {"path": [[-half - 0.42, 0.04, 3.1], [-0.4, 0.05, 3.05], [0.5, 0.03, 3.09], [half + 0.4, 0.06, 3.12]], "radius": 0.058}, "slot": "wood", "segments": 8})
    for i in range(19):
        u = -1 + 2 * i / 18
        path = [hung(u + rng.uniform(-0.012, 0.012), v / 8) for v in range(9)]
        pieces.append({"tube": {"path": [[path[0][0], 0.04, top + 0.10], *path], "radius": 0.015, "smooth": False}, "slot": "net", "segments": 4, "bevel": False})
    for j in range(1, 23):
        if j in (9, 15):  # torn, and never mended
            spans = [(0, 5), (7, 10)]
        else:
            spans = [(0, 10)]
        v = j / 22 + rng.uniform(-0.006, 0.006)
        for a, b in spans:
            pieces.append({"tube": {"path": [hung(-1 + 2 * k / 10, min(1, v)) for k in range(a, b + 1)], "radius": 0.021 if j == 22 else 0.014, "smooth": False}, "slot": "net", "segments": 4, "bevel": False})
    # Rags knotted over the holes.
    for u, v, w, h, slot, turn in ((-0.55, 0.42, 0.17, 0.42, "rag_red", 6), (-0.38, 0.38, 0.13, 0.34, "rag_pale", -8), (0.35, 0.40, 0.15, 0.40, "rag_red", 9),
                                   (0.12, 0.68, 0.22, 0.32, "rag_pale", -5), (0.7, 0.66, 0.12, 0.30, "rag_red", 4)):
        x, y, z = hung(u, v)
        pieces.append({"extrude": {"outline": [[-w / 2, 0], [w / 2, 0.02], [w * 0.42, -h * 0.55], [w * 0.55, -h * 0.94], [w * 0.1, -h * 0.82], [-w * 0.3, -h], [-w * 0.45, -h * 0.5]], "height": 0.012},
                       "slot": slot, "rotate": [78, turn, turn * 1.5], "at": [x, y - 0.035, z]})
    # The gutter: half a log, hollowed, on two stones, lower towards the jar.
    log = {"cylinder": {"a": [-1.55, 0, 0], "b": [1.6, 0, 0], "radius": 0.21, "radius_b": 0.19}, "slot": "wood", "segments": 14,
           "cut": [{"box": {"lower": [-2, -0.4, 0.07], "upper": [2, 0.4, 0.5]}}, {"cylinder": {"a": [-1.43, 0, 0.07], "b": [2, 0, 0.05], "radius": 0.145}}]}
    pieces.append({"group": [log, {"box": {"lower": [-1.42, -0.115, -0.03], "upper": [1.55, 0.115, -0.015]}, "slot": "water", "bevel": False}],
                   "rotate": [0, 3.2, 0], "at": [0, -0.80, 0.44]})
    for x, h in ((-1.15, 0.34), (1.1, 0.24)):
        pieces.append({"box": {"size": [0.34, 0.42, h + 0.1]}, "slot": "red", "rotate": [0, 0, rng.uniform(-14, 14)], "at": [x, -0.80, h / 2 - 0.04]})
    jar = [[0.0, 0], [0.17, 0.0], [0.27, 0.13], [0.30, 0.27], [0.24, 0.40], [0.175, 0.45], [0.215, 0.49], [0.20, 0.50], [0.155, 0.455], [0.19, 0.38], [0.0, 0.38]]
    pieces.append({"group": [{"lathe": {"profile": jar}, "slot": "clay", "segments": 20, "bevel": False},
                             {"cylinder": {"a": [0, 0, 0.385], "b": [0, 0, 0.40], "radius": 0.2}, "slot": "water", "segments": 16, "bevel": False}],
                   "at": [1.86, -0.82, -0.12], "rotate": [2, -3, 0]})
    spec("prop_dew_net", {"wood": WOOD, "rope": ROPE, "net": NET, "red": RED, "clay": CLAY, "water": WATER,
                          "rag_red": rag([0.27, 0.05, 0.028], 3), "rag_pale": rag([0.42, 0.36, 0.27], 4)}, pieces, 14000, 0.012)


if __name__ == "__main__":
    dew_net()
    clan_well()
    shaft_lid()
    shaft_open()
