"""Writes the memory palace's entrance-hall console set: a riveted brass and copper
desk in the manner of a Jules Verne control room, its moving parts (a name drum, a
crank, a pull lever) as separate props so a game can turn them, and the emblems
that mark the doors of the palace's wings (a filing cabinet, a desk calendar).

    python tools/props/console.py      # writes assets/specs/prop_console_*.json, prop_emblem_*.json

Coordinates: metres, Z up, front -Y. Moving parts have their origin on their axle or pivot.
"""

from __future__ import annotations

import json
from pathlib import Path

SPECS = Path(__file__).resolve().parents[2] / "assets" / "specs"

BRASS = {"base_color": [0.6, 0.42, 0.17, 1], "roughness": 0.34, "metallic": 1.0,
         "pattern": {"layers": [
             {"mottle": {"color": [0.46, 0.31, 0.12], "scale": 60, "coverage": 0.28, "contrast": 1.3, "roughness": 0.48}},
             {"mottle": {"color": [0.3, 0.36, 0.24], "scale": 45, "coverage": 0.015, "contrast": 3, "roughness": 0.8, "seed": 5}},
             {"cavities": {"color": [0.1, 0.07, 0.035], "radius": 0.015, "roughness": 0.75}},
             {"edges": {"color": [0.86, 0.67, 0.38], "radius": 0.004, "breakup": 0.55, "amount": 0.85, "roughness": 0.18}}]}}
COPPER = {"base_color": [0.55, 0.26, 0.15, 1], "roughness": 0.42, "metallic": 1.0,
          "pattern": {"layers": [
              {"mottle": {"color": [0.32, 0.14, 0.08], "scale": 9, "coverage": 0.45, "contrast": 1.8, "roughness": 0.55}},
              {"mottle": {"color": [0.24, 0.42, 0.34], "scale": 22, "stretch": [1, 1, 5], "coverage": 0.06, "contrast": 2.4, "roughness": 0.85, "seed": 3}},
              {"cavities": {"color": [0.08, 0.05, 0.03], "radius": 0.015, "roughness": 0.8}},
              {"edges": {"color": [0.78, 0.45, 0.28], "radius": 0.005, "breakup": 0.6, "amount": 0.7, "roughness": 0.25}}]}}
IRON = {"base_color": [0.09, 0.085, 0.08, 1], "roughness": 0.55, "metallic": 0.8,
        "pattern": {"layers": [
            {"mottle": {"color": [0.2, 0.1, 0.05], "scale": 12, "coverage": 0.2, "contrast": 2, "roughness": 0.85}},
            {"edges": {"color": [0.32, 0.31, 0.3], "radius": 0.004, "breakup": 0.6, "amount": 0.7, "roughness": 0.3}}]}}
EBONY = {"base_color": [0.035, 0.022, 0.016, 1], "roughness": 0.3, "metallic": 0.0,
         "pattern": {"layers": [
             {"grain": {"spacing": 0.004, "axis": "x", "warp": 1.5, "color": [0.08, 0.05, 0.035], "amount": 0.6}},
             {"edges": {"color": [0.14, 0.1, 0.07], "radius": 0.003, "breakup": 0.5, "amount": 0.5}}]}}
WALNUT = {"base_color": [0.2, 0.11, 0.06, 1], "roughness": 0.5, "metallic": 0.0,
          "pattern": {"layers": [
              {"grain": {"spacing": 0.006, "axis": "x", "warp": 2, "color": [0.11, 0.06, 0.03], "amount": 0.7}},
              {"cavities": {"color": [0.05, 0.03, 0.015], "radius": 0.012}},
              {"edges": {"color": [0.34, 0.22, 0.13], "radius": 0.004, "breakup": 0.5, "amount": 0.6}}]}}
