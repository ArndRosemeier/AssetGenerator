"""Held weapons for Solvane: shared parts and tier materials, written out as prop.assembly specs.

    python tools/weapons/kit.py            # writes assets/specs/weapon_<kind>_t<tier>.json

Every weapon is built with its grip at the origin, the handle up Z and the edge to the front
(-Y), so its `grip` mark is the identity frame (the format agreed with Actors' grip system,
assetkit/marks.py). Sizes in metres. Tier materials follow Solvane's world bible chapter 06:
tier 1 Frontier Iron (hand-forged, hammer-marked, oiled wood, brown leather), tier 2 Veridian
Steel (cleaner steel with a cool temper, silvered bronze fittings, dark red tooled leather).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------------------------
# Materials per tier (linear colours)
# ---------------------------------------------------------------------------------------------


def blade_steel(tier: int) -> dict:
    """The blade's flats: tier 1 dark forged iron with hammer dents and long scratches,
    tier 2 polished steel with a faint cool temper."""
    if tier == 1:
        return {
            "base_color": [0.15, 0.15, 0.155, 1],
            "roughness": 0.5,
            "metallic": 1.0,
            "pattern": {
                "layers": [
                    {
                        "mottle": {
                            "color": [0.12, 0.118, 0.115],
                            "scale": 160,
                            "coverage": 0.5,
                            "contrast": 1.5,
                            "roughness": 0.58,
                            "relief": -0.00008,
                        }
                    },
                    {
                        "mottle": {
                            "color": [0.07, 0.066, 0.062],
                            "scale": 14,
                            "coverage": 0.3,
                            "contrast": 1.4,
                            "stretch": [1, 1, 4],
                            "seed": 3,
                            "roughness": 0.68,
                        }
                    },
                    {
                        "grain": {
                            "color": [0.26, 0.26, 0.265],
                            "axis": "y",
                            "spacing": 0.0018,
                            "warp": 0.5,
                            "sharpness": 7,
                            "amount": 0.2,
                            "roughness": 0.36,
                        }
                    },
                    {
                        "spots": {
                            "color": [0.16, 0.08, 0.035],
                            "size": 0.003,
                            "density": 0.04,
                            "softness": 0.6,
                            "seed": 11,
                            "roughness": 0.9,
                        }
                    },
                ]
            },
        }
    return {
        "base_color": [0.6, 0.62, 0.64, 1],
        "roughness": 0.27,
        "metallic": 1.0,
        "pattern": {
            "layers": [
                {
                    "mottle": {
                        "color": [0.44, 0.56, 0.58],
                        "scale": 5,
                        "coverage": 0.55,
                        "contrast": 1.1,
                        "stretch": [1, 1, 3],
                        "amount": 0.55,
                        "roughness": 0.15,
                    }
                },
                {
                    "grain": {
                        "color": [0.72, 0.74, 0.75],
                        "axis": "y",
                        "spacing": 0.0016,
                        "warp": 0.4,
                        "sharpness": 8,
                        "amount": 0.3,
                        "roughness": 0.12,
                    }
                },
                {
                    "mottle": {
                        "color": [0.4, 0.42, 0.43],
                        "scale": 120,
                        "coverage": 0.25,
                        "contrast": 1.5,
                        "amount": 0.25,
                        "roughness": 0.25,
                    }
                },
            ]
        },
    }


def blade_edge(tier: int) -> dict:
    """The ground edges: freshly honed, bright and fine-scratched along the edge."""
    base = [0.52, 0.52, 0.53] if tier == 1 else [0.78, 0.79, 0.8]
    return {
        "base_color": [*base, 1],
        "roughness": 0.26 if tier == 1 else 0.11,
        "metallic": 1.0,
        "pattern": {
            "layers": [
                {
                    "grain": {
                        "color": [c * 0.7 for c in base],
                        "axis": "y",
                        "spacing": 0.0012,
                        "warp": 1,
                        "sharpness": 6,
                        "amount": 0.4,
                        "roughness": 0.3,
                    }
                },
                {
                    "mottle": {
                        "color": [c * 0.8 for c in base],
                        "scale": 40,
                        "coverage": 0.3,
                        "contrast": 1.5,
                        "amount": 0.4,
                    }
                },
            ]
        },
    }


def fitting(tier: int) -> dict:
    """Guards, pommels, ferrules, rivets."""
    if tier == 1:
        return {
            "base_color": [0.13, 0.125, 0.12, 1],
            "roughness": 0.6,
            "metallic": 1.0,
            "pattern": {
                "layers": [
                    {
                        "mottle": {
                            "color": [0.06, 0.055, 0.05],
                            "scale": 45,
                            "coverage": 0.5,
                            "contrast": 2.5,
                            "roughness": 0.8,
                            "relief": -0.0002,
                        }
                    },
                    {
                        "mottle": {
                            "color": [0.2, 0.1, 0.045],
                            "scale": 30,
                            "coverage": 0.18,
                            "contrast": 3,
                            "seed": 9,
                            "roughness": 0.9,
                            "amount": 0.8,
                        }
                    },
                    {
                        "edges": {
                            "color": [0.45, 0.44, 0.42],
                            "radius": 0.003,
                            "breakup": 0.5,
                            "roughness": 0.3,
                        }
                    },
                    {"cavities": {"color": [0.03, 0.025, 0.02], "radius": 0.004, "roughness": 0.9}},
                ]
            },
        }
    return {  # silvered bronze
        "base_color": [0.62, 0.6, 0.56, 1],
        "roughness": 0.3,
        "metallic": 1.0,
        "pattern": {
            "layers": [
                {
                    "mottle": {
                        "color": [0.42, 0.33, 0.2],
                        "scale": 30,
                        "coverage": 0.3,
                        "contrast": 2,
                        "amount": 0.6,
                        "roughness": 0.4,
                    }
                },
                {"cavities": {"color": [0.12, 0.1, 0.07], "radius": 0.004, "roughness": 0.7}},
                {"edges": {"color": [0.85, 0.84, 0.8], "radius": 0.002, "breakup": 0.3, "roughness": 0.15}},
            ]
        },
    }


def grip_leather(tier: int) -> dict:
    colour = [0.11, 0.06, 0.03] if tier == 1 else [0.09, 0.025, 0.018]
    return {
        "base_color": [*colour, 1],
        "roughness": 0.72,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                {
                    "grain": {
                        "color": [c * 0.35 for c in colour],
                        "axis": "z",
                        "spacing": 0.0075,
                        "warp": 0.15,
                        "sharpness": 4,
                        "roughness": 0.85,
                        "relief": -0.0007,
                    }
                },
                {
                    "mottle": {
                        "color": [c * 1.7 for c in colour],
                        "scale": 40,
                        "coverage": 0.35,
                        "contrast": 2,
                        "amount": 0.6,
                        "roughness": 0.55,
                    }
                },
                {
                    "edges": {
                        "color": [c * 2.2 for c in colour],
                        "radius": 0.002,
                        "breakup": 0.5,
                        "amount": 0.6,
                        "roughness": 0.45,
                    }
                },
            ]
        },
    }


# ---------------------------------------------------------------------------------------------
# More materials
# ---------------------------------------------------------------------------------------------


def wood(tier: int, along: str = "z", base: list | None = None, roughness: float | None = None) -> dict:
    """Hafts and stocks: tier 1 oiled ash, tier 2 dark heartwood. The fibres run `along` an
    axis: long thin streaks over a broader figure, with worn lighter edges. `base` and
    `roughness` make other woods (a spruce soundboard, varnished maple)."""
    base = base or ([0.16, 0.095, 0.05] if tier == 1 else [0.085, 0.04, 0.022])
    i = "xyz".index(along)

    def stretch(n: float) -> list:
        return [n if k == i else 1 for k in range(3)]

    return {
        "base_color": [*base, 1],
        "roughness": roughness if roughness is not None else (0.58 if tier == 1 else 0.42),
        "metallic": 0.0,
        "pattern": {
            "layers": [
                {
                    "mottle": {
                        "color": [c * 1.45 for c in base],
                        "scale": 9,
                        "coverage": 0.45,
                        "contrast": 1.2,
                        "stretch": stretch(12),
                        "amount": 0.7,
                    }
                },
                {
                    "mottle": {
                        "color": [c * 0.55 for c in base],
                        "scale": 220,
                        "coverage": 0.35,
                        "contrast": 2.2,
                        "stretch": stretch(45),
                        "seed": 4,
                        "roughness": 0.7,
                        "relief": -0.00008,
                    }
                },
                {
                    "mottle": {
                        "color": [c * 0.45 for c in base],
                        "scale": 70,
                        "coverage": 0.12,
                        "contrast": 3,
                        "stretch": stretch(25),
                        "seed": 8,
                        "amount": 0.8,
                    }
                },
                {
                    "edges": {
                        "color": [c * 1.6 for c in base],
                        "radius": 0.003,
                        "breakup": 0.6,
                        "amount": 0.5,
                        "roughness": 0.35,
                    }
                },
                {"cavities": {"color": [c * 0.3 for c in base], "radius": 0.004, "amount": 0.7}},
            ]
        },
    }


def stock(tier: int) -> dict:
    """Crossbow stocks: wood with its fibres along the stock (Y)."""
    return wood(tier, "y")


def head_iron(tier: int) -> dict:
    """Axe, mace and hammer heads: like the blade flats, with worn bright edges."""
    m = blade_steel(tier)
    m = json.loads(json.dumps(m))
    m["pattern"]["layers"].append(
        {
            "edges": {
                "color": [0.6, 0.6, 0.61] if tier == 1 else [0.85, 0.86, 0.87],
                "radius": 0.004,
                "breakup": 0.3,
                "roughness": 0.2,
            }
        }
    )
    m["pattern"]["layers"].append(
        {"cavities": {"color": [0.04, 0.035, 0.03], "radius": 0.005, "amount": 0.8, "roughness": 0.85}}
    )
    return m


def cord(tier: int) -> dict:
    """Bowstrings, bindings."""
    base = [0.42, 0.36, 0.26] if tier == 1 else [0.32, 0.3, 0.27]
    return {
        "base_color": [*base, 1],
        "roughness": 0.8,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                {
                    "grain": {
                        "color": [c * 0.6 for c in base],
                        "axis": "z",
                        "spacing": 0.002,
                        "sharpness": 3,
                        "amount": 0.5,
                    }
                }
            ]
        },
    }


def paint(tier: int) -> dict:
    """A shield's painted face, per pale (split down the middle): tier 1 madder red and bone over
    wood, tier 2 deep Veridian green and silver-white. Worn back to the wood at the rim."""
    base = [0.2, 0.035, 0.022] if tier == 1 else [0.018, 0.075, 0.042]
    second = [0.42, 0.37, 0.27] if tier == 1 else [0.5, 0.52, 0.5]
    return {
        "base_color": [*base, 1],
        "roughness": 0.7,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                {"gradient": {"color": second, "axis": "x", "from": 0.001, "to": -0.001, "roughness": 0.65}},
                {
                    "mottle": {
                        "color": [c * 0.7 for c in base],
                        "scale": 9,
                        "coverage": 0.45,
                        "contrast": 1.5,
                        "amount": 0.45,
                    }
                },
                {
                    "grain": {
                        "color": [c * 0.55 for c in base],
                        "axis": "x",
                        "spacing": 0.012,
                        "warp": 1.5,
                        "sharpness": 3,
                        "amount": 0.25,
                        "relief": -0.0002,
                    }
                },
                {
                    "mottle": {
                        "color": [0.16, 0.1, 0.05],
                        "scale": 30,
                        "coverage": 0.1,
                        "contrast": 3,
                        "seed": 4,
                        "roughness": 0.85,
                        "amount": 0.55,
                    }
                },
                {"edges": {"color": [0.14, 0.09, 0.05], "radius": 0.012, "breakup": 0.7, "amount": 0.8}},
            ]
        },
    }


def cloth(tier: int) -> dict:
    """A torch's pitch-soaked wrapping."""
    return {
        "base_color": [0.06, 0.045, 0.03, 1],
        "roughness": 0.85,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                {
                    "grain": {
                        "color": [0.16, 0.12, 0.08],
                        "axis": "z",
                        "spacing": 0.01,
                        "warp": 0.5,
                        "sharpness": 3,
                        "relief": 0.0008,
                    }
                },
                {
                    "mottle": {
                        "color": [0.015, 0.012, 0.01],
                        "scale": 25,
                        "coverage": 0.45,
                        "contrast": 2,
                        "roughness": 0.4,
                    }
                },
            ]
        },
    }


