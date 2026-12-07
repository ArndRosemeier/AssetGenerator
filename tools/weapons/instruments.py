"""Musical instruments for Solvane's bards, written out as prop.assembly specs.

    python tools/weapons/instruments.py [kind ...]   # writes assets/specs/instrument_<kind>_t<tier>.json

Built like the weapons in kit.py (Z up, the playing face to the front, -Y; sizes in metres) and
held the same way: empty glTF nodes the game attaches hands, lips and belts to
(assetkit/marks.py). Every instrument carries:

    grip    the right (playing) hand: on the strings for a lute, lyre or fiddle (an open hand,
            `"measure": false`), round the lower pipe of a flute, the beater of a drum, the
            tube of a horn
    grip2   the left hand: the neck, the upper pipe, the drum's carrying loop, the lyre's arm
    sheath  where it hangs on the body (a strap on the back, a cord at the hip)
    mouth   wind instruments: where the lips meet it, as the player's head frame while playing
            (glTF +Y the player's up, +Z the way the player faces), so a game puts this node on
            the head's mouth and the instrument sits as it is played
    chin    the fiddle: the same head frame, where the jaw rests

Parts a hand takes away are their own mesh node (`separate`): the drum's `beater`, the
fiddle's `bow`; their own `grip` mark is on them, at rest beside the instrument.

Tier 1 is plain workshop wood, gut and dull brass; tier 2 dark heartwood, bone and
mother-of-pearl inlay, silver strings and bright brass (world bible chapter 06, Frontier and
Veridian). All shapes and materials are made here from numbers: no third-party assets.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import kit  # noqa: E402

ROOT = kit.ROOT

# ---------------------------------------------------------------------------------------------
# Materials (linear colours)
# ---------------------------------------------------------------------------------------------


def bowl(tier: int) -> dict:
    """A lute's or lyre's body: staves of wood with dark glue lines between them (tier 2 pale
    holly lines between dark heartwood)."""
    m = kit.wood(tier, "z", base=[0.2, 0.11, 0.05] if tier == 1 else None)
    line = [0.04, 0.022, 0.012] if tier == 1 else [0.5, 0.45, 0.34]
    m["pattern"]["layers"].insert(
        0,
        {
            "grain": {
                "color": line,
                "axis": "x",
                "spacing": 0.03,
                "warp": 0.0,
                "sharpness": 14,
                "amount": 0.9,
                "relief": -0.0002,
            }
        },
    )
    return m


def spruce(tier: int) -> dict:
    """Soundboards: pale straight-grained spruce, aged to honey under varnish in tier 2."""
    return kit.wood(
        tier,
        "z",
        base=[0.34, 0.22, 0.1] if tier == 1 else [0.3, 0.16, 0.06],
        roughness=0.5 if tier == 1 else 0.3,
    )


def varnish(tier: int) -> dict:
    """The fiddle's body: maple under orange-brown (tier 1) or deep red (tier 2) varnish."""
    return kit.wood(
        tier,
        "z",
        base=[0.26, 0.085, 0.02] if tier == 1 else [0.15, 0.03, 0.012],
        roughness=0.32 if tier == 1 else 0.2,
    )


def ebony(tier: int) -> dict:
    """Fingerboards, bridges, pegs: stained pear (tier 1) or ebony (tier 2)."""
    base = [0.035, 0.022, 0.014] if tier == 1 else [0.012, 0.01, 0.009]
    return {
        "base_color": [*base, 1],
        "roughness": 0.5 if tier == 1 else 0.3,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                {
                    "grain": {
                        "color": [c * 2.2 for c in base],
                        "axis": "x",
                        "spacing": 0.004,
                        "sharpness": 3,
                        "amount": 0.4,
                    }
                },
                {"edges": {"color": [c * 3 for c in base], "radius": 0.002, "breakup": 0.5, "amount": 0.6}},
            ]
        },
    }


def strings(tier: int) -> dict:
    """Gut (tier 1) or silver-wound (tier 2) strings."""
    if tier == 1:
        return {"base_color": [0.55, 0.45, 0.28, 1], "roughness": 0.45, "metallic": 0.0}
    return {"base_color": [0.8, 0.79, 0.76, 1], "roughness": 0.25, "metallic": 1.0}


