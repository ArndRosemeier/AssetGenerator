"""Dungeon doors, gates, grilles, chests and shrine fittings, written out as prop.assembly specs.

    python tools/props/dungeon.py            # writes assets/specs/prop_dungeon_*.json, prop_shrine_*.json

Props with moving parts also get one spec per part (`<prop>_<part>`): the chest's and the
reliquary's `base` and `lid` (a lid has its hinge line at the origin, so a turn about X opens
it), the floor grate's `slab` and `grate` (the grate lifts out). The whole props stay as they
are, for dressing that never opens.

They show off the kit's CSG (`boolean`, `cut`, holed and bevelled `extrude`, assetkit/csg.py)
and relational placement (`name`, `on`, `align`): windows and slots cut through planks, a
keyhole plate, a pierced reliquary, a basin cut into an altar. Materials are shared with
prop_arched_iron_door (oak, iron, bronze), prop_crypt_lantern (wax) and a dark dungeon stone,
kept in dungeon_materials.json. Metres, Z up, front -Y, feet at the origin.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MATS = json.loads((Path(__file__).with_name("dungeon_materials.json")).read_text(encoding="utf-8"))


def box(size: list, at: list, slot: str | None = None, **more: object) -> dict:
    p: dict = {"box": {"size": size}, "at": at, **more}
    if slot:
        p["slot"] = slot
    return p


def cyl(a: list, b: list, r: float, slot: str | None = None, **more: object) -> dict:
    p: dict = {"cylinder": {"a": a, "b": b, "radius": r}, **more}
    if slot:
        p["slot"] = slot
    return p


def circle(cx: float, cy: float, r: float, n: int = 16) -> list:
    return [
        [round(cx + r * math.cos(2 * math.pi * i / n), 4), round(cy + r * math.sin(2 * math.pi * i / n), 4)]
        for i in range(n)
    ]


def rect(cx: float, cy: float, w: float, h: float) -> list:
    return [
        [cx - w / 2, cy - h / 2],
        [cx + w / 2, cy - h / 2],
        [cx + w / 2, cy + h / 2],
        [cx - w / 2, cy + h / 2],
    ]


def keyhole(cx: float, cy: float, s: float) -> list:
    """A keyhole outline: a round top over a flared slot, `s` the round's radius."""
    top = [
        [round(cx + s * math.cos(a), 4), round(cy + s * math.sin(a), 4)]
        for a in [math.radians(-60 + 300 * i / 14) for i in range(15)]
    ]
    return top + [[cx - s * 0.9, cy - s * 2.6], [cx + s * 0.9, cy - s * 2.6]]


def pointed_arch(w: float, spring: float, rise: float, n: int = 10) -> list:
    """An outline from the floor up two straight jambs to a pointed (two-centred) arch."""
    h = w / 2
    r = (h * h + rise * rise) / (2 * h)  # each arc's radius, centred on the far jamb's line
    pts = [[-h, 0.0], [h, 0.0], [h, spring]]
    for i in range(1, n + 1):  # right arc: centre at (h - r, spring)
        a = math.acos((h - (h - r)) / r) if r else 0
        top = math.acos((0 - (h - r)) / r)
        t = a + (top - a) * i / n
        pts.append([round(h - r + r * math.cos(t), 4), round(spring + r * math.sin(t), 4)])
    left = [[-x, y] for x, y in reversed(pts[3:-1])]
    return pts + left + [[-h, spring]]


# ---------------------------------------------------------------------------------------------