PAPER = {"base_color": [0.86, 0.8, 0.66, 1], "roughness": 0.85, "metallic": 0.0,
         "pattern": {"layers": [
             {"grain": {"spacing": 0.0025, "axis": "z", "sharpness": 3, "color": [0.6, 0.54, 0.42], "amount": 0.5}},
             {"mottle": {"color": [0.7, 0.6, 0.42], "scale": 30, "coverage": 0.3}}]}}
GLASS = {"base_color": [1.0, 0.72, 0.36, 1], "roughness": 0.08, "metallic": 0.0, "alpha": 0.35}
FILAMENT = {"base_color": [1.0, 0.62, 0.22, 1], "roughness": 0.5, "metallic": 0.0}
GARNET = {"base_color": [0.45, 0.03, 0.04, 1], "roughness": 0.12, "metallic": 0.0}

RIVET = {"sphere": {"centre": [0, 0, 0], "radius": 0.0055}, "slot": "brass", "segments": 8}


def spec(asset_id: str, pieces: list, materials: dict, *, max_tri: int, max_dim: float, base: bool = True,
         parts: dict | None = None, bevel: float = 0.0015) -> dict:
    params = {"pieces": pieces, "bevel": bevel, "detail": 0.8}
    if parts:
        params["parts"] = parts
    if not base:
        params["settle"] = False
    return {
        "spec_version": 1,
        "id": asset_id,
        "generator": "prop.assembly",
        "params": params,
        "materials": materials,
        "qa": {"max_triangles": max_tri, "require_uvs": True, "require_manifold": True,
               "require_origin_at_base": base, "max_dimension_m": max_dim},
    }


