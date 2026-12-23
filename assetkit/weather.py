"""Pattern layers painted over a generated model's own colour map: grime, soot, sun bleach and dust
on a `mesh.source` asset, by the same layers a kit material uses (`mottle`, `gradient`, `facing`,
`cavities`, `edges`, `spots`, ...).

A model from a picture comes with one colour map, often cleaner and paler than its concept. Its
material in the spec may carry a `pattern`; each layer then paints over that map where its mask
says, at the 3D point each texel maps to (the kit frame: metres, Z up, the asset on Z = 0), so a
`gradient` from z 0.0 to 0.4 puts dirt on the bottom 40 cm whatever the UV layout. A layer's
`roughness` changes the metallic-roughness map's green channel the same way. Relief needs an exact
shape, which a source has not, so `relief` is refused here.
"""

from __future__ import annotations

import numpy as np

from assetkit import png
from assetkit.asset import Textures
from assetkit.material import Pattern, Surface, _creases_at, _mask
from assetkit.texbake import _rasterize, from_srgb, to_srgb

CHUNK = 400_000  # texels evaluated at once: keeps the noise layers' working arrays small


class WeatherError(ValueError):
    """A pattern that cannot paint over a source's map."""


def weather(
    vertices: np.ndarray, triangles: np.ndarray, uvs: np.ndarray, textures: Textures, pattern: Pattern
) -> Textures:
    """`textures` with `pattern` painted over its colour (and roughness) map. `vertices` (V, 3) in
    the kit frame, `triangles` (T, 3), `uvs` (V, 2) per vertex in glTF's convention (v down the
    image, as the map's rows run)."""
    if any(layer.relief for layer in pattern.layers):
        raise WeatherError("a pattern over a source's map cannot carry `relief` (a source has no exact shape)")
    image = png.decode(textures.color)
    size = image.shape[0]
    if image.shape[1] != size:
        raise WeatherError(f"the source's colour map is {image.shape[1]}x{size}: only square maps are weathered")
    corner_uv = np.asarray(uvs, dtype=np.float64)[np.asarray(triangles, dtype=np.int64)]
    tri, bary = _rasterize(corner_uv, size)
    hit = np.nonzero(tri >= 0)[0]
    surface = Surface(np.asarray(vertices, dtype=np.float64), np.asarray(triangles, dtype=np.int64))

    flat = image.reshape(-1, 3)
    rough_image = None
    if textures.metallic_roughness is not None and any(layer.roughness is not None for layer in pattern.layers):
        rough_image = png.decode(textures.metallic_roughness)
        if rough_image.shape[:2] != image.shape[:2]:
            raise WeatherError("the source's roughness map is not the size of its colour map")
    rough_flat = None if rough_image is None else rough_image.reshape(-1, 3)

    for start in range(0, len(hit), CHUNK):
        pick = hit[start : start + CHUNK]
        points, bend, normals = surface.at(tri[pick], bary[pick])
        creases = _creases_at(surface, points)
        color = from_srgb(flat[pick])
        rough = None if rough_flat is None else rough_flat[pick, 1].copy()
        for layer in pattern.layers:
            m = _mask(layer, points, bend, normals, creases) * layer.amount
            color += (np.asarray(layer.color) - color) * m[:, None]
            if rough is not None and layer.roughness is not None:
                rough += (layer.roughness - rough) * m
        flat[pick] = to_srgb(np.clip(color, 0.0, 1.0))
        if rough is not None:
            rough_flat[pick, 1] = np.clip(rough, 0.0, 1.0)

    return Textures(
        color=png.encode(flat.reshape(image.shape)),
        metallic_roughness=textures.metallic_roughness if rough_image is None else png.encode(rough_image),
        normal=textures.normal,
        emissive=textures.emissive,
        emissive_strength=textures.emissive_strength,
    )