def brass(tier: int) -> dict:
    """Horns and fittings: dull tarnished brass (tier 1), bright polished brass (tier 2)."""
    if tier == 1:
        base, rough = [0.42, 0.27, 0.09], 0.45
        layers = [
            {
                "mottle": {
                    "color": [0.2, 0.13, 0.05],
                    "scale": 30,
                    "coverage": 0.4,
                    "contrast": 1.5,
                    "amount": 0.6,
                    "roughness": 0.6,
                }
            },
            {
                "mottle": {
                    "color": [0.14, 0.2, 0.15],
                    "scale": 60,
                    "coverage": 0.06,
                    "contrast": 3,
                    "seed": 5,
                    "amount": 0.4,
                    "roughness": 0.85,
                }
            },
            {"cavities": {"color": [0.05, 0.035, 0.015], "radius": 0.004, "roughness": 0.8}},
            {"edges": {"color": [0.75, 0.55, 0.25], "radius": 0.002, "breakup": 0.4, "roughness": 0.25}},
        ]
    else:
        base, rough = [0.78, 0.56, 0.22], 0.2
        layers = [
            {
                "mottle": {
                    "color": [0.55, 0.36, 0.13],
                    "scale": 25,
                    "coverage": 0.3,
                    "contrast": 1.8,
                    "amount": 0.5,
                    "roughness": 0.35,
                }
            },
            {"cavities": {"color": [0.2, 0.12, 0.04], "radius": 0.004, "roughness": 0.6}},
        ]
    return {"base_color": [*base, 1], "roughness": rough, "metallic": 1.0, "pattern": {"layers": layers}}


def hide(tier: int) -> dict:
    """Drumheads: scraped calfskin, darker where the beater falls."""
    base = [0.52, 0.42, 0.28] if tier == 1 else [0.62, 0.56, 0.44]
    return {
        "base_color": [*base, 1],
        "roughness": 0.75,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                {
                    "mottle": {
                        "color": [c * 0.8 for c in base],
                        "scale": 5,
                        "coverage": 0.5,
                        "contrast": 1.2,
                        "amount": 0.4,
                    }
                },
                {
                    "mottle": {
                        "color": [c * 0.6 for c in base],
                        "scale": 40,
                        "coverage": 0.12,
                        "contrast": 2,
                        "seed": 3,
                        "amount": 0.35,
                    }
                },
            ]
        },
    }


def shell(tier: int) -> dict:
    """A drum's shell: painted wood, worn back at the edges (madder red, or Veridian green)."""
    base = [0.2, 0.035, 0.022] if tier == 1 else [0.018, 0.075, 0.042]
    return {
        "base_color": [*base, 1],
        "roughness": 0.65 if tier == 1 else 0.45,
        "metallic": 0.0,
        "pattern": {
            "layers": [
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
                        "axis": "y",
                        "spacing": 0.012,
                        "warp": 1.5,
                        "sharpness": 3,
                        "amount": 0.25,
                    }
                },
                {"edges": {"color": [0.16, 0.1, 0.05], "radius": 0.008, "breakup": 0.7, "amount": 0.8}},
            ]
        },
    }


def hole(tier: int) -> dict:
    """The dark inside of a sound hole, a finger hole or a bell's throat."""
    return {"base_color": [0.008, 0.006, 0.005, 1], "roughness": 0.95, "metallic": 0.0}


def inlay(tier: int) -> dict:
    """Rosettes and bands: bone (tier 1), mother-of-pearl (tier 2)."""
    if tier == 1:
        return {"base_color": [0.62, 0.56, 0.44, 1], "roughness": 0.45, "metallic": 0.0}
    return {
        "base_color": [0.72, 0.74, 0.76, 1],
        "roughness": 0.18,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                {
                    "mottle": {
                        "color": [0.6, 0.75, 0.8],
                        "scale": 60,
                        "coverage": 0.4,
                        "contrast": 2,
                        "amount": 0.5,
                    }
                },
                {
                    "mottle": {
                        "color": [0.8, 0.68, 0.75],
                        "scale": 45,
                        "coverage": 0.3,
                        "contrast": 2,
                        "seed": 2,
                        "amount": 0.4,
                    }
                },
            ]
        },
    }