def desk() -> dict:
    tubes_x = -0.48
    p = [
        {"name": "plinth", "box": {"lower": [-0.72, -0.46, 0], "upper": [0.72, 0.46, 0.07]}, "slot": "iron"},
        {"box": {"lower": [-0.64, -0.38, 0.07], "upper": [0.64, 0.38, 0.84]}, "slot": "copper"},
        {"box": {"lower": [-0.665, -0.405, 0.07], "upper": [0.665, 0.405, 0.13]}, "slot": "brass"},
        {"box": {"lower": [-0.665, -0.405, 0.78], "upper": [0.665, 0.405, 0.84]}, "slot": "brass"},
        {"cylinder": {"a": [0.645, -0.385, 0.07], "b": [0.645, -0.385, 0.84], "radius": 0.042}, "slot": "brass", "mirror": "x"},
        {"cylinder": {"a": [0.645, 0.385, 0.07], "b": [0.645, 0.385, 0.84], "radius": 0.042}, "slot": "brass", "mirror": "x"},
        # Straps between the panels, and the tubes between the straps.
        {"box": {"size": [0.034, 0.014, 0.65]}, "at": [-0.32, -0.386, 0.455], "slot": "brass", "repeat": {"count": 3, "step": [0.32, 0, 0]}},
        {"group": [
            {"cylinder": {"a": [0, -0.47, 0.215], "b": [0, -0.47, 0.665], "radius": 0.04}, "slot": "glass"},
            {"tube": {"path": [[0, -0.47, 0.22], [0.012, -0.47, 0.32], [-0.012, -0.47, 0.44], [0.012, -0.47, 0.56], [0, -0.47, 0.66]], "radius": 0.0045}, "slot": "filament"},
            {"lathe": {"profile": [[0.052, 0], [0.052, 0.028], [0.044, 0.04], [0.03, 0.05]]}, "at": [0, -0.47, 0.17], "slot": "brass"},
            {"lathe": {"profile": [[0.052, 0], [0.052, 0.028], [0.044, 0.04], [0.03, 0.05]]}, "rotate": [180, 0, 0], "at": [0, -0.47, 0.71], "slot": "brass"},
            {"lathe": {"profile": [[0.012, 0], [0.012, 0.02], [0.004, 0.035]]}, "at": [0, -0.47, 0.705], "slot": "brass"},
            {"box": {"size": [0.024, 0.1, 0.024]}, "at": [0, -0.425, 0.19], "slot": "brass"},
            {"box": {"size": [0.024, 0.1, 0.024]}, "at": [0, -0.425, 0.69], "slot": "brass"},
        ], "at": [tubes_x, 0, 0], "repeat": {"count": 4, "step": [0.32, 0, 0]}},
        {"ref": "rivet", "at": [-0.63, -0.406, 0.1], "repeat": {"count": 24, "step": [0.0548, 0, 0]}},
        {"ref": "rivet", "at": [-0.63, -0.406, 0.81], "repeat": {"count": 24, "step": [0.0548, 0, 0]}},
        {"ref": "rivet", "at": [-0.32, -0.394, 0.16], "repeat": {"count": 11, "step": [0, 0, 0.058]}, "mirror": "x"},
        {"ref": "rivet", "at": [0.0, -0.394, 0.16], "repeat": {"count": 11, "step": [0, 0, 0.058]}},
        # The deck.
        {"name": "deck", "box": {"lower": [-0.72, -0.49, 0.84], "upper": [0.72, 0.45, 0.9]}, "slot": "brass"},
        {"box": {"lower": [-0.7, -0.5, 0.835], "upper": [0.7, -0.47, 0.86]}, "slot": "copper", "bevel": False},
        {"ref": "rivet", "at": [-0.68, -0.493, 0.875], "repeat": {"count": 20, "step": [0.0716, 0, 0]}},
        # The gauge board behind, with two gauge housings (faces and needles come from the game).
        {"box": {"lower": [-0.52, 0.3, 0.9], "upper": [0.52, 0.4, 1.62]}, "slot": "copper"},
        {"box": {"lower": [-0.55, 0.28, 1.6], "upper": [0.55, 0.42, 1.66]}, "slot": "brass"},
        {"box": {"lower": [-0.55, 0.28, 0.9], "upper": [-0.5, 0.42, 1.6]}, "slot": "brass", "mirror": "x"},
        {"ref": "rivet", "at": [-0.48, 0.297, 0.95], "repeat": {"count": 12, "step": [0, 0, 0.055]}, "mirror": "x"},
        {"cylinder": {"a": [0.27, 0.3, 1.43], "b": [0.27, 0.284, 1.43], "radius": 0.118}, "slot": "iron", "mirror": "x"},
        {"torus": {"centre": [0.27, 0.282, 1.43], "radius": 0.116, "thickness": 0.018, "axis": "y"}, "slot": "brass", "mirror": "x"},
        {"ref": "rivet", "at": [0.27, 0.297, 1.565], "mirror": "x"},
        {"ref": "rivet", "at": [0.27, 0.297, 1.295], "mirror": "x"},
        # The name drum's cheeks and axle bearings (the drum turns in them).
        {"group": [
            {"box": {"lower": [-0.328, -0.2, 0.9], "upper": [-0.302, 0.08, 1.15]}, "slot": "brass"},
            {"cylinder": {"a": [-0.33, -0.06, 1.15], "b": [-0.3, -0.06, 1.15], "radius": 0.215}, "slot": "brass"},
            {"cylinder": {"a": [-0.345, -0.06, 1.15], "b": [-0.3, -0.06, 1.15], "radius": 0.04}, "slot": "iron"},
            {"ref": "rivet", "at": [-0.335, -0.17, 0.95], "repeat": {"count": 4, "step": [0, 0.07, 0]}},
            # A pointer on each cheek, to the plate that faces the visitor.
            {"cylinder": {"a": [-0.29, -0.06 - 0.222 * 0.819, 1.15 + 0.222 * 0.574], "b": [-0.29, -0.06 - 0.19 * 0.819, 1.15 + 0.19 * 0.574], "radius": 0.013, "radius_b": 0.0}, "slot": "brass"},
        ], "mirror": "x"},
        # The pull lever's quadrant: a base and two lugs (the lever is its own prop).
        {"box": {"lower": [0.44, -0.37, 0.9], "upper": [0.62, -0.23, 0.925]}, "slot": "brass"},
        {"box": {"size": [0.022, 0.06, 0.08]}, "at": [0.488, -0.3, 0.955], "slot": "iron"},
        {"box": {"size": [0.022, 0.06, 0.08]}, "at": [0.572, -0.3, 0.955], "slot": "iron"},
        {"torus": {"centre": [0.53, -0.3, 0.925], "radius": 0.09, "thickness": 0.012, "axis": "x"}, "slot": "brass",
         "cut": [{"box": {"lower": [0.4, -0.5, 0.75], "upper": [0.7, 0.0, 0.915]}}]},
        # The register: a sloping plate in front of the drum (the folder's name comes from the game).
        {"box": {"lower": [-0.27, -0.48, 0.9], "upper": [0.27, -0.34, 0.935]}, "slot": "brass"},
        {"ref": "rivet", "at": [-0.255, -0.465, 0.936], "repeat": {"count": 2, "step": [0.51, 0, 0]}},
        # Valve wheels and pipes along the side, for a working look.
        {"tube": {"path": [[-0.665, -0.2, 0.4], [-0.7, -0.2, 0.4], [-0.7, -0.2, 0.86], [-0.6, -0.2, 0.93], [-0.52, -0.1, 0.93]], "radius": 0.014}, "slot": "copper"},
        {"torus": {"centre": [-0.71, -0.2, 0.62], "radius": 0.045, "thickness": 0.01, "axis": "x"}, "slot": "brass"},
        {"cylinder": {"a": [-0.7, -0.2, 0.62], "b": [-0.725, -0.2, 0.62], "radius": 0.012}, "slot": "brass"},
    ]
    mats = {"brass": BRASS, "copper": COPPER, "iron": IRON, "glass": GLASS, "filament": FILAMENT}
    return spec("prop_console_desk", p, mats, max_tri=60000, max_dim=1.8, parts={"rivet": RIVET})


