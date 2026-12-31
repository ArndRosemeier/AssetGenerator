#!/usr/bin/env python3
"""The wooden letter fish of Sylvaris that nobody fetched (Solvane, the dead-letter tree).

    python tools/props/letter_fish.py

Writes `prop_letter_fish_hung`: strings of wooden fish under the bare branches and in the hollow
of `prop_letter_tree`, in that tree's own coordinates, so both stand at the same place with the
same turn and scale. And `prop_letter_fish_strewn`: a few that fell, one broken open with its letter.
Reads the tree's mesh to find where a string can hang free. Same tree, same fish.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from blender.generators.mesh_source import _prepare  # noqa: E402
from blender.lib.spec import load_spec  # noqa: E402

SPECS = ROOT / "assets" / "specs"
TREE = "prop_letter_tree"

WOOD = {
    "base_color": [0.5, 0.46, 0.39, 1], "roughness": 0.86, "metallic": 0.0,
    "pattern": {"layers": [
        {"grain": {"color": [0.27, 0.23, 0.18], "spacing": 0.018, "axis": "y", "warp": 1.6, "amount": 0.7}},
        {"mottle": {"color": [0.62, 0.61, 0.57], "scale": 9, "stretch": [1, 1, 5], "coverage": 0.45, "amount": 0.7}},
        {"mottle": {"color": [0.17, 0.2, 0.09], "scale": 5, "coverage": 0.2, "seed": 4, "amount": 0.6}},
        {"edges": {"color": [0.56, 0.5, 0.41], "radius": 0.02, "breakup": 0.6, "amount": 0.6}},
    ]},
}
# The blue of the harbour's post, worn off where a fish rubbed.
PAINT = {
    "base_color": [0.13, 0.29, 0.42, 1], "roughness": 0.78, "metallic": 0.0,
    "pattern": {"layers": [
        {"mottle": {"color": [0.52, 0.48, 0.4], "scale": 11, "stretch": [1, 1, 4], "coverage": 0.42, "contrast": 4, "seed": 2}},
        {"mottle": {"color": [0.28, 0.45, 0.55], "scale": 6, "coverage": 0.4, "seed": 9, "amount": 0.6}},
        {"edges": {"color": [0.5, 0.44, 0.35], "radius": 0.025, "breakup": 0.5, "amount": 0.8}},
    ]},
}
STRING = {"base_color": [0.3, 0.26, 0.19, 1], "roughness": 0.95, "metallic": 0.0}
PAPER = {
    "base_color": [0.62, 0.54, 0.39, 1], "roughness": 0.9, "metallic": 0.0,
    "pattern": {"layers": [{"mottle": {"color": [0.36, 0.28, 0.17], "scale": 9, "coverage": 0.4, "amount": 0.7}}]},
}


def fish(slot: str, length: float, sides: int) -> list[dict]:
    """A fish with its nose at the origin and its tail down, flat across Y."""
    s = length
    body = [[-0.86, 0.012, 0.03], [-0.7, 0.03, 0.06], [-0.45, 0.062, 0.125], [-0.22, 0.066, 0.135], [-0.07, 0.044, 0.085], [0, 0.012, 0.022]]
    tail = [[-0.03, 0.1], [0.03, 0.1], [0.13, -0.14], [0.02, -0.06], [-0.11, -0.14]]
    fin = [[0.0, 0.1], [0.11, -0.06], [0.0, -0.08]]

    def plate(outline, at, thick, turn=0):
        return {"extrude": {"outline": [[x * s, y * s] for x, y in outline], "height": thick * s},
                "rotate": [90, 0, turn], "at": [a * s for a in at], "slot": slot}

    return [
        {"loft": {"sections": [[z * s, y * s, x * s] for z, y, x in body]}, "slot": slot, "segments": sides},
        plate(tail, [0, 0.012, -0.88], 0.024),
        plate(fin, [0.11, 0.008, -0.42], 0.016),
        plate([[-x, y] for x, y in reversed(fin)], [-0.1, 0.008, -0.3], 0.016),
    ]


def tree_surface(spacing: float = 0.12) -> np.ndarray:
    """Points all over the tree as the finished prop has it: metres, Z up, foot at 0."""
    points, triangles, _, _ = _prepare(load_spec(SPECS / f"{TREE}.json"))
    a, b, c = (points[triangles[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    rng = np.random.default_rng(7)
    pick = rng.choice(len(area), int(area.sum() / spacing**2) + 1, p=area / area.sum())
    u, v = np.sqrt(rng.random(len(pick))), rng.random(len(pick))
    return a[pick] * (1 - u)[:, None] + b[pick] * (u * (1 - v))[:, None] + c[pick] * (u * v)[:, None]


def hung(surface: np.ndarray, count: int, seed: int, among: np.ndarray, apart: float, found: list) -> list[tuple[list[float], float, float]]:
    """Where `count` more strings hang from the points `among`: (upper end, how long the string is, the fish's length).
    Nothing touches the wood, and no two hang nearer than `apart`."""
    rng = random.Random(seed)
    top = surface[:, 2].max()
    order = list(np.flatnonzero(among))
    most = len(found) + count
    rng.shuffle(order)
    for i in order:
        x, y, z = (float(v) for v in surface[i])
        length = rng.uniform(0.65, 0.95)
        if z < 0.24 * top or any(math.dist((x, y), p[0][:2]) < apart for p in found):
            continue
        # Its string leaves the wood downwards: nothing of the tree within reach below.
        below = surface[(np.hypot(surface[:, 0] - x, surface[:, 1] - y) < 0.3) & (surface[:, 2] < z - 0.35)]
        clear = z - (float(below[:, 2].max()) if len(below) else 0.0)
        # Over the head of who walks there, but some hang low enough to touch.
        room = min(clear - length - 0.35, z - length - (1.5 if rng.random() < 0.3 else 2.6))
        if room < 0.5:
            continue
        found.append(([x, y, z], rng.uniform(0.45, 1.0) * min(room, 5.0), length))
        if len(found) == most:
            break
    return found


def write(name: str, pieces: list[dict], triangles: int, lods: list[dict]) -> None:
    slots = {"wood": WOOD, "paint": PAINT, "string": STRING, "paper": PAPER}
    used = json.dumps(pieces)
    spec = {
        "spec_version": 1, "id": name, "generator": "prop.assembly",
        "materials": {k: m for k, m in slots.items() if f'"slot": "{k}"' in used},
        "params": {"pieces": pieces, "settle": False},
        "qa": {"max_triangles": triangles, "require_uvs": True, "require_manifold": True, "require_origin_at_base": False, "max_dimension_m": 30.0},
        "textures": {"max_size": 512},
        "lods": lods,
    }
    (SPECS / f"{name}.json").write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8")
    print(name, len(pieces), "pieces")


def swag(places: list, sides: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for (x, y, z), string, length in places:
        slot = "paint" if rng.random() < 0.45 else "wood"
        group = [*fish(slot, length, sides),
                 {"cylinder": {"a": [0, 0, -0.03], "b": [0, 0, string + 0.05], "radius": 0.009}, "slot": "string", "segments": 3}]
        out.append({"group": group, "rotate": [0, 0, round(rng.uniform(0, 360))], "at": [round(x, 3), round(y, 3), round(z - string, 3)]})
    return out


def main() -> None:
    surface = tree_surface()
    # The hollow looks to -Y: a curtain of them hangs in its arch, where one comes in.
    arch = (np.abs(surface[:, 0]) < 2.6) & (surface[:, 1] < 0.6) & (surface[:, 2] < 6.5)
    places = hung(surface, 34, 5, arch, 0.33, [])
    places = hung(surface, 84, 11, np.ones(len(surface), bool), 0.42, places)
    write("prop_letter_fish_hung", swag(places, 7, 3), 17500, [
        {"max_triangles": 11000, "params": {"pieces": swag(places, 4, 3), "settle": False}},
        {"max_triangles": 5500, "params": {"pieces": swag(places[::2], 4, 3), "settle": False}},
    ])
    rng = random.Random(5)
    lying = []
    for k in range(5):
        a, r = k * 1.256 + rng.uniform(-0.3, 0.3), rng.uniform(0.35, 0.95)
        lying.append({"group": fish("paint" if k % 2 else "wood", rng.uniform(0.55, 0.75), 8), "rotate": [90 + rng.uniform(-8, 8), 0, rng.uniform(0, 360)],
                      "at": [r * math.cos(a), r * math.sin(a), 0.06]})
    # One came apart: its letter lies beside it.
    lying += [{"box": {"size": [0.26, 0.19, 0.012]}, "rotate": [6, -5, 24], "at": [0.05, -0.1, 0.03], "slot": "paper"},
              {"box": {"size": [0.2, 0.15, 0.01]}, "rotate": [-9, 7, 71], "at": [0.21, 0.05, 0.035], "slot": "paper"}]
    write("prop_letter_fish_strewn", lying, 1600, [])


if __name__ == "__main__":
    main()
