"""The Unmoored Core (the boss of Solvane's Sheared Spire), written out as a rigged prop.assembly spec.

    python tools/props/spire.py    # writes creature_unmoored_core

A cluster of six-sided crystals inside two broken bronze rings that turn round it, blocks of the
tower's marble still bolted to them. Metres, Z up, front -Y; the heart hangs HEART m over the ground.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEART = 2.6

CRYSTAL = {
    "base_color": [0.42, 0.26, 0.86, 1.0],
    "roughness": 0.12,
    "metallic": 0.1,
    "pattern": {
        "layers": [
            {"mottle": {"color": [0.78, 0.7, 1.0], "scale": 1.6, "stretch": [1, 1, 3.0], "coverage": 0.42,
                        "contrast": 2.2, "amount": 0.7, "roughness": 0.1, "seed": 5}},
            {"mottle": {"color": [0.16, 0.07, 0.4], "scale": 3.4, "stretch": [1, 1, 2.4], "coverage": 0.3,
                        "contrast": 2.6, "amount": 0.7, "roughness": 0.2, "seed": 9}},
            {"cells": {"size": 0.3, "width": 0.014, "color": [0.95, 0.9, 1.0], "fill": 0.1, "amount": 0.9,
                       "roughness": 0.05, "relief": -0.002, "seed": 11}},
            {"edges": {"color": [0.97, 0.95, 1.0], "radius": 0.03, "breakup": 0.25, "amount": 0.85, "roughness": 0.05}},
        ]
    },
}
MARBLE = {
    "base_color": [0.6, 0.58, 0.55, 1.0],
    "roughness": 0.6,
    "metallic": 0.0,
    "pattern": {
        "layers": [
            {"mottle": {"color": [0.4, 0.38, 0.38], "scale": 3.0, "coverage": 0.36, "contrast": 1.6, "amount": 0.6, "seed": 2}},
            {"cells": {"size": 0.34, "width": 0.01, "color": [0.24, 0.2, 0.26], "fill": 0.12, "amount": 0.75,
                       "relief": -0.003, "seed": 6}},
            {"mottle": {"color": [0.2, 0.17, 0.15], "scale": 14.0, "coverage": 0.2, "contrast": 3.0, "amount": 0.6,
                        "roughness": 0.9, "relief": -0.004, "seed": 13}},
            {"edges": {"color": [0.8, 0.78, 0.74], "radius": 0.02, "breakup": 0.5, "amount": 0.7}},
        ]
    },
}
RING_BRONZE = {
    "base_color": [0.2, 0.12, 0.055, 1.0],
    "roughness": 0.45,
    "metallic": 0.85,
    "pattern": {
        "layers": [
            {"mottle": {"color": [0.09, 0.055, 0.035], "scale": 5.0, "coverage": 0.45, "contrast": 2.4, "amount": 0.8,
                        "roughness": 0.7, "relief": -0.001, "seed": 4}},
            {"mottle": {"color": [0.13, 0.25, 0.2], "scale": 12.0, "coverage": 0.16, "contrast": 3.4, "amount": 0.7,
                        "roughness": 0.9, "relief": 0.001, "seed": 8}},
            {"edges": {"color": [0.55, 0.38, 0.18], "radius": 0.02, "breakup": 0.45, "amount": 0.75, "roughness": 0.3}},
        ]
    },
}


def spar(length: float, radius: float, at: list, rotate: list, sharp: float = 0.45) -> dict:
    """A six-sided crystal pointed at both ends, its thickest part a little over its middle."""
    half = length / 2
    profile = [[0.004, -half], [radius * 0.62, -half * (1 - sharp)], [radius, half * 0.1],
               [radius * 0.86, half * (1 - sharp)], [0.004, half]]
    return {"lathe": {"profile": profile}, "segments": 6, "slot": "crystal", "bone": "heart",
            "rotate": rotate, "at": [at[0], at[1], round(at[2] + HEART, 3)]}


def crystals() -> list:
    out = [spar(2.5, 0.5, [0, 0, 0], [0, 0, 12])]
    # A crown of lesser spars leaning out, no two alike.
    for k, (length, radius, lean, z) in enumerate(((1.6, 0.33, 24, 0.12), (1.3, 0.28, -30, -0.16), (1.7, 0.31, 19, -0.1),
                                                   (1.2, 0.25, 38, 0.2), (1.5, 0.32, -21, 0.05), (1.05, 0.22, 44, -0.24))):
        turn = 60 * k + 17
        a = math.radians(turn)
        out.append(spar(length, radius, [round(0.3 * math.sin(a), 3), round(-0.3 * math.cos(a), 3), z], [lean, 0, turn]))
    return out


def ring(radius: float, bone: str, gap: list, tilt: list, clamps: list) -> list:
    """A flat hoop with a raised rim each side, broken open at `gap` degrees, marble clamped to it."""
    section = [[0, -0.15], [0.12, -0.15], [0.12, -0.115], [0.085, -0.1], [0.085, 0.1], [0.12, 0.115], [0.12, 0.15], [0, 0.15]]
    wedge = [[0, 0]]
    for k in range(4):
        a = math.radians(gap[0] + (gap[1] - gap[0]) * k / 3)
        r = radius * (1.5 + 0.12 * (-1) ** k)
        wedge.append([round(r * math.cos(a), 3), round(r * math.sin(a), 3)])
    hoop = {"boolean": {"op": "cut",
                        "base": {"torus": {"centre": [0, 0, 0], "radius": radius, "section": section, "axis": "z"},
                                 "segments": 56},
                        "tools": {"extrude": {"outline": wedge, "height": 1.0}, "at": [0, 0, -0.5]}},
            "slot": "bronze"}
    parts = [hoop]
    # Studs with star marks between the clamps.
    for k in range(18):
        deg = gap[1] + 10 + (340 - (gap[1] - gap[0])) * k / 17
        if min(abs((deg - c + 180) % 360 - 180) for c in clamps) < 13:
            continue
        a = math.radians(deg)
        out = [round(math.cos(a), 4), round(math.sin(a), 4)]
        parts.append({"cylinder": {"a": [out[0] * (radius + 0.06), out[1] * (radius + 0.06), 0],
                                   "b": [out[0] * (radius + 0.115), out[1] * (radius + 0.115), 0],
                                   "radius": 0.045, "radius_b": 0.028}, "slot": "bronze", "segments": 8})
    for k, deg in enumerate(clamps):
        a = math.radians(deg)
        block = {"group": [
            {"box": {"size": [0.34, 0.52 + 0.1 * (k % 2), 0.46]}, "at": [0.03, 0, 0], "slot": "marble", "bevel": True},
            {"box": {"size": [0.12, 0.62 + 0.1 * (k % 2), 0.56]}, "at": [0.24, 0, 0], "slot": "marble", "bevel": True},
            *[{"cylinder": {"a": [0.29, y, 0], "b": [0.36, y, 0], "radius": 0.055}, "slot": "bronze", "segments": 6}
              for y in (-0.15, 0.15)],
        ], "rotate": [0, 0, deg], "at": [round(radius * math.cos(a), 3), round(radius * math.sin(a), 3), 0]}
        parts.append(block)
    return [{"group": parts, "bone": bone, "rotate": tilt, "at": [0, 0, HEART]}]


def spec() -> dict:
    lunge = {"keys": {"ease": "smooth", "at": [
        {"t": 0.0}, {"t": 0.38, "turns": {"heart": {"pitch": -10}}, "move": [0, 0.15, 0.45]},
        {"t": 0.54, "turns": {"heart": {"pitch": 16}}, "move": [0, -0.35, -0.35]}, {"t": 1.0}]}}
    fall = {"keys": {"ease": "smooth", "at": [
        {"t": 0.0}, {"t": 0.3, "move": [0, 0, 0.35]},
        {"t": 0.75, "turns": {"heart": {"pitch": 58, "roll": 20}}, "move": [0, 0, -0.6]},
        {"t": 1.0, "turns": {"heart": {"pitch": 62, "roll": 22}}, "move": [0, 0, -0.65]}]}}

    def clip(seconds: float, bob: float, inner: int, outer: int, pitch: float = 0.0) -> dict:
        motions = [{"move": {"z": bob, "wave": "sine", "cycles": 1}}, {"spin": {"bone": "ring_in", "turns": inner}},
                   {"spin": {"bone": "ring_out", "turns": outer}}]
        motions.append({"turn": {"bone": "heart", "pitch": pitch, "wave": "constant"}} if pitch
                       else {"turn": {"bone": "heart", "roll": 3, "cycles": 1}})
        return {"seconds": seconds, "motions": motions}

    return {
        "spec_version": 1,
        "id": "creature_unmoored_core",
        "generator": "prop.assembly",
        "params": {
            "pieces": [*crystals(), *ring(1.36, "ring_in", [18, 47], [78, 0, 20], [110, 205, 318]),
                       *ring(1.72, "ring_out", [200, 236], [24, 14, 0], [20, 128])],
            "settle": False,
            "rig": {
                "bones": {
                    "root": {"head": [0, 0, 0], "tail": [0, 0, 0.3]},
                    "heart": {"parent": "root", "head": [0, 0, 0.3], "tail": [0, 0, HEART]},
                    "ring_in": {"parent": "heart", "head": [0, 0, HEART], "tail": [0, 0, HEART + 0.4]},
                    "ring_out": {"parent": "heart", "head": [0, 0, HEART], "tail": [0.1, 0.12, HEART + 0.4]},
                },
                "clips": {
                    "Idle": clip(8.0, 0.12, 1, -1),
                    "Walk": clip(4.0, 0.1, 1, -1, 5.0),
                    "Run": clip(2.0, 0.08, 1, -1, 12.0),
                    "Attack": {"seconds": 1.8, "loop": False, "motions": [
                        lunge, {"spin": {"bone": "ring_in", "turns": 2}}, {"spin": {"bone": "ring_out", "turns": -2}}]},
                    "Death": {"seconds": 3.2, "loop": False, "motions": [
                        fall, {"spin": {"bone": "ring_in", "turns": 1}}]},
                },
            },
        },
        "materials": {"crystal": CRYSTAL, "bronze": RING_BRONZE, "marble": MARBLE},
        "qa": {"max_triangles": 14000, "require_uvs": True, "require_manifold": True, "require_origin_at_base": False,
               "max_dimension_m": 5.0},
    }


if __name__ == "__main__":
    s = spec()
    (ROOT / "assets/specs" / f"{s['id']}.json").write_text(json.dumps(s) + "\n", encoding="utf-8")
