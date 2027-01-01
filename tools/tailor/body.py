"""The body every garment is made on: Actors' base body (MakeHuman, CC0), its distance field and its limbs."""

from __future__ import annotations

import json
from functools import cached_property
from pathlib import Path

import numpy as np
from numba import njit, prange
from scipy import ndimage
from scipy.spatial import cKDTree

from tools.beasts.mesh import normals

TYPES = {"f32": np.float32, "u32": np.uint32, "u16": np.uint16, "i16": np.int16, "u8": np.uint8}


@njit(cache=True, parallel=True, fastmath=True)
def trilinear(g, lo, cell, p):
    out = np.empty(len(p), np.float32)
    nx, ny, nz = g.shape
    for i in prange(len(p)):
        x = min(max((p[i, 0] - lo[0]) / cell, 0.0), nx - 1.001)
        y = min(max((p[i, 1] - lo[1]) / cell, 0.0), ny - 1.001)
        z = min(max((p[i, 2] - lo[2]) / cell, 0.0), nz - 1.001)
        a, b, c = int(x), int(y), int(z)
        x -= a
        y -= b
        z -= c
        out[i] = (
            ((g[a, b, c] * (1 - z) + g[a, b, c + 1] * z) * (1 - y) + (g[a, b + 1, c] * (1 - z) + g[a, b + 1, c + 1] * z) * y) * (1 - x)
            + ((g[a + 1, b, c] * (1 - z) + g[a + 1, b, c + 1] * z) * (1 - y) + (g[a + 1, b + 1, c] * (1 - z) + g[a + 1, b + 1, c + 1] * z) * y) * x
        )
    return out


class Grid:
    def __init__(self, values, lo, cell):
        self.g, self.lo, self.cell = np.ascontiguousarray(values, np.float32), np.asarray(lo, float), float(cell)

    def __call__(self, p):
        return trilinear(self.g, self.lo, self.cell, np.ascontiguousarray(p, np.float64))

    def blurred(self, metres):
        """The field of a simpler body: hollows filled, bumps taken off."""
        return Grid(ndimage.gaussian_filter(self.g, metres / self.cell, mode="nearest"), self.lo, self.cell)


