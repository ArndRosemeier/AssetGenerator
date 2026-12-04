"""Which faces of an asset nobody can ever see: inside closed parts, against each other, buried.

A face is seen when some direction shows it: looking at the asset from that direction (an
orthographic view), nothing lies in front of the face. Seen from 48 directions spread over the
whole sphere (or the upper half, for a prop that never leaves the ground), every face that no
view shows can go without changing any picture of the asset. Taken from blender-to-web's
"cut only what cannot be seen", where it removed 476,000 faces of one model with no visible
change; done here with the inspection sheet's rasterizer, so it needs no Blender.

Each view draws a depth buffer. A face counts as seen in a view when it wins a pixel, or when
one of its sample points (centre and three points towards its corners) is no further than the
nearest surface around that pixel: small faces that cover no pixel are kept that way. Every
doubt keeps the face. It is a measurement and a mask: nothing ships culled unless a step asks.

The result opens the mesh (QA wants closed parts), so culling belongs after QA, at export or
packing, and only for assets that never come apart or move relative to each other. A face seen
only through a narrow slot can be missed between directions: compare the pictures (`proof`).
"""

from __future__ import annotations

import math

import numpy as np

from assetview.model import ViewModel
from assetview.raster import Camera, frame, rasterize

DIRECTIONS = 48
SIZE = 512
SAMPLES = np.array(
    [[1 / 3, 1 / 3, 1 / 3], [4 / 6, 1 / 6, 1 / 6], [1 / 6, 4 / 6, 1 / 6], [1 / 6, 1 / 6, 4 / 6]]
)


def directions(count: int = DIRECTIONS, upper_only: bool = False) -> np.ndarray:
    """`count` view directions (where the eye looks) spread evenly over the sphere (a Fibonacci
    spiral); with `upper_only`, only eyes above the ground (looking down by 3 degrees or more)."""
    golden = math.pi * (3.0 - math.sqrt(5.0))
    result = []
    n = count * 2 if upper_only else count
    for i in range(n):
        z = 1.0 - 2.0 * (i + 0.5) / n
        r = math.sqrt(max(0.0, 1.0 - z * z))
        result.append((r * math.cos(golden * i), r * math.sin(golden * i), z))
    dirs = np.array(result)
    if upper_only:
        dirs = dirs[
            dirs[:, 2] <= -0.05
        ]  # forward points down: the eye is at least 3 degrees above the ground
    return dirs


def seen_faces(
    model: ViewModel, count: int = DIRECTIONS, size: int = SIZE, upper_only: bool = False
) -> np.ndarray:
    """Per triangle, whether any of the views shows it (True: keep)."""
    triangles = model.triangles
    seen = np.zeros(len(triangles), dtype=bool)
    corners = model.positions[triangles]  # (T, 3, 3)
    samples = np.einsum("sk,tkd->tsd", SAMPLES, corners).reshape(-1, 3)  # (T*4, 3)
    owner = np.repeat(np.arange(len(triangles)), len(SAMPLES))
    radius = float(np.linalg.norm(model.positions.max(axis=0) - model.positions.min(axis=0))) / 2
    for forward in directions(count, upper_only):
        up = (0.0, 0.0, 1.0) if abs(forward[2]) < 0.95 else (0.0, 1.0, 0.0)
        fr = frame(Camera(tuple(forward), up=up), model.positions, size)
        pas = rasterize(model, fr, size)
        won = pas.tri[pas.tri >= 0]
        seen[won] = True
        # The surface in front at each pixel, taken as the furthest of the drawn pixels around it
        # (3x3), so a sample is not hidden by its own triangle's slope across a pixel. A pixel
        # where nothing is drawn hides nothing.
        hit = pas.tri >= 0
        depth = np.where(hit, pas.closeness, np.inf)
        padded = np.pad(depth, 1, constant_values=np.inf)
        stack = [
            padded[1 + dy : 1 + dy + size, 1 + dx : 1 + dx + size] for dy in (-1, 0, 1) for dx in (-1, 0, 1)
        ]
        nearest = np.where(hit, np.min(np.stack(stack), axis=0), -np.inf)
        todo = ~seen[owner]
        if not todo.any():
            break
        screen, close = fr.project(samples[todo])
        px = np.floor(screen).astype(np.int64)
        inside = (px[:, 0] >= 0) & (px[:, 0] < size) & (px[:, 1] >= 0) & (px[:, 1] < size)
        tolerance = 2e-3 * radius  # metres: half a millimetre on a lantern (the 3x3 above covers slope)
        visible = np.zeros(len(px), dtype=bool)
        visible[inside] = close[inside] >= nearest[px[inside, 1], px[inside, 0]] - tolerance
        seen[owner[todo][visible]] = True
    return seen


def without(model: ViewModel, keep: np.ndarray) -> ViewModel:
    """The model with only the kept triangles (flat material colours: per-triangle paint is dropped)."""
    return ViewModel(
        positions=model.positions,
        triangles=model.triangles[keep],
        tri_slot=model.tri_slot[keep],
        slots=model.slots,
        slot_colors=model.slot_colors,
        real_edges=model.real_edges[keep],
        source=model.source,
        slot_alpha=model.slot_alpha,
        crease=None if model.crease is None else model.crease[keep],
        corner_normals=None if model.corner_normals is None else model.corner_normals[keep],
    )


def proof(model: ViewModel, keep: np.ndarray, size: int = 320) -> tuple[np.ndarray, int]:
    """Hero, back and low views of the whole model above the culled one, and how many pixels
    differ between them (0 is the goal)."""
    from assetview.views import clean_views

    # Both drawn with the whole model's normals: culling must not change shading where a hidden
    # face shared a vertex with a seen one (an export keeps the normals it had before the cut).
    whole = ViewModel(**{**model.__dict__, "paint": None, "corner_normals": _corner_normals(model)})
    before = clean_views(whole, size)
    after = clean_views(without(whole, keep), size)
    top = np.concatenate(list(before.values()), axis=1)
    bottom = np.concatenate(list(after.values()), axis=1)
    differ = int((np.abs(top - bottom).max(axis=2) > 0.02).sum())
    return np.concatenate([top, bottom], axis=0), differ


def _corner_normals(model: ViewModel) -> np.ndarray:
    """The normals the model is shaded with, per triangle corner (T, 3, 3): stored ones, or smooth
    with hard creases as the sheet draws them."""
    if model.corner_normals is not None and not np.isnan(model.corner_normals).any():
        return model.corner_normals
    from assetview.sheet import CREASE, _normals

    p, t = model.positions, model.triangles
    face = _normals(model)
    weighted = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    vertex = np.zeros_like(p)
    for k in range(3):
        np.add.at(vertex, t[:, k], weighted)
    vertex /= np.maximum(np.linalg.norm(vertex, axis=1, keepdims=True), 1e-12)
    corner = vertex[t]
    limit = model.crease if model.crease is not None else np.full(len(t), CREASE)
    keep = (corner * face[:, None, :]).sum(axis=2) >= limit[:, None]
    return np.where(keep[..., None], corner, face[:, None, :])
