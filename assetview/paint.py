"""Surface colour per pixel: material patterns (kit assets) or baked textures (shipped .glb).

The sheet's material views colour each pixel by what lies there, not by one value per
material: a kit asset evaluates its patterns at the pixel's surface point (no Blender, no
UVs); a shipped file samples its base colour texture through its UVs. Either way the sheet
shows the surface that ships.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from assetkit.material import Surface, coverage, detail_normals, evaluate
from assetkit.png import decode as png_decode
from assetkit.texbake import SlotLook, from_srgb


class PatternPaint:
    """Patterns evaluated on the model's own (welded) mesh."""

    def __init__(
        self,
        positions: np.ndarray,
        triangles: np.ndarray,
        tri_slot: np.ndarray,
        looks: Sequence[SlotLook],
        origins: Sequence[tuple[float, float, float]],
        shapes: Sequence[object] | None = None,
    ) -> None:
        self.surface = Surface(positions, triangles)
        self.tri_slot = tri_slot
        self.looks = looks
        self.origins = origins  # per slot
        self.shapes = shapes or [None] * len(looks)  # per slot: its part's exact shape, or None

    def detailed(self) -> bool:
        """Whether some slot has detail beyond the mesh (an exact shape, or relief)."""
        return any(s is not None for s in self.shapes) or any(
            look.pattern is not None and any(x.relief for x in look.pattern.layers) for look in self.looks
        )

    def normals(self, tri: np.ndarray, bary: np.ndarray, base: np.ndarray) -> np.ndarray:
        """The finished surface's normals (exact shape, relief) where the mesh's are `base`."""
        out = base.copy()
        slot = self.tri_slot[tri]
        for s, look in enumerate(self.looks):
            pick = np.nonzero(slot == s)[0]
            if len(pick) and (self.shapes[s] is not None or look.pattern is not None):
                out[pick] = detail_normals(
                    look.pattern,
                    self.surface,
                    tri[pick],
                    bary[pick],
                    base[pick],
                    self.origins[s],
                    self.shapes[s],  # type: ignore[arg-type]
                )
        return out

    def colors(self, tri: np.ndarray, bary: np.ndarray) -> np.ndarray:
        out = np.zeros((len(tri), 3))
        slot = self.tri_slot[tri]
        for s, look in enumerate(self.looks):
            pick = np.nonzero(slot == s)[0]
            if not len(pick):
                continue
            if look.pattern is None:
                out[pick] = look.base_color
            else:
                out[pick] = evaluate(
                    look.pattern,
                    self.surface,
                    tri[pick],
                    bary[pick],
                    look.base_color,
                    look.roughness,
                    self.origins[s],
                )[0]
        return out

    def report(self, slots: Sequence[str]) -> list[dict[str, object]]:
        """Per patterned slot, how much of its surface each layer paints, with what to look at:
        a layer under 1% does not show, one over 90% hides everything beneath it."""
        out: list[dict[str, object]] = []
        v, t = self.surface.vertices, self.surface.triangles
        area = 0.5 * np.sqrt((np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]) ** 2).sum(axis=1))
        tri_all, bary_all, weight_all = _even_samples(area)
        for s, look in enumerate(self.looks):
            pick = np.nonzero(self.tri_slot == s)[0]
            if look.pattern is None or not len(pick):
                continue
            take = np.nonzero(self.tri_slot[tri_all] == s)[0]
            shares = coverage(
                look.pattern, self.surface, tri_all[take], bary_all[take], self.origins[s], weight_all[take]
            )
            layers = [
                {"layer": layer.kind, "covers": round(c, 3)}
                for layer, c in zip(look.pattern.layers, shares, strict=True)
            ]
            # An `inside` layer paints small things on purpose (eyes, an emblem): it does not
            # show only when its shape misses the surface altogether.
            flags = [
                f"{d['layer']} (layer {i + 1}) does not show ({d['covers']:.0%})"
                for i, d in enumerate(layers)
                if (shares[i] <= 0.0 if look.pattern.layers[i].kind == "inside" else d["covers"] < 0.01)
            ]  # type: ignore[operator]
            flags += [
                f"{d['layer']} (layer {i + 1}) covers {d['covers']:.0%}: it hides the layers beneath"
                for i, d in enumerate(layers)
                if d["covers"] > 0.9
            ]  # type: ignore[operator]
            out.append({"slot": slots[s], "layers": layers, "flags": flags})
        return out


