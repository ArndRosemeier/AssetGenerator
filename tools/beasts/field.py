"""Signed distance fields for big bodies, compiled: lofts, ellipsoids and round cones pressed together like clay.

A `Body` is a list of parts in the order a sculptor lays them on. Each part is added or carved with its own blend
`k`, and a mirrored part is made once for both sides. Axes are glTF's: +X the animal's left, +Y up, +Z forward; metres.
"""

from __future__ import annotations

import numpy as np
from numba import njit, prange

ELLIPSOID, CONE, LOFT = 0, 1, 2


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def spline(keys: np.ndarray, t: np.ndarray, u: np.ndarray) -> np.ndarray:
    """Monotone-enough cubic through `keys` at parameters `t`, read at `u`."""
    from scipy.interpolate import PchipInterpolator

    return PchipInterpolator(t, keys, axis=0)(u)


class Body:
    def __init__(self) -> None:
        self.kind, self.op, self.k, self.mirror, self.bound, self.data, self.names = [], [], [], [], [], [], []
        self.samples: list[np.ndarray] = []
        self.first = 0
        self.scale = 1.0
        """Sizes and blends given from here on are this many times as large (places are not)."""

    def _add(self, name, kind, op, k, mirror, bound, data):
        self.names.append(name)
        self.kind.append(kind)
        self.op.append(op)
        self.k.append(k)
        self.mirror.append(mirror)
        self.bound.append(bound)
        self.data.append(np.pad(np.asarray(data, float), (0, 16 - len(data))))

    def ellipsoid(self, name, centre, radii, forward=(0, 0, 1), up=(0, 1, 0), k=0.05, mirror=False, carve=False):
        """`radii` are (side, up, forward) in the frame given by `forward` and `up`."""
        radii, k = np.asarray(radii, float) * self.scale, k * self.scale
        w = unit(forward)
        u = unit(np.cross(up, w))
        v = np.cross(w, u)
        c = np.asarray(centre, float)
        self._add(name, ELLIPSOID, int(carve), k, mirror, [*c, max(radii), max(min(radii) / max(radii), 0.1)], [*c, *radii, *u, *v, *w])

    def cone(self, name, a, b, ra, rb, k=0.05, mirror=False, carve=False, flat=1.0, flat_axis=(1, 0, 0)):
        """A round cone. `flat` < 1 thins it along `flat_axis`."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        ra, rb, k = ra * self.scale, rb * self.scale, k * self.scale
        mid = (a + b) / 2
        self._add(name, CONE, int(carve), k, mirror, [*mid, np.linalg.norm(a - b) / 2 + max(ra, rb), min(flat, 1.0)],
                  [*a, *b, ra, rb, flat, *unit(flat_axis)])

    def loft(self, name, keys, k=0.05, mirror=False, carve=False, step=0.02, up=(0, 1, 0)):
        """Sections swept along a path: keys are [x, y, z, up, down, half width, exponent]."""
        keys = np.array(keys, float)
        keys[:, 3:6] *= self.scale
        k *= self.scale
        t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(keys[:, :3], axis=0), axis=1))])
        n = max(int(t[-1] / step), 8) + 1
        s = spline(keys, t, np.linspace(0, t[-1], n))
        tangent = np.gradient(s[:, :3], axis=0)
        tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
        side = np.cross(np.asarray(up, float), tangent)
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        above = np.cross(tangent, side)
        rows = np.hstack([s[:, :3], tangent, side, above, s[:, 3:7]])
        lo, hi = s[:, :3].min(0), s[:, :3].max(0)
        c = (lo + hi) / 2
        r = (np.linalg.norm(s[:, :3] - c, axis=1) + s[:, 3:6].max(1) * 1.42).max()
        self._add(name, LOFT, int(carve), k, mirror, [*c, r, 0.55], [self.first, n])
        self.samples.append(rows)
        self.first += n
        return rows

    def pack(self):
        rows = np.vstack(self.samples) if self.samples else np.zeros((1, 16))
        return (np.array(self.kind, np.int64), np.array(self.op, np.int64), np.array(self.k, float),
                np.array(self.mirror, np.bool_), np.array(self.bound, float), np.array(self.data, float), rows)


@njit(cache=True, fastmath=True)
def _part(kind, e, rows, x, y, z):
    if kind == ELLIPSOID:
        px, py, pz = x - e[0], y - e[1], z - e[2]
        u = px * e[6] + py * e[7] + pz * e[8]
        v = px * e[9] + py * e[10] + pz * e[11]
        w = px * e[12] + py * e[13] + pz * e[14]
        k0 = np.sqrt((u / e[3]) ** 2 + (v / e[4]) ** 2 + (w / e[5]) ** 2)
        k1 = np.sqrt((u / e[3] ** 2) ** 2 + (v / e[4] ** 2) ** 2 + (w / e[5] ** 2) ** 2)
        if k1 < 1e-9:
            return -min(e[3], e[4], e[5])
        return k0 * (k0 - 1.0) / k1
    if kind == CONE:
        ax, ay, az = e[0], e[1], e[2]
        dx, dy, dz = e[3] - ax, e[4] - ay, e[5] - az
        px, py, pz = x - ax, y - ay, z - az
        f = e[8]
        if f != 1.0:
            s = px * e[9] + py * e[10] + pz * e[11]
            g = s / f - s
            px, py, pz = px + g * e[9], py + g * e[10], pz + g * e[11]
        ll = dx * dx + dy * dy + dz * dz
        t = (px * dx + py * dy + pz * dz) / ll
        t = min(max(t, 0.0), 1.0)
        qx, qy, qz = px - t * dx, py - t * dy, pz - t * dz
        d = np.sqrt(qx * qx + qy * qy + qz * qz) - (e[6] + t * (e[7] - e[6]))
        return d * (f if f < 1.0 else 1.0)
    first, n = int(e[0]), int(e[1])
    best, at = 1e9, first
    for i in range(first, first + n, 3):
        d = (x - rows[i, 0]) ** 2 + (y - rows[i, 1]) ** 2 + (z - rows[i, 2]) ** 2
        if d < best:
            best, at = d, i
    lo, hi = max(first, at - 2), min(first + n - 1, at + 2)
    for i in range(lo, hi + 1):
        d = (x - rows[i, 0]) ** 2 + (y - rows[i, 1]) ** 2 + (z - rows[i, 2]) ** 2
        if d < best:
            best, at = d, i
    r = rows[at]
    px, py, pz = x - r[0], y - r[1], z - r[2]
    along = px * r[3] + py * r[4] + pz * r[5]
    other = at + 1 if along > 0 else at - 1
    over = 0.0
    if other < first or other >= first + n:
        f = 0.0
        over = abs(along)
        other = at
    else:
        o = rows[other]
        gap = np.sqrt((o[0] - r[0]) ** 2 + (o[1] - r[1]) ** 2 + (o[2] - r[2]) ** 2)
        f = min(abs(along) / max(gap, 1e-6), 1.0)
    o = rows[other]
    cx, cy, cz = r[0] + f * (o[0] - r[0]), r[1] + f * (o[1] - r[1]), r[2] + f * (o[2] - r[2])
    px, py, pz = x - cx, y - cy, z - cz
    s = px * (r[6] + f * (o[6] - r[6])) + py * (r[7] + f * (o[7] - r[7])) + pz * (r[8] + f * (o[8] - r[8]))
    u = px * (r[9] + f * (o[9] - r[9])) + py * (r[10] + f * (o[10] - r[10])) + pz * (r[11] + f * (o[11] - r[11]))
    up = r[12] + f * (o[12] - r[12])
    down = r[13] + f * (o[13] - r[13])
    half = r[14] + f * (o[14] - r[14])
    m = r[15] + f * (o[15] - r[15])
    tall = up if u > 0 else down
    q = ((abs(s) / half) ** m + (abs(u) / tall) ** m) ** (1.0 / m)
    length = np.sqrt(s * s + u * u)
    if q < 1e-4:
        d = -min(half, tall)
    else:
        d = (q - 1.0) * length / q
        # Flat sections: the radial distance overstates the true one.
        flat = min(half, tall) / max(half, tall)
        d *= 0.45 + 0.55 * flat if d < 0 else 0.6 + 0.4 * flat
    if over > 0:
        d = np.sqrt(max(d, 0.0) ** 2 + over * over) if d > 0 else max(d, over)
    return d


@njit(cache=True, fastmath=True)
def _at(kind, op, ks, mirror, bound, data, rows, x, y, z):
    d = 1e3
    for i in range(len(kind)):
        px = abs(x) if mirror[i] else x
        b = np.sqrt((px - bound[i, 0]) ** 2 + (y - bound[i, 1]) ** 2 + (z - bound[i, 2]) ** 2) - bound[i, 3]
        k = ks[i]
        if op[i] == 0:
            if b * bound[i, 4] > d + k:
                continue
            p = _part(kind[i], data[i], rows, px, y, z)
            h = max(k - abs(d - p), 0.0) / k
            d = min(d, p) - h * h * k * 0.25
        else:
            if -b * bound[i, 4] < d - k:
                continue
            p = -_part(kind[i], data[i], rows, px, y, z)
            h = max(k - abs(d - p), 0.0) / k
            d = max(d, p) + h * h * k * 0.25
    return d


@njit(cache=True, parallel=True, fastmath=True)
def distance(body, points):
    kind, op, ks, mirror, bound, data, rows = body
    out = np.empty(len(points))
    for i in prange(len(points)):
        out[i] = _at(kind, op, ks, mirror, bound, data, rows, points[i, 0], points[i, 1], points[i, 2])
    return out


@njit(cache=True, parallel=True, fastmath=True)
def gradient(body, points, h):
    kind, op, ks, mirror, bound, data, rows = body
    out = np.empty((len(points), 3))
    for i in prange(len(points)):
        x, y, z = points[i, 0], points[i, 1], points[i, 2]
        gx = gy = gz = 0.0
        for sx, sy, sz in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)):
            d = _at(kind, op, ks, mirror, bound, data, rows, x + sx * h, y + sy * h, z + sz * h)
            gx, gy, gz = gx + sx * d, gy + sy * d, gz + sz * d
        g = max(np.sqrt(gx * gx + gy * gy + gz * gz), 1e-12)
        out[i, 0], out[i, 1], out[i, 2] = gx / g, gy / g, gz / g
    return out


@njit(cache=True, parallel=True, fastmath=True)
def _grid(body, ox, oy, oz, nx, ny, nz, h):
    kind, op, ks, mirror, bound, data, rows = body
    out = np.empty((nx, ny, nz), np.float32)
    for i in prange(nx):
        for j in range(ny):
            for l in range(nz):
                out[i, j, l] = _at(kind, op, ks, mirror, bound, data, rows, ox + i * h, oy + j * h, oz + l * h)
    return out


def _near(pack, centre, size):
    """The parts that can shape the surface inside a block: the rest are left out there."""
    kind, op, k, mirror, bound, data, rows = pack
    c = np.repeat(centre[None], len(kind), 0)
    c[:, 0] = np.where(mirror, np.abs(c[:, 0]), c[:, 0])
    half = size * 0.87
    b = np.linalg.norm(c - bound[:, :3], axis=1) - bound[:, 3] - half
    keep = b * bound[:, 4] <= 2 * half + k
    return kind[keep], op[keep], k[keep], mirror[keep], bound[keep], data[keep], rows


def surface(body: Body, lo, hi, cell: float, block: int = 32):
    """The body's surface as a dense triangle mesh: marching cubes, only in the blocks it passes through."""
    from skimage.measure import marching_cubes

    pack = body.pack()
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    size = block * cell
    n = np.ceil((hi - lo) / size).astype(int)
    idx = np.stack(np.meshgrid(*[np.arange(c) for c in n], indexing="ij"), -1).reshape(-1, 3)
    centre = distance(pack, lo + (idx + 0.5) * size)
    idx = idx[np.abs(centre) < size * 1.5]
    verts, faces, total = [], [], 0
    for b in idx:
        at = lo + b * size
        g = _grid(_near(pack, at + size / 2, size), *at, block + 1, block + 1, block + 1, cell)
        if g.min() > 0 or g.max() < 0:
            continue
        g = np.where(np.abs(g) < 1e-7, np.float32(1e-7), g)
        v, f, _, _ = marching_cubes(g, 0.0)
        verts.append((b * block + v.astype(np.float64)))
        faces.append(f + total)
        total += len(v)
    v, f = np.vstack(verts), np.vstack(faces)
    _, first, inverse = np.unique(np.round(v * 4096).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    v, f = v[first] * cell + lo, inverse.reshape(-1)[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    # Outward winding.
    a, b, c = v[f[0::97, 0]], v[f[0::97, 1]], v[f[0::97, 2]]
    face = np.cross(b - a, c - a)
    if (face * gradient(pack, (a + b + c) / 3, cell * 0.3)).sum() < 0:
        f = f[:, ::-1]
    return v, f.astype(np.int32)


@njit(cache=True, parallel=True, fastmath=True)
def _one(kind, mirror, data, rows, points):
    out = np.empty(len(points))
    for i in prange(len(points)):
        x = abs(points[i, 0]) if mirror else points[i, 0]
        out[i] = _part(kind, data, rows, x, points[i, 1], points[i, 2])
    return out


def part_distance(body: Body, match, points):
    """Distance to the nearest of the parts whose name `match` accepts."""
    pack = body.pack()
    out = np.full(len(points), 1e3)
    for i, name in enumerate(body.names):
        if match(name):
            out = np.minimum(out, _one(pack[0][i], pack[3][i], pack[5][i], pack[6], points))
    return out


def without(body: Body, match):
    """The same body, packed, lacking the parts `match` accepts."""
    keep = np.array([not match(n) for n in body.names])
    return tuple(a[keep] for a in body.pack()[:6]) + (body.pack()[6],)


def occlusion(pack, points, normal, steps=(0.02, 0.05, 0.12, 0.28, 0.6)):
    """How much open air each point sees, 0..1, from the field along its normal."""
    total, weight, w = np.zeros(len(points)), 0.0, 1.0
    for s in steps:
        d = distance(pack, points + normal * s)
        total += w * np.clip((s * 0.9 - d) / s, 0, 1)
        weight += w
        w *= 0.8
    return 1 - total / weight