def stone(tier: int) -> dict:
    """The wizard staff's moonstone: milky, faintly blue."""
    return {
        "base_color": [0.62, 0.68, 0.78, 1],
        "roughness": 0.12,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                {
                    "mottle": {
                        "color": [0.85, 0.88, 0.95],
                        "scale": 40,
                        "coverage": 0.4,
                        "contrast": 1.5,
                        "amount": 0.6,
                    }
                }
            ]
        },
    }


MATS = {
    "steel": blade_steel,
    "edge": blade_edge,
    "fitting": fitting,
    "grip": grip_leather,
    "wood": wood,
    "stock": stock,
    "head": head_iron,
    "cord": cord,
    "string": cord,
    "paint": paint,
    "cloth": cloth,
    "stone": stone,
}

# ---------------------------------------------------------------------------------------------
# Parts (grip at the origin, handle up Z, edge to -Y)
# ---------------------------------------------------------------------------------------------


def loft(sections: list, slot: str, power: float = 2.0, **place: object) -> dict:
    return {"loft": {"sections": sections, "power": power}, "slot": slot, **place}


def grip(length: float, width: float, depth: float, slot: str = "grip", z: float = 0.0) -> dict:
    """An oval handle centred at `z`: `width` across the edge direction (Y), `depth` across the
    flat (X), slightly swelled in the middle."""
    h = length / 2
    return loft(
        [
            [z - h, width * 0.46, depth * 0.46],
            [z - h * 0.6, width * 0.5, depth * 0.5],
            [z + h * 0.6, width * 0.5, depth * 0.5],
            [z + h, width * 0.46, depth * 0.46],
        ],
        slot,
        2.3,
    )


def haft(z0: float, z1: float, width: float, depth: float, slot: str = "wood", knob: bool = True) -> dict:
    """A wooden haft from z0 to z1, oval, a little swelled at the foot (`knob`)."""
    secs = [[z0, width * 0.42, depth * 0.42]]
    if knob:
        secs += [[z0 + 0.008, width * 0.58, depth * 0.56], [z0 + 0.03, width * 0.5, depth * 0.5]]
    secs += [
        [z0 + (z1 - z0) * 0.5, width * 0.48, depth * 0.48],
        [z1 - 0.004, width * 0.5, depth * 0.5],
        [z1, width * 0.44, depth * 0.44],
    ]
    return loft(secs, slot, 2.2)


def guard_bar(
    z: float, span: float, height: float, depth: float, slot: str = "fitting", droop: float = 0.0
) -> dict:
    """A cross-guard across the blade's width (Y), tapered to rounded ends; `droop` bends the
    arms toward the blade (metres at the tips)."""
    h = span / 2
    d = droop
    return loft(
        [
            [-h, 0, 0, d],
            [-h + 0.004, height * 0.42, depth * 0.42, d],
            [-h * 0.6, height * 0.36, depth * 0.38, d * 0.35],
            [-0.012, height * 0.5, depth * 0.5],
            [0.012, height * 0.5, depth * 0.5],
            [h * 0.6, height * 0.36, depth * 0.38, d * 0.35],
            [h - 0.004, height * 0.42, depth * 0.42, d],
            [h, 0, 0, d],
        ],
        slot,
        3,
        rotate=[90, 0, 0],
        at=[0, 0, z],
    )


def wheel_pommel(z: float, radius: float, thick: float, slot: str = "fitting") -> dict:
    """A disc pommel below the grip (its top at `z`), its faces toward the flats (X)."""
    return {
        "group": [
            loft(
                [
                    [-thick / 2, 0, 0],
                    [-thick * 0.45, radius * 0.75, radius * 0.75],
                    [-thick * 0.25, radius, radius],
                    [thick * 0.25, radius, radius],
                    [thick * 0.45, radius * 0.75, radius * 0.75],
                    [thick / 2, 0, 0],
                ],
                slot,
                2,
                rotate=[0, 90, 0],
                at=[0, 0, z - radius],
            ),
            {
                "lathe": {
                    "profile": [
                        [0.004, -thick * 0.62],
                        [radius * 0.32, -thick * 0.62],
                        [radius * 0.38, -thick * 0.5],
                        [0, -thick * 0.5],
                    ]
                },
                "rotate": [0, 90, 0],
                "at": [0, 0, z - radius],
                "slot": slot,
                "mirror": "x",
            },
            {
                "cylinder": {
                    "a": [0, 0, z - radius * 0.4],
                    "b": [0, 0, z + 0.004],
                    "radius": radius * 0.3,
                    "radius_b": radius * 0.38,
                },
                "slot": slot,
            },
        ]
    }


def pear_pommel(z: float, radius: float, slot: str = "fitting") -> dict:
    """A turned pear pommel hanging below `z`."""
    r = radius
    return {
        "lathe": {
            "profile": [
                [0, z - 2.4 * r],
                [r * 0.35, z - 2.35 * r],
                [r * 0.9, z - 1.8 * r],
                [r, z - 1.2 * r],
                [r * 0.7, z - 0.5 * r],
                [r * 0.45, z - 0.1 * r],
                [r * 0.5, z + 0.004],
                [0, z + 0.004],
            ]
        },
        "slot": slot,
    }


def ring(z: float, r: float, t: float, slot: str = "fitting") -> dict:
    return {"torus": {"centre": [0, 0, z], "radius": r, "thickness": t, "axis": "z"}, "slot": slot}


def ferrule(z0: float, z1: float, r0: float, r1: float, slot: str = "fitting") -> dict:
    return {"cylinder": {"a": [0, 0, z0], "b": [0, 0, z1], "radius": r0, "radius_b": r1}, "slot": slot}


