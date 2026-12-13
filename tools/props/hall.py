"""Writes the memory palace's entrance-hall furnishings, in the manner of a
19th-century scientist's hall (Nautilus, Jules Verne): bookshelves, a display
cabinet of curiosities, an orrery, a floor globe, a telescope, a potted palm, a
reading chair with a lamp, a chandelier, a ship's wheel trophy, a pipe valve
with its gauge, and framed maps.

    python tools/props/hall.py      # writes assets/specs/prop_hall_*.json

Coordinates: metres, Z up, front -Y. Furniture that stands against a wall has
its back on y = 0 (it reaches toward -Y), so the game sets it flush on a wall.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from console import BRASS, COPPER, EBONY, GLASS, IRON, OCEAN, PAPER, RIVET, SPECS, WALNUT, spec  # noqa: E402

LEATHER = {"base_color": [0.22, 0.09, 0.05, 1], "roughness": 0.55, "metallic": 0.0,
           "pattern": {"layers": [
               {"mottle": {"color": [0.13, 0.05, 0.03], "scale": 14, "coverage": 0.4, "contrast": 1.6, "roughness": 0.7}},
               {"cells": {"size": 0.02, "width": 0.002, "color": [0.1, 0.04, 0.02], "amount": 0.5}},
               {"edges": {"color": [0.38, 0.2, 0.11], "radius": 0.012, "breakup": 0.6, "amount": 0.7, "roughness": 0.35}}]}}


def book_leather(rgb: list[float], seed: int) -> dict:
    return {"base_color": rgb + [1], "roughness": 0.6, "metallic": 0.0,
            "pattern": {"layers": [
                {"mottle": {"color": [c * 0.6 for c in rgb], "scale": 20, "coverage": 0.4, "contrast": 1.5, "seed": seed}},
                {"edges": {"color": [min(1.0, c * 1.6 + 0.08) for c in rgb], "radius": 0.003, "breakup": 0.5, "amount": 0.7}}]}}


BOOKS = {
    "book_red": book_leather([0.32, 0.06, 0.04], 1),
    "book_green": book_leather([0.07, 0.17, 0.09], 2),
    "book_blue": book_leather([0.06, 0.09, 0.2], 3),
    "book_tan": book_leather([0.42, 0.27, 0.13], 4),
}
CLEAR = {"base_color": [0.8, 0.88, 0.86, 1], "roughness": 0.05, "metallic": 0.0, "alpha": 0.18}
BONE = {"base_color": [0.78, 0.72, 0.6, 1], "roughness": 0.7, "metallic": 0.0,
        "pattern": {"layers": [
            {"mottle": {"color": [0.5, 0.42, 0.3], "scale": 25, "coverage": 0.4, "contrast": 1.6}},
            {"cavities": {"color": [0.3, 0.24, 0.16], "radius": 0.01}}]}}
LEAF = {"base_color": [0.1, 0.24, 0.07, 1], "roughness": 0.55, "metallic": 0.0,
        "pattern": {"layers": [
            {"grain": {"spacing": 0.008, "axis": "z", "sharpness": 3, "color": [0.05, 0.13, 0.03], "amount": 0.6}},
            {"mottle": {"color": [0.3, 0.32, 0.1], "scale": 8, "coverage": 0.2, "contrast": 2, "seed": 9}},
            {"edges": {"color": [0.28, 0.24, 0.1], "radius": 0.004, "breakup": 0.5, "amount": 0.6}}]}}
SOIL = {"base_color": [0.08, 0.055, 0.04, 1], "roughness": 0.95, "metallic": 0.0,
        "pattern": {"layers": [{"spots": {"size": 0.006, "spacing": 0.012, "density": 0.5, "color": [0.16, 0.12, 0.08]}}]}}
SHADE = {"base_color": [1.0, 0.8, 0.5, 1], "roughness": 0.3, "metallic": 0.0, "alpha": 0.7}
FILAMENT = {"base_color": [1.0, 0.62, 0.22, 1], "roughness": 0.5, "metallic": 0.0}
FACE = {"base_color": [0.88, 0.83, 0.7, 1], "roughness": 0.6, "metallic": 0.0,
        "pattern": {"layers": [{"mottle": {"color": [0.65, 0.58, 0.44], "scale": 30, "coverage": 0.35}}]}}
MAP = {"base_color": [0.8, 0.7, 0.5, 1], "roughness": 0.85, "metallic": 0.0,
       "pattern": {"layers": [
           {"mottle": {"color": [0.36, 0.42, 0.44], "scale": 3, "coverage": 0.45, "contrast": 4, "seed": 31}},
           {"grain": {"spacing": 0.03, "axis": "x", "sharpness": 6, "color": [0.45, 0.36, 0.22], "amount": 0.35}},
           {"grain": {"spacing": 0.03, "axis": "z", "sharpness": 6, "color": [0.45, 0.36, 0.22], "amount": 0.35}},
           {"mottle": {"color": [0.55, 0.42, 0.25], "scale": 12, "coverage": 0.25, "seed": 32}}]}}
GILT = {"base_color": [0.62, 0.46, 0.2, 1], "roughness": 0.4, "metallic": 1.0,
        "pattern": {"layers": [
            {"grain": {"spacing": 0.01, "axis": "x", "sharpness": 4, "color": [0.3, 0.2, 0.08], "amount": 0.5}},
            {"cavities": {"color": [0.12, 0.08, 0.03], "radius": 0.012}},
            {"edges": {"color": [0.9, 0.72, 0.4], "radius": 0.004, "breakup": 0.5, "amount": 0.8}}]}}


def book_row(x0: float, x1: float, z: float, y_back: float, depth: float, seed: int) -> list:
    """Books standing on a shelf from x0 to x1, of mixed heights and colours, a few leaning."""
    slots = list(BOOKS)
    pieces = []
    x = x0
    k = seed
    while True:
        k = (k * 1103515245 + 12345) & 0x7FFFFFFF
        w = 0.025 + (k % 23) / 23 * 0.035
        h = 0.2 + ((k >> 5) % 17) / 17 * 0.13
        if x + w > x1:
            break
        d = depth - ((k >> 9) % 5) * 0.012
        pieces.append({"box": {"lower": [x, y_back - d, z], "upper": [x + w - 0.002, y_back - 0.01, z + h]},
                       "slot": slots[(k >> 3) % len(slots)]})
        x += w
        if (k >> 12) % 9 == 0 and x + 0.12 < x1:
            # A gap with a book leaning into it.
            pieces.append({"box": {"size": [0.03, d - 0.01, h]}, "rotate": [0, 18, 0],
                           "at": [x + 0.028 + h * 0.15, y_back - 0.01 - (d - 0.01) / 2, z + h / 2 - 0.012],
                           "slot": slots[(k >> 6) % len(slots)]})
            x += 0.11
    return pieces


def bookshelf() -> dict:
    w, d, h = 1.2, 0.4, 2.4
    p = [
        {"box": {"lower": [-w / 2, -d, 0], "upper": [-w / 2 + 0.035, 0, h]}, "slot": "walnut", "mirror": "x"},
        {"box": {"lower": [-w / 2 + 0.03, -0.02, 0.1], "upper": [w / 2 - 0.03, -0.004, h - 0.05]}, "slot": "walnut"},
        {"box": {"lower": [-w / 2 - 0.02, -d - 0.02, 0], "upper": [w / 2 + 0.02, -0.006, 0.12]}, "slot": "walnut"},
        {"box": {"lower": [-w / 2 - 0.04, -d - 0.05, h], "upper": [w / 2 + 0.04, -0.002, h + 0.06]}, "slot": "walnut"},
        {"box": {"lower": [-w / 2 - 0.02, -d - 0.03, h - 0.08], "upper": [w / 2 + 0.02, -0.008, h - 0.002]}, "slot": "walnut"},
    ]
    shelves = [0.12, 0.56, 1.0, 1.44, 1.88]
    for i, z in enumerate(shelves):
        p.append({"box": {"lower": [-w / 2 + 0.032, -d, z - 0.003], "upper": [w / 2 - 0.032, -0.018, z + 0.025]}, "slot": "walnut"})
        top = z + 0.025
        if i == 4:
            # Rolled maps lying on the top shelf, and a brass instrument.
            for j in range(4):
                p.append({"cylinder": {"a": [-0.5, -0.1 - j * 0.07, top + 0.03], "b": [0.05 + j * 0.06, -0.1 - j * 0.07, top + 0.03],
                                       "radius": 0.03}, "slot": "paper"})
            p.append({"lathe": {"profile": [[0.06, 0], [0.06, 0.02], [0.02, 0.04], [0.015, 0.2], [0.04, 0.22], [0.0, 0.24]]},
                      "at": [0.35, -0.2, top], "slot": "brass"})
        else:
            p += book_row(-w / 2 + 0.04, w / 2 - 0.04, top - 0.002, -0.02, 0.3, 17 + i * 7)
    p.append({"cylinder": {"a": [-w / 2 + 0.05, -d - 0.035, 0.6], "b": [-w / 2 + 0.05, -d - 0.035, h - 0.1], "radius": 0.012},
              "slot": "brass", "mirror": "x"})
    for z in (0.6, h - 0.1):
        p.append({"box": {"lower": [-w / 2 + 0.035, -d - 0.045, z - 0.02], "upper": [-w / 2 + 0.07, -d, z + 0.02]},
                  "slot": "brass", "mirror": "x"})
    mats = {"walnut": WALNUT, "paper": PAPER, "brass": BRASS, **BOOKS}
    return spec("prop_hall_bookshelf", p, mats, max_tri=60000, max_dim=2.6)


def cabinet() -> dict:
    """A glass-fronted display cabinet of curiosities on a walnut base."""
    w, d = 1.0, 0.5
    p = [
        {"box": {"lower": [-w / 2, -d, 0], "upper": [w / 2, 0, 0.85]}, "slot": "walnut"},
        {"box": {"lower": [-w / 2 - 0.02, -d - 0.02, 0.85], "upper": [w / 2 + 0.02, 0, 0.88]}, "slot": "walnut"},
        # Drawer fronts and their pulls.
        {"box": {"lower": [-0.45, -d - 0.01, 0.5], "upper": [-0.01, -d, 0.8]}, "slot": "walnut", "mirror": "x"},
        {"box": {"lower": [-0.45, -d - 0.01, 0.08], "upper": [0.45, -d, 0.45]}, "slot": "walnut"},
        {"torus": {"centre": [-0.23, -d - 0.015, 0.63], "radius": 0.025, "thickness": 0.006, "axis": "y"}, "slot": "brass", "mirror": "x"},
        {"torus": {"centre": [0, -d - 0.015, 0.25], "radius": 0.03, "thickness": 0.007, "axis": "y"}, "slot": "brass"},
        # The glass case: brass posts, a walnut top, glass on three sides.
        {"box": {"lower": [-w / 2, -d, 0.88], "upper": [-w / 2 + 0.03, -d + 0.03, 2.0]}, "slot": "brass", "mirror": "x"},
        {"box": {"lower": [-w / 2, -0.03, 0.88], "upper": [-w / 2 + 0.03, 0, 2.0]}, "slot": "brass", "mirror": "x"},
        {"box": {"lower": [-w / 2, -0.02, 0.88], "upper": [w / 2, 0, 2.0]}, "slot": "walnut"},
        {"box": {"lower": [-w / 2 - 0.02, -d - 0.02, 2.0], "upper": [w / 2 + 0.02, 0, 2.08]}, "slot": "walnut"},
        {"box": {"lower": [-w / 2 - 0.04, -d - 0.04, 2.08], "upper": [w / 2 + 0.04, 0, 2.12]}, "slot": "walnut"},
        {"box": {"lower": [-w / 2 + 0.03, -d + 0.01, 0.88], "upper": [w / 2 - 0.03, -d + 0.02, 2.0]}, "slot": "clear", "bevel": False},
        {"box": {"lower": [-w / 2 + 0.01, -d + 0.03, 0.88], "upper": [-w / 2 + 0.02, -0.03, 2.0]}, "slot": "clear", "bevel": False, "mirror": "x"},
        # Glass shelves.
        {"box": {"lower": [-w / 2 + 0.03, -d + 0.02, 1.25], "upper": [w / 2 - 0.03, -0.02, 1.26]}, "slot": "clear", "bevel": False},
        {"box": {"lower": [-w / 2 + 0.03, -d + 0.02, 1.62], "upper": [w / 2 - 0.03, -0.02, 1.63]}, "slot": "clear", "bevel": False},
        # Curiosities: a brass globe on a stand, an ammonite, bottles, a skull-like bone, a sextant ring.
        {"sphere": {"centre": [-0.25, -0.25, 1.02], "radius": 0.08}, "slot": "brass"},
        {"lathe": {"profile": [[0.05, 0], [0.05, 0.015], [0.015, 0.03], [0.015, 0.06]]}, "at": [-0.25, -0.25, 0.88], "slot": "walnut"},
        {"torus": {"centre": [0.15, -0.25, 0.96], "radius": 0.06, "thickness": 0.03, "axis": "y"}, "slot": "bone"},
        {"torus": {"centre": [0.15, -0.25, 0.96], "radius": 0.025, "thickness": 0.018, "axis": "y"}, "slot": "bone"},
        {"box": {"lower": [0.05, -0.32, 0.88], "upper": [0.25, -0.18, 0.9]}, "slot": "walnut"},
        {"lathe": {"profile": [[0.035, 0], [0.035, 0.12], [0.012, 0.16], [0.012, 0.19]]}, "at": [-0.3, -0.25, 1.26], "slot": "glass"},
        {"lathe": {"profile": [[0.03, 0], [0.03, 0.09], [0.01, 0.12], [0.01, 0.14]]}, "at": [-0.18, -0.2, 1.26], "slot": "clear"},
        {"sphere": {"centre": [0.05, -0.25, 1.34], "radius": 0.075}, "slot": "bone"},
        {"box": {"lower": [0.0, -0.29, 1.26], "upper": [0.1, -0.21, 1.29]}, "slot": "bone"},
        {"torus": {"centre": [0.27, -0.25, 1.36], "radius": 0.08, "thickness": 0.01, "axis": "y"}, "slot": "brass",
         "cut": [{"box": {"lower": [0.15, -0.35, 1.26], "upper": [0.4, -0.15, 1.33]}}]},
        {"cylinder": {"a": [0.27, -0.25, 1.26], "b": [0.27, -0.25, 1.44], "radius": 0.008}, "slot": "brass"},
        {"box": {"lower": [-0.38, -0.3, 1.63], "upper": [-0.08, -0.24, 1.66]}, "slot": "book_red"},
        {"box": {"lower": [-0.36, -0.3, 1.66], "upper": [-0.1, -0.25, 1.69]}, "slot": "book_tan"},
        {"lathe": {"profile": [[0.06, 0], [0.06, 0.015], [0.04, 0.03], [0.04, 0.2], [0.0, 0.22]]}, "at": [0.2, -0.25, 1.63], "slot": "clear"},
        {"sphere": {"centre": [0.2, -0.25, 1.73], "radius": 0.035}, "slot": "bone"},
    ]
    mats = {"walnut": WALNUT, "brass": BRASS, "clear": CLEAR, "glass": GLASS, "bone": BONE,
            "book_red": BOOKS["book_red"], "book_tan": BOOKS["book_tan"]}
    return spec("prop_hall_cabinet", p, mats, max_tri=60000, max_dim=2.2)


def orrery() -> dict:
    """A brass orrery on a turned walnut pedestal."""
    p = [
        {"lathe": {"profile": [[0.26, 0], [0.26, 0.05], [0.2, 0.08], [0.11, 0.12], [0.09, 0.5], [0.12, 0.85], [0.2, 0.9], [0.2, 0.95]]}, "slot": "walnut"},
        {"lathe": {"profile": [[0.18, 0], [0.18, 0.02], [0.05, 0.05], [0.03, 0.12], [0.02, 0.3]]}, "at": [0, 0, 0.95], "slot": "brass"},
        {"sphere": {"centre": [0, 0, 1.33], "radius": 0.09}, "slot": "brass"},
        {"torus": {"centre": [0, 0, 1.33], "radius": 0.32, "thickness": 0.008, "axis": "z"}, "slot": "brass", "rotate": [12, 0, 0]},
        {"torus": {"centre": [0, 0, 0], "radius": 0.3, "thickness": 0.008, "axis": "z"}, "slot": "brass", "rotate": [70, 0, 30], "at": [0, 0, 1.33]},
        {"tube": {"path": [[0, 0, 1.25], [0.12, 0, 1.25], [0.2, 0, 1.3], [0.2, 0, 1.36]], "radius": 0.006}, "slot": "brass", "repeat": {"around": 3}},
        {"sphere": {"centre": [0.2, 0, 1.39], "radius": 0.03}, "slot": "ocean", "repeat": {"around": 3}},
        {"tube": {"path": [[0, 0, 1.2], [0.25, 0, 1.2], [0.36, 0, 1.24], [0.36, 0, 1.3]], "radius": 0.006}, "slot": "brass", "repeat": {"around": 2, "start": 60}},
        {"sphere": {"centre": [0.36, 0, 1.34], "radius": 0.045}, "slot": "copper", "repeat": {"around": 2, "start": 60}},
        {"cylinder": {"a": [0, 0, 1.18], "b": [0, 0, 1.25], "radius": 0.02}, "slot": "brass"},
    ]
    return spec("prop_hall_orrery", p, {"walnut": WALNUT, "brass": BRASS, "ocean": OCEAN, "copper": COPPER}, max_tri=40000, max_dim=1.7)


def globe() -> dict:
    """A floor globe in a walnut stand with a brass meridian."""
    p = [
        {"tube": {"path": [[0.0, 0.0, 0.25], [0.18, 0.0, 0.18], [0.32, 0.0, 0.02], [0.34, 0, 0.0]], "radius": 0.025}, "slot": "walnut", "repeat": {"around": 3}},
        {"lathe": {"profile": [[0.06, 0.2], [0.07, 0.24], [0.04, 0.3], [0.035, 0.55]]}, "slot": "walnut"},
        {"tube": {"path": [[0.03, 0.0, 0.5], [0.3, 0.0, 0.62], [0.42, 0.0, 0.84]], "radius": 0.02}, "slot": "walnut", "repeat": {"around": 3}},
        {"torus": {"centre": [0, 0, 0.86], "radius": 0.43, "thickness": 0.025, "axis": "z"}, "slot": "walnut"},
        {"sphere": {"centre": [0, 0, 0.92], "radius": 0.36}, "slot": "ocean", "segments": 40},
        {"torus": {"centre": [0, 0, 0], "radius": 0.385, "thickness": 0.01, "axis": "x"}, "slot": "brass", "rotate": [0, 23, 0], "at": [0, 0, 0.92]},
    ]
    return spec("prop_hall_globe", p, {"walnut": WALNUT, "brass": BRASS, "ocean": OCEAN}, max_tri=40000, max_dim=1.4)


def telescope() -> dict:
    """A brass telescope on a walnut tripod, pointing up toward the ceiling."""
    p = [
        {"cylinder": {"a": [0, 0, 1.15], "b": [0.48, 0, 0.0], "radius": 0.018}, "slot": "walnut", "repeat": {"around": 3, "start": 90}},
        {"cylinder": {"a": [0, 0, 1.1], "b": [0, 0, 1.22], "radius": 0.04}, "slot": "brass"},
        {"sphere": {"centre": [0, 0, 1.24], "radius": 0.035}, "slot": "brass"},
        {"cylinder": {"a": [0, 0.35, 1.13], "b": [0, -0.6, 1.4], "radius": 0.05}, "slot": "brass"},
        {"cylinder": {"a": [0, -0.6, 1.4], "b": [0, -0.75, 1.44], "radius": 0.058}, "slot": "brass"},
        {"cylinder": {"a": [0, 0.35, 1.13], "b": [0, 0.5, 1.09], "radius": 0.032}, "slot": "brass"},
        {"cylinder": {"a": [0, 0.5, 1.09], "b": [0, 0.58, 1.07], "radius": 0.02}, "slot": "ebony"},
    ]
    return spec("prop_hall_telescope", p, {"walnut": WALNUT, "brass": BRASS, "ebony": EBONY}, max_tri=20000, max_dim=1.6)


def palm() -> dict:
    """A potted palm: fronds fanning from a brass planter."""
    frond = {"blade": {"stations": [[0.0, 0.006, 0.006, 0.006], [0.25, 0.06, 0.06, 0.004], [0.7, 0.07, 0.07, 0.003], [1.0, 0.0, 0.0, 0.002]],
                       "grind": 0.9, "edge": 0.001}, "slot": "leaf", "bevel": False}
    p = [
        {"lathe": {"profile": [[0.15, 0], [0.17, 0.03], [0.2, 0.08], [0.22, 0.38], [0.24, 0.4], [0.2, 0.4]]}, "slot": "brass"},
        {"cylinder": {"a": [0, 0, 0.33], "b": [0, 0, 0.37], "radius": 0.2}, "slot": "soil"},
        {"cylinder": {"a": [0, 0, 0.3], "b": [0, 0, 0.75], "radius": 0.03, "radius_b": 0.02}, "slot": "leaf"},
        dict(frond, rotate=[-55, 0, 0], at=[0, 0, 0.62], repeat={"around": 7}),
        dict(frond, rotate=[-30, 0, 0], at=[0, 0, 0.72], scale=0.85, repeat={"around": 6, "start": 25}),
        dict(frond, rotate=[-12, 0, 0], at=[0, 0, 0.74], scale=0.7, repeat={"around": 4, "start": 50}),
    ]
    return spec("prop_hall_palm", p, {"brass": BRASS, "soil": SOIL, "leaf": LEAF}, max_tri=70000, max_dim=2.2)


def armchair() -> dict:
    """A buttoned leather wing chair, a side table and a reading lamp."""
    p = [
        {"loft": {"sections": [[0.12, 0.34, 0.34], [0.42, 0.36, 0.36], [0.46, 0.34, 0.34]], "power": 6}, "slot": "leather"},
        {"loft": {"sections": [[0.4, 0.09, 0.36, 0.28], [1.05, 0.08, 0.34, 0.31], [1.12, 0.05, 0.3, 0.31]], "power": 6}, "slot": "leather"},
        {"loft": {"sections": [[0.41, 0.3, 0.07, -0.03, 0.34], [0.66, 0.32, 0.08, -0.04, 0.35], [0.7, 0.3, 0.07, -0.04, 0.35]], "power": 4}, "slot": "leather", "mirror": "x"},
        {"sphere": {"centre": [0, 0, 0], "radius": 0.012}, "at": [-0.2, 0.2, 0.62], "slot": "leather", "repeat": {"count": 3, "step": [0.2, 0, 0]}},
        {"sphere": {"centre": [0, 0, 0], "radius": 0.012}, "at": [-0.2, 0.2, 0.86], "slot": "leather", "repeat": {"count": 3, "step": [0.2, 0, 0]}},
        {"lathe": {"profile": [[0.03, 0], [0.035, 0.03], [0.025, 0.12]]}, "at": [-0.3, -0.3, 0], "slot": "walnut", "mirror": "x"},
        {"lathe": {"profile": [[0.03, 0], [0.035, 0.03], [0.025, 0.12]]}, "at": [-0.3, 0.3, 0], "slot": "walnut", "mirror": "x"},
        # The side table and its lamp.
        {"lathe": {"profile": [[0.18, 0], [0.18, 0.02], [0.05, 0.05], [0.04, 0.55], [0.25, 0.58], [0.25, 0.61]]}, "at": [0.72, 0.05, 0], "slot": "walnut"},
        {"lathe": {"profile": [[0.08, 0], [0.08, 0.02], [0.02, 0.05], [0.015, 0.38]]}, "at": [0.72, 0.05, 0.61], "slot": "brass"},
        {"lathe": {"profile": [[0.06, 0], [0.16, -0.14], [0.17, -0.16], [0.07, -0.02]]}, "at": [0.72, 0.05, 1.12], "slot": "shade"},
        {"sphere": {"centre": [0.72, 0.05, 1.0], "radius": 0.03}, "slot": "filament"},
        {"box": {"lower": [0.6, -0.05, 0.61], "upper": [0.82, 0.1, 0.65]}, "slot": "book_green"},
    ]
    mats = {"leather": LEATHER, "walnut": WALNUT, "brass": BRASS, "shade": SHADE, "filament": FILAMENT, "book_green": BOOKS["book_green"]}
    return spec("prop_hall_armchair", p, mats, max_tri=40000, max_dim=1.5)


def chandelier() -> dict:
    """A brass chandelier with glass globes, hung from its top (the origin)."""
    arm = {"tube": {"path": [[0.05, 0, -0.75], [0.3, 0, -0.78], [0.5, 0, -0.7], [0.55, 0, -0.6]], "radius": 0.014}, "slot": "brass"}
    p = [
        {"torus": {"centre": [0, 0, -0.03], "radius": 0.025, "thickness": 0.006, "axis": "x"}, "slot": "iron"},
        {"cylinder": {"a": [0, 0, -0.05], "b": [0, 0, -0.45], "radius": 0.012}, "slot": "iron"},
        {"lathe": {"profile": [[0.0, -0.4], [0.06, -0.45], [0.09, -0.6], [0.12, -0.75], [0.07, -0.85], [0.03, -1.0], [0.0, -1.05]]}, "slot": "brass"},
        dict(arm, repeat={"around": 6}),
        {"lathe": {"profile": [[0.035, 0], [0.045, 0.03], [0.03, 0.05]]}, "at": [0.55, 0, -0.6], "slot": "brass", "repeat": {"around": 6}},
        {"sphere": {"centre": [0.55, 0, -0.5], "radius": 0.065}, "slot": "glass", "repeat": {"around": 6}},
        {"sphere": {"centre": [0.55, 0, -0.51], "radius": 0.022}, "slot": "filament", "repeat": {"around": 6}},
        {"cylinder": {"a": [0.55, 0, -0.58], "b": [0.55, 0, -0.5], "radius": 0.006}, "slot": "brass", "repeat": {"around": 6}},
        {"tube": {"path": [[0.05, 0, -0.55], [0.22, 0, -0.56], [0.3, 0, -0.5], [0.32, 0, -0.42]], "radius": 0.011}, "slot": "brass", "repeat": {"around": 4, "start": 30}},
        {"sphere": {"centre": [0.32, 0, -0.38], "radius": 0.05}, "slot": "glass", "repeat": {"around": 4, "start": 30}},
        {"sphere": {"centre": [0.32, 0, -0.38], "radius": 0.018}, "slot": "filament", "repeat": {"around": 4, "start": 30}},
        {"cylinder": {"a": [0.32, 0, -0.43], "b": [0.32, 0, -0.38], "radius": 0.005}, "slot": "brass", "repeat": {"around": 4, "start": 30}},
        {"torus": {"centre": [0, 0, -0.72], "radius": 0.42, "thickness": 0.008, "axis": "z"}, "slot": "brass"},
    ]
    return spec("prop_hall_chandelier", p, {"brass": BRASS, "iron": IRON, "glass": GLASS, "filament": FILAMENT}, max_tri=40000, max_dim=1.3, base=False)


def ship_wheel() -> dict:
    """A ship's wheel hung on the wall as a trophy (back on y = 0)."""
    p = [
        {"torus": {"centre": [0, -0.06, 0], "radius": 0.3, "section": [[-0.025, -0.02], [0.025, -0.02], [0.025, 0.02], [-0.025, 0.02]], "axis": "y"}, "slot": "walnut"},
        {"cylinder": {"a": [0, -0.06, 0], "b": [0, -0.06, 0.44], "radius": 0.016}, "slot": "walnut", "rotate": [0, 0, 0], "repeat": {"around": 8}},
        {"cylinder": {"a": [0, -0.11, 0], "b": [0, 0.0, 0], "radius": 0.07}, "slot": "brass"},
        {"cylinder": {"a": [0, -0.12, 0], "b": [0, -0.11, 0], "radius": 0.05}, "slot": "brass"},
    ]
    # The spokes run in the wheel's plane (x-z): turn the "around Z" repeat into one about Y.
    p[1] = {"group": [{"cylinder": {"a": [0, 0, 0], "b": [0.44, 0, 0], "radius": 0.016}, "slot": "walnut", "repeat": {"around": 8}}],
            "rotate": [90, 0, 0], "at": [0, -0.06, 0]}
    p.append({"group": [{"lathe": {"profile": [[0.022, 0], [0.025, 0.04], [0.015, 0.09], [0.0, 0.1]]}, "rotate": [0, 90, 0], "at": [0.44, 0, 0],
                         "slot": "walnut", "repeat": {"around": 8}}], "rotate": [90, 0, 0], "at": [0, -0.06, 0]})
    return spec("prop_hall_wheel", p, {"walnut": WALNUT, "brass": BRASS}, max_tri=30000, max_dim=1.2, base=False)