def cell_door() -> dict:
    """A plank cell door: a barred window and a food slot cut through the planks, iron straps,
    a lock box with a keyhole plate and a drop ring, pintle hinges."""
    W, H, T = 1.0, 2.0, 0.08
    grooves = [
        box([0.008, 0.006, H + 0.02], [x, y, H / 2]) for x in (-0.3, -0.1, 0.1, 0.3) for y in (-T / 2, T / 2)
    ]
    leaf = {
        "name": "leaf",
        "boolean": {
            "op": "cut",
            "base": box([W, T, H], [0, 0, H / 2]),
            "tools": [box([0.28, T + 0.02, 0.22], [0, 0, 1.56]), box([0.32, T + 0.02, 0.075], [0, 0, 0.62])]
            + grooves,
        },
        "slot": "oak",
    }
    bezel = {
        "extrude": {
            "outline": rect(0, 0, 0.38, 0.32),
            "holes": [rect(0, 0, 0.28, 0.22)],
            "height": 0.012,
            "bevel": 0.003,
        },
        "rotate": [90, 0, 0],
        "slot": "iron",
        "on": {"to": "leaf", "side": "front", "gap": -0.002},
        "align": {"to": "leaf", "x": "center", "z": "min", "offset": [0, 0, 1.4]},
    }
    bezel_back = {**bezel, "on": {"to": "leaf", "side": "back", "gap": -0.002}}
    straps = [
        box(
            [W - 0.02, 0.012, 0.075],
            [0, 0, 0],
            "iron",
            on={"to": "leaf", "side": "front", "gap": -0.002},
            align={"to": "leaf", "x": "center", "z": "min", "offset": [0, 0, z]},
        )
        for z in (0.18, 0.92, 1.84)
    ]
    rivets = [
        {
            "sphere": {"centre": [0, 0, 0], "radius": 0.011},
            "slot": "iron",
            "on": {"to": "leaf", "side": "front", "gap": 0.002},
            "align": {"to": "leaf", "x": "min", "z": "min", "offset": [0.06, 0, z + 0.0265]},
            "repeat": {"count": 9, "step": [0.11, 0, 0]},
        }
        for z in (0.18, 0.92, 1.84)
    ]
    bars = [cyl([x, 0, 1.43], [x, 0, 1.69], 0.011, "iron") for x in (-0.07, 0.0, 0.07)]
    flap = {
        "extrude": {"outline": rect(0, 0, 0.36, 0.11), "height": 0.008, "bevel": 0.002},
        "rotate": [90, 0, 0],
        "slot": "iron",
        "name": "flap",
        "on": {"to": "leaf", "side": "front", "gap": 0.0},
        "align": {"to": "leaf", "x": "center", "z": "min", "offset": [0, 0, 0.6]},
    }
    lock = {
        "name": "lock",
        **box([0.14, 0.05, 0.2], [0, 0, 0], "iron"),
        "on": {"to": "leaf", "side": "front", "gap": -0.002},
        "align": {"to": "leaf", "x": "max", "z": "min", "offset": [-0.1, 0, 1.02]},
    }
    plate = {
        "extrude": {
            "outline": rect(0, 0, 0.1, 0.15),
            "holes": [keyhole(0, 0.02, 0.012)],
            "height": 0.006,
            "bevel": 0.0015,
        },
        "rotate": [90, 0, 0],
        "slot": "bronze",
        "on": {"to": "lock", "side": "front", "gap": -0.001},
        "align": {"to": "lock", "x": "center", "z": "center"},
    }
    ring = {
        "torus": {"centre": [0, 0, 0], "radius": 0.05, "thickness": 0.012, "axis": "y"},
        "slot": "iron",
        "on": {"to": "leaf", "side": "front", "gap": -0.006},
        "align": {"to": "leaf", "x": "min", "z": "min", "offset": [0.62, 0, 1.06]},
    }
    hinges = [
        cyl([-W / 2 - 0.02, 0, z], [-W / 2 - 0.02, 0, z + 0.12], 0.022, "iron") for z in (0.12, 0.86, 1.78)
    ]
    return {
        "pieces": [leaf, bezel, bezel_back, *straps, *rivets, *bars, flap, lock, plate, ring, *hinges],
        "slots": ["oak", "iron", "bronze"],
        "qa": 9000,
        "dim": 2.2,
    }