def drum() -> dict:
    gear = {"group": [
        {"cylinder": {"a": [0, 0, 0], "b": [0, 0, 0.014], "radius": 0.17}, "slot": "brass"},
        {"box": {"size": [0.02, 0.014, 0.011]}, "at": [0.177, 0, 0.007], "slot": "brass", "repeat": {"around": 40}},
        {"cylinder": {"a": [0, 0, -0.004], "b": [0, 0, 0.018], "radius": 0.05}, "slot": "iron"},
    ], "rotate": [0, 90, 0]}
    p = [
        {"cylinder": {"a": [-0.265, 0, 0], "b": [0.265, 0, 0], "radius": 0.148}, "slot": "iron"},
        {"cylinder": {"a": [-0.268, 0, 0], "b": [-0.235, 0, 0], "radius": 0.157}, "slot": "brass", "mirror": "x"},
        dict(gear, at=[-0.29, 0, 0]),
        dict(gear, at=[0.276, 0, 0]),
        {"cylinder": {"a": [-0.36, 0, 0], "b": [0.36, 0, 0], "radius": 0.018}, "slot": "iron"},
    ]
    return spec("prop_console_drum", p, {"brass": BRASS, "iron": IRON}, max_tri=30000, max_dim=0.8, base=False, parts={"rivet": RIVET})


def crank() -> dict:
    p = [
        {"cylinder": {"a": [0, 0, 0], "b": [0.035, 0, 0], "radius": 0.034}, "slot": "brass"},
        {"box": {"lower": [0.024, -0.017, -0.16], "upper": [0.042, 0.017, 0.0]}, "slot": "brass"},
        {"cylinder": {"a": [0.022, 0, -0.15], "b": [0.044, 0, -0.15], "radius": 0.026}, "slot": "brass"},
        {"cylinder": {"a": [0.042, 0, -0.15], "b": [0.15, 0, -0.15], "radius": 0.008}, "slot": "iron"},
        {"lathe": {"profile": [[0.017, 0], [0.022, 0.02], [0.021, 0.07], [0.016, 0.095]]}, "rotate": [0, 90, 0], "at": [0.05, 0, -0.15], "slot": "ebony"},
        {"sphere": {"centre": [0.152, 0, -0.15], "radius": 0.013}, "slot": "brass"},
    ]
    return spec("prop_console_crank", p, {"brass": BRASS, "iron": IRON, "ebony": EBONY}, max_tri=8000, max_dim=0.4, base=False)