def sword_blade(
    z0: float,
    length: float,
    width: float,
    thick: float,
    *,
    tip: float = 0.08,
    taper: float = 0.7,
    fuller: float = 0.6,
    grind: float = 0.42,
    back: str = "edge",
    curve: float = 0.0,
    slot: str = "steel",
) -> dict:
    """A straight (or `curve`d) blade from `z0`, `width` wide at the base narrowing to `taper`
    of it before a `tip` long point; a fuller down `fuller` of its length."""
    w = width / 2
    z1 = z0 + length
    zt = z1 - tip

    def bend(z: float) -> float:
        t = (z - z0) / length
        return curve * t * t

    if back == "spine":
        st = [
            [z0, w * 1.6, w * 0.4, thick, bend(z0)],
            [z0 + 0.025, w * 1.55, w * 0.4, thick * 0.96, bend(z0 + 0.025)],
            [zt, w * 1.6 * taper, w * 0.4 * taper, thick * 0.75, bend(zt)],
            [zt + tip * 0.6, w * 1.6 * taper * 0.7, w * 0.25, thick * 0.55, bend(zt + tip * 0.6)],
            [z1, 0, 0, thick * 0.3, bend(z1)],
        ]
    else:
        st = [
            [z0, w, w, thick],
            [z0 + 0.025, w * 0.96, w * 0.96, thick * 0.96],
            [zt, w * taper, w * taper, thick * 0.78],
            [zt + tip * 0.55, w * taper * 0.62, w * taper * 0.62, thick * 0.6],
            [z1, 0, 0, thick * 0.32],
        ]
    body: dict = {"stations": st, "grind": grind, "edge": 0.0007, "edge_slot": "edge", "back": back}
    if fuller > 0:
        body["fuller"] = {
            "from": z0 + 0.012,
            "to": z0 + length * fuller,
            "width": width * 0.26,
            "depth": thick * 0.24,
            "at": 0.0 if back == "edge" else w * 0.2,
        }
    return {"blade": body, "slot": slot}


def axe_bit(
    z: float,
    reach: float,
    height: float,
    beard: float,
    eye_w: float,
    *,
    thick: float = 0.012,
    back: float = 0.0,
    slot: str = "head",
) -> dict:
    """An axe's bit from the haft (at height `z`) out to the front (-Y): `reach` long, its edge
    `height` tall, hanging `beard` below. Built as a blade along -Y, thinning to the edge."""
    hz = height / 2
    e, r, hb = eye_w * 0.5, reach, hz + beard
    # A narrow neck flaring in a concave sweep to a wide, slightly convex edge.
    st = [
        [eye_w * 0.4, 0.024, 0.02, thick],
        [e + r * 0.22, 0.02 + beard * 0.1, 0.016, thick * 0.85],
        [e + r * 0.5, hz * 0.3 + beard * 0.32, hz * 0.28, thick * 0.6],
        [e + r * 0.75, hz * 0.66 + beard * 0.68, hz * 0.6, thick * 0.35],
        [e + r * 0.93, hb * 0.98, hz * 0.95, thick * 0.14],
        [e + r, hb * 0.9, hz * 0.86, 0.0035],
        [e + r * 1.035, hb * 0.55, hz * 0.5, 0.0015],
    ]
    if back:
        st = [[-back, 0.012, 0.012, thick * 0.6]] + st
    # Local Z runs to the front (-Y), local Y up (+Z): front edge (local -Y) is the beard (down).
    return {
        "blade": {
            "stations": [[a, f, b, t, (b - f) * 0.0] for a, f, b, t in st],
            "grind": 0.12,
            "round": True,
            "edge": 0.0012,
        },
        "slot": slot,
        "rotate": [90, 0, 0],
        "at": [0, 0, z],
    }


# ---------------------------------------------------------------------------------------------
# Shaped heads (CSG: assetkit.csg / manifold3d)
# ---------------------------------------------------------------------------------------------


def bezier(p0: tuple, p1: tuple, p2: tuple, n: int = 8, first: bool = True) -> list:
    """Points along a quadratic Bezier curve, rounded to 0.1 mm."""
    out = []
    for i in range(0 if first else 1, n + 1):
        t = i / n
        a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
        out.append([round(a * p0[k] + b * p1[k] + c * p2[k], 4) for k in range(2)])
    return out


def arc(cy: float, cz: float, ry: float, rz: float, a0: float, a1: float, n: int = 12) -> list:
    """Points on an ellipse round (cy, cz) from angle a0 to a1 degrees (0 points to -Y, the
    front; 90 up +Z)."""
    out = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        out.append([round(cy - ry * math.cos(a), 4), round(cz + rz * math.sin(a), 4)])
    return out


def circle(cy: float, cz: float, r: float, n: int = 16) -> list:
    return [
        [round(cy + r * math.cos(2 * math.pi * i / n), 4), round(cz + r * math.sin(2 * math.pi * i / n), 4)]
        for i in range(n)
    ]


def shaped_bit(
    outline: list,
    z: float,
    thick: float,
    grind_from: float,
    edge_at: float,
    *,
    holes: list | None = None,
    edge: float = 0.0007,
    slot: str = "head",
    edge_slot: str = "edge",
) -> dict:
    """An axe bit (or any blade) cut to `outline` [[y, dz], ...] in the plane of the haft (y to
    the front, -Y; dz up from `z`), `thick` through its flats (X), pierced by `holes`.

    CSG: the outline's prism is intersected with a wedge that keeps the full thickness back
    of y = `grind_from` and grinds to `edge` at y = `edge_at`, so the edge follows the
    outline's curve and the ground band takes `edge_slot` (the polished bevel)."""
    t = thick / 2
    back = max(p[0] for p in outline) + 0.05
    prism: dict = {"extrude": {"outline": outline, "height": thick}, "rotate": [90, 0, 90], "at": [-t, 0, z]}
    if holes:
        prism["extrude"]["holes"] = holes
    lo = min(p[1] for p in outline) + z - 0.02
    hi = max(p[1] for p in outline) + z + 0.02
    wedge = {
        "extrude": {
            "outline": [
                [-thick, back],
                [-t, grind_from],
                [-edge, edge_at],
                [edge, edge_at],
                [t, grind_from],
                [thick, back],
            ],
            "height": hi - lo,
        },
        "at": [0, 0, lo],
        "slot": edge_slot,
    }
    return {"boolean": {"op": "intersect", "base": prism, "tools": wedge}, "slot": slot}


def eye_block(z0: float, z1: float, wide: float, deep: float, slot: str = "head") -> dict:
    """The socket round the top of a haft (an axe's or hammer's eye)."""
    return loft(
        [
            [z0, deep * 0.45, wide * 0.42],
            [z0 + 0.006, deep * 0.5, wide * 0.5],
            [z1 - 0.006, deep * 0.5, wide * 0.5],
            [z1, deep * 0.45, wide * 0.42],
        ],
        slot,
        4,
    )


def bow_limb(
    length: float, width: float, depth: float, draw: float, recurve: float = 0.0, slot: str = "wood"
) -> list:
    """The upper limb up Z from the handle, bending back toward the archer (+Y) by `draw` at the
    tip (a braced bow), `recurve` flicking the last part forward; the lower limb mirrors it."""
    secs = []
    n = 9
    for i in range(n + 1):
        t = i / n
        z = 0.05 + length * t
        y = draw * t**1.7 - recurve * max(0.0, (t - 0.8) / 0.2) ** 2
        k = 1 - 0.6 * t
        if i == n:
            secs.append([z, depth * 0.25, width * 0.25, y])
        else:
            secs.append([z, depth * 0.5 * (0.6 + 0.4 * k), width * 0.5 * (0.45 + 0.55 * k), y])
    up = loft(secs, slot, 2.4)
    down = {**loft(secs, slot, 2.4), "scale": [1, 1, -1]}
    tip_y = secs[-1][3]
    return [
        up,
        down,
        {
            "cylinder": {
                "a": [0, tip_y, 0.05 + length - 0.012],
                "b": [0, tip_y, -0.05 - length + 0.012],
                "radius": 0.0016,
            },
            "slot": "string",
        },
    ], tip_y


def board(stations: list, thick: float, curl: float, at_y: float, slot: str = "paint") -> dict:
    """A shield board facing the front (-Y), dished toward the wearer by `curl`: `stations`
    [[z, half_width], ...] give its outline bottom to top."""
    st = [[z, w, w, thick] for z, w in stations]
    return {
        "blade": {
            "stations": st,
            "grind": 0.06,
            "round": True,
            "edge": thick * 0.7,
            "curl": curl,
            "samples": 20,
        },
        "slot": slot,
        "rotate": [0, 0, 90],
        "at": [0, at_y, 0],
    }


def board_rim(
    stations: list, thick: float, curl: float, at_y: float, r: float, slot: str = "fitting"
) -> dict:
    """A metal rim round a board's outline."""
    pts = []
    for z, w in stations:
        pts.append((z, w))
    loop = [(w, z) for z, w in pts] + [(-w, z) for z, w in reversed(pts)]
    path = []
    for u, z in loop:
        bend = u * u / (2 * curl) if curl else 0.0
        path.append([round(-u, 5), round(at_y + bend, 5), round(z, 5)])
    path.append(path[0])
    path = [p for i, p in enumerate(path) if i == 0 or math.dist(p, path[i - 1]) > 1e-4]
    return {"tube": {"path": path, "radius": r, "smooth": False}, "slot": slot}