def portcullis() -> dict:
    """A portcullis: square uprights ending in spikes, flat cross bars notched to take them,
    bolted where they cross."""
    W, H = 2.4, 3.0
    xs = [round(-1.1 + 0.2 * i, 3) for i in range(12)]
    uprights = [
        {
            "name": "uprights",
            "group": [box([0.05, 0.05, H - 0.2], [x, 0, 0.2 + (H - 0.2) / 2]) for x in xs],
            "slot": "iron",
        }
    ]
    spikes = [
        {
            "loft": {"sections": [[0.0, 0.005, 0.005], [0.2, 0.026, 0.026]], "power": 6},
            "at": [x, 0, 0.0],
            "slot": "iron",
        }
        for x in xs
    ]
    notches = [box([0.056, 0.03, 0.14], [x, -0.012, 0]) for x in xs]
    cross = [
        {
            "boolean": {"op": "cut", "base": box([W + 0.06, 0.03, 0.12], [0, 0, 0]), "tools": notches},
            "slot": "iron",
            "on": {"to": "uprights", "side": "back", "gap": -0.012},
            "align": {"to": "uprights", "x": "center", "z": "min", "offset": [0, 0, z]},
        }
        for z in (0.3, 1.05, 1.8, 2.55)
    ]
    # A bolt through each crossing, its head proud of the uprights' front.
    bolts = [
        {
            "cylinder": {"a": [xs[0], 0.05, z + 0.06], "b": [xs[0], -0.035, z + 0.06], "radius": 0.012},
            "slot": "iron",
            "repeat": {"count": 12, "step": [0.2, 0, 0]},
        }
        for z in (0.5, 1.25, 2.0, 2.75)
    ]
    top = box([W + 0.1, 0.09, 0.14], [0, 0.0, H - 0.05], "iron")
    return {"pieces": [*uprights, *spikes, *cross, *bolts, top], "slots": ["iron"], "qa": 14000, "dim": 3.1}


def floor_grate() -> dict:
    """A drain in the floor: a stone slab with a round seat and a dark pit cut into it, an iron
    grate of slots sitting in the seat."""
    slab = {
        "name": "slab",
        "boolean": {
            "op": "cut",
            "base": box([1.0, 1.0, 0.14], [0, 0, 0.07]),
            "tools": [cyl([0, 0, 0.1], [0, 0, 0.2], 0.37), cyl([0, 0, 0.03], [0, 0, 0.2], 0.3)],
        },
        "slot": "stone",
    }
    slots = [
        rect(x, 0, 0.034, 2 * math.sqrt(max(0.0, 0.29**2 - x * x)) - 0.04)
        for x in [-0.24 + 0.06 * i for i in range(9)]
    ]
    loose = {
        "extrude": {"outline": circle(0, 0, 0.365, 40), "holes": slots, "height": 0.03, "bevel": 0.004},
        "slot": "iron",
    }
    grate = {**loose, "on": {"to": "slab", "side": "top", "gap": -0.042}, "align": "slab"}
    return {
        "pieces": [slab, grate],
        "slots": ["stone", "iron"],
        "qa": 6000,
        "dim": 1.1,
        # The grate lifts out of its seat (0.098 m up the slab): two models a game moves apart.
        "parts": {
            "slab": {"pieces": [slab], "slots": ["stone"], "qa": 3000},
            "grate": {"pieces": [loose], "slots": ["iron"], "qa": 4000},
        },
    }