def lever() -> dict:
    p = [
        {"cylinder": {"a": [-0.03, 0, 0], "b": [0.03, 0, 0], "radius": 0.028}, "slot": "brass"},
        {"cylinder": {"a": [-0.042, 0, 0], "b": [0.042, 0, 0], "radius": 0.01}, "slot": "iron"},
        {"cylinder": {"a": [0, 0, 0.01], "b": [0, 0, 0.33], "radius": 0.016, "radius_b": 0.011}, "slot": "brass"},
        {"torus": {"centre": [0, 0, 0.13], "radius": 0.017, "thickness": 0.007, "axis": "z"}, "slot": "brass"},
        {"lathe": {"profile": [[0.013, 0], [0.019, 0.012], [0.016, 0.026]]}, "at": [0, 0, 0.32], "slot": "brass"},
        {"sphere": {"centre": [0, 0, 0.375], "radius": 0.038}, "slot": "garnet"},
    ]
    return spec("prop_console_lever", p, {"brass": BRASS, "iron": IRON, "garnet": GARNET}, max_tri=8000, max_dim=0.5, base=False)


SHELF = [
    {"box": {"lower": [-0.24, -0.2, -0.035], "upper": [0.24, 0.2, 0.0]}, "slot": "brass"},
    {"tube": {"path": [[0.17, 0.2, -0.3], [0.17, 0.14, -0.2], [0.17, 0.02, -0.06], [0.17, -0.16, -0.035]], "radius": 0.012}, "slot": "brass", "mirror": "x"},
    {"box": {"lower": [-0.22, 0.17, -0.34], "upper": [0.22, 0.2, -0.035]}, "slot": "brass"},
    {"ref": "rivet", "at": [-0.19, 0.168, -0.3], "repeat": {"count": 2, "step": [0.38, 0, 0]}},
]


def emblem_folder() -> dict:
    """A filing cabinet: the wing of folders."""
    drawer = {"group": [
        {"box": {"lower": [-0.13, -0.02, 0], "upper": [0.13, 0.0, 0.17]}, "slot": "walnut"},
        {"box": {"size": [0.07, 0.006, 0.035]}, "at": [0, -0.023, 0.115], "slot": "brass"},
        {"torus": {"centre": [0, -0.023, 0.07], "radius": 0.028, "thickness": 0.006, "axis": "y"}, "slot": "brass",
         "cut": [{"box": {"lower": [-0.05, -0.05, 0.07], "upper": [0.05, 0.0, 0.12]}}]},
    ]}
    p = SHELF + [
        {"box": {"lower": [-0.15, -0.14, 0.0], "upper": [0.15, 0.16, 0.4]}, "slot": "walnut"},
        {"box": {"lower": [-0.16, -0.15, 0.4], "upper": [0.16, 0.17, 0.425]}, "slot": "walnut"},
        dict(drawer, at=[0, -0.14, 0.02]),
        # The top drawer stands open, its cards showing.
        {"box": {"lower": [-0.125, -0.32, 0.2], "upper": [0.125, -0.14, 0.33]}, "slot": "walnut",
         "cut": [{"box": {"lower": [-0.11, -0.3, 0.215], "upper": [0.11, -0.13, 0.34]}}]},
        dict(drawer, at=[0, -0.32, 0.2]),
        {"box": {"size": [0.2, 0.0025, 0.13]}, "at": [0, -0.28, 0.275], "slot": "paper", "repeat": {"count": 14, "step": [0, 0.011, 0]}},
        {"box": {"size": [0.04, 0.0035, 0.03]}, "at": [-0.06, -0.247, 0.35], "slot": "paper", "repeat": {"count": 4, "step": [0.04, 0.033, 0]}},
    ]
    return spec("prop_emblem_folder", p, {"brass": BRASS, "walnut": WALNUT, "paper": PAPER}, max_tri=30000, max_dim=0.9,
                base=False, parts={"rivet": RIVET})


