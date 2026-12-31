"""Writes the Barefoot Line of the Amber Riverlands (Solvane): `python tools/props/barefoot_line.py`.

`prop_boot_line`: a sagging rope between two leaning willow poles from which the Red-Briar robbers hang the boots of
those they sent home barefoot, a pair to a victim, tied at the laces, crimson rags between them. Along x, 6 m.
`prop_boot_heap`: boots nobody has hung up yet, beside an upturned crate. The ground is z = 0.
"""
import json
import math
import random
from pathlib import Path

SPECS = Path(__file__).resolve().parents[2] / "assets/specs"


def leather(base, wear, seed):
    """Worn leather: scuffed pale where it bends, mud up from the sole, creases across the instep."""
    dark = [c * 0.4 for c in base]
    return {"base_color": [*base, 1], "roughness": 0.72, "metallic": 0.0, "pattern": {"layers": [
        {"mottle": {"color": dark, "scale": 11, "coverage": 0.5, "contrast": 1.5, "seed": seed, "amount": 0.65}},
        {"grain": {"color": dark, "spacing": 0.03, "axis": "z", "warp": 1.8, "sharpness": 3, "seed": seed + 1, "amount": 0.5, "relief": -0.002}},
        {"mottle": {"color": wear, "scale": 16, "coverage": 0.28, "contrast": 2.2, "seed": seed + 2, "amount": 0.5}},
        {"cavities": {"color": [0.015, 0.01, 0.007], "radius": 0.02, "amount": 0.7}},
        {"edges": {"color": wear, "radius": 0.012, "breakup": 0.6, "amount": 0.5}}]}}


def rag(base, seed):
    return {"base_color": [*base, 1], "roughness": 0.95, "metallic": 0.0, "pattern": {"layers": [
        {"mottle": {"color": [c * 0.4 for c in base], "scale": 8, "coverage": 0.5, "seed": seed, "amount": 0.7}},
        {"mottle": {"color": [min(1, c * 1.5) for c in base], "scale": 14, "coverage": 0.3, "seed": seed + 5, "amount": 0.4}}]}}


WOOD = {"base_color": [0.20, 0.145, 0.09, 1], "roughness": 0.92, "metallic": 0.0, "pattern": {"layers": [
    {"mottle": {"color": [0.075, 0.05, 0.03], "scale": 9, "stretch": [1, 1, 7], "coverage": 0.5, "relief": -0.004}},
    {"mottle": {"color": [0.36, 0.30, 0.21], "scale": 6, "stretch": [1, 1, 5], "coverage": 0.3, "seed": 5, "amount": 0.6}},
    {"facing": {"color": [0.12, 0.16, 0.06], "direction": [0, 0, 1], "angle": 55, "breakup": 0.8, "scale": 6, "seed": 6, "amount": 0.4}}]}}
ROPE = {"base_color": [0.30, 0.22, 0.125, 1], "roughness": 0.95, "metallic": 0.0,
        "pattern": {"layers": [{"grain": {"color": [0.12, 0.08, 0.045], "spacing": 0.018, "axis": "x", "warp": 0.4, "relief": -0.003}}]}}
SOLE = {"base_color": [0.05, 0.035, 0.024, 1], "roughness": 0.95, "metallic": 0.0,
        "pattern": {"layers": [{"mottle": {"color": [0.17, 0.125, 0.08], "scale": 12, "coverage": 0.45, "amount": 0.8}}]}}
MATERIALS = {"wood": WOOD, "rope": ROPE, "sole": SOLE,
             "brown": leather([0.17, 0.085, 0.042], [0.36, 0.23, 0.13], 21), "black": leather([0.045, 0.036, 0.032], [0.18, 0.14, 0.11], 31),
             "tan": leather([0.30, 0.175, 0.085], [0.47, 0.33, 0.19], 41), "green": leather([0.10, 0.105, 0.05], [0.24, 0.25, 0.12], 51),
             "red": rag([0.33, 0.035, 0.05], 3)}