# ---------------------------------------------------------------------------------------------
# Weapons: each returns its pieces and marks
# ---------------------------------------------------------------------------------------------

G = {"grip": {"at": [0, 0, 0]}}


def short_sword() -> tuple[list, dict]:
    """60 cm: a 45 cm double-edged blade with a fuller, a straight guard, a wheel pommel."""
    return [
        grip(0.1, 0.034, 0.031),
        ring(-0.05, 0.0155, 0.004),
        ring(0.05, 0.0165, 0.004),
        guard_bar(0.06, 0.17, 0.016, 0.02),
        sword_blade(0.068, 0.457, 0.05, 0.0068, tip=0.065, taper=0.6, fuller=0.62),
        wheel_pommel(-0.054, 0.024, 0.016),
    ], {**G, "tip": {"at": [0, 0, 0.525]}, "sheath": {"at": [0, 0, 0.062]}}


def longsword() -> tuple[list, dict]:
    """95 cm: a 76 cm blade, a longer grip for a hand and a half, drooping quillons."""
    return [
        grip(0.13, 0.035, 0.031, z=0.012),
        ring(-0.053, 0.0155, 0.004),
        ring(0.077, 0.0165, 0.004),
        guard_bar(0.086, 0.22, 0.017, 0.022, droop=0.02),
        sword_blade(0.095, 0.76, 0.048, 0.0066, tip=0.09, taper=0.62, fuller=0.7),
        wheel_pommel(-0.057, 0.028, 0.018),
    ], {**G, "tip": {"at": [0, 0, 0.855]}, "sheath": {"at": [0, 0, 0.088]}}


def greatsword() -> tuple[list, dict]:
    """140 cm two-hander: a 102 cm blade with a ricasso, a 26 cm grip, a long straight guard."""
    return [
        grip(0.26, 0.037, 0.033, z=-0.07),
        ring(-0.2, 0.0165, 0.005),
        ring(0.06, 0.0175, 0.005),
        guard_bar(0.072, 0.34, 0.02, 0.026, droop=-0.012),
        {
            "blade": {
                "stations": [[0.08, 0.019, 0.019, 0.009], [0.16, 0.019, 0.019, 0.009]],
                "grind": 0.15,
                "round": True,
                "edge": 0.004,
            },
            "slot": "steel",
        },
        guard_bar(0.165, 0.07, 0.012, 0.016),
        sword_blade(0.16, 0.95, 0.056, 0.0075, tip=0.12, taper=0.58, fuller=0.55),
        pear_pommel(-0.2, 0.026),
    ], {
        "grip": {"at": [0, 0, 0]},
        "grip2": {"at": [0, 0, -0.13]},
        "tip": {"at": [0, 0, 1.11]},
        "sheath": {"at": [0, 0, 0.074]},
    }


def dirk() -> tuple[list, dict]:
    """35 cm: a stiff 23 cm diamond blade, a short guard, a cap pommel."""
    return [
        grip(0.09, 0.03, 0.027),
        ring(0.046, 0.0145, 0.0035),
        guard_bar(0.052, 0.085, 0.012, 0.016),
        sword_blade(0.058, 0.23, 0.036, 0.0075, tip=0.07, taper=0.65, fuller=0.0, grind=1.0),
        pear_pommel(-0.045, 0.017),
    ], {**G, "tip": {"at": [0, 0, 0.288]}, "sheath": {"at": [0, 0, 0.054]}}


def rapier() -> tuple[list, dict]:
    """100 cm: a slender 88 cm blade, a wire-wound grip and a swept hilt."""
    bow = [[0, -0.02, 0.06], [0, -0.055, 0.045], [0, -0.065, 0.0], [0, -0.05, -0.04], [0, -0.016, -0.052]]
    return [
        grip(0.095, 0.03, 0.028),
        ring(-0.048, 0.014, 0.004),
        guard_bar(0.062, 0.21, 0.011, 0.012, droop=-0.025),
        {"tube": {"path": bow, "radius": 0.0042}, "slot": "fitting"},
        {
            "torus": {"centre": [0, 0, 0.075], "radius": 0.03, "thickness": 0.006, "axis": "y"},
            "slot": "fitting",
            "rotate": [0, 0, 90],
            "mirror": "x",
            "at": [0.012, 0, 0],
        },
        sword_blade(0.066, 0.88, 0.026, 0.0075, tip=0.12, taper=0.55, fuller=0.0, grind=1.0),
        pear_pommel(-0.05, 0.021),
    ], {**G, "tip": {"at": [0, 0, 0.946]}, "sheath": {"at": [0, 0, 0.064]}}


def scimitar() -> tuple[list, dict]:
    """80 cm: a curved single-edged blade sweeping back, a pierced D-shaped knuckle guard."""
    # The guard in the plane of the blade (y front, z up), one plate round the hand's front:
    # a quillon to the back, the bow down the edge side to the pommel. Bevelled, pierced.
    outer = [[0.034, 0.058], [0.038, 0.063], [0.034, 0.068]]
    outer += bezier((-0.03, 0.069), (-0.07, 0.068), (-0.071, 0.02), 6)
    outer += bezier((-0.071, 0.02), (-0.072, -0.045), (-0.03, -0.062), 6, first=False)
    outer += [[-0.006, -0.063], [-0.006, -0.05]]
    inner = bezier((-0.026, -0.049), (-0.056, -0.04), (-0.057, 0.0), 6)
    inner += bezier((-0.057, 0.0), (-0.057, 0.05), (-0.028, 0.052), 6, first=False)
    guard = {
        "extrude": {
            "outline": outer + inner + [[0.03, 0.052]],
            "height": 0.006,
            "bevel": 0.0012,
            "holes": [
                circle(-0.064, 0.03, 0.0032, 10),
                circle(-0.0645, 0.0, 0.0035, 10),
                circle(-0.062, -0.03, 0.0032, 10),
            ],
        },
        "rotate": [90, 0, 90],
        "at": [-0.003, 0, 0],
        "slot": "fitting",
    }
    return [
        grip(0.1, 0.033, 0.029),
        ring(-0.05, 0.015, 0.004),
        guard,
        loft([[0.06, 0.02, 0.012], [0.068, 0.019, 0.011]], "fitting", 4),
        sword_blade(0.064, 0.66, 0.04, 0.0068, tip=0.14, taper=1.25, fuller=0.0, back="spine", curve=0.11),
        pear_pommel(-0.05, 0.019),
    ], {**G, "tip": {"at": [0, 0.11, 0.724]}, "sheath": {"at": [0, 0, 0.06]}}


def bearded_bit(scale: float, z: float, thick: float, holes: bool = False) -> dict:
    """A bearded axe bit: a straight top, an edge curving down into a long beard hooked back
    toward the haft. `scale` 1 is a 60 cm hand axe's head."""
    k = scale
    top = [[-0.018 * k, 0.022 * k], [-0.06 * k, 0.028 * k]]
    edge = arc(-0.08 * k, -0.04 * k, 0.036 * k, 0.085 * k, 75, -85, 12)
    beard = bezier(
        (-0.077 * k, -0.125 * k), (-0.07 * k, -0.032 * k), (-0.018 * k, -0.026 * k), 9, first=False
    )
    outline = top + edge + beard
    hole = [circle(-0.052 * k, -0.01 * k, 0.008 * k, 12)] if holes else None
    return shaped_bit(outline, z, thick, -0.085 * k, -0.118 * k, holes=hole)


def hand_axe() -> tuple[list, dict]:
    """60 cm: an ash haft, a bearded iron head with a hooked beard, langets down the haft."""
    return [
        haft(-0.12, 0.47, 0.034, 0.027),
        grip(0.11, 0.036, 0.03, z=-0.04),
        eye_block(0.38, 0.465, 0.03, 0.05),
        {"box": {"size": [0.004, 0.014, 0.08]}, "at": [0.0145, 0, 0.36], "slot": "head", "mirror": "x"},
        bearded_bit(1.0, 0.43, 0.011),
        loft(
            [[0.0, 0.012, 0.011], [0.03, 0.007, 0.007], [0.04, 0, 0]],
            "head",
            3,
            rotate=[-90, 0, 0],
            at=[0, 0.02, 0.43],
        ),
    ], {**G, "tip": {"at": [0, -0.118, 0.41]}, "sheath": {"at": [0, 0, 0.37]}}


def throwing_axe() -> tuple[list, dict]:
    """35 cm, light: a small bearded head, pierced to save weight."""
    return [
        haft(-0.07, 0.29, 0.028, 0.024),
        grip(0.09, 0.03, 0.026, z=-0.02),
        eye_block(0.215, 0.285, 0.026, 0.04),
        bearded_bit(0.68, 0.255, 0.008, holes=True),
    ], {**G, "tip": {"at": [0, -0.08, 0.24]}, "sheath": {"at": [0, 0, 0.21]}}