@dataclass
class TexturePaint:
    """Base colour textures sampled through per-corner UVs (glTF convention: v down)."""

    corner_uvs: np.ndarray  # (T, 3, 2)
    tri_slot: np.ndarray  # (T,)
    textures: Sequence[np.ndarray | None]  # per slot: (H, W, 3) linear, rows top first
    factors: np.ndarray  # (S, 3) linear base colour factors

    def colors(self, tri: np.ndarray, bary: np.ndarray) -> np.ndarray:
        slot = self.tri_slot[tri]
        out = self.factors[slot].copy()
        uv = (self.corner_uvs[tri] * bary[:, :, None]).sum(axis=1)
        for s, texture in enumerate(self.textures):
            if texture is None:
                continue
            pick = np.nonzero(slot == s)[0]
            h, w = texture.shape[:2]
            col = np.clip((uv[pick, 0] % 1.0) * w, 0, w - 1).astype(np.int64)
            row = np.clip((uv[pick, 1] % 1.0) * h, 0, h - 1).astype(np.int64)
            out[pick] *= texture[row, col]
        return out


def pixel_barycentrics(positions: np.ndarray, triangles: np.ndarray, pas: object) -> tuple[np.ndarray, ...]:
    """For a raster pass: the hit mask (H, W), and per hit pixel its triangle and barycentric
    weights there (perspective-correct)."""
    hit = pas.tri >= 0  # type: ignore[attr-defined]
    tri = pas.tri[hit]  # type: ignore[attr-defined]
    ys, xs = np.nonzero(hit)
    screen, close = pas.frame.project(positions)  # type: ignore[attr-defined]
    corners = screen[triangles[tri]]
    px, py = xs + 0.5, ys + 0.5
    (ax, ay), (bx, by), (cx, cy) = (corners[:, k].T for k in range(3))
    area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    area = np.where(np.abs(area) < 1e-12, 1e-12, area)
    w0 = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area
    w1 = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area
    w = np.clip(np.stack([w0, w1, 1.0 - w0 - w1], axis=1), 0.0, None)
    if not pas.frame.ortho:  # type: ignore[attr-defined]
        w = w * close[triangles[tri]]
    w /= np.maximum(w.sum(axis=1, keepdims=True), 1e-30)
    return hit, tri, w


def decode_png(data: bytes) -> np.ndarray:
    """An 8-bit RGB, RGBA, grey or grey-alpha PNG (not interlaced) as (H, W, 3) floats 0..1,
    rows top first (assetkit.png)."""
    return png_decode(data)


def glb_textures(glb: object) -> list[np.ndarray | None]:
    """Per glTF material, its base colour texture as linear (H, W, 3), or None."""
    doc = glb.doc  # type: ignore[attr-defined]
    out: list[np.ndarray | None] = []
    decoded: dict[int, np.ndarray | None] = {}  # materials of one part share one image
    for material in doc.get("materials", []):
        ref = material.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if ref is None:
            out.append(None)
            continue
        texture = doc["textures"][ref["index"]]
        # A WebP texture names its image in EXT_texture_webp (the kit creatures export WebP).
        source = texture.get("source", texture.get("extensions", {}).get("EXT_texture_webp", {}).get("source"))
        if source not in decoded:
            image = doc["images"][source]
            view = doc["bufferViews"][image["bufferView"]]
            start = view.get("byteOffset", 0)
            blob = glb.binary[start : start + view["byteLength"]]  # type: ignore[attr-defined]
            png = image.get("mimeType", "image/png") == "image/png"
            decoded[source] = from_srgb(decode_png(blob)) if png else None
        out.append(decoded[source])
    return out


SAMPLES = 200_000  # points the coverage report measures, spread evenly over the surface


def _even_samples(area: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Points spread evenly by area over all triangles (at least one each, a low-discrepancy
    set within each), as triangle indices, barycentric weights and the area each stands for:
    a worn edge a few millimetres wide registers on a large flat face too."""
    total = max(float(area.sum()), 1e-30)
    count = np.clip(np.ceil(area / total * SAMPLES), 1, 4096).astype(np.int64)
    tri = np.repeat(np.arange(len(area)), count)
    k = np.arange(len(tri)) - np.repeat(np.cumsum(count) - count, count)
    # The R2 sequence, folded into the triangle.
    u = (0.5 + k * 0.7548776662466927) % 1.0
    v = (0.5 + k * 0.5698402909980532) % 1.0
    flip = u + v > 1.0
    u, v = np.where(flip, 1.0 - u, u), np.where(flip, 1.0 - v, v)
    bary = np.stack([1.0 - u - v, u, v], axis=1)
    return tri, bary, area[tri] / count[tri]