def wall_grille() -> dict:
    """A barred window in a stone surround: a pointed-arch opening through a bevelled block,
    iron bars let into the stone, a cross bar through them."""
    surround = {
        "name": "surround",
        "extrude": {
            "outline": rect(0, 0.7, 1.1, 1.4),
            "holes": [[[x, y + 0.2] for x, y in pointed_arch(0.6, 0.6, 0.42)]],
            "height": 0.32,
            "bevel": 0.02,
        },
        "rotate": [90, 0, 0],
        "at": [0, 0.16, 0],
        "slot": "stone",
    }
    bars = [
        cyl([x, 0, 0.12], [x, 0, 1.28 if abs(x) < 0.1 else 1.05], 0.016, "iron")
        for x in (-0.2, -0.07, 0.07, 0.2)
    ]
    cross = {
        "boolean": {
            "op": "cut",
            "base": box([0.74, 0.02, 0.05], [0, 0, 0.62]),
            "tools": [cyl([x, -0.05, 0.62], [x, 0.05, 0.62], 0.017) for x in (-0.2, -0.07, 0.07, 0.2)],
        },
        "slot": "iron",
    }
    return {"pieces": [surround, *bars, cross], "slots": ["stone", "iron"], "qa": 6000, "dim": 1.5}


def chest() -> dict:
    """An iron-bound strongbox: a barrel lid (a block cut to a curve), banded body and lid,
    a keyhole plate and hasp on the front, ring handles on the ends, a plinth of skids. Its boards
    run across (`oak_boards`: the door's oak with the grain turned and no moss)."""
    W, D, Hb = 0.9, 0.55, 0.4
    R = 0.31
    cz = Hb + 0.2 - R
    # The base is a real box, 4 cm walls round an empty inside: seen when the lid stands open.
    inside = box([W - 0.08, D - 0.08, Hb], [0, 0, 0.1 + Hb / 2])
    def hollow(piece: dict, into: float) -> dict:
        # The iron ends `into` the boards, so no iron face lies in the plane of a wooden one.
        cut = box([W - 0.08 + 2 * into, D - 0.08 + 2 * into, Hb + into], [0, 0, 0.1 + Hb / 2 - into / 2])
        slot = piece.pop("slot")
        return {"boolean": {"op": "cut", "base": piece, "tools": cut}, "slot": slot}

    body = {
        "name": "body",
        "boolean": {
            "op": "cut",
            "base": box([W, D, Hb], [0, 0, 0.04 + Hb / 2]),
            "tools": [
                inside,
                *(box([W + 0.02, 0.008, 0.006], [0, y, z]) for y in (-D / 2, D / 2) for z in (0.17, 0.3)),
            ],
        },
        "slot": "oak_boards",
    }
    lid = {
        "name": "lid",
        "boolean": {
            "op": "intersect",
            "base": box([W, D, 0.2], [0, 0, 0.04 + Hb + 0.1]),
            "tools": {
                "cylinder": {"a": [-0.5, 0, 0.04 + cz], "b": [0.5, 0, 0.04 + cz], "radius": R},
                "segments": 48,
            },
        },
        "slot": "oak_boards",
    }

    def lid_band(x: float) -> dict:
        return {
            "boolean": {
                "op": "intersect",
                "base": {
                    "boolean": {
                        "op": "cut",
                        "base": cyl(
                            [x - 0.03, 0, 0.04 + cz], [x + 0.03, 0, 0.04 + cz], R + 0.008, segments=48
                        ),
                        "tools": cyl(
                            [x - 0.04, 0, 0.04 + cz], [x + 0.04, 0, 0.04 + cz], R - 0.004, segments=48
                        ),
                    }
                },
                "tools": box([0.08, D + 0.04, 0.21], [x, 0, 0.04 + Hb + 0.105]),
            },
            "slot": "iron",
        }

    # The bands go round under the boards, 1 cm below them: 2 mm flickered on a chest seen from below.
    bands = [
        hollow(box([0.06, D + 0.018, Hb + 0.012], [x, 0, 0.036 + Hb / 2], "iron"), 0.015) for x in (-0.34, 0.0, 0.34)
    ]
    lbands = [lid_band(x) for x in (-0.34, 0.34)]
    # The rim stands 6 mm above the boards: flush tops flicker (z-fighting).
    rim = hollow(box([W + 0.012, D + 0.012, 0.036], [0, 0, 0.04 + Hb - 0.012], "iron"), 0.01)
    plate = {
        "name": "plate",
        "extrude": {
            "outline": rect(0, 0, 0.13, 0.17),
            "holes": [keyhole(0, 0.0, 0.013)],
            "height": 0.008,
            "bevel": 0.002,
        },
        "rotate": [90, 0, 0],
        "slot": "bronze",
        "on": {"to": "body", "side": "front", "gap": -0.001},
        "align": {"to": "body", "x": "center", "z": "max", "offset": [0, 0, -0.04]},
    }
    hasp = {
        "extrude": {
            "outline": [[-0.025, 0], [0.025, 0], [0.025, 0.1], [0, 0.12], [-0.025, 0.1]],
            "height": 0.008,
            "bevel": 0.002,
        },
        "rotate": [90, 0, 0],
        "slot": "iron",
        "on": {"to": "lid", "side": "front", "gap": -0.022},
        "align": {"to": "lid", "x": "center", "z": "min", "offset": [0, 0, -0.06]},
    }
    handles = [
        {
            "group": [
                {
                    "torus": {"centre": [0, 0, 0], "radius": 0.055, "thickness": 0.013, "axis": "x"},
                    "at": [0, 0, -0.045],
                },
                box([0.012, 0.08, 0.06], [0, 0, 0.0]),
            ],
            "slot": "iron",
            "on": {"to": "body", "side": side, "gap": 0.0},
            "align": {"to": "body", "y": "center", "z": "max", "offset": [0, 0, -0.08]},
        }
        for side in ("left", "right")
    ]
    skids = [box([W - 0.04, 0.08, 0.05], [0, y, 0.025], "oak_boards") for y in (-0.18, 0.18)]
    base = [body, rim, *bands, plate, *handles, *skids]
    top = [lid, *lbands, hasp]
    return {
        "pieces": [body, lid, rim, *bands, *lbands, plate, hasp, *handles, *skids],
        "slots": ["oak_boards", "iron", "bronze"],
        "qa": 8000,
        "dim": 1.1,
        # The lid opens on a hinge along the body's back top edge: its model has that line at
        # the origin (along X), the base keeps the whole chest's origin.
        "parts": {
            "base": {"pieces": base, "slots": ["oak_boards", "iron", "bronze"], "qa": 6000, "fixed": True},
            "lid": {
                "pieces": top,
                "slots": ["oak_boards", "iron"],
                "qa": 4000,
                "hinge": [0, D / 2, 0.04 + Hb],
            },
        },
    }