def valve() -> dict:
    """A pipe valve with a pressure gauge, set on a horizontal pipe along a wall
    (the pipe's axis is x, through the origin, back of the bracket on y = 0)."""
    p = [
        {"box": {"lower": [-0.05, -0.02, -0.06], "upper": [0.05, 0.0, 0.06]}, "slot": "iron"},
        {"cylinder": {"a": [-0.12, -0.09, 0], "b": [0.12, -0.09, 0], "radius": 0.045}, "slot": "copper"},
        {"cylinder": {"a": [0, -0.02, 0], "b": [0, -0.09, 0], "radius": 0.02}, "slot": "iron"},
        {"lathe": {"profile": [[0.05, 0], [0.05, 0.08], [0.03, 0.12]]}, "at": [0, -0.09, 0.02], "slot": "brass"},
        {"cylinder": {"a": [0, -0.09, 0.12], "b": [0, -0.09, 0.22], "radius": 0.012}, "slot": "brass"},
        {"torus": {"centre": [0, -0.09, 0.22], "radius": 0.06, "thickness": 0.009, "axis": "z"}, "slot": "iron"},
        {"group": [{"cylinder": {"a": [0, 0, 0], "b": [0.06, 0, 0], "radius": 0.006}, "slot": "iron", "repeat": {"around": 4}}], "at": [0, -0.09, 0.22]},
        # The gauge on a short riser.
        {"cylinder": {"a": [0.09, -0.09, 0.03], "b": [0.09, -0.09, 0.12], "radius": 0.01}, "slot": "brass"},
        {"cylinder": {"a": [0.09, -0.11, 0.2], "b": [0.09, -0.07, 0.2], "radius": 0.075}, "slot": "brass"},
        {"cylinder": {"a": [0.09, -0.115, 0.2], "b": [0.09, -0.11, 0.2], "radius": 0.064}, "slot": "face"},
        {"box": {"size": [0.004, 0.003, 0.05]}, "rotate": [0, 40, 0], "at": [0.105, -0.117, 0.215], "slot": "iron"},
    ]
    return spec("prop_hall_valve", p, {"iron": IRON, "copper": COPPER, "brass": BRASS, "face": FACE}, max_tri=20000, max_dim=0.5, base=False)


