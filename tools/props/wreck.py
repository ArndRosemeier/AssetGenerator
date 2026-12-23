"""The hard-edged props of the Silver Sovereign (Solvane's wreck), written out as prop.assembly specs.

    python tools/props/wreck.py    # writes prop_ship_cannon, prop_ship_cannon_fallen, prop_silver_bars

The ship's organic props (figurehead, lantern, star clam, siren's nest) are picture-to-model
sources under assets/sources. Metres, Z up, front -Y, feet at the origin.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MATS = json.loads((Path(__file__).with_name("dungeon_materials.json")).read_text(encoding="utf-8"))

SILVER = {
    "base_color": [0.5, 0.5, 0.49, 1.0],
    "roughness": 0.42,
    "metallic": 0.85,
    "pattern": {
        "layers": [
            {"mottle": {"color": [0.12, 0.12, 0.13], "scale": 9.0, "coverage": 0.45, "contrast": 2.4, "seed": 3,
                        "amount": 0.85, "roughness": 0.75, "relief": -0.0008}},
            {"mottle": {"color": [0.2, 0.33, 0.27], "scale": 21.0, "coverage": 0.2, "contrast": 3.0, "seed": 8,
                        "amount": 0.6, "roughness": 0.9, "relief": 0.0006}},
            {"edges": {"color": [0.8, 0.8, 0.77], "radius": 0.01, "breakup": 0.45, "amount": 0.7, "roughness": 0.3}},
        ]
    },
}
SEA_BRONZE = {
    "base_color": [0.2, 0.13, 0.06, 1.0],
    "roughness": 0.5,
    "metallic": 0.8,
    "pattern": {
        "layers": [
            {"mottle": {"color": [0.12, 0.3, 0.23], "scale": 6.0, "coverage": 0.42, "contrast": 2.6, "seed": 4,
                        "amount": 0.8, "roughness": 0.92, "relief": 0.001}},
            {"mottle": {"color": [0.5, 0.49, 0.42], "scale": 26.0, "coverage": 0.12, "contrast": 4.0, "seed": 11,
                        "amount": 0.8, "roughness": 0.95, "relief": 0.0025}},
            {"edges": {"color": [0.5, 0.36, 0.17], "radius": 0.012, "breakup": 0.5, "amount": 0.55, "roughness": 0.4}},
        ]
    },
}
MATERIALS = {"oak": MATS["oak"], "iron": MATS["iron"], "bronze": SEA_BRONZE, "silver": SILVER}

#: The gun: radius against the way from the cascabel to the muzzle.
GUN = [
    [0.004, 0.0], [0.055, 0.02], [0.07, 0.07], [0.045, 0.12], [0.06, 0.15], [0.19, 0.18], [0.215, 0.2],
    [0.215, 0.26], [0.195, 0.28], [0.188, 0.72], [0.205, 0.74], [0.205, 0.8], [0.18, 0.82], [0.168, 1.24],
    [0.182, 1.26], [0.182, 1.31], [0.158, 1.33], [0.122, 2.16], [0.14, 2.18], [0.14, 2.22], [0.128, 2.25],
    [0.165, 2.4], [0.158, 2.44], [0.085, 2.44], [0.075, 2.2], [0.004, 2.19],
]


def gun(at: list, rotate: list) -> dict:
    """The barrel on its own axis with trunnions and two dolphins (its lifting handles)."""
    dolphins = [
        {
            "tube": {"path": [[x, 0.15, 1.02], [x, 0.25, 1.06], [x, 0.25, 1.18], [x, 0.14, 1.22]], "radius": 0.02},
            "slot": "bronze",
        }
        for x in (-0.07, 0.07)
    ]
    return {
        "group": [
            {"lathe": {"profile": GUN}, "slot": "bronze", "segments": 28},
            {"cylinder": {"a": [-0.31, 0, 1.08], "b": [0.31, 0, 1.08], "radius": 0.06}, "slot": "bronze"},
            *dolphins,
        ],
        "rotate": rotate,
        "at": at,
    }


def carriage() -> list:
    """A naval truck carriage: stepped cheeks, axles, four wooden wheels, a quoin, breeching ring bolts."""
    cheek = [[-0.72, 0.2], [0.62, 0.2], [0.62, 0.62], [0.3, 0.62], [0.3, 0.55], [0.0, 0.55], [0.0, 0.46],
             [-0.3, 0.46], [-0.3, 0.37], [-0.72, 0.37]]
    out: list = []
    for x in (-0.31, 0.21):
        out.append({"extrude": {"outline": cheek, "height": 0.1, "bevel": 0.008}, "rotate": [90, 0, 90],
                    "at": [x, 0, 0], "slot": "oak"})
        out.append({"box": {"size": [0.112, 0.2, 0.018]}, "at": [x + 0.05, 0.46, 0.626], "slot": "iron"})
    for y, r in ((0.42, 0.19), (-0.5, 0.16)):
        out.append({"box": {"size": [0.8, 0.13, 0.13]}, "at": [0, y, r], "slot": "oak"})
        for x in (-0.46, 0.46):
            out.append({"cylinder": {"a": [x - 0.055, y, r], "b": [x + 0.055, y, r], "radius": r}, "slot": "oak",
                        "segments": 20, "bevel": True})
            out.append({"cylinder": {"a": [x - 0.075, y, r], "b": [x + 0.075, y, r], "radius": 0.045},
                        "slot": "iron"})
    out.append({"box": {"size": [0.42, 0.7, 0.07]}, "at": [0, -0.22, 0.3], "slot": "oak"})
    out.append({"box": {"size": [0.2, 0.34, 0.11]}, "at": [0, -0.5, 0.385], "slot": "oak"})
    for x in (-0.33, 0.33):
        out.append({"cylinder": {"a": [x * 0.7, -0.3, 0.38], "b": [x * 1.05, -0.3, 0.38], "radius": 0.02},
                    "slot": "iron"})
        out.append({"torus": {"centre": [x, -0.3, 0.33], "radius": 0.055, "thickness": 0.013, "axis": "x"},
                    "slot": "iron"})
    return out


def flip(pieces: list) -> dict:
    """Built muzzle to +Y: turn it to face the front."""
    return {"group": pieces, "rotate": [0, 0, 180]}


def cannon() -> list:
    # Muzzle to +Y, trunnions in the front step of the cheeks, a touch of elevation.
    return [flip([*carriage(), gun([0, -0.62, 0.62], [-87, 0, 0])])]


def fallen() -> list:
    """A gun that has broken loose: the barrel on the deck, one wheel and a cheek beside it."""
    return [
        gun([0, 1.2, 0.2185], [91.3, 0, 0]),
        {"cylinder": {"a": [0.62, 0.25, 0], "b": [0.62, 0.25, 0.11], "radius": 0.19}, "slot": "oak",
         "segments": 20, "bevel": True},
        {"box": {"size": [0.42, 1.1, 0.1]}, "at": [-0.6812, 0.1, 0.05], "rotate": [0, 0, 17], "slot": "oak", "bevel": False},
    ]


def silver_bars() -> list:
    """A slid stack of silver bars, each cast in a mould: wider at the foot than on top."""
    rng = random.Random(602)
    section = [[-0.08, 0], [0.08, 0], [0.056, 0.095], [-0.056, 0.095]]
    bar = {"group": [{"extrude": {"outline": section, "height": 0.4}, "rotate": [90, 0, 0], "at": [0, 0.2, 0],
                      "slot": "silver"}]}
    out: list = []
    for layer, (rows, cols) in enumerate(((4, 3), (3, 3), (3, 2), (2, 1))):
        for r in range(rows):
            for c in range(cols):
                if layer and rng.random() < 0.2:
                    continue
                turn = 0 if layer % 2 else 90
                u, v = (c - (cols - 1) / 2) * 0.43, (r - (rows - 1) / 2) * 0.185
                x, y = (u, v) if turn else (v, u)
                out.append({**bar, "rotate": [0, 0, round(turn + rng.uniform(-5, 5), 1)],
                            "at": [round(x + rng.uniform(-0.012, 0.012), 3), round(y + rng.uniform(-0.01, 0.01), 3),
                                   round(layer * 0.0945 + r * 0.0004 + c * 0.0002, 4)]})
    for x, y, a in ((0.86, 0.2, 35), (0.8, -0.34, -20), (-0.98, -0.3, 64), (-0.2, 0.68, 12), (0.3, -0.72, 78)):
        out.append({**bar, "rotate": [0, 0, a], "at": [x, y, 0]})
    return out


def write(name: str, pieces: list, triangles: int, size: float) -> None:
    text = json.dumps(pieces)
    spec = {
        "spec_version": 1,
        "id": name,
        "generator": "prop.assembly",
        "params": {"pieces": pieces, "bevel": 0.004},
        "materials": {k: v for k, v in MATERIALS.items() if f'"slot": "{k}"' in text},
        "textures": {"max_size": 512},
        "qa": {"max_triangles": triangles, "require_uvs": True, "require_manifold": True, "require_origin_at_base": True,
               "max_dimension_m": size},
    }
    (ROOT / "assets/specs" / f"{name}.json").write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    write("prop_ship_cannon", cannon(), 9000, 3.2)
    write("prop_ship_cannon_fallen", fallen(), 7000, 3.2)
    write("prop_silver_bars", silver_bars(), 6000, 2.4)