def crescent_bit(z: float, reach: float, half: float, thick: float, *, holes: bool = True) -> dict:
    """A great axe's crescent bit: a convex edge `reach` to the front between two horns
    `half` above and below `z`, a concave sweep back to the eye from each horn."""
    tip_y = -reach * 0.75
    edge = arc(-reach * 0.66, 0.0, reach * 0.34, half, 78, -78, 16)
    low = bezier((tip_y, -half), (-reach * 0.3, -half * 0.12), (-0.02, -0.045), 10, first=False)
    up = bezier((-0.02, 0.045), (-reach * 0.3, half * 0.12), (edge[0][0], edge[0][1]), 10)[:-1]
    outline = up + edge + low
    hole = (
        [
            circle(-reach * 0.5, 0.0, reach * 0.075, 18),
            circle(-reach * 0.62, half * 0.36, reach * 0.035, 12),
            circle(-reach * 0.62, -half * 0.36, reach * 0.035, 12),
        ]
        if holes
        else None
    )
    return shaped_bit(outline, z, thick, -reach * 0.78, -reach - 0.002, holes=hole)


def greataxe() -> tuple[list, dict]:
    """120 cm two-hander: a long haft and a double-bitted head of two pierced crescents."""
    bit = crescent_bit(0.59, 0.2, 0.17, 0.014)
    return [
        haft(-0.5, 0.66, 0.038, 0.03),
        grip(0.14, 0.039, 0.032, z=-0.42),
        grip(0.1, 0.039, 0.032, z=0.0),
        eye_block(0.5, 0.68, 0.04, 0.062),
        {"box": {"size": [0.005, 0.016, 0.14]}, "at": [0.0165, 0, 0.45], "slot": "head", "mirror": "x"},
        {**bit, "mirror": "y"},
        loft([[0.675, 0.012, 0.012], [0.71, 0.006, 0.006], [0.73, 0, 0]], "head", 3),
    ], {
        "grip": {"at": [0, 0, 0]},
        "grip2": {"at": [0, 0, -0.42]},
        "tip": {"at": [0, -0.202, 0.59]},
        "sheath": {"at": [0, 0, 0.2]},
    }


def mace() -> tuple[list, dict]:
    """65 cm: an iron-shod haft and a seven-flanged head."""
    flange = {
        "extrude": {
            "outline": [[0.012, 0.0], [0.036, 0.012], [0.04, 0.05], [0.03, 0.075], [0.012, 0.085]],
            "height": 0.007,
        },
        "rotate": [90, 0, 0],
        "at": [0, 0.0035, 0.48],
        "repeat": {"around": 7},
        "slot": "head",
    }
    return [
        haft(-0.12, 0.5, 0.032, 0.03),
        grip(0.12, 0.035, 0.032, z=-0.04),
        ferrule(0.43, 0.49, 0.017, 0.016),
        {
            "lathe": {
                "profile": [[0, 0.47], [0.017, 0.47], [0.02, 0.5], [0.019, 0.545], [0.01, 0.57], [0, 0.575]]
            },
            "slot": "head",
        },
        flange,
    ], {**G, "tip": {"at": [0, 0, 0.575]}, "sheath": {"at": [0, 0, 0.42]}}


def scepter() -> tuple[list, dict]:
    """55 cm: a slender metal-shod scepter with a crowned flanged head."""
    flange = {
        "extrude": {"outline": [[0.008, 0.0], [0.026, 0.015], [0.026, 0.04], [0.008, 0.06]], "height": 0.005},
        "rotate": [90, 0, 0],
        "at": [0, 0.0025, 0.4],
        "repeat": {"around": 6},
        "slot": "fitting",
    }
    return [
        haft(-0.1, 0.42, 0.026, 0.026),
        grip(0.1, 0.03, 0.03, z=-0.03),
        ferrule(0.36, 0.41, 0.014, 0.013),
        ring(0.36, 0.014, 0.005),
        flange,
        {"sphere": {"centre": [0, 0, 0.47], "radius": 0.012}, "slot": "fitting"},
        pear_pommel(-0.1, 0.016),
    ], {**G, "tip": {"at": [0, 0, 0.482]}, "sheath": {"at": [0, 0, 0.35]}}


def faceted_head(length: float, side: float, chamfer: float, z: float, slot: str = "head") -> dict:
    """A square hammer head along Y (`length`), its four long edges chamfered: CSG intersect
    of a square bar and the same bar turned 45 degrees."""
    d = side / 2 + (side / 2 - chamfer) if chamfer else side
    return {
        "boolean": {
            "op": "intersect",
            "base": {"box": {"size": [side, length, side]}},
            "tools": {"box": {"size": [d, length + 0.01, d]}, "rotate": [0, 45, 0]},
        },
        "at": [0, 0, z],
        "slot": slot,
    }


def warhammer() -> tuple[list, dict]:
    """65 cm: a faceted head with a waffled striking face to the front, a back spike, a top
    spike and langets down the haft."""
    face = faceted_head(0.075, 0.042, 0.008, 0.46)
    grooves = [
        {"box": {"size": [0.003, 0.008, 0.06]}, "at": [x, -0.0375, 0.46]} for x in (-0.0075, 0.0075)
    ] + [{"box": {"size": [0.06, 0.008, 0.003]}, "at": [0, -0.0375, 0.46 + dz]} for dz in (-0.0075, 0.0075)]
    face["at"] = [0, -0.0125, 0.46]
    face["boolean"]["base"] = {"box": {"size": [0.042, 0.075, 0.042]}}
    return [
        haft(-0.12, 0.5, 0.033, 0.028),
        grip(0.11, 0.036, 0.031, z=-0.04),
        eye_block(0.42, 0.5, 0.032, 0.05),
        {"box": {"size": [0.004, 0.014, 0.1]}, "at": [0.0155, 0, 0.38], "slot": "head", "mirror": "x"},
        {**face, "cut": grooves},
        loft(
            [[0.0, 0.016, 0.012], [0.05, 0.008, 0.006], [0.09, 0, 0]],
            "head",
            2.5,
            rotate=[-90, 0, 0],
            at=[0, 0.02, 0.46],
        ),
        loft([[0.495, 0.01, 0.01], [0.54, 0, 0]], "head", 2.5),
    ], {**G, "tip": {"at": [0, -0.05, 0.46]}, "sheath": {"at": [0, 0, 0.41]}}


def maul() -> tuple[list, dict]:
    """110 cm two-hander: a heavy faceted head with dished faces and a band of grooves, and
    langets strapping it to the haft."""
    head = faceted_head(0.18, 0.11, 0.022, 0.56)
    bands = [
        {"box": {"size": [0.14, 0.006, 0.14]}, "at": [0, y, 0.56], "slot": "head"} for y in (-0.06, 0.06)
    ]
    head["cut"] = [
        {"cylinder": {"a": [0, -0.1, 0.56], "b": [0, -0.087, 0.56], "radius": 0.036}},
        {"cylinder": {"a": [0, 0.087, 0.56], "b": [0, 0.1, 0.56], "radius": 0.036}},
    ] + [
        {
            "boolean": {
                "op": "cut",
                "base": b,
                "tools": {"box": {"size": [0.104, 0.02, 0.104]}, "at": [0, b["at"][1], 0.56]},
            }
        }
        for b in bands
    ]
    return [
        haft(-0.42, 0.6, 0.04, 0.034),
        grip(0.14, 0.044, 0.038, z=-0.34),
        grip(0.1, 0.044, 0.038),
        head,
        {"box": {"size": [0.005, 0.018, 0.16]}, "at": [0.019, 0, 0.44], "slot": "head", "mirror": "x"},
        ferrule(0.47, 0.5, 0.021, 0.02),
    ], {
        "grip": {"at": [0, 0, 0]},
        "grip2": {"at": [0, 0, -0.34]},
        "tip": {"at": [0, -0.09, 0.56]},
        "sheath": {"at": [0, 0, 0.2]},
    }


def club() -> tuple[list, dict]:
    """70 cm: a knotty wooden club swelling to its head, bound with iron bands."""
    return [
        loft(
            [
                [-0.11, 0.016, 0.016],
                [-0.1, 0.02, 0.02],
                [0.05, 0.018, 0.017],
                [0.3, 0.034, 0.033, 0.003],
                [0.5, 0.045, 0.043, -0.004, 0.003],
                [0.57, 0.04, 0.04],
                [0.59, 0.02, 0.02],
            ],
            "wood",
            2.3,
        ),
        grip(0.12, 0.037, 0.035, z=-0.04),
        {
            "torus": {"centre": [0, 0, 0.36], "radius": 0.037, "thickness": 0.008, "axis": "z"},
            "slot": "fitting",
        },
        {
            "torus": {"centre": [0, 0, 0.5], "radius": 0.044, "thickness": 0.008, "axis": "z"},
            "slot": "fitting",
        },
        {"sphere": {"centre": [0.044, 0, 0.43], "radius": 0.006}, "slot": "fitting", "repeat": {"around": 6}},
    ], {**G, "tip": {"at": [0, 0, 0.59]}, "sheath": {"at": [0, 0, 0.3]}}