def altar() -> dict:
    """A shrine altar: plinth, a block with a sunk front panel holding a sun disc, a top slab
    with an offering basin cut into it, candles on bronze dishes standing on the slab."""
    plinth = box([1.5, 0.8, 0.12], [0, 0, 0.06], "stone", name="plinth")
    block = {
        "name": "block",
        "boolean": {
            "op": "cut",
            "base": box([1.3, 0.6, 0.74], [0, 0, 0]),
            "tools": [box([1.0, 0.06, 0.48], [0, -0.3, 0.0])],
        },
        "slot": "stone",
        "on": "plinth",
    }
    disc = {
        "name": "disc",
        "extrude": {
            "outline": circle(0, 0, 0.19, 40),
            "holes": [circle(0, 0, 0.12, 32)],
            "height": 0.03,
            "bevel": 0.006,
        },
        "rotate": [90, 0, 0],
        "slot": "stone",
        "align": {"to": "block", "x": "center", "z": "center", "offset": [0, -0.255, 0]},
    }
    rays = {
        "extrude": {"outline": [[-0.016, 0.2], [0.016, 0.2], [0, 0.26]], "height": 0.02},
        "rotate": [90, 0, 0],
        "slot": "bronze",
        "at": [0, -0.245, 0.12 + 0.37],
        "repeat": {"around": 12},
    }
    sun = {"cylinder": {"a": [0, -0.25, 0.49], "b": [0, -0.29, 0.49], "radius": 0.1}, "slot": "bronze"}
    top = {
        "name": "top",
        "boolean": {
            "op": "cut",
            "base": box([1.45, 0.75, 0.12], [0, 0, 0]),
            "tools": [{"lathe": {"profile": [[0, -0.01], [0.13, -0.01], [0.17, 0.08], [0, 0.08]]}}],
        },
        "slot": "stone",
        "on": "block",
    }
    dish = {
        "lathe": {
            "profile": [
                [0, 0],
                [0.05, 0],
                [0.075, 0.02],
                [0.07, 0.025],
                [0.045, 0.012],
                [0.02, 0.012],
                [0.02, 0.05],
                [0, 0.05],
            ]
        },
        "slot": "bronze",
        "name": "dish",
        "on": "top",
        "align": {"to": "top", "x": "max", "y": "center", "offset": [-0.13, 0.05, 0]},
    }
    candle = {
        "lathe": {"profile": [[0, 0], [0.028, 0], [0.028, 0.2], [0.022, 0.21], [0.004, 0.205], [0, 0.215]]},
        "slot": "wax",
        "on": {"to": "dish", "gap": -0.04},
        "align": "dish",
    }
    return {
        "pieces": [
            plinth,
            block,
            disc,
            rays,
            sun,
            top,
            dish,
            candle,
            {
                **dish,
                "name": "dish2",
                "align": {"to": "top", "x": "min", "y": "center", "offset": [0.13, 0.05, 0]},
            },
            {
                **candle,
                "on": {"to": "dish2", "gap": -0.04},
                "align": "dish2",
                "lathe": {
                    "profile": [[0, 0], [0.026, 0], [0.026, 0.14], [0.02, 0.15], [0.004, 0.145], [0, 0.155]]
                },
            },
        ],
        "slots": ["stone", "bronze", "wax"],
        "qa": 9000,
        "dim": 1.6,
    }