def felt(tier: int) -> dict:
    """A beater's head: felted wool over a wooden ball."""
    base = [0.38, 0.33, 0.26] if tier == 1 else [0.12, 0.02, 0.018]
    return {
        "base_color": [*base, 1],
        "roughness": 0.95,
        "metallic": 0.0,
        "pattern": {
            "layers": [
                {
                    "mottle": {
                        "color": [c * 0.7 for c in base],
                        "scale": 50,
                        "coverage": 0.5,
                        "contrast": 1.5,
                        "amount": 0.5,
                    }
                }
            ]
        },
    }


def hair(tier: int) -> dict:
    """A bow's horsehair."""
    return {"base_color": [0.72, 0.68, 0.6, 1], "roughness": 0.6, "metallic": 0.0}


MATS = {
    "bowl": bowl,
    "spruce": spruce,
    "varnish": varnish,
    "ebony": ebony,
    "string": strings,
    "brass": brass,
    "hide": hide,
    "shell": shell,
    "hole": hole,
    "inlay": inlay,
    "wood": kit.wood,
    "boxwood": lambda tier: kit.wood(tier, "z", base=[0.4, 0.26, 0.11] if tier == 1 else [0.07, 0.03, 0.016]),
    "cord": kit.cord,
    "grip": kit.grip_leather,
    "beater_stick": kit.wood,
    "beater_head": felt,
    "bow_stick": ebony,
    "bow_hair": hair,
}

# ---------------------------------------------------------------------------------------------
# Small parts
# ---------------------------------------------------------------------------------------------


def rod(a: list, b: list, r: float, slot: str, rb: float | None = None) -> dict:
    body: dict = {"a": a, "b": b, "radius": r}
    if rb is not None:
        body["radius_b"] = rb
    return {"cylinder": body, "slot": slot}


def string_line(points: list, slot: str = "string", r: float = 0.0006) -> dict:
    """A string over a bridge: straight pieces through the given points."""
    if len(points) == 2:
        return rod(points[0], points[1], r, slot)
    return {"tube": {"path": points, "radius": r, "smooth": False}, "slot": slot}


def plate(outline_xz: list, y0: float, thick: float, slot: str) -> dict:
    """A flat plate facing the front: its outline in (x, z), from y0 to y0 - thick."""
    return {
        "extrude": {"outline": outline_xz, "height": thick},
        "rotate": [90, 0, 0],
        "at": [0, y0, 0],
        "slot": slot,
    }