class Body:
    def __init__(self, pack: Path, cache: Path):
        m = json.loads((pack / "manifest.json").read_text())
        raw = (pack / m["blob"]).read_bytes()
        read = lambda q: np.frombuffer(raw, TYPES[q["type"]], q["count"], q["offset"])
        self.v = read(m["basePositions"]).reshape(-1, 3).astype(float)
        mesh = next(x for x in m["meshes"] if x["role"] == "body" and "indices" in x and x["source"]["kind"] == "base")
        f = read(mesh["baseIndex"])[read(mesh["indices"])].reshape(-1, 3).astype(np.int64)
        self.f = f
        self.joints, self.weights = read(m["skin"]["joints"]).reshape(-1, 4), read(m["skin"]["weights"]).reshape(-1, 4)
        bones = m["skeleton"]["bones"]
        self.names = [b["name"] for b in bones]
        self.parent = [b["parent"] for b in bones]
        self.head = {b["name"]: self.v[b["head"]["vertices"]].mean(0) for b in bones}
        self.tail = {b["name"]: self.v[b["tail"]["vertices"]].mean(0) for b in bones}
        self.cache = cache
        used = np.unique(f)
        self.floor, self.top = self.v[used, 1].min(), self.v[used, 1].max()
        self.skin = used

    @cached_property
    def field(self) -> Grid:
        """Signed distance to the skin (metres, inside negative), 4 mm grid."""
        file = self.cache / "body-field.npz"
        if file.exists():
            d = np.load(file)
            return Grid(d["g"], d["lo"], d["cell"])
        v, f = self.v, self.f
        n = normals(v, f)
        a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
        pts, nrm = [v[self.skin]], [n[self.skin]]
        k = 5  # points across each triangle (edges are 5 to 20 mm)
        for i in range(k + 1):
            for j in range(k + 1 - i):
                u, w = i / k, j / k
                pts.append(a * (1 - u - w) + b * u + c * w)
                nrm.append(n[f[:, 0]] * (1 - u - w) + n[f[:, 1]] * u + n[f[:, 2]] * w)
        pts, nrm = np.vstack(pts), np.vstack(nrm)
        cell, lo, hi = 0.004, v[self.skin].min(0) - 0.14, v[self.skin].max(0) + 0.14
        dims = np.ceil((hi - lo) / cell).astype(int)
        tree = cKDTree(pts)

        def signed(q):
            d, i = tree.query(q, workers=-1)
            return d * np.where(((q - pts[i]) * nrm[i]).sum(1) < 0, -1.0, 1.0)

        # Far from the skin a 16 mm grid is enough; the fine one is asked only near it.
        at = lambda dims, c: np.stack(np.meshgrid(*[lo[i] + np.arange(dims[i]) * c for i in range(3)], indexing="ij"), -1).reshape(-1, 3)
        rough = (dims + 3) // 4 + 1
        far = Grid(signed(at(rough, 4 * cell)).reshape(rough), lo, 4 * cell)
        q = at(dims, cell)
        g = far(q)
        near = np.abs(g) < 0.03
        g[near] = signed(q[near])
        g = g.reshape(dims).astype(np.float32)
        # The mouth, the nostrils and the eye holes leave pockets of the wrong sign: fill what is not joined to the outside.
        out, _ = ndimage.label(g > 0)
        g = np.where((g > 0) & (out != out[0, 0, 0]), -np.abs(g), g)
        np.savez(file, g=g, lo=lo, cell=cell)
        return Grid(g, lo, cell)

    def joint(self, name, side=1):
        """A joint on the wearer's left (+x); `side` -1 mirrors it."""
        p = self.head[name].copy()
        p[0] *= side
        return p


def segment(p, a, b):
    """Signed metres along a-b from a (not clamped), and the distance to its axis."""
    d = b - a
    l = np.linalg.norm(d)
    d = d / l
    q = p - a
    s = q @ d
    return s, np.linalg.norm(q - s[:, None] * d, axis=1), l


class Limb:
    """Coordinates along a bent limb: metres from the top, angle round it (0 = ahead for legs, outside for arms)."""

    def __init__(self, points, ahead, soft=0.05):
        self.p = [np.asarray(q, float) for q in points]
        self.ahead, self.soft = np.asarray(ahead, float), soft
        self.len = [np.linalg.norm(b - a) for a, b in zip(self.p, self.p[1:])]
        self.at = np.cumsum([0, *self.len])
        self.total = self.at[-1]

    def __call__(self, p):
        s, d, ang = [], [], []
        for i, (a, b) in enumerate(zip(self.p, self.p[1:])):
            t, r, l = segment(p, a, b)
            x = (b - a) / l
            u = self.ahead - x * (self.ahead @ x)
            u /= np.linalg.norm(u)
            w = np.cross(x, u)
            q = p - a
            clamp = np.maximum(np.maximum(-t, t - l), 0)
            s.append(self.at[i] + t)
            d.append(np.hypot(r, clamp))
            ang.append(np.stack([q @ u, q @ w], 1) / np.maximum(r, 1e-6)[:, None])
        s, d, ang = np.array(s), np.array(d), np.array(ang)
        best = d.min(0)
        w = np.exp(-((d - best) / 0.012))
        w /= w.sum(0)
        m = (ang * w[:, :, None]).sum(0)
        return (s * w).sum(0), best, np.arctan2(m[:, 1], m[:, 0])


def limbs(body: Body):
    j = body.joint
    return {
        "arm": Limb([j("upperarm_l"), j("lowerarm_l"), j("hand_l")], [1, 0.2, 0.5]),
        "leg": Limb([j("thigh_l"), j("calf_l"), j("foot_l")], [0, 0, 1]),
    }


def mirror(p):
    q = np.array(p, float)
    q[:, 0] = np.abs(q[:, 0])
    return q
