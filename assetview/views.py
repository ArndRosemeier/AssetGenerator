"""Clean pictures of an asset, with nothing on them but the asset: for a reviewer who must not
be told what the inspection sheet's grids, labels and diagnostic colours would tell them.

    hero    perspective from front-right, a little above (the view the asset is judged by)
    back    perspective from back-left
    low     perspective from front-left, near eye level of a person beside it

Lit and coloured as it ships (patterns, smooth shading), on a plain background, anti-aliased.
"""

from __future__ import annotations

import numpy as np

from assetview.model import ViewModel
from assetview.paint import pixel_barycentrics
from assetview.raster import Camera, Pass, frame, rasterize
from assetview.sheet import _material_colors, _normals, _to_display, smooth_light

VIEWS: dict[str, Camera] = {
    "hero": Camera((-1.0, 1.25, -0.75), ortho=False),
    "back": Camera((1.0, -1.25, -0.6), ortho=False),
    "low": Camera((1.0, 1.1, -0.18), ortho=False),
}
PLAIN = np.array([0.46, 0.47, 0.49])


def clean_views(
    model: ViewModel, size: int = 640, names: tuple[str, ...] = tuple(VIEWS)
) -> dict[str, np.ndarray]:
    """One RGB image (display space, 0..1) per named view."""
    normals = _normals(model)
    images: dict[str, np.ndarray] = {}
    big = size * 2
    for name in names:
        pas = rasterize(model, frame(VIEWS[name], model.positions, big), big)
        image = _render(model, pas, normals, big)
        # Drawn at twice the size and averaged down: smooth edges, and glass (which the rasterizer
        # draws on every other pixel) blends with what lies behind it instead of showing a mesh.
        images[name] = image.reshape(size, 2, size, 2, 3).mean(axis=(1, 3))
    return images


def _render(model: ViewModel, pas: Pass, normals: np.ndarray, size: int) -> np.ndarray:
    image = np.empty((size, size, 3))
    image[:] = PLAIN
    hit = pas.tri >= 0
    if not hit.any():
        return image
    tri = pas.tri[hit]
    color = _material_colors(model)[model.tri_slot[tri]]
    if model.paint is not None:
        _, ptri, bary = pixel_barycentrics(model.positions, model.triangles, pas)
        color = np.maximum(_to_display(model.paint.colors(ptri, bary)), 0.16)
    image[hit] = color * smooth_light(model, pas, normals)[:, None]
    return image
