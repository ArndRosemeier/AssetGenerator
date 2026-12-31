"""Writes the wells of the Red Crags (Solvane): `python tools/props/clan_wells.py`.

The ground is z = 0; the lowest course goes 0.2 m into it, so they stand on a slope too.
`prop_clan_well`: a ring of worn red blocks round dark water, eleven notches in its rim, a tripod
with rope and bucket, a trough. `prop_shaft_lid`: a capped air shaft of an old water gallery, a collar
of pale fitted stone under a squat dome. `prop_shaft_open`: the same with its lid pushed off and broken.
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


if __name__ == "__main__":
    clan_well()
    shaft_lid()
    shaft_open()