def reliquary() -> dict:
    """A bronze reliquary casket: a hollow body with quatrefoil windows cut through its walls
    showing the relic inside, a gabled lid (a block cut to a ridge), ball feet and a finial."""
    W, D, H = 0.4, 0.26, 0.24

    def quatrefoil(cx: float, cz: float, r: float, axis: str) -> list:
        out = []
        for dx, dz in ((r, 0), (-r, 0), (0, r), (0, -r)):
            if axis == "y":
                out.append(cyl([cx + dx, -0.3, cz + dz], [cx + dx, 0.3, cz + dz], r * 1.05))
            else:
                out.append(cyl([-0.3, cx + dx, cz + dz], [0.3, cx + dx, cz + dz], r * 1.05))
        return out

    windows = (
        quatrefoil(-0.1, 0.17, 0.022, "y")
        + quatrefoil(0.1, 0.17, 0.022, "y")
        + quatrefoil(0.0, 0.17, 0.02, "x")
    )
    body = {
        "name": "body",
        "boolean": {
            "op": "cut",
            "base": box([W, D, H], [0, 0, 0.05 + H / 2]),
            "tools": [box([W - 0.024, D - 0.024, H - 0.012], [0, 0, 0.05 + H / 2 + 0.012])] + windows,
        },
        "slot": "bronze",
    }
    relic = {"sphere": {"centre": [0, 0, 0.13], "radius": 0.07}, "slot": "bone", "scale": [1.5, 1.0, 1.0]}
    cushion = box([W - 0.03, D - 0.03, 0.03], [0, 0, 0.075], "oak")
    lid = {
        "name": "lid",
        "boolean": {
            "op": "intersect",
            "base": box([W + 0.03, D + 0.03, 0.14], [0, 0, 0.07]),
            "tools": {"box": {"size": [W + 0.1, 0.25, 0.25]}, "rotate": [45, 0, 0], "at": [0, 0, -0.04]},
        },
        "slot": "bronze",
        "on": "body",
    }
    feet = {
        "sphere": {"centre": [0, 0, 0.028], "radius": 0.028},
        "slot": "bronze",
        "at": [W / 2 - 0.03, D / 2 - 0.03, 0],
        "mirror": "x",
    }
    feet2 = {**feet, "at": [W / 2 - 0.03, -(D / 2 - 0.03), 0]}
    finial = {
        "lathe": {"profile": [[0, 0], [0.018, 0], [0.012, 0.02], [0.02, 0.045], [0.0, 0.075]]},
        "slot": "bronze",
        "on": "lid",
        "align": "lid",
    }
    # Standing alone, the lid sits where `on: body` puts it: on the body's top.
    lid_alone = {k: v for k, v in lid.items() if k != "on"} | {"at": [0, 0, 0.05 + H]}
    return {
        "pieces": [body, relic, cushion, lid, feet, feet2, finial],
        "slots": ["bronze", "bone", "oak"],
        "qa": 9000,
        "dim": 0.6,
        # The gabled lid opens on a hinge along the body's back top edge (origin of its model).
        "parts": {
            "base": {
                "pieces": [body, relic, cushion, feet, feet2],
                "slots": ["bronze", "bone", "oak"],
                "qa": 6000,
            },
            "lid": {
                "pieces": [lid_alone, finial],
                "slots": ["bronze"],
                "qa": 4000,
                "hinge": [0, D / 2, 0.05 + H],
            },
        },
    }