def emblem_month() -> dict:
    """A desk calendar with pages turning: the wing of months."""
    p = SHELF + [
        {"box": {"lower": [-0.2, -0.12, 0.0], "upper": [0.2, 0.08, 0.04]}, "slot": "walnut"},
        {"cylinder": {"a": [-0.18, -0.02, 0.04], "b": [-0.18, 0.04, 0.38], "radius": 0.012}, "slot": "brass", "mirror": "x"},
        {"cylinder": {"a": [-0.19, 0.04, 0.38], "b": [0.19, 0.04, 0.38], "radius": 0.01}, "slot": "brass"},
        {"sphere": {"centre": [0.195, 0.04, 0.38], "radius": 0.016}, "slot": "brass", "mirror": "x"},
        # The page block hanging from the rod, and pages flipping over it.
        {"box": {"size": [0.3, 0.035, 0.3]}, "rotate": [-10, 0, 0], "at": [0, 0.008, 0.215], "slot": "paper"},
        {"box": {"size": [0.3, 0.003, 0.14]}, "rotate": [-55, 0, 0], "at": [0, -0.02, 0.335], "slot": "paper", "bevel": False},
        {"box": {"size": [0.3, 0.003, 0.14]}, "rotate": [-120, 0, 0], "at": [0, 0.08, 0.36], "slot": "paper", "bevel": False},
        {"torus": {"centre": [-0.12, 0.035, 0.375], "radius": 0.016, "thickness": 0.005, "axis": "x"}, "slot": "brass", "repeat": {"count": 7, "step": [0.04, 0, 0]}},
        # A brass plaque with a red month band.
        {"box": {"size": [0.3, 0.006, 0.06]}, "rotate": [-10, 0, 0], "at": [0, -0.002, 0.27], "slot": "red"},
        {"box": {"size": [0.03, 0.005, 0.03]}, "rotate": [-10, 0, 0], "at": [-0.1, -0.0105, 0.22], "slot": "ink", "repeat": {"count": 5, "step": [0.05, 0, 0]}},
        {"box": {"size": [0.03, 0.005, 0.03]}, "rotate": [-10, 0, 0], "at": [-0.1, -0.019, 0.17], "slot": "ink", "repeat": {"count": 5, "step": [0.05, 0, 0]}},
        {"box": {"size": [0.03, 0.005, 0.03]}, "rotate": [-10, 0, 0], "at": [-0.1, -0.028, 0.12], "slot": "ink", "repeat": {"count": 4, "step": [0.05, 0, 0]}},
    ]
    red = {"base_color": [0.42, 0.06, 0.05, 1], "roughness": 0.7, "metallic": 0.0}
    ink = {"base_color": [0.12, 0.1, 0.09, 1], "roughness": 0.8, "metallic": 0.0}
    return spec("prop_emblem_month", p, {"brass": BRASS, "walnut": WALNUT, "paper": PAPER, "red": red, "ink": ink},
                max_tri=30000, max_dim=0.9, base=False, parts={"rivet": RIVET})