def wand() -> tuple[list, dict]:
    """35 cm: turned wood, a metal ferrule and a small pale stone."""
    return [
        {
            "lathe": {
                "profile": [
                    [0, -0.1],
                    [0.008, -0.1],
                    [0.011, -0.09],
                    [0.012, -0.05],
                    [0.0105, 0.0],
                    [0.008, 0.12],
                    [0.0065, 0.22],
                    [0.005, 0.235],
                    [0, 0.236],
                ]
            },
            "slot": "wood",
        },
        ferrule(-0.1, -0.075, 0.0115, 0.012),
        ring(0.05, 0.0105, 0.003),
        ferrule(0.2, 0.232, 0.006, 0.0085),
        {"sphere": {"centre": [0, 0, 0.243], "radius": 0.009}, "slot": "stone"},
    ], {**G, "tip": {"at": [0, 0, 0.252]}, "sheath": {"at": [0, 0, 0.0]}}


def tonfa() -> tuple[list, dict]:
    """50 cm wooden tonfa: a side handle (the grip) and the long body along the forearm (+Y)."""
    return [
        grip(0.12, 0.032, 0.03, slot="wood", z=0.0),
        {"sphere": {"centre": [0, 0, -0.062], "radius": 0.02}, "slot": "wood"},
        loft(
            [[-0.12, 0.019, 0.017], [-0.11, 0.021, 0.019], [0.36, 0.021, 0.019], [0.37, 0.018, 0.016]],
            "wood",
            3,
            rotate=[-90, 0, 0],
            at=[0, 0, 0.082],
        ),
        ferrule(0.058, 0.07, 0.017, 0.019),
        {"cylinder": {"a": [0, 0.35, 0.082], "b": [0, 0.375, 0.082], "radius": 0.0205}, "slot": "fitting"},
    ], {**G, "tip": {"at": [0, 0.37, 0.082]}, "sheath": {"at": [0, 0.12, 0.082]}}


def fist_wrap() -> tuple[list, dict]:
    """A leather wrap round a fist with an iron knuckle plate: scalloped over the four
    knuckles, bevelled, pierced, three short studs (one hand; mirror for the other)."""
    band = {
        "torus": {
            "centre": [0, 0, 0.0],
            "radius": 0.043,
            "section": [[-0.003, -0.035], [0.004, -0.035], [0.004, 0.035], [-0.003, 0.035]],
            "axis": "z",
        },
        "slot": "grip",
        "scale": [0.62, 1.0, 1.0],
        "name": "band",
    }
    # The plate faces the front (-Y): outline in (x across, z along the row of knuckles), a
    # rounded lobe over each of the four knuckles, the ends rounded.
    right = []
    for n in range(33):
        z = -0.044 + 0.088 * n / 32
        w = 0.014 + 0.0045 * abs(math.sin(math.pi * z / 0.022))
        w *= math.sqrt(max(0.0, 1 - (abs(z) / 0.0445) ** 6))
        right.append([round(max(w, 0.0015), 4), round(z, 4)])
    outline = right + [[-x, z] for x, z in reversed(right)]
    plate = {
        "extrude": {
            "outline": outline,
            "height": 0.006,
            "bevel": 0.0015,
            "holes": [circle(0.0, zc, 0.0026, 10) for zc in (0.022, 0.0, -0.022)],
        },
        "rotate": [90, 0, 0],
        "slot": "fitting",
        "name": "plate",
        "on": {"to": "band", "side": "front", "gap": -0.004},
        "align": {"to": "band", "x": "center", "z": "center"},
    }
    studs = {
        "loft": {"sections": [[0.0, 0.006, 0.006], [0.006, 0.004, 0.004], [0.009, 0, 0]], "power": 2.0},
        "rotate": [90, 0, 0],
        "slot": "fitting",
        "on": {"to": "plate", "side": "front", "gap": -0.001},
        "align": {"to": "plate", "x": "center", "z": "max", "offset": [0, 0, -0.005]},
        "repeat": {"count": 4, "step": [0, 0, -0.022]},
    }
    return [
        band,
        {
            "torus": {"centre": [0, 0, -0.042], "radius": 0.038, "thickness": 0.014, "axis": "z"},
            "slot": "grip",
            "scale": [0.72, 1.0, 1.0],
        },
        plate,
        studs,
    ], {"grip": {"at": [0, 0, 0], "thickness": 0.012, "measure": False}, "sheath": {"at": [0, 0, 0]}}


def spear() -> tuple[list, dict]:
    """210 cm: an ash shaft, a leaf-shaped head on a socket."""
    return [
        haft(-0.9, 1.06, 0.032, 0.032, knob=False),
        grip(0.14, 0.034, 0.034),
        grip(0.14, 0.034, 0.034, z=-0.5),
        ferrule(-0.92, -0.86, 0.015, 0.017),
        ferrule(0.98, 1.08, 0.018, 0.013),
        sword_blade(1.07, 0.27, 0.07, 0.009, tip=0.16, taper=0.95, fuller=0.0, grind=1.0, slot="head"),
    ], {
        "grip": {"at": [0, 0, 0]},
        "grip2": {"at": [0, 0, -0.5]},
        "tip": {"at": [0, 0, 1.34]},
        "sheath": {"at": [0, 0, 0.1]},
    }


def halberd_bit(z: float) -> dict:
    """A halberd's broad axe blade: a straight top, a long convex edge dropping to a point
    below, a concave throat back to the socket, pierced by a quatrefoil of holes."""
    top = [[-0.02, 0.07], [-0.1, 0.085], [-0.165, 0.11]]
    edge = arc(-0.16, -0.015, 0.012, 0.125, 82, -80, 12)
    throat = bezier((-0.14, -0.14), (-0.07, -0.06), (-0.02, -0.07), 8, first=False)
    holes = [circle(-0.085, 0.02, 0.016, 16)] + [
        circle(-0.085 + dy, 0.02 + dz, 0.007, 10)
        for dy, dz in ((0.03, 0.0), (-0.03, 0.0), (0, 0.03), (0, -0.03))
    ]
    return shaped_bit(top + edge + throat, z, 0.013, -0.12, -0.174, holes=holes)


def halberd() -> tuple[list, dict]:
    """220 cm: an axe blade to the front, a hook to the back, a top spike and langets."""
    hook = {
        "blade": {
            "stations": [
                [0.0, 0.03, 0.022, 0.012, 0.0],
                [0.06, 0.02, 0.012, 0.009, -0.01],
                [0.12, 0.008, 0.006, 0.006, -0.04],
                [0.15, 0, 0, 0.003, -0.07],
            ],
            "grind": 0.5,
            "edge": 0.001,
        },
        "slot": "head",
        "rotate": [-90, 0, 0],
        "at": [0, 0.02, 1.2],
    }
    return [
        haft(-0.95, 1.3, 0.034, 0.03, knob=False),
        grip(0.14, 0.036, 0.032),
        grip(0.14, 0.036, 0.032, z=-0.55),
        ferrule(-0.97, -0.9, 0.016, 0.017),
        eye_block(1.12, 1.3, 0.034, 0.05),
        halberd_bit(1.21),
        hook,
        sword_blade(1.3, 0.3, 0.04, 0.012, tip=0.12, taper=0.8, fuller=0.0, grind=1.0, slot="head"),
        {"box": {"size": [0.006, 0.018, 0.32]}, "at": [0.017, 0, 1.0], "slot": "head", "mirror": "x"},
    ], {
        "grip": {"at": [0, 0, 0]},
        "grip2": {"at": [0, 0, -0.55]},
        "tip": {"at": [0, 0, 1.6]},
        "sheath": {"at": [0, 0, 0.1]},
    }


def scythe() -> tuple[list, dict]:
    """190 cm war scythe: a gently bent snath, a hand peg, a long curved blade to the front."""
    snath = [[0, 0.0, -0.95], [0, 0.01, -0.4], [0, 0.0, 0.2], [0, -0.03, 0.65], [0, -0.04, 0.9]]
    blade = {
        "blade": {
            "stations": [
                [0.0, 0.035, 0.012, 0.007, 0],
                [0.15, 0.036, 0.01, 0.006, -0.012],
                [0.4, 0.03, 0.008, 0.005, -0.06],
                [0.58, 0.018, 0.005, 0.004, -0.13],
                [0.68, 0, 0, 0.002, -0.2],
            ],
            "grind": 0.55,
            "edge": 0.0007,
            "back": "spine",
            "edge_slot": "edge",
        },
        "slot": "steel",
        "rotate": [90, 0, 0],
        "at": [0, -0.048, 0.86],
        "bevel": False,
    }
    return [
        {"tube": {"path": snath, "radius": 0.017}, "slot": "wood"},
        grip(0.13, 0.036, 0.036, z=-0.55),
        loft(
            [[0, 0.016, 0.016], [0.1, 0.014, 0.014], [0.11, 0.01, 0.01]],
            "wood",
            2,
            rotate=[90, 0, 0],
            at=[0, 0, 0.0],
        ),
        {"cylinder": {"a": [0, -0.03, 0.8], "b": [0, -0.04, 0.9], "radius": 0.021}, "slot": "fitting"},
        blade,
    ], {
        "grip": {"at": [0, -0.06, 0.0], "along": [0, -1, 0], "edge": [0, 0, 1]},
        "grip2": {"at": [0, 0.005, -0.55]},
        "tip": {"at": [0, -0.74, 0.66]},
        "sheath": {"at": [0, 0, 0.1]},
    }