PROPS = {
    "prop_dungeon_cell_door": cell_door,
    "prop_dungeon_portcullis": portcullis,
    "prop_dungeon_floor_grate": floor_grate,
    "prop_dungeon_wall_grille": wall_grille,
    "prop_dungeon_chest": chest,
    "prop_shrine_altar": altar,
    "prop_shrine_reliquary": reliquary,
}


def part_ids() -> dict[str, tuple[str, str]]:
    """The moving parts' own models: `<prop>_<part>` -> (prop, part)."""
    return {f"{a}_{name}": (a, name) for a, make in PROPS.items() for name in make().get("parts", {})}


def spec(asset_id: str) -> dict:
    """A whole prop's spec, or one moving part's (`<prop>_<part>`, see `part_ids`). A part with a
    `hinge` is built with that line at its origin (`settle` off), so turning it opens it; a
    `fixed` part keeps the whole prop's frame so its hinge lines up; any other part settles."""
    parts = part_ids()
    if asset_id in parts:
        whole, name = parts[asset_id]
        full = PROPS[whole]()
        p = {**full["parts"][name], "dim": full["dim"]}
        if "hinge" in p:
            p["pieces"] = [{"group": p["pieces"], "at": [-v for v in p["hinge"]]}]
            p["settle"] = False
        elif p.get("fixed"):
            p["settle"] = False
    else:
        p = PROPS[asset_id]()
    params: dict = {"pieces": p["pieces"], "bevel": 0.003, "detail": 1.0}
    if p.get("settle") is False:
        params["settle"] = False
    return {
        "spec_version": 1,
        "id": asset_id,
        "generator": "prop.assembly",
        "params": params,
        "materials": {s: MATS[s] for s in p["slots"]},
        "qa": {
            "max_triangles": p["qa"],
            "require_uvs": True,
            "require_manifold": True,
            "require_origin_at_base": p.get("settle") is not False,
            "max_dimension_m": p["dim"],
        },
    }


def main() -> None:
    for asset_id in sys.argv[1:] or [*PROPS, *part_ids()]:
        path = ROOT / "assets/specs" / f"{asset_id}.json"
        path.write_text(json.dumps(spec(asset_id), indent=1) + "\n", encoding="utf-8")
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