GRANITE = {"base_color": [0.24, 0.22, 0.21, 1], "roughness": 0.45, "metallic": 0.0,
           "pattern": {"layers": [
               {"spots": {"size": 0.012, "spacing": 0.02, "density": 0.6, "softness": 0.2, "color": [0.55, 0.5, 0.46], "amount": 0.7}},
               {"spots": {"size": 0.008, "spacing": 0.016, "density": 0.5, "softness": 0.2, "color": [0.08, 0.07, 0.07], "seed": 4}},
               {"mottle": {"color": [0.16, 0.14, 0.13], "scale": 2, "coverage": 0.4, "contrast": 1.4}},
               {"cavities": {"color": [0.06, 0.05, 0.05], "radius": 0.03}},
               {"edges": {"color": [0.42, 0.4, 0.38], "radius": 0.02, "breakup": 0.6, "amount": 0.6}}]}}
OAK = {"base_color": [0.3, 0.18, 0.09, 1], "roughness": 0.55, "metallic": 0.0,
       "pattern": {"layers": [
           {"grain": {"spacing": 0.012, "axis": "x", "warp": 2, "color": [0.17, 0.1, 0.05], "amount": 0.7}},
           {"cells": {"size": 0.28, "width": 0.01, "color": [0.08, 0.05, 0.03]}},
           {"edges": {"color": [0.45, 0.3, 0.17], "radius": 0.01, "breakup": 0.5, "amount": 0.6}}]}}
OCEAN = {"base_color": [0.08, 0.2, 0.32, 1], "roughness": 0.3, "metallic": 0.0,
         "pattern": {"layers": [
             {"mottle": {"color": [0.55, 0.45, 0.25], "scale": 9, "coverage": 0.36, "contrast": 3.5, "seed": 21}},
             {"mottle": {"color": [0.3, 0.38, 0.18], "scale": 14, "coverage": 0.12, "contrast": 3, "seed": 22}}]}}


def obelisk() -> dict:
    """A granite obelisk with a doorway: a door of the map hall. The portal stands
    in the doorway's back plane (y = -0.2, 1.7 m by 2.7 m from z = 0.45)."""
    sill = 0.45
    p = [
        {"box": {"lower": [-1.45, -1.0, 0.0], "upper": [1.45, 1.0, 0.22]}, "slot": "granite"},
        {"box": {"lower": [-1.32, -0.9, 0.22], "upper": [1.32, 0.9, sill]}, "slot": "granite"},
        {"loft": {"sections": [[sill, 0.8, 1.25], [5.6, 0.52, 0.82]], "power": 8}, "slot": "granite", "bevel": False,
         "cut": [
             {"box": {"lower": [-0.85, -1.2, sill - 0.01], "upper": [0.85, -0.2, sill + 2.7]}},
             {"cylinder": {"a": [0, -1.2, sill + 2.7], "b": [0, -0.2, sill + 2.7], "radius": 0.85}},
         ]},
        {"loft": {"sections": [[5.58, 0.55, 0.86], [6.5, 0.0, 0.0]], "power": 8}, "slot": "brass", "bevel": False},
        {"loft": {"sections": [[5.5, 0.56, 0.87], [5.62, 0.56, 0.87]], "power": 8}, "slot": "brass"},
        # A brass surround round the doorway's mouth, and a fan in its arch.
        {"box": {"lower": [-1.02, -0.86, sill], "upper": [-0.83, -0.7, sill + 2.7]}, "slot": "brass", "mirror": "x"},
        {"torus": {"centre": [0, -0.78, sill + 2.7], "radius": 0.91, "section": [[-0.075, -0.08], [0.075, -0.08], [0.075, 0.08], [-0.075, 0.08]], "axis": "y"},
         "slot": "brass", "cut": [{"box": {"lower": [-1.2, -1.0, 0.0], "upper": [1.2, 0.0, sill + 2.7]}}]},
        {"cylinder": {"a": [0, -0.24, sill + 2.7], "b": [0, -0.205, sill + 2.7], "radius": 0.86}, "slot": "brass",
         "cut": [{"box": {"lower": [-1.0, -0.3, 0.0], "upper": [1.0, -0.1, sill + 2.7]}}]},
        {"box": {"lower": [-0.9, -0.26, sill - 0.02], "upper": [0.9, -0.19, sill + 2.69]}, "slot": "iron"},
        # Brass rings round the shaft, high up.
        {"loft": {"sections": [[4.2, 0.6, 0.94], [4.3, 0.6, 0.94]], "power": 8}, "slot": "brass"},
        {"loft": {"sections": [[4.5, 0.585, 0.92], [4.56, 0.585, 0.92]], "power": 8}, "slot": "brass"},
    ]
    return spec("prop_map_obelisk", p, {"granite": GRANITE, "brass": BRASS, "iron": IRON}, max_tri=60000, max_dim=7.0, bevel=0.004)