def staff() -> tuple[list, dict]:
    """180 cm wizard's staff: carved heartwood, a crook holding a moonstone, silvered bands."""
    secs = [[-0.6, 0.015, 0.015], [-0.58, 0.017, 0.017]]
    import random

    rnd = random.Random(7)
    for i in range(1, 12):
        z = -0.58 + i * 0.15
        r = 0.017 + 0.0025 * rnd.random()
        secs.append(
            [z, r, r * (0.9 + 0.1 * rnd.random()), 0.003 * (rnd.random() - 0.5), 0.003 * (rnd.random() - 0.5)]
        )
    secs.append([1.12, 0.02, 0.02])
    crook = [
        [0, 0.0, 1.1],
        [0, -0.02, 1.2],
        [0, -0.07, 1.25],
        [0, -0.115, 1.22],
        [0, -0.12, 1.16],
        [0, -0.1, 1.12],
    ]
    return [
        loft(secs, "wood", 2.2),
        grip(0.13, 0.04, 0.04),
        ferrule(-0.62, -0.56, 0.016, 0.018),
        ring(0.6, 0.019, 0.006),
        ring(1.0, 0.019, 0.006),
        {"tube": {"path": crook, "radius": 0.014}, "slot": "wood"},
        {"cylinder": {"a": [0, -0.064, 1.235], "b": [0, -0.064, 1.15], "radius": 0.003}, "slot": "fitting"},
        {"sphere": {"centre": [0, -0.064, 1.14], "radius": 0.02}, "slot": "stone"},
        ferrule(1.07, 1.12, 0.019, 0.0175),
    ], {
        "grip": {"at": [0, 0, 0]},
        "grip2": {"at": [0, 0, -0.35]},
        "tip": {"at": [0, -0.064, 1.14]},
        "sheath": {"at": [0, 0, 0.3]},
    }


def quarterstaff() -> tuple[list, dict]:
    """180 cm: a plain fighting staff with iron end caps and two leather grips."""
    return [
        haft(-1.15, 0.65, 0.034, 0.034, knob=False),
        grip(0.16, 0.036, 0.036),
        grip(0.16, 0.036, 0.036, z=-0.5),
        ferrule(-1.17, -1.07, 0.018, 0.0175),
        ferrule(0.57, 0.67, 0.0175, 0.018),
    ], {
        "grip": {"at": [0, 0, 0]},
        "grip2": {"at": [0, 0, -0.5]},
        "tip": {"at": [0, 0, 0.67]},
        "sheath": {"at": [0, 0, -0.25]},
    }


def bow_marks(length: float, tip_y: float) -> dict:
    """A bow's grip, the nock on the string at rest, and the string's ends: tip on the upper
    limb, tip2 on the lower."""
    end = 0.05 + length - 0.012
    return {
        "grip": {"at": [0, 0, 0]},
        "nock": {"at": [0, tip_y, 0]},
        "tip": {"at": [0, tip_y, end]},
        "tip2": {"at": [0, tip_y, -end]},
        "sheath": {"at": [0, 0, 0]},
    }


def longbow() -> tuple[list, dict]:
    """180 cm self longbow, braced: limbs bend back toward the archer (+Y), a string behind."""
    length = 0.85
    limbs, tip_y = bow_limb(length, 0.032, 0.026, 0.15)
    return [
        grip(0.1, 0.036, 0.03, slot="grip"),
        *limbs,
        ring(0.05, 0.016, 0.004, slot="cord"),
        ring(-0.05, 0.016, 0.004, slot="cord"),
    ], bow_marks(length, tip_y)


def recurve() -> tuple[list, dict]:
    """120 cm composite recurve: shorter limbs flicking forward at the tips."""
    length = 0.55
    limbs, tip_y = bow_limb(length, 0.036, 0.022, 0.13, recurve=0.07)
    return [
        grip(0.1, 0.038, 0.032, slot="grip"),
        *limbs,
        ferrule(0.05, 0.065, 0.017, 0.016),
        ferrule(-0.065, -0.05, 0.016, 0.017),
    ], bow_marks(length, tip_y)


def crossbow(light: bool = False) -> tuple[list, dict]:
    """A heavy crossbow (rifle stock; the grip is the wrist, its axis to the front) or a light
    one-handed one (a pistol grip, like a bow's)."""
    span = 0.26 if light else 0.36
    if light:
        stock = loft(
            [
                [-0.05, 0.022, 0.016, 0.06],
                [0.0, 0.024, 0.017, 0.06],
                [0.3, 0.02, 0.016, 0.06],
                [0.32, 0.016, 0.014, 0.06],
            ],
            "stock",
            3.5,
            rotate=[90, 0, 0],
        )
        handle = grip(0.11, 0.034, 0.028, slot="wood", z=0.0)
        y_front, z_rail = -0.32, 0.06
        marks = {"grip": {"at": [0, 0, 0]}}
    else:
        stock = loft(
            [
                [-0.38, 0.055, 0.022, -0.035],
                [-0.2, 0.038, 0.02, -0.012],
                [-0.05, 0.024, 0.018, 0.0],
                [0.08, 0.03, 0.026, 0.0],
                [0.45, 0.03, 0.026, 0.0],
                [0.47, 0.025, 0.022, 0.0],
            ],
            "stock",
            3.2,
            rotate=[90, 0, 0],
        )
        handle = grip(0.001, 0.001, 0.001)  # placeholder, dropped below
        y_front, z_rail = -0.47, 0.03
        marks = {
            "grip": {"at": [0, 0.05, 0.0], "along": [0, -1, 0], "edge": [0, 0, 1]},
            "grip2": {"at": [0, -0.22, 0.012], "along": [0, -1, 0], "edge": [0, 0, 1]},
        }
    pieces = [stock]
    if light:
        pieces.append(handle)
    # The prod across the front, bending back at the tips; its string to the latch.
    prod = loft(
        [
            [-span, 0.008, 0.006, 0.07],
            [-span * 0.5, 0.012, 0.01, 0.02],
            [0, 0.014, 0.012],
            [span * 0.5, 0.012, 0.01, 0.02],
            [span, 0.008, 0.006, 0.07],
        ],
        "head",
        2.5,
        rotate=[0, 90, 0],
        at=[0, y_front + 0.03, z_rail],
    )
    nock_y = 0.04 if light else 0.0
    pieces += [
        prod,
        {
            "tube": {
                "path": [
                    [-span + 0.005, y_front + 0.03 + 0.07, z_rail],
                    [0, nock_y, z_rail + 0.01],
                    [span - 0.005, y_front + 0.03 + 0.07, z_rail],
                ],
                "radius": 0.0018,
                "smooth": False,
            },
            "slot": "cord",
        },
        {"box": {"size": [0.02, 0.06, 0.02]}, "at": [0, y_front + 0.04, z_rail], "slot": "fitting"},
        # The nut that holds the string: a horn roller across the tiller, between iron cheeks.
        {
            "cylinder": {
                "a": [-0.016, nock_y + 0.012, z_rail + 0.004],
                "b": [0.016, nock_y + 0.012, z_rail + 0.004],
                "radius": 0.011,
            },
            "slot": "fitting",
        },
        {
            "box": {"size": [0.003, 0.07, 0.034]},
            "at": [0.0275, nock_y + 0.012, z_rail - 0.012],
            "slot": "fitting",
            "mirror": "x",
        },
        # Cord lashing the prod to the tiller.
        {
            "torus": {
                "centre": [0.022, y_front + 0.03, z_rail - 0.006],
                "radius": 0.026,
                "thickness": 0.0045,
                "axis": "x",
            },
            "slot": "cord",
            "scale": [1, 0.9, 1.05],
            "mirror": "x",
        },
        # A bolt in the groove, its fletchings up and to the sides.
        {
            "cylinder": {
                "a": [0, nock_y + 0.005, z_rail + 0.006],
                "b": [0, y_front - 0.035, z_rail + 0.006],
                "radius": 0.0045,
            },
            "slot": "wood",
        },
        {
            "cylinder": {
                "a": [0, y_front - 0.035, z_rail + 0.006],
                "b": [0, y_front - 0.07, z_rail + 0.006],
                "radius": 0.0065,
                "radius_b": 0.0,
            },
            "slot": "head",
        },
        {
            "extrude": {
                "outline": [[0.0, 0.0], [0.05, 0.0], [0.04, 0.012], [0.008, 0.012]],
                "height": 0.0012,
            },
            "rotate": [90, 0, -90],
            "at": [0, nock_y - 0.012, z_rail + 0.009],
            "slot": "cloth",
        },
    ]
    if not light:
        # The long trigger lever under the tiller.
        pieces.append(
            {
                "tube": {
                    "path": [[0, nock_y + 0.012, -0.02], [0, 0.09, -0.048], [0, 0.27, -0.058]],
                    "radius": 0.0045,
                },
                "slot": "fitting",
            }
        )
    if not light:
        pieces.append(
            {
                "torus": {
                    "centre": [0, y_front - 0.02, z_rail],
                    "radius": 0.04,
                    "thickness": 0.008,
                    "axis": "z",
                },
                "slot": "fitting",
                "scale": [0.7, 1, 1],
            }
        )
    marks["nock"] = {"at": [0, nock_y, z_rail + 0.01], "along": [0, -1, 0], "edge": [0, 0, 1]}
    marks["tip"] = {"at": [0, y_front, z_rail]}
    marks["sheath"] = {"at": [0, -0.1, z_rail]}
    return pieces, marks