def smooth(sections: list, steps: int = 3) -> list:
    """More sections between the given ones, on a Catmull-Rom curve through them: a body whose
    outline reads round, not faceted."""
    out = []
    ext = [sections[0], *sections, sections[-1]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(steps):
            t = k / steps
            out.append(
                [
                    round(
                        0.5
                        * (
                            2 * b
                            + (c - a) * t
                            + (2 * a - 5 * b + 4 * c - d) * t * t
                            + (3 * b - a - 3 * c + d) * t**3
                        ),
                        5,
                    )
                    for a, b, c, d in zip(p0, p1, p2, p3, strict=True)
                ]
            )
    out.append(sections[-1])
    return [[z, max(hy, 0.0), max(hx, 0.0), *rest] for z, hy, hx, *rest in out]


def outline_of(sections: list, grow: float) -> list:
    """The (x, z) outline of a loft's sections (their half_x), a little larger: a top plate."""
    right = [[s[2] + grow, s[0]] for s in sections if s[2] > 0]
    return right + [[-x, z] for x, z in reversed(right)]


# ---------------------------------------------------------------------------------------------
# Instruments
# ---------------------------------------------------------------------------------------------


LUTE_BOWL_KEYS = [
    [-0.48, 0.03, 0.05],
    [-0.47, 0.085, 0.11],
    [-0.45, 0.12, 0.138],
    [-0.415, 0.142, 0.154],
    [-0.36, 0.152, 0.16],
    [-0.3, 0.15, 0.156],
    [-0.23, 0.138, 0.14],
    [-0.16, 0.115, 0.115],
    [-0.09, 0.085, 0.083],
    [-0.035, 0.055, 0.052],
    [0.0, 0.03, 0.032],
]
LUTE_BOWL = smooth(LUTE_BOWL_KEYS)


def lute(tier: int) -> tuple[list, dict]:
    """A round-backed lute, 0.8 m: a ribbed bowl, a spruce top with a carved rose, a fretted
    neck and a pegbox bent back."""
    back = math.radians(65)
    d = (0.0, math.sin(back), math.cos(back))  # up the pegbox
    nut = 0.3
    pegbox = {
        "box": {"size": [0.042, 0.026, 0.17]},
        "rotate": [-65, 0, 0],
        "at": [0, d[1] * 0.085 + 0.004, nut + d[2] * 0.085],
        "slot": "wood",
    }
    pegs = {
        "group": [
            rod([-0.045, 0.0, 0.0], [0.045, 0.0, 0.0], 0.0035, "ebony"),
            rod([0.035, 0.0, 0.0], [0.05, 0.0, 0.0], 0.008, "ebony"),
        ],
        "at": [0, d[1] * 0.04 + 0.004, nut + d[2] * 0.04],
        "repeat": {"count": 5, "step": [0, d[1] * 0.026, d[2] * 0.026]},
    }
    rose_z = -0.17
    pieces = [
        {"loft": {"sections": LUTE_BOWL, "power": 2.0, "flat": "front"}, "slot": "bowl"},
        plate(outline_of(LUTE_BOWL, 0.002), 0.001, 0.003, "spruce"),
        rod([0, -0.0015, rose_z], [0, -0.0028, rose_z], 0.042, "hole"),
        {
            "torus": {"centre": [0, -0.002, rose_z], "radius": 0.046, "thickness": 0.005, "axis": "y"},
            "slot": "inlay" if tier == 2 else "ebony",
        },
        # The neck: half-round behind, flat in front, an ebony fingerboard on it.
        {
            "loft": {
                "sections": [
                    [-0.004, 0.026, 0.034, -0.0015],
                    [0.06, 0.024, 0.03, -0.0015],
                    [nut, 0.02, 0.026, -0.0015],
                ],
                "flat": "front",
            },
            "slot": "wood",
        },
        {
            "loft": {
                "sections": [[-0.09, 0.0035, 0.031, -0.0045], [nut, 0.0035, 0.025, -0.0045]],
                "power": 8,
            },
            "slot": "ebony",
        },
        {"box": {"size": [0.052, 0.006, 0.006]}, "at": [0, -0.0095, nut], "slot": "inlay"},
        pegbox,
        pegs,
        # Bridge and strings.
        {"box": {"size": [0.11, 0.012, 0.012]}, "at": [0, -0.0075, -0.4], "slot": "ebony"},
    ]
    # Frets: thin cords round the neck.
    for k in range(8):
        z = nut - 0.03 - k * 0.032 * (0.94**k)
        pieces.append(
            {
                "box": {"size": [0.054 - k * 0.0006, 0.0016, 0.0016]},
                "at": [0, -0.0082, z],
                "slot": "cord" if tier == 1 else "string",
            }
        )
    for i in range(6):
        t = (i - 2.5) / 2.5
        pieces.append(string_line([[t * 0.035, -0.0125, -0.4], [t * 0.021, -0.0108, nut]]))
    if tier == 2:
        pieces += [
            {
                "torus": {"centre": [0, -0.002, rose_z], "radius": 0.054, "thickness": 0.003, "axis": "y"},
                "slot": "inlay",
            },
            {"box": {"size": [0.004, 0.006, 0.004]}, "at": [0, -0.0077, nut - 0.15], "slot": "inlay"},
        ]
    marks = {
        "grip": {"at": [0, -0.05, -0.22], "edge": [0, 1, 0], "measure": False, "thickness": 0.02},
        "grip2": {"at": [0, 0.0, 0.16]},
        "sheath": {"at": [0, 0.15, -0.3]},
    }
    return pieces, marks


def wind_flute(tier: int) -> tuple[list, dict]:
    """A wooden duct flute, 0.52 m, played downward from the lips: a beak, a window, seven
    finger holes in front and a thumb hole behind, turned rings and a flared foot."""
    profile = [
        [0.0, -0.26],
        [0.017, -0.26],
        [0.018, -0.25],
        [0.0145, -0.225],
        [0.0125, -0.19],
        [0.012, -0.03],
        [0.0135, -0.025],
        [0.0135, -0.015],
        [0.012, -0.01],
        [0.0125, 0.18],
        [0.0145, 0.19],
        [0.0145, 0.205],
        [0.0135, 0.21],
        [0.0125, 0.245],
        [0.0, 0.245],
    ]
    pieces = [
        {"lathe": {"profile": profile}, "slot": "boxwood"},
        # The beak: a flattened taper to the lips.
        {
            "loft": {
                "sections": [[0.24, 0.0115, 0.0125], [0.27, 0.0075, 0.011], [0.285, 0.0045, 0.008]],
                "power": 2.5,
            },
            "slot": "boxwood",
        },
        {"box": {"size": [0.009, 0.004, 0.008]}, "at": [0, -0.0115, 0.225], "slot": "hole"},
    ]
    holes = [0.14, 0.115, 0.09, 0.05, 0.025, 0.0, -0.035]
    for z in holes:
        pieces.append(rod([0, -0.0108, z], [0, -0.0123, z], 0.0034, "hole"))
    pieces.append(rod([0, 0.0108, 0.165], [0, 0.0123, 0.165], 0.0034, "hole"))
    band = "inlay" if tier == 2 else "cord"
    for z in (-0.02, 0.2):
        pieces.append(
            {"torus": {"centre": [0, 0, z], "radius": 0.0138, "thickness": 0.003, "axis": "z"}, "slot": band}
        )
    if tier == 2:
        pieces.append(
            {
                "torus": {"centre": [0, 0, -0.24], "radius": 0.0165, "thickness": 0.0028, "axis": "z"},
                "slot": "brass",
            }
        )
    # Played pointing down and forward, 55 degrees below level; the holes face up and out.
    s, c = math.sin(math.radians(55)), math.cos(math.radians(55))
    marks = {
        "grip": {"at": [0, 0, 0.0]},
        "grip2": {"at": [0, 0, 0.11]},
        "mouth": {"at": [0, 0, 0.285], "along": [0, -c, s], "edge": [0, -s, -c]},
        "sheath": {"at": [0, 0, 0.0]},
    }
    return pieces, marks


def drum(tier: int) -> tuple[list, dict]:
    """A tabor, 0.3 m across: a painted shell, calfskin heads in wooden hoops laced with a
    zigzag cord, a leather carrying loop, and a felt-headed beater (its own node)."""
    r, half = 0.15, 0.066
    pieces = [
        rod([0, -half, 0], [0, half, 0], r, "shell"),
        rod([0, -half - 0.003, 0], [0, -half + 0.001, 0], r - 0.004, "hide"),
        rod([0, half - 0.001, 0], [0, half + 0.003, 0], r - 0.004, "hide"),
        {
            "torus": {"centre": [0, -half - 0.001, 0], "radius": r + 0.002, "thickness": 0.013, "axis": "y"},
            "slot": "wood",
        },
        {
            "torus": {"centre": [0, half + 0.001, 0], "radius": r + 0.002, "thickness": 0.013, "axis": "y"},
            "slot": "wood",
        },
        {
            "torus": {"centre": [0, 0, r + 0.022], "radius": 0.032, "thickness": 0.009, "axis": "x"},
            "slot": "grip",
            "scale": [1, 1.0, 1.0],
        },
    ]
    n = 14
    ring_r = r + 0.008
    for k in range(n):
        a0, a1 = math.tau * k / n, math.tau * (k + 0.5) / n
        p0 = [ring_r * math.cos(a0), -half + 0.004, ring_r * math.sin(a0)]
        p1 = [ring_r * math.cos(a1), half - 0.004, ring_r * math.sin(a1)]
        a2 = math.tau * (k + 1) / n
        p2 = [ring_r * math.cos(a2), -half + 0.004, ring_r * math.sin(a2)]
        pieces += [rod(p0, p1, 0.0024, "cord"), rod(p1, p2, 0.0024, "cord")]
    if tier == 2:
        # Brass tacks round the shell's middle.
        tack = {
            "sphere": {"centre": [r + 0.001, 0, 0], "radius": 0.005},
            "slot": "brass",
            "repeat": {"around": 14, "start": 0},
        }
        pieces.append({"group": [tack], "rotate": [90, 0, 0]})
    # The beater, at rest in front of the drum, handle down.
    bx, by = 0.2, -0.14
    pieces += [
        rod([bx, by, -0.14], [bx, by, 0.13], 0.0065, "beater_stick", rb=0.005),
        {"sphere": {"centre": [bx, by, 0.145], "radius": 0.02}, "slot": "beater_head"},
        {
            "torus": {"centre": [bx, by, -0.12], "radius": 0.0075, "thickness": 0.003, "axis": "z"},
            "slot": "beater_stick",
        },
    ]
    marks = {
        "grip": {"at": [bx, by, -0.08], "edge": [0, 1, 0], "measure": False, "thickness": 0.013},
        "grip2": {"at": [0, 0, r + 0.054], "along": [1, 0, 0], "measure": False, "thickness": 0.02},
        "sheath": {"at": [0, half + 0.004, 0]},
    }
    return pieces, marks


def brass_horn(tier: int) -> tuple[list, dict]:
    """A natural horn, 0.5 m: one conical brass tube rising to a flared bell, a mouthpiece,
    bands and a carrying cord. Played level from the lips, the bell curving up."""
    sections = []
    length = 0.42
    for i in range(15):
        t = i / 14
        z = length * t
        rr = 0.0075 + 0.018 * t**1.6
        if t > 0.82:
            rr += 0.04 * ((t - 0.82) / 0.18) ** 2.2
        y = 0.1 * t * t
        sections.append([z, rr, rr, -y])
    bell_y = -sections[-1][3]
    bell_r = sections[-1][1]
    pieces = [
        {"loft": {"sections": sections}, "slot": "brass"},
        rod([0, -bell_y, length - 0.003], [0, -bell_y, length + 0.0005], bell_r - 0.005, "hole"),
        {
            "torus": {
                "centre": [0, -bell_y, length],
                "radius": bell_r - 0.001,
                "thickness": 0.005,
                "axis": "z",
            },
            "slot": "brass",
        },
        {
            "lathe": {
                "profile": [
                    [0.0, -0.04],
                    [0.0055, -0.04],
                    [0.0045, -0.025],
                    [0.0075, -0.008],
                    [0.009, -0.004],
                    [0.0085, 0.002],
                    [0.0, 0.002],
                ]
            },
            "slot": "brass",
        },
    ]
    for t in (0.3, 0.68):
        z = length * t
        rr = 0.0075 + 0.018 * t**1.6
        pieces.append(
            {
                "torus": {
                    "centre": [0, -0.1 * t * t, z],
                    "radius": rr + 0.0005,
                    "thickness": 0.004,
                    "axis": "z",
                },
                "slot": "inlay" if tier == 2 else "brass",
            }
        )
    # The cord hangs below, from band to band.
    a = [0, -0.1 * 0.09 + 0.012, length * 0.3]
    b = [0, -0.1 * 0.46 + 0.022, length * 0.68]
    mid = [0, 0.09, (a[2] + b[2]) / 2]
    pieces.append(
        {
            "tube": {
                "path": [a, [0, 0.06, a[2] + 0.03], mid, [0, 0.07, b[2] - 0.03], b],
                "radius": 0.0035,
                "smooth": True,
            },
            "slot": "grip",
        }
    )
    # Played from the lips, tilted 10 degrees up: the player's up is +Y here, turned by the tilt.
    s, c = math.sin(math.radians(10)), math.cos(math.radians(10))
    gz = length * 0.5
    marks = {
        "grip": {"at": [0, -0.1 * 0.25, gz], "edge": [0, -1, 0]},
        "mouth": {"at": [0, 0, -0.04], "along": [0, -c, s], "edge": [0, s, c]},
        "sheath": {"at": [0, 0.06, gz]},
        "tip": {"at": [0, -bell_y, length]},
    }
    return pieces, marks


def lyre(tier: int) -> tuple[list, dict]:
    """A lyre, 0.55 m: a sound box, two curved arms, a yoke with tuning pegs, seven strings."""
    box = [[-0.25, 0.03, 0.11], [-0.24, 0.036, 0.13], [-0.1, 0.036, 0.13], [-0.08, 0.03, 0.115]]
    pieces = [
        {"loft": {"sections": box, "power": 6}, "slot": "bowl"},
        {"box": {"size": [0.23, 0.004, 0.14]}, "at": [0, -0.036, -0.165], "slot": "spruce"},
        rod([0, -0.037, -0.125], [0, -0.0395, -0.125], 0.026, "hole"),
        {
            "torus": {"centre": [0, -0.038, -0.125], "radius": 0.029, "thickness": 0.004, "axis": "y"},
            "slot": "inlay" if tier == 2 else "ebony",
        },
        {
            "tube": {
                "path": [
                    [0.1, 0, -0.1],
                    [0.128, 0, 0.0],
                    [0.124, 0, 0.12],
                    [0.134, 0, 0.22],
                    [0.158, 0, 0.27],
                ],
                "radius": 0.014,
                "smooth": True,
            },
            "slot": "wood",
            "mirror": "x",
        },
        rod([-0.17, 0, 0.245], [0.17, 0, 0.245], 0.012, "ebony"),
        {"box": {"size": [0.09, 0.008, 0.02]}, "at": [0, -0.04, -0.22], "slot": "ebony"},
        {
            "box": {"size": [0.1, 0.01, 0.006]},
            "at": [0, -0.041, -0.18],
            "slot": "ebony" if tier == 1 else "inlay",
        },
    ]
    for i in range(7):
        t = (i - 3) / 3
        xb, xt = t * 0.036, t * 0.075
        pieces.append(string_line([[xb, -0.042, -0.215], [xb, -0.0465, -0.18], [xt, -0.012, 0.245]]))
        pieces.append(rod([xt, 0.008, 0.245], [xt, 0.03, 0.245], 0.0045, "ebony"))
    if tier == 2:
        pieces.append(
            {"sphere": {"centre": [0.155, 0, 0.27], "radius": 0.017}, "slot": "brass", "mirror": "x"}
        )
    marks = {
        "grip": {"at": [0, -0.07, 0.02], "edge": [0, 1, 0], "measure": False, "thickness": 0.02},
        "grip2": {"at": [-0.122, 0, 0.12]},
        "sheath": {"at": [0, 0.036, -0.16]},
    }
    return pieces, marks


FIDDLE_KEYS = [
    [-0.355, 0.012, 0.03],
    [-0.35, 0.018, 0.07],
    [-0.335, 0.021, 0.092],
    [-0.31, 0.022, 0.1025],
    [-0.27, 0.022, 0.098],
    [-0.235, 0.022, 0.075],
    [-0.2, 0.022, 0.056],
    [-0.165, 0.022, 0.058],
    [-0.13, 0.022, 0.075],
    [-0.085, 0.022, 0.084],
    [-0.05, 0.022, 0.078],
    [-0.02, 0.019, 0.055],
    [0.0, 0.012, 0.02],
]
FIDDLE_BODY = smooth(FIDDLE_KEYS)


def fiddle(tier: int) -> tuple[list, dict]:
    """A fiddle, 0.6 m, and its bow (its own node): a varnished body with f-holes, an ebony
    fingerboard, a scroll, four strings over a bridge."""
    nut = 0.13
    pieces = [
        {"loft": {"sections": FIDDLE_BODY, "power": 4}, "slot": "varnish"},
        {
            "loft": {
                "sections": [[-0.01, 0.017, 0.016, -0.004], [nut, 0.016, 0.012, -0.004]],
                "flat": "front",
            },
            "slot": "varnish",
        },
        {
            "loft": {"sections": [[-0.13, 0.003, 0.021, -0.025], [nut, 0.003, 0.012, -0.024]], "power": 8},
            "slot": "ebony",
        },
        {"box": {"size": [0.024, 0.022, 0.07]}, "at": [0, -0.006, 0.165], "slot": "varnish"},
        {
            "torus": {"centre": [0, -0.006, 0.205], "radius": 0.011, "thickness": 0.013, "axis": "x"},
            "slot": "varnish",
        },
        {
            "group": [
                rod([-0.026, 0, 0], [0.026, 0, 0], 0.0032, "ebony"),
                rod([0.022, 0, 0], [0.032, 0, 0], 0.0075, "ebony"),
            ],
            "at": [0, -0.006, 0.145],
            "repeat": {"count": 4, "step": [0, 0, 0.014]},
        },
        {
            "box": {"size": [0.004, 0.005, 0.06]},
            "at": [0.036, -0.0205, -0.195],
            "rotate": [0, 8, 0],
            "slot": "hole",
        },
        {
            "box": {"size": [0.004, 0.005, 0.06]},
            "at": [-0.036, -0.0205, -0.195],
            "rotate": [0, -8, 0],
            "slot": "hole",
        },
        {"box": {"size": [0.04, 0.014, 0.003]}, "at": [0, -0.028, -0.2], "slot": "spruce"},
        {
            "loft": {
                "sections": [
                    [-0.35, 0.003, 0.012, -0.024],
                    [-0.3, 0.004, 0.02, -0.025],
                    [-0.25, 0.003, 0.018, -0.026],
                ],
                "power": 4,
            },
            "slot": "ebony",
        },
        {"box": {"size": [0.026, 0.006, 0.005]}, "at": [0, -0.026, nut], "slot": "inlay"},
    ]
    for i in range(4):
        t = (i - 1.5) / 1.5
        pieces.append(
            string_line(
                [[t * 0.011, -0.028, -0.26], [t * 0.017, -0.0352, -0.2], [t * 0.008, -0.0285, nut]], r=0.0005
            )
        )
    if tier == 2:
        pieces.append({"box": {"size": [0.03, 0.002, 0.018]}, "at": [0, -0.0225, -0.34], "slot": "inlay"})
    # The bow, at rest in front of the fiddle: stick above, hair below, a frog at the foot.
    bx, by = 0.16, -0.08
    pieces += [
        {
            "tube": {
                "path": [[bx, by, -0.35], [bx, by - 0.006, 0.0], [bx, by, 0.36]],
                "radius": 0.004,
                "smooth": True,
            },
            "slot": "bow_stick",
        },
        {"box": {"size": [0.006, 0.0012, 0.66]}, "at": [bx, by + 0.014, 0.0], "slot": "bow_hair"},
        {"box": {"size": [0.012, 0.022, 0.035]}, "at": [bx, by + 0.008, -0.33], "slot": "bow_stick"},
        {"box": {"size": [0.008, 0.02, 0.015]}, "at": [bx, by + 0.008, 0.355], "slot": "bow_stick"},
    ]
    # Held under the jaw, the scroll to the player's left and a little forward, the top up.
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    marks = {
        "grip": {"at": [bx, by + 0.004, -0.29], "edge": [0, 1, 0], "measure": False, "thickness": 0.012},
        "grip2": {"at": [0, 0, 0.09]},
        "chin": {"at": [-0.04, -0.03, -0.33], "along": [0, -1, 0], "edge": [c, 0, s]},
        "sheath": {"at": [0, 0.022, -0.18]},
    }
    return pieces, marks


INSTRUMENTS = {
    "lute": lute,
    "wind_flute": wind_flute,
    "drum": drum,
    "brass_horn": brass_horn,
    "lyre": lyre,
    "fiddle": fiddle,
}
SEPARATE = {
    "drum": [{"node": "beater", "slots": ["beater_stick", "beater_head"]}],
    "fiddle": [{"node": "bow", "slots": ["bow_stick", "bow_hair"]}],
}


def spec(kind: str, tier: int) -> dict:
    pieces, marks = INSTRUMENTS[kind](tier)
    slots = kit._slots(pieces)
    params: dict = {"pieces": pieces, "marks": marks, "bevel": 0.0006, "settle": False, "detail": 1.5}
    if kind in SEPARATE:
        params["separate"] = SEPARATE[kind]
    return {
        "spec_version": 1,
        "id": f"instrument_{kind}_t{tier}",
        "generator": "prop.assembly",
        "params": params,
        "materials": {slot: MATS[slot](tier) for slot in slots},
        "textures": {"texels_per_metre": 2048, "max_size": 2048},
        "qa": {
            "max_triangles": 24000,
            "require_uvs": True,
            "require_manifold": True,
            "require_origin_at_base": False,
            "max_dimension_m": 1.0,
        },
    }


def main() -> None:
    kinds = sys.argv[1:] or list(INSTRUMENTS)
    for kind in kinds:
        for tier in (1, 2):
            s = spec(kind, tier)
            path = ROOT / "assets/specs" / f"{s['id']}.json"
            path.write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
            print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