def door_leaf() -> dict:
    """The obelisk's door: oak with brass studs, hinged on its left edge (the origin)."""
    p = [
        {"box": {"lower": [0.0, -0.035, 0.0], "upper": [1.7, 0.035, 2.7]}, "slot": "oak"},
        {"box": {"lower": [0.02, -0.05, 0.25], "upper": [1.68, -0.035, 0.33]}, "slot": "iron"},
        {"box": {"lower": [0.02, -0.05, 2.35], "upper": [1.68, -0.035, 2.43]}, "slot": "iron"},
        {"sphere": {"centre": [0, 0, 0], "radius": 0.016}, "at": [0.15, -0.035, 0.6], "slot": "brass", "segments": 8,
         "repeat": {"count": 8, "step": [0.2, 0, 0]}},
        {"sphere": {"centre": [0, 0, 0], "radius": 0.016}, "at": [0.15, -0.035, 1.35], "slot": "brass", "segments": 8,
         "repeat": {"count": 8, "step": [0.2, 0, 0]}},
        {"sphere": {"centre": [0, 0, 0], "radius": 0.016}, "at": [0.15, -0.035, 2.1], "slot": "brass", "segments": 8,
         "repeat": {"count": 8, "step": [0.2, 0, 0]}},
        {"cylinder": {"a": [1.45, -0.035, 1.3], "b": [1.45, -0.07, 1.3], "radius": 0.06}, "slot": "brass"},
        {"torus": {"centre": [1.45, -0.075, 1.235], "radius": 0.07, "thickness": 0.014, "axis": "y"}, "slot": "brass"},
    ]
    return spec("prop_map_door", p, {"oak": OAK, "brass": BRASS, "iron": IRON}, max_tri=20000, max_dim=3.0, base=False)


def emblem_globe() -> dict:
    """A globe on a brass stand: the wing of places."""
    p = SHELF + [
        {"lathe": {"profile": [[0.12, 0], [0.12, 0.02], [0.08, 0.04], [0.03, 0.06], [0.025, 0.12]]}, "slot": "brass"},
        {"sphere": {"centre": [0, 0, 0.3], "radius": 0.16}, "slot": "ocean", "segments": 32},
        {"torus": {"centre": [0, 0, 0.3], "radius": 0.18, "thickness": 0.012, "axis": "x"}, "slot": "brass", "rotate": [0, 23, 0], "at": [0, 0, 0]},
        {"cylinder": {"a": [0, 0, 0.11], "b": [0, 0, 0.13], "radius": 0.03}, "slot": "brass"},
        {"tube": {"path": [[0, 0, 0.12], [0.0, 0.0, 0.13], [0.07, 0, 0.13], [0.15, 0, 0.17]], "radius": 0.012}, "slot": "brass"},
    ]
    return spec("prop_emblem_globe", p, {"brass": BRASS, "ocean": OCEAN}, max_tri=30000, max_dim=0.9, base=False, parts={"rivet": RIVET})


def main() -> None:
    for s in (desk(), drum(), crank(), lever(), emblem_folder(), emblem_month(), obelisk(), door_leaf(), emblem_globe()):
        path = SPECS / f"{s['id']}.json"
        path.write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
        print(path.relative_to(SPECS.parents[1]))


if __name__ == "__main__":
    main()