def light_crossbow() -> tuple[list, dict]:
    return crossbow(light=True)


def throwing_knife() -> tuple[list, dict]:
    """23 cm: a leaf blade and a cord-wrapped handle (one of the set)."""
    return [
        grip(0.08, 0.026, 0.02, slot="cord"),
        sword_blade(0.04, 0.14, 0.032, 0.005, tip=0.06, taper=1.0, fuller=0.0, grind=0.8),
        ferrule(-0.048, -0.04, 0.009, 0.011),
        {
            "torus": {"centre": [0, 0, -0.058], "radius": 0.01, "thickness": 0.004, "axis": "x"},
            "slot": "fitting",
        },
    ], {"grip": {"at": [0, 0, 0]}, "tip": {"at": [0, 0, 0.18]}, "sheath": {"at": [0, 0, 0.04]}}


def shuriken() -> tuple[list, dict]:
    """A four-pointed throwing star, 11 cm across; held by a point between the fingers."""
    pts = []
    for k in range(8):
        a = math.tau * k / 8 + math.pi / 4
        r = 0.055 if k % 2 == 0 else 0.016
        pts.append([round(r * math.cos(a), 5), round(r * math.sin(a), 5)])
    return [
        {
            "extrude": {"outline": pts, "height": 0.003},
            "rotate": [0, 90, 0],
            "at": [-0.0015, 0, 0.0],
            "slot": "head",
        },
        {"torus": {"centre": [0, 0, 0], "radius": 0.007, "thickness": 0.003, "axis": "x"}, "slot": "fitting"},
    ], {
        "grip": {"at": [0, 0, -0.04], "thickness": 0.005, "measure": False},
        "tip": {"at": [0, 0, 0.039]},
        "sheath": {"at": [0, 0, 0]},
    }


def shield(kind: str) -> tuple[list, dict]:
    """A shield facing the front (-Y): its hand grip is a bar behind the board (the origin, up
    Z), its forearm strap toward the wearer's elbow (+X, for a left arm)."""
    if kind == "buckler":
        r = 0.175
        stations = [
            [r * math.sin(a), r * math.cos(a)] for a in (-math.pi / 2 + math.pi * k / 16 for k in range(17))
        ]
        curl, thick, at_y = 0.6, 0.008, -0.05
        boss = {
            "lathe": {
                "profile": [[0, 0.0], [0.07, 0.0], [0.068, 0.012], [0.05, 0.035], [0.025, 0.048], [0, 0.052]]
            },
            "rotate": [90, 0, 0],
            "at": [0, at_y - 0.002, 0],
            "slot": "head",
        }
        extra = [boss]
        strap = None
    elif kind == "kite":
        top, w = 0.3, 0.28
        stations = [
            [-0.62, 0.0],
            [-0.5, 0.075],
            [-0.35, 0.145],
            [-0.2, 0.2],
            [-0.05, 0.245],
            [0.1, 0.27],
            [0.22, w],
        ]
        stations += [
            [top + 0.08 * math.sin(a), w * math.cos(a)] for a in (math.pi / 2 * k / 6 for k in range(1, 7))
        ]
        stations[-1][1] = 0.0
        curl, thick, at_y = 0.45, 0.014, -0.065
        extra = [
            {
                "sphere": {"centre": [0, at_y - 0.004, 0.06], "radius": 0.022},
                "slot": "head",
                "scale": [1, 0.5, 1],
            }
        ]
        strap = 0.2
    else:  # tower
        stations = [[-0.75, 0.25], [-0.74, 0.29], [-0.72, 0.3], [0.5, 0.3], [0.53, 0.29], [0.55, 0.25]]
        curl, thick, at_y = 0.42, 0.02, -0.07
        extra = [
            {"box": {"size": [0.56, 0.012, 0.03]}, "at": [0, at_y - 0.012, z], "slot": "head"}
            for z in (-0.45, 0.25)
        ]
        strap = 0.2
    pieces = [
        board(stations, thick, curl, at_y),
        board_rim(stations, thick, curl, at_y, thick * 0.55 + 0.002),
    ]
    pieces += extra
    # The hand grip: a bar up Z behind the board, on two posts.
    pieces += [
        grip(0.1, 0.032, 0.03),
        {"box": {"size": [0.03, abs(at_y) + 0.004, 0.012]}, "at": [0, at_y / 2, 0.056], "slot": "fitting"},
        {"box": {"size": [0.03, abs(at_y) + 0.004, 0.012]}, "at": [0, at_y / 2, -0.056], "slot": "fitting"},
    ]
    marks: dict = {"grip": {"at": [0, 0, 0]}, "sheath": {"at": [0, at_y + 0.02, 0]}}
    if strap:
        sy = at_y + 0.028
        pieces.append(
            {
                "torus": {"centre": [strap, sy, 0], "radius": 0.045, "thickness": 0.01, "axis": "x"},
                "slot": "grip",
                "scale": [1, 0.75, 1.2],
            }
        )
        marks["strap"] = {"at": [strap, sy, 0], "along": [0, 0, 1]}
    return pieces, marks


def hand_torch() -> tuple[list, dict]:
    """A torch: a pine handle, a head of pitch-soaked cloth bound with cord."""
    return [
        haft(-0.1, 0.36, 0.034, 0.032),
        grip(0.11, 0.036, 0.034, z=-0.02),
        loft(
            [
                [0.24, 0.02, 0.02],
                [0.27, 0.038, 0.037],
                [0.33, 0.042, 0.041, 0.002],
                [0.39, 0.036, 0.035],
                [0.41, 0.022, 0.022],
                [0.415, 0.0, 0.0],
            ],
            "cloth",
            2,
        ),
        ring(0.28, 0.037, 0.004, slot="cord"),
        ring(0.36, 0.039, 0.004, slot="cord"),
    ], {**G, "tip": {"at": [0, 0, 0.415]}, "sheath": {"at": [0, 0, 0.1]}}


WEAPONS = {
    "short_sword": short_sword,
    "longsword": longsword,
    "greatsword": greatsword,
    "dirk": dirk,
    "rapier": rapier,
    "scimitar": scimitar,
    "hand_axe": hand_axe,
    "throwing_axe": throwing_axe,
    "greataxe": greataxe,
    "mace": mace,
    "scepter": scepter,
    "warhammer": warhammer,
    "maul": maul,
    "club": club,
    "wand": wand,
    "tonfa": tonfa,
    "fist_wrap": fist_wrap,
    "spear": spear,
    "halberd": halberd,
    "scythe": scythe,
    "staff": staff,
    "quarterstaff": quarterstaff,
    "longbow": longbow,
    "recurve": recurve,
    "crossbow": crossbow,
    "light_crossbow": light_crossbow,
    "throwing_knife": throwing_knife,
    "shuriken": shuriken,
    "buckler": lambda: shield("buckler"),
    "kite_shield": lambda: shield("kite"),
    "tower_shield": lambda: shield("tower"),
    "hand_torch": hand_torch,
}


def _slots(pieces: list) -> list:
    out: list = []

    def walk(p: dict) -> None:
        if "group" in p:
            for q in p["group"]:
                walk({**q, "slot": q.get("slot", p.get("slot"))})
            return
        if "boolean" in p:  # CSG: the base and tools carry slots of their own (or inherit)
            for key in ("base", "tools"):
                part = p["boolean"][key]
                for q in part if isinstance(part, list) else [part]:
                    walk({**q, "slot": q.get("slot", p.get("slot"))})
        for key in ("slot",):
            if p.get(key) and p[key] not in out:
                out.append(p[key])
        for body in p.values():
            if isinstance(body, dict) and body.get("edge_slot") and body["edge_slot"] not in out:
                out.append(body["edge_slot"])

    for p in pieces:
        walk(p)
    return out


def spec(kind: str, tier: int) -> dict:
    pieces, marks = WEAPONS[kind]()
    slots = _slots(pieces)
    return {
        "spec_version": 1,
        "id": f"weapon_{kind}_t{tier}",
        "generator": "prop.assembly",
        "params": {
            "pieces": pieces,
            "marks": marks,
            "bevel": 0.0008,
            "settle": False,
            "detail": 1.5,
            **({"separate": ["string"]} if "string" in slots else {}),
        },
        "materials": {slot: MATS[slot](tier) for slot in slots},
        "textures": {"texels_per_metre": 2048, "max_size": 2048},
        "qa": {
            "max_triangles": 16000,
            "require_uvs": True,
            "require_manifold": True,
            "require_origin_at_base": False,
            "max_dimension_m": 2.8,
        },
    }


def main() -> None:
    kinds = sys.argv[1:] or list(WEAPONS)
    for kind in kinds:
        for tier in (1, 2):
            s = spec(kind, tier)
            path = ROOT / "assets/specs" / f"{s['id']}.json"
            path.write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
            print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
