"""Work on maps baked from a full-detail model onto a reduced one (`blender/lib/rebake.py` renders
them): averaged down, spread over the seams, and normals turned into the frame a renderer uses.
Maps are (H, W, 4) floats whose alpha says where something was baked."""

from __future__ import annotations

import numpy as np

from assetkit.texbake import _rasterize


def in_uv_frame(
    points: np.ndarray, normals: np.ndarray, corners: np.ndarray, uv: np.ndarray, world: np.ndarray
) -> np.ndarray:
    """A baked map of normals in the object's own axes (0..1, alpha where baked) turned into a
    tangent-space one, with the frame a renderer takes from each face's UVs (no stored tangents):
    exactly undone when drawn, so the reduced mesh's facets do not show.

    `points` and `normals` (V, 3), triangles `corners` (T, 3) into them, `uv` (T, 3, 2) with v up,
    `world` (size, size, 4) with its first row at v = 0."""
    size = world.shape[0]
    face, weights = _rasterize(uv, size)
    flat = world.reshape(-1, 4)
    hit = np.nonzero((face >= 0) & (flat[:, 3] > 0))[0]
    f, w = face[hit], weights[hit]
    n = (normals[corners[f]] * w[..., None]).sum(axis=1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    p, t = points[corners[f]], uv[f]
    one, two, by_one, by_two = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    across, along = np.cross(two, n), np.cross(n, one)
    facing = np.sign((np.cross(one, two) * n).sum(axis=1, keepdims=True))
    tangent = (across * by_one[:, :1] + along * by_two[:, :1]) * facing
    bitangent = (across * by_one[:, 1:] + along * by_two[:, 1:]) * facing
    scale = np.sqrt(np.maximum((tangent**2).sum(axis=1), (bitangent**2).sum(axis=1)))
    scale = np.maximum(scale, 1e-20)[:, None]
    tangent, bitangent = tangent / scale, bitangent / scale

    m = flat[hit, :3] * 2.0 - 1.0
    # The part of m in the surface as x * tangent + y * bitangent (the two are not square).
    tt, bb, tb = (tangent**2).sum(axis=1), (bitangent**2).sum(axis=1), (tangent * bitangent).sum(axis=1)
    mt, mb = (m * tangent).sum(axis=1), (m * bitangent).sum(axis=1)
    det = np.maximum(tt * bb - tb * tb, 1e-3)
    local = np.stack([(mt * bb - mb * tb) / det, (mb * tt - mt * tb) / det, (m * n).sum(axis=1)], axis=1)
    # Where a fold of the raw model hid the reduced one, the ray met a back: light it as a slope.
    local[:, 2] = np.maximum(local[:, 2], 0.2)
    local /= np.linalg.norm(local, axis=1, keepdims=True)
    out = np.zeros_like(flat)
    out[hit, :3], out[hit, 3] = local * 0.5 + 0.5, 1.0
    return out.reshape(world.shape)


def shrink(pixels: np.ndarray, factor: int) -> np.ndarray:
    """(H, W, C) averaged over blocks of `factor`, counting only texels with alpha (the last channel)."""
    h, w, c = pixels.shape
    blocks = pixels.reshape(h // factor, factor, w // factor, factor, c)
    weight = blocks[..., -1:]
    total = weight.sum(axis=(1, 3))
    out = np.zeros((h // factor, w // factor, c), pixels.dtype)
    np.divide((blocks * weight).sum(axis=(1, 3)), total, out=out, where=total > 0)
    out[..., -1] = (total[..., 0] > 0).astype(pixels.dtype)
    return out


def widen(pixels: np.ndarray, texels: int) -> np.ndarray:
    """Each chart spread outwards by `texels`, every texel taking the mean of its neighbours with
    alpha: what a filtered lookup at a seam reads belongs to the chart itself."""
    for _ in range(texels):
        known = np.pad(pixels[..., -1:] > 0, ((1, 1), (1, 1), (0, 0))).astype(pixels.dtype)
        values = np.pad(pixels, ((1, 1), (1, 1), (0, 0))) * known
        total, count = np.zeros_like(pixels), np.zeros_like(pixels[..., :1])
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                window = (slice(dy, dy + pixels.shape[0]), slice(dx, dx + pixels.shape[1]))
                total += values[window]
                count += known[window]
        grown = np.divide(total, count, out=np.zeros_like(pixels), where=count > 0)
        grown[..., -1] = (count[..., 0] > 0).astype(pixels.dtype)
        pixels = np.where(pixels[..., -1:] > 0, pixels, grown)
    return pixels


def fill(pixels: np.ndarray) -> np.ndarray:
    """Texels without alpha take the average of the nearest ones that have it, coarser and coarser
    the farther away: no black bleeds over a seam, near or in the distance."""
    if pixels.shape[0] == 1 or pixels[..., -1].min() > 0:
        return pixels
    coarse = fill(shrink(pixels, 2))
    spread = coarse.repeat(2, axis=0).repeat(2, axis=1)
    return np.where(pixels[..., -1:] > 0, pixels, spread)
