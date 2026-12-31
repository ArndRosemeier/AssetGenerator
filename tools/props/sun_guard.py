"""The guards of Solvane's Hollow Sun, written out as prop.assembly specs.

    python tools/props/sun_guard.py

`creature_sun_guard` stands like a statue (Perch), wakes (Wake) and fights with its gnomon spear.
`prop_sun_guard_statue` is the same figure in the same pose, without a rig and with a dead lens:
a hall full of them hides the one that lives. `prop_sun_guard_broken` is one that lost its head
and an arm. `prop_sun_guard_plinth` is what they stand on.

Blocks of sandstone with open joints on bronze pins, a round lens for a face, the disc of a sundial
behind the head. Metres, Z up, front -Y; the guard's right side (its spear) is -X.
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

STONE = {
    "base_color": [0.5, 0.36, 0.2, 1.0],
    "roughness": 0.93,
    "metallic": 0.0,
    "pattern": {
        "layers": [
            {"mottle": {"color": [0.62, 0.47, 0.29], "scale": 2.2, "stretch": [1, 1, 0.35], "coverage": 0.45,
                        "contrast": 1.6, "amount": 0.7, "seed": 3}},
            {"mottle": {"color": [0.38, 0.26, 0.14], "scale": 6.0, "coverage": 0.34, "contrast": 1.5, "amount": 0.6,
                        "relief": -0.003, "seed": 11}},
            {"cells": {"size": 0.23, "width": 0.006, "color": [0.17, 0.11, 0.06], "fill": 0.08, "amount": 0.8,
                       "relief": -0.004, "seed": 6}},
            {"mottle": {"color": [0.26, 0.17, 0.1], "scale": 38.0, "coverage": 0.12, "contrast": 3.0, "amount": 0.65,
                        "relief": -0.003, "seed": 21}},
            {"edges": {"color": [0.74, 0.58, 0.38], "radius": 0.016, "breakup": 0.6, "amount": 0.75}},
        ]
    },
}
BRONZE = {
    "base_color": [0.3, 0.18, 0.07, 1.0],
    "roughness": 0.5,
    "metallic": 0.8,
    "pattern": {
        "layers": [
            {"mottle": {"color": [0.12, 0.075, 0.04], "scale": 8.0, "coverage": 0.45, "contrast": 2.4, "amount": 0.8,
                        "roughness": 0.75, "relief": -0.001, "seed": 4}},
            {"mottle": {"color": [0.13, 0.27, 0.21], "scale": 16.0, "coverage": 0.26, "contrast": 3.0, "amount": 0.75,
                        "roughness": 0.95, "relief": 0.001, "seed": 8}},
            {"edges": {"color": [0.68, 0.46, 0.2], "radius": 0.012, "breakup": 0.45, "amount": 0.8, "roughness": 0.28}},
        ]
    },
}
LIT = {"base_color": [0.85, 0.36, 0.07, 1.0], "roughness": 0.08, "metallic": 0.0,
       "emission": 0.7}
DEAD = {"base_color": [0.045, 0.05, 0.05, 1.0], "roughness": 0.1, "metallic": 0.0}

BONES = {
    "hips": {"head": [0, 0, 0.98], "tail": [0, 0, 1.14]},
    "chest": {"parent": "hips", "head": [0, 0, 1.14], "tail": [0, 0, 1.68]},
    "head": {"parent": "chest", "head": [0, 0, 1.7], "tail": [0, 0, 2.1]},
    "upper_arm.L": {"parent": "chest", "head": [0.45, 0, 1.56], "tail": [0.47, 0, 1.17]},
    "forearm.L": {"parent": "upper_arm.L", "head": [0.47, 0, 1.17], "tail": [0.47, 0, 0.78]},
    "thigh.L": {"parent": "hips", "head": [0.19, 0, 0.98], "tail": [0.19, -0.03, 0.59]},
    "shin.L": {"parent": "thigh.L", "head": [0.19, -0.03, 0.59], "tail": [0.19, 0.02, 0.18]},
    "foot.L": {"parent": "shin.L", "head": [0.19, 0.02, 0.18], "tail": [0.19, -0.2, 0.05]},
}
#: How it stands on its plinth: the spear upright beside it, the head a little bowed.
PERCH = {"upper_arm.R": 16, "forearm.R": 74, "head": -9}


def block(rng, lower, upper, taper=0.0, chips=2, **more):
    """A block of stone a little out of true; `taper`: so much narrower (a share) at its foot.
    Its corners are knocked off at `chips` places."""
    (x0, y0, z0), (x1, y1, z1) = lower, upper
    cx, w, h = (x0 + x1) / 2, x1 - x0, z1 - z0
    j = lambda: rng.uniform(-0.006, 0.006)  # noqa: E731
    low = w * (1 - taper) / 2
    outline = [[cx - low + j(), j()], [cx + low + j(), j()], [cx + w / 2 + j(), h + j()], [cx - w / 2 + j(), h + j()]]
    piece = {"extrude": {"outline": [[round(a, 4), round(b, 4)] for a, b in outline], "height": round(y1 - y0, 4), "bevel": 0.012},
             "rotate": [90, 0, 0], "at": [0, round(y1, 4), round(z0, 4)], "slot": "stone"}
    cuts = []
    for _ in range(chips):
        sx, sz, sy = rng.choice([-1, 1]), rng.choice([0, 1]), rng.choice([-1, -1, 1])
        half = low if sz == 0 else w / 2
        size = rng.uniform(0.05, 0.11)
        cuts.append({"box": {"size": [size, size * rng.uniform(1.0, 2.0), size * rng.uniform(0.7, 1.4)]}, "slot": "stone",
                     "rotate": [round(rng.uniform(20, 60)), round(rng.uniform(20, 60)), round(rng.uniform(0, 90))],
                     "at": [round(cx + sx * half, 3), round(y0 if sy < 0 else y1, 3), round(z0 + sz * h, 3)]})
    if cuts:
        piece["cut"] = cuts
    piece.update(more)
    return piece


def pin(at, r=0.022, out=0.02, axis=1):
    a, b = list(at), list(at)
    a[axis] += out
    b[axis] -= out
    return {"cylinder": {"a": a, "b": b, "radius": r}, "slot": "bronze", "segments": 8}


def collar(at, half, tall=0.05):
    """A bronze band round a joint."""
    x, y, z = at
    return {"loft": {"sections": [[-tall / 2, half[1], half[0]], [0, half[1] + 0.012, half[0] + 0.012], [tall / 2, half[1], half[0]]], "power": 5},
            "segments": 16, "at": [x, y, z], "slot": "bronze"}


def disc():
    """The sundial behind its head: a plate with twelve teeth, two of them gone, and a rim."""
    out = []
    for k in range(144):
        a = k / 144 * math.tau
        tooth = (k // 12) % 12
        into = abs((k % 12) - 6) / 6
        r = 0.33 + (0.11 * max(0.0, 1 - into * 1.7) if tooth not in (4, 9) else 0.0)
        out.append([round(r * math.sin(a), 4), round(r * math.cos(a), 4)])
    y = 0.235
    plate = {"extrude": {"outline": out[::-1], "height": 0.026}, "rotate": [90, 0, 0], "at": [0, y, 1.93], "slot": "bronze"}
    rings = [{"torus": {"centre": [0, y - 0.026, 1.93], "radius": r, "thickness": 0.012, "axis": "y"}, "slot": "bronze", "segments": 40}
             for r in (0.31, 0.25)]
    boss = {"cylinder": {"a": [0, y + 0.03, 1.93], "b": [0, 0.1, 1.93], "radius": 0.07}, "slot": "bronze"}
    return [plate, *rings, boss]


def spear():
    """Straight ahead at rest: the forearm that holds it hangs down then."""
    x, z = -0.47, 0.76
    head = {"blade": {"stations": [[0, 0.02, 0.02, 0.03], [0.05, 0.075, 0.075, 0.036], [0.16, 0.05, 0.05, 0.03], [0.4, 0, 0, 0.004]]},
            "rotate": [90, 0, 0], "at": [x, -0.86, z], "slot": "bronze"}
    return [{"cylinder": {"a": [x, 1.1, z], "b": [x, -0.88, z], "radius": 0.021}, "slot": "bronze", "segments": 10}, head,
            *[{"torus": {"centre": [x, y, z], "radius": 0.024, "thickness": 0.012, "axis": "y"}, "slot": "bronze", "segments": 12} for y in (1.06, -0.2, 0.2, -0.84)]]


def pieces(broken=False):
    """bone -> its pieces."""
    rng = random.Random(1207)
    b = {}
    b["hips"] = [block(rng, (-0.27, -0.16, 0.95), (0.27, 0.17, 1.1), chips=1), collar((0, 0, 1.12), (0.27, 0.18), 0.07),
                 {"cylinder": {"a": [0, -0.17, 1.12], "b": [0, -0.215, 1.12], "radius": 0.06}, "slot": "bronze", "segments": 12}]
    # The kilt: slabs of different lengths round the hips.
    for x, w, foot in ((-0.21, 0.15, 0.7), (0, 0.23, 0.6), (0.21, 0.15, 0.68)):
        for y0, y1, tilt in ((-0.225, -0.165, -5), (0.175, 0.23, 5)):
            slab = block(rng, (x - w / 2, y0, foot + (0.04 if y0 > 0 else 0)), (x + w / 2, y1, 1.09), taper=-0.12, chips=1)
            b["hips"].append({"group": [slab, pin((x, (y0 + y1) / 2, 1.03), out=0.045)], "rotate": [tilt * 0.6, 0, 0], "at": [0, tilt * 0.0092, 0]})
    for s in (-1, 1):
        b["hips"].append(block(rng, (min(s * 0.275, s * 0.33), -0.13, 0.7), (max(s * 0.275, s * 0.33), 0.14, 1.09), chips=1))
    b["chest"] = [block(rng, (-0.29, -0.17, 1.15), (0.29, 0.18, 1.31), taper=0.06, chips=1),
                  block(rng, (-0.37, -0.215, 1.325), (-0.006, 0.2, 1.66), taper=0.1), block(rng, (0.006, -0.215, 1.325), (0.37, 0.2, 1.66), taper=0.1),
                  collar((0, 0, 1.69), (0.12, 0.12), 0.07), pin((-0.27, -0.21, 1.59)), pin((0.27, -0.21, 1.59)), pin((-0.2, -0.17, 1.24)), pin((0.2, -0.17, 1.24)),
                  {"torus": {"centre": [0, -0.215, 1.5], "radius": 0.085, "thickness": 0.016, "axis": "y"}, "slot": "bronze", "segments": 24},
                  {"box": {"lower": [-0.007, -0.235, 1.44], "upper": [0.007, -0.21, 1.56]}, "slot": "bronze", "rotate": [0, 0, 0]}]
    if not broken:
        b["head"] = [block(rng, (-0.18, -0.17, 1.74), (0.18, 0.17, 2.12), taper=0.08, chips=3),
                     {"cylinder": {"a": [0, -0.13, 1.93], "b": [0, -0.2, 1.93], "radius": 0.145}, "slot": "bronze", "segments": 28},
                     {"torus": {"centre": [0, -0.2, 1.93], "radius": 0.128, "thickness": 0.03, "axis": "y"}, "slot": "bronze", "segments": 28},
                     {"sphere": {"centre": [0, 0, 0], "radius": 0.118}, "scale": [1, 0.5, 1], "at": [0, -0.2, 1.93], "slot": "lens", "segments": 24},
                     *[pin((0.152 * math.sin(a), -0.2, 1.93 + 0.152 * math.cos(a)), 0.012, 0.012) for a in [k * math.tau / 8 for k in range(8)]], *disc()]
    for side, s in (("R", -1), ("L", 1)):
        span = lambda a, c: (min(s * a, s * c), max(s * a, s * c))  # noqa: B023, E731
        x0, x1 = span(0.375, 0.6)
        u0, u1 = span(0.39, 0.55)
        arm = [block(rng, (x0, -0.17, 1.44), (x1, 0.17, 1.72), taper=0.12), block(rng, (u0, -0.095, 1.22), (u1, 0.105, 1.43), chips=1),
               pin((s * 0.5, 0, 1.66), 0.026, 0.19), {"sphere": {"centre": [s * 0.47, 0, 1.17], "radius": 0.082}, "slot": "bronze", "segments": 14}]
        f0, f1 = span(0.37, 0.57)
        h0, h1 = span(0.39, 0.55)
        fore = [block(rng, (f0, -0.11, 0.9), (f1, 0.12, 1.12), taper=0.16), collar((s * 0.47, 0, 0.88), (0.075, 0.075), 0.05),
                block(rng, (h0, -0.09, 0.69), (h1, 0.09, 0.86), chips=1), pin((s * 0.47, 0, 1.02), out=0.13)]
        for k in range(4):  # the fingers, closed
            y = -0.066 + k * 0.044
            fore.append({"box": {"size": [0.05, 0.039, 0.1]}, "at": [s * 0.4, round(y, 3), 0.755], "slot": "stone", "bevel": True})
        if side == "R":
            fore += spear()
        if broken and side == "L":
            arm, fore = arm[:1], []
        b[f"upper_arm.{side}"], b[f"forearm.{side}"] = arm, fore
        x = s * 0.19
        b[f"thigh.{side}"] = [block(rng, (x - 0.12, -0.14, 0.63), (x + 0.12, 0.13, 0.94), taper=0.08, chips=1), pin((x, -0.01, 0.59), 0.05, 0.124)]
        b[f"shin.{side}"] = [block(rng, (x - 0.125, -0.15, 0.24), (x + 0.125, 0.12, 0.565), taper=-0.06), collar((x, -0.005, 0.215), (0.1, 0.1), 0.05),
                             block(rng, (x - 0.09, -0.185, 0.45), (x + 0.09, -0.12, 0.6), chips=1)]
        b[f"foot.{side}"] = [block(rng, (x - 0.13, -0.16, 0.0), (x + 0.13, 0.17, 0.19), taper=-0.05, chips=1),
                             *[block(rng, (x - 0.125 + k * 0.085, -0.27, 0.0), (x - 0.045 + k * 0.085, -0.155, 0.12 - 0.015 * k), chips=0) for k in range(3)]]
    return b


def standing(bones, parts, pose):
    """The parts in `pose` (pitch in degrees per bone), without a rig: each turned about its bone's
    head, after its parent."""
    twin = lambda b: {**b, "head": [-b["head"][0], *b["head"][1:]], **({"parent": b["parent"].replace(".L", ".R")} if "parent" in b else {})}  # noqa: E731
    every = {**bones, **{k.replace(".L", ".R"): twin(v) for k, v in bones.items() if k.endswith(".L")}}

    def gather(bone):
        mine = list(parts.get(bone, []))
        for child, v in every.items():
            if v.get("parent") == bone:
                mine += gather(child)
        turn = pose.get(bone, 0)
        if not turn or not mine:
            return mine
        h = every[bone]["head"]
        back = {"group": mine, "at": [-c for c in h]}
        return [{"group": [back], "rotate": [-turn, 0, 0], "at": h}]

    return gather("hips")


def keys(*at, **more):
    return {"keys": {"ease": "smooth", "at": list(at), **more}}


def key(t, move=(0, 0, 0), feet=True, **pitch):
    turns = {}
    for k, v in pitch.items():
        name = k.replace("_L", ".L").replace("_R", ".R")
        turns[name] = v if isinstance(v, dict) else {"pitch": v}
    out = {"t": t, "turns": turns, "move": list(move)}
    if feet:
        out["feet"] = {"leg.*": [0, 0, 0]}
    return out


def clips():
    still = {k.replace(".", "_"): v for k, v in PERCH.items()}
    ready = dict(upper_arm_R=-12, forearm_R=52, upper_arm_L=14, forearm_L=38, chest=-4, head=0)
    low = (0, 0, -0.05)
    carry = [keys(key(0, feet=False, **ready), key(1, feet=False, **ready))]

    def walk(seconds, stride, lift, lean, duty=0.62):
        return {"seconds": seconds, "motions": [
            {"gait": {"legs": {"leg.L": 0.0}, "stride": stride, "lift": lift, "duty": duty}}, {"move": {"z": 0.02, "wave": "bounce", "cycles": 2}},
            {"move": {"z": -0.06, "wave": "constant"}}, *carry, {"turn": {"bone": "chest", "yaw": 7, "cycles": 1, "phase": 0.25}},
            {"turn": {"bone": "chest", "pitch": -lean, "wave": "constant"}}, {"turn": {"bone": "upper_arm.L", "pitch": 20, "cycles": 1, "phase": 0.75}},
            {"turn": {"bone": "head", "yaw": -6, "cycles": 1, "phase": 0.25}}]}

    return {
        "Perch": {"seconds": 1.0, "hold": True, "motions": [keys(key(0, **still), key(1, **still))]},
        # The head comes up first, then the shoulders, then it shakes the dust off.
        "Wake": {"seconds": 1.4, "loop": False, "motions": [keys(
            key(0, **still), key(0.22, **{**still, "head": 8}), key(0.4, **{**still, "head": {"yaw": 24, "pitch": 4}}),
            key(0.58, **{**still, "head": {"yaw": -20, "pitch": 4}, "chest": 5, "upper_arm_L": -14}), key(0.8, low, **{**ready, "chest": -9}), key(1.0, low, **ready))]},
        "Idle": {"seconds": 4.0, "motions": [keys(key(0, low, **ready), key(0.5, (0, 0, -0.062), **{**ready, "chest": -6, "forearm_R": 56}), key(1, low, **ready)),
                                             {"turn": {"bone": "head", "yaw": 14, "cycles": 1}}]},
        "Walk": walk(1.3, 0.62, 0.09, 3),
        "Run": walk(0.6, 1.0, 0.15, 11, 0.5),
        "Attack": {"seconds": 1.3, "loop": False, "motions": [keys(
            key(0, low, **ready),
            key(0.36, (0, 0.1, -0.08), chest={"pitch": 7, "yaw": -26}, head={"yaw": 22}, upper_arm_R=-52, forearm_R=54, upper_arm_L=34, forearm_L=44),
            key(0.5, (0, -0.16, -0.12), chest={"pitch": -13, "yaw": 24}, head={"yaw": -20}, upper_arm_R=46, forearm_R=-26, upper_arm_L=-26, forearm_L=34),
            key(0.62, (0, -0.16, -0.12), chest={"pitch": -14, "yaw": 25}, head={"yaw": -20}, upper_arm_R=48, forearm_R=-27, upper_arm_L=-28, forearm_L=34),
            key(1.0, low, **ready))]},
        "Death": {"seconds": 2.6, "loop": False, "motions": [keys(
            key(0, low, **ready), key(0.25, (0, 0.05, -0.1), chest=10, head=16, upper_arm_R=-6, forearm_R=30, upper_arm_L=-10, forearm_L=20),
            # (It goes down on its knees and its head sinks: what drove it is out.)
            key(0.55, (0, -0.02, -0.4), feet=False, hips=6, chest=4, head=10, upper_arm_R=2, forearm_R=6, upper_arm_L=0, forearm_L=8,
                thigh_L=2, thigh_R=4, shin_L=-82, shin_R=-84, foot_L=-80, foot_R=-80),
            key(0.72, (0, -0.02, -0.41), feet=False, hips=0, chest=-34, head=-14, upper_arm_R=36, forearm_R=-2, upper_arm_L=34, forearm_L=4,
                thigh_L=6, thigh_R=8, shin_L=-90, shin_R=-92, foot_L=-86, foot_R=-86),
            key(1.0, (0, -0.02, -0.41), feet=False, hips=-3, chest=-42, head=-26, upper_arm_R=44, forearm_R=1, upper_arm_L=45, forearm_L=4,
                thigh_L=7, thigh_R=9, shin_L=-90, shin_R=-92, foot_L=-86, foot_R=-86))]},
    }


def spec(id, params, lens, triangles, **qa):
    return {"spec_version": 1, "id": id, "generator": "prop.assembly", "params": params,
            "materials": {"stone": STONE, "bronze": BRONZE, **({"lens": lens} if lens else {})},
            "qa": {"max_triangles": triangles, "require_uvs": True, "require_manifold": True, "require_origin_at_base": False, "max_dimension_m": 3.5, **qa}}


def main():
    parts = pieces()
    rigged = [{**p, "bone": bone} for bone, ps in parts.items() for p in ps]
    moves = clips()
    legs = {"leg.L": {"upper": "thigh.L", "lower": "shin.L", "foot": "foot.L"}}
    out = [spec("creature_sun_guard", {"settle": False, "pieces": rigged, "rig": {"bones": BONES, "legs": legs, "clips": moves}}, LIT, 14000),
           spec("prop_sun_guard_statue", {"settle": False, "pieces": standing(BONES, parts, PERCH)}, DEAD, 14000),
           spec("prop_sun_guard_broken", {"settle": False, "pieces": standing(BONES, pieces(broken=True), PERCH)}, None, 14000)]
    rng = random.Random(5)
    plinth = [block(rng, (-0.55, -0.55, 0), (0.55, 0.55, 0.16), chips=4), block(rng, (-0.45, -0.47, 0.155), (0.45, 0.45, 0.42), chips=5),
              block(rng, (-0.5, -0.52, 0.415), (0.5, 0.5, 0.5), chips=5),
              {"box": {"lower": [-0.2, -0.485, 0.23], "upper": [0.2, -0.46, 0.35]}, "slot": "bronze"}]
    out.append(spec("prop_sun_guard_plinth", {"settle": False, "pieces": plinth}, None, 2500))
    for s in out:
        (ROOT / "assets/specs" / f"{s['id']}.json").write_text(json.dumps(s, indent=1) + "\n")
        print(s["id"])


if __name__ == "__main__":
    main()