def boot(slot, height=0.30, size=1.0, limp=0.0):
    """A boot standing at the origin, toe to -y, about 0.29 m long. Its shaft is open and folds over by `limp`."""
    s = size
    height = max(height, 0.215 * s)
    upper = {"loft": {"sections": [
        [0.022 * s, 0.054 * s, 0.150 * s, -0.070 * s], [0.055 * s, 0.056 * s, 0.150 * s, -0.070 * s], [0.085 * s, 0.050 * s, 0.128 * s, -0.052 * s],
        [0.110 * s, 0.046 * s, 0.090 * s, -0.016 * s], [0.140 * s, 0.047 * s, 0.066 * s, 0.008 * s], [0.190 * s, 0.052 * s, 0.060 * s, 0.016 * s + limp * 0.2],
        [0.190 * s + (height - 0.190 * s) * 0.6, 0.058 * s, 0.064 * s, 0.020 * s + limp * 0.6], [height, 0.060 * s, 0.066 * s, 0.022 * s + limp]]}, "slot": slot, "segments": 14, "bevel": False}
    mouth = {"loft": {"sections": [[height - 0.004, 0.050 * s, 0.056 * s, 0.022 * s + limp], [height + 0.003, 0.050 * s, 0.056 * s, 0.022 * s + limp]]}, "slot": "sole", "segments": 14, "bevel": False}
    cuff = {"loft": {"sections": [[height - 0.035, 0.0625 * s, 0.069 * s, 0.021 * s + limp * 0.9], [height + 0.002, 0.066 * s, 0.072 * s, 0.022 * s + limp]]}, "slot": slot, "segments": 14, "bevel": False}
    sole = {"loft": {"sections": [[-0.012, 0.056 * s, 0.153 * s, -0.070 * s], [0.024 * s, 0.060 * s, 0.158 * s, -0.070 * s]]}, "slot": "sole", "segments": 16, "bevel": False}
    laces = [{"tube": {"path": [[-0.034 * s, y + 0.020 * s, z], [0, y, z + 0.004], [0.034 * s, y + 0.020 * s, z]], "radius": 0.005, "smooth": False}, "slot": "rope", "segments": 4, "bevel": False}
             for y, z in ((-0.112 * s, 0.107 * s), (-0.083 * s, 0.124 * s), (-0.056 * s, 0.146 * s), (-0.043 * s, 0.176 * s))]
    return [upper, mouth, cuff, sole, *laces]


def spec(name, pieces, triangles, bevel=0.004):
    used = {q.get("slot") for p in pieces for q in flat(p)} - {None}
    doc = {"spec_version": 1, "id": name, "generator": "prop.assembly", "textures": {"texels_per_metre": 256, "max_size": 2048},
           "materials": {k: v for k, v in MATERIALS.items() if k in used}, "params": {"settle": False, "bevel": bevel, "pieces": pieces}, "qa": {"max_triangles": triangles, "require_uvs": True, "require_manifold": False, "require_origin_at_base": False, "max_dimension_m": 9.0}}
    (SPECS / f"{name}.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")


def flat(piece):
    return [r for q in piece["group"] for r in flat(q)] if "group" in piece else [piece]


def line():
    rng = random.Random(1405)
    half, top = 2.9, 2.35

    def rope(u):
        return [u * half, 0.03 * math.sin(5 * u), top - 0.42 * (1 - u * u) + 0.02 * math.sin(9 * u)]

    pieces = []
    for side in (-1, 1):
        x = side * half
        pieces.append({"tube": {"path": [[x + side * 0.02, 0.02, -0.35], [x + side * 0.10, -0.03, 0.8], [x + side * 0.05, 0.03, 1.7], [x + side * 0.16, 0, 2.62]], "radius": 0.075}, "slot": "wood", "segments": 9})
        pieces.append({"cylinder": {"a": [x + side * 0.07, 0, 1.9], "b": [x - side * 0.10, 0.14, 2.42], "radius": 0.045, "radius_b": 0.03}, "slot": "wood", "segments": 7})
        for z in (top - 0.03, top + 0.005, top + 0.04):
            pieces.append({"torus": {"centre": [x + side * 0.11, 0, z], "radius": 0.085, "thickness": 0.016, "axis": "z"}, "slot": "rope", "segments": 12})
        pieces.append({"tube": {"path": [[x + side * 0.1, 0, top], [x + side * 0.75, 0.03, 1.1], [x + side * 1.25, 0.05, -0.05]], "radius": 0.014, "smooth": False}, "slot": "rope", "segments": 5, "bevel": False})
        pieces.append({"cylinder": {"a": [x + side * 1.32, 0.05, -0.15], "b": [x + side * 1.2, 0.05, 0.24], "radius": 0.032}, "slot": "wood", "segments": 6})
    pieces.append({"tube": {"path": [[-half - 0.1, 0, top], *[rope(-0.94 + 1.88 * k / 14) for k in range(15)], [half + 0.1, 0, top]], "radius": 0.017}, "slot": "rope", "segments": 6, "bevel": False})
    slots = ["brown", "black", "tan", "brown", "green", "black", "brown", "tan", "black", "brown", "green"]
    for i, slot in enumerate(slots):
        u = -0.86 + 1.72 * i / (len(slots) - 1) + rng.uniform(-0.03, 0.03)
        x, y, z = rope(u)
        size = rng.choice((0.8, 1.0, 1.1, 1.25, 0.62)) if i != 5 else 1.9  # one pair was a giant's
        tall = rng.uniform(0.2, 0.36) * (1.4 if i == 5 else 1)
        for k in (-1, 1):
            drop = rng.uniform(0.10, 0.26)
            toe = rng.uniform(28, 62)  # it hangs from its laces, toe down
            turn = rng.uniform(-60, 60) + (180 if rng.random() < 0.4 else 0)
            at = [x + k * (0.055 * size + 0.02), y + k * 0.03, z - drop - tall * 1.0 - 0.02]
            pieces.append({"group": [{"group": boot(slot, tall, size, limp=rng.uniform(-0.02, 0.03)), "rotate": [toe * 0.45, 0, 0], "at": [0, 0, 0]}], "rotate": [0, k * rng.uniform(2, 9), turn], "at": at})
            pieces.append({"tube": {"path": [[x, y, z + 0.018], [(x + at[0]) / 2, (y + at[1]) / 2, z - drop * 0.5], [at[0], at[1], at[2] + tall * 0.97]], "radius": 0.006, "smooth": False}, "slot": "rope", "segments": 4, "bevel": False})
        pieces.append({"torus": {"centre": [x, y, z], "radius": 0.022, "thickness": 0.008, "axis": "x"}, "slot": "rope", "segments": 8})
    for i in range(8):
        u = -0.93 + 1.86 * i / 7 + rng.uniform(-0.03, 0.03)
        x, y, z = rope(u)
        w, h = rng.uniform(0.06, 0.10), rng.uniform(0.3, 0.7)
        pieces.append({"extrude": {"outline": [[-w / 2, 0.02], [w / 2, 0.02], [w * 0.4, -h * 0.5], [w * 0.62, -h * 0.93], [w * 0.1, -h * 0.8], [-w * 0.25, -h], [-w * 0.5, -h * 0.5]], "height": 0.008},
                       "slot": "red", "rotate": [90 + rng.uniform(-6, 6), 0, rng.uniform(-25, 25)], "at": [x, y - 0.012, z]})
    spec("prop_boot_line", pieces, 26000)