def frame() -> dict:
    """An old map in a gilt frame (back on y = 0), 0.9 m by 0.7 m."""
    w, h = 0.9, 0.7
    p = [
        {"extrude": {"outline": [[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]], "height": 0.04,
                     "holes": [[[-w / 2 + 0.07, -h / 2 + 0.07], [w / 2 - 0.07, -h / 2 + 0.07], [w / 2 - 0.07, h / 2 - 0.07], [-w / 2 + 0.07, h / 2 - 0.07]]],
                     "bevel": 0.01},
         "rotate": [90, 0, 0], "slot": "gilt"},
        {"box": {"lower": [-w / 2 + 0.05, -0.015, -h / 2 + 0.05], "upper": [w / 2 - 0.05, -0.005, h / 2 - 0.05]}, "slot": "map", "bevel": False},
    ]
    return spec("prop_hall_frame", p, {"gilt": GILT, "map": MAP}, max_tri=20000, max_dim=1.0, base=False)


def main() -> None:
    for s in (bookshelf(), cabinet(), orrery(), globe(), telescope(), palm(), armchair(), chandelier(), ship_wheel(), valve(), frame()):
        path = SPECS / f"{s['id']}.json"
        path.write_text(json.dumps(s, indent=1) + "\n", encoding="utf-8")
        print(path.relative_to(SPECS.parents[1]))


if __name__ == "__main__":
    main()
