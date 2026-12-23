"""The parts of a generated model that give light: lamp glass, crystals, amber, glowing caps.

A model from a picture is one surface with one colour map, so a lantern's glass cannot be a slot of
its own. `params.glow` of a `mesh.source` spec picks the glowing texels by their colour and height
and writes them to an emissive map:

    "glow": {"hue": [190, 230], "saturation": [0.1, 1], "value": [0.5, 1], "above": 1.5, "strength": 3}

`hue` in degrees, `saturation` and `value` 0 to 1 (each `[from, to]`, optional: any), `above` in
metres over the asset's foot (optional), `strength` how bright the map's colours glow (linear, 1 is
a plain white surface in full light). The colour the light has is the surface's own.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from assetkit import png
from assetkit.asset import Textures
from assetkit.material import Surface
from assetkit.texbake import _rasterize

SOFT = 0.06  # the share over which a mask's edge fades, so the glow does not end in a pixel stair


class GlowError(ValueError):
    """A glow that picks nothing, or a map it cannot read."""


def glow(
    vertices: np.ndarray,
    triangles: np.ndarray,
    uvs: np.ndarray,
    textures: Textures,
    *,
    hue: tuple[float, float] = (0.0, 360.0),
    saturation: tuple[float, float] = (0.0, 1.0),
    value: tuple[float, float] = (0.0, 1.0),
    above: float | None = None,
    strength: float,
) -> Textures:
    """`textures` with an emissive map: the colour map where the texel's colour and height match."""
    image = png.decode(textures.color)
    size = image.shape[0]
    if image.shape[1] != size:
        raise GlowError(f"the source's colour map is {image.shape[1]}x{size}: only square maps can glow")
    rgb = image.reshape(-1, 3)
    high, low = rgb.max(axis=1), rgb.min(axis=1)
    mask = _within(high, value) * _within((high - low) / np.maximum(high, 1e-6), saturation)
    if hue[1] - hue[0] < 360.0:
        mask *= _within(_hue(rgb, high, low) / 360.0, (hue[0] / 360.0, hue[1] / 360.0))
    if above is not None:
        corner_uv = np.asarray(uvs, dtype=np.float64)[np.asarray(triangles, dtype=np.int64)]
        tri, bary = _rasterize(corner_uv, size)
        hit = np.nonzero(tri >= 0)[0]
        surface = Surface(np.asarray(vertices, dtype=np.float64), np.asarray(triangles, dtype=np.int64))
        points, _, _ = surface.at(tri[hit], bary[hit])
        lifted = np.zeros(len(mask))
        lifted[hit] = points[:, 2] >= above
        mask *= lifted
    if mask.max() < 0.5:
        raise GlowError("nothing on the model matches: widen hue, saturation, value or above")
    lit = (rgb * mask[:, None]).reshape(image.shape)
    return replace(textures, emissive=png.encode(lit), emissive_strength=strength)


def _within(x: np.ndarray, span: tuple[float, float]) -> np.ndarray:
    """1 inside `span`, fading to 0 over `SOFT` beyond it."""
    return np.clip(1.0 - np.maximum(span[0] - x, x - span[1]) / SOFT, 0.0, 1.0)


def _hue(rgb: np.ndarray, high: np.ndarray, low: np.ndarray) -> np.ndarray:
    spread = np.maximum(high - low, 1e-6)
    r, g, b = rgb.T
    turn = np.where(high == r, (g - b) / spread, np.where(high == g, 2.0 + (b - r) / spread, 4.0 + (r - g) / spread))
    return (turn * 60.0) % 360.0