def heap():
    rng = random.Random(88)
    pieces = []
    planks = 5
    for k in range(planks):  # the crate, upside down: its bottom boards are its top
        y = -0.24 + 0.48 * k / (planks - 1)
        pieces.append({"box": {"size": [0.78, 0.105, 0.026]}, "slot": "wood", "at": [0, y, 0.47 + rng.uniform(-0.004, 0.004)], "rotate": [0, 0, rng.uniform(-1, 1)]})
    for y in (-0.29, 0.29):
        for z in (0.10, 0.245, 0.39):
            pieces.append({"box": {"size": [0.72, 0.024, 0.124]}, "slot": "wood", "at": [0, y, z], "rotate": [0, rng.uniform(-1, 1), 0]})
    for x in (-0.37, 0.37):
        for z in (0.10, 0.245, 0.39):
            pieces.append({"box": {"size": [0.024, 0.57, 0.128]}, "slot": "wood", "at": [x, 0, z], "rotate": [rng.uniform(-1, 1), 0, 0]})
        for y in (-0.26, 0.26):
            pieces.append({"box": {"size": [0.05, 0.05, 0.46]}, "slot": "wood", "at": [x * 0.93, y, 0.235]})
    slots = ["brown", "black", "tan", "green"]
    for i in range(3):
        for k in (-1, 1):
            pieces.append({"group": boot(slots[i], rng.uniform(0.2, 0.33), 1.0 + 0.1 * i), "rotate": [0, 0, rng.uniform(-5, 5)], "at": [0.62 + 0.36 * i + (0.082 + 0.008 * i) * k, rng.uniform(-0.1, 0.05), 0.018]})
    # Thrown down in front of it, each on its side, none through another.
    lying = [(0.30, -0.62, 20), (0.62, -0.50, 95), (0.92, -0.66, 160), (0.55, -0.86, 230), (0.16, -0.92, 300), (0.88, -1.02, 60)]
    for x, y, turn in lying:
        size = rng.uniform(0.8, 1.1)
        pieces.append({"group": [{"group": boot(rng.choice(slots), rng.uniform(0.2, 0.3), size), "rotate": [0, rng.choice((-88, 88)), 0], "at": [0, 0, 0]}],
                       "rotate": [0, 0, turn], "at": [x, y, 0.058 * size]})
    pieces.append({"group": boot("black", 0.3, 1.05), "rotate": [0, 0, 24], "at": [-0.12, 0.05, 0.505]})
    spec("prop_boot_heap", pieces, 14000)


if __name__ == "__main__":
    line()
    heap()
