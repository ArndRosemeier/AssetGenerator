"""Forms as distance functions: small shapes, the ways to join them, and the mesh of their surface."""

from __future__ import annotations

import numpy as np
from skimage.measure import marching_cubes

from tools.beasts import mesh


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def union(*d, k=0.0):
    out = d[0]
    for x in d[1:]:
        out = np.minimum(out, x) if k <= 0 else smin(out, x, k)
    return out


def box(p, at, half, r=0.0, turn=None):
    q = p - np.asarray(at, float)
    if turn is not None:
        q = q @ np.asarray(turn, float).T  # rows of `turn` are the box's own axes
    q = np.abs(q) - (np.asarray(half, float) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r


def ellipsoid(p, at, radii, turn=None):
    q = p - np.asarray(at, float)
    if turn is not None:
        q = q @ np.asarray(turn, float).T
    r = np.asarray(radii, float)
    k0, k1 = np.linalg.norm(q / r, axis=1), np.linalg.norm(q / r**2, axis=1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def axes(y, z=None):
    """A frame (rows x, y, z) whose y looks along `y`, z as near `z` as it can."""
    y = np.asarray(y, float) / np.linalg.norm(y)
    z = np.array([0, 0, 1.0]) if z is None else np.asarray(z, float)
    if abs(z @ y) > 0.98:
        z = np.array([1.0, 0, 0])
    z = z - y * (z @ y)
    z /= np.linalg.norm(z)
    return np.stack([np.cross(y, z), y, z])


def cylinder(p, a, b, radius, r=0.0, inner=None):
    """From a to b with rounded rims; `inner` makes it a pipe."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    l = np.linalg.norm(b - a)
    d = (b - a) / l
    q = p - (a + b) / 2
    y = q @ d
    rad = np.linalg.norm(q - y[:, None] * d, axis=1)
    if inner is None:
        x = rad - (radius - r)
    else:
        x = np.abs(rad - (radius + inner) / 2) - ((radius - inner) / 2 - r)
    y = np.abs(y) - (l / 2 - r)
    return np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - r


def tube(p, path, radius):
    """A round hose along a path of points; returns distance and metres along it."""
    path = np.asarray(path, float)
    best, along, at = np.full(len(p), 1e9), np.zeros(len(p)), 0.0
    for a, b in zip(path, path[1:]):
        d = b - a
        l = np.linalg.norm(d)
        t = np.clip(((p - a) @ d) / l**2, 0, 1)
        e = np.linalg.norm(p - a - t[:, None] * d, axis=1)
        k = e < best
        best[k], along[k] = e[k], at + t[k] * l
        at += l
    return best - radius, along


def curve(points, n=40):
    """A smooth path (Catmull-Rom) through the points."""
    from scipy.interpolate import CubicSpline

    q = np.asarray(points, float)
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1) ** 0.5)])
    return CubicSpline(t, q)(np.linspace(0, t[-1], n))


def surface(fn, lo, hi, cell, coarse=6, relax=3):
    """The zero surface of `fn(points) -> distance`, evaluated only near it; vertices, triangles and true normals."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    big = cell * coarse
    dims = np.ceil((hi - lo) / big).astype(int) + 1
    at = lambda idx, c: lo + idx * c
    idx = np.stack(np.meshgrid(*[np.arange(d) for d in dims], indexing="ij"), -1).reshape(-1, 3)
    far = np.asarray(fn(at(idx, big)), np.float32).reshape(dims)
    reach = big * 1.9
    near = np.abs(far) < reach
    # Each island of near blocks gets a grid of its own, so that small things far apart cost little.
    from scipy import ndimage

    isles, _ = ndimage.label(near, np.ones((3, 3, 3)))
    vs, fs, count = [], [], 0
    for i, box_ in enumerate(ndimage.find_objects(isles)):
        block = far[box_]
        mine = isles[box_] == i + 1
        if min(block.shape) < 2:
            continue
        start, fine = np.array([x.start for x in box_]) * coarse, (np.array(block.shape) - 1) * coarse + 1
        sel = np.ix_(*[np.minimum((np.arange(m) + coarse // 2) // coarse, k - 1) for m, k in zip(fine, block.shape)])
        g, want = block[sel].copy(), mine[sel]
        g[~want] = np.copysign(reach, g[~want])
        pts = np.argwhere(want)
        for c in range(0, len(pts), 2_000_000):
            q = pts[c : c + 2_000_000]
            g[q[:, 0], q[:, 1], q[:, 2]] = fn(at(q + start, cell))
        if g.min() >= 0 or g.max() <= 0:
            continue
        v, f, _, _ = marching_cubes(g, 0.0)
        vs.append((v.astype(float) + start) * cell + lo)
        fs.append(f[:, ::-1].astype(np.int64) + count)
        count += len(v)
    v, f = np.vstack(vs), np.vstack(fs)
    a = mesh.adjacency(len(v), f)

    def gradient(q, e=cell * 0.5):
        k = np.stack([fn(q + d) - fn(q - d) for d in np.eye(3) * e], 1)
        return k / np.maximum(np.linalg.norm(k, axis=1, keepdims=True), 1e-9)

    for _ in range(relax):  # even out the slivers, then back onto the true surface
        n = gradient(v)
        move = a @ v - v
        v = v + 0.6 * (move - n * (move * n).sum(1, keepdims=True))
        d = np.asarray(fn(v))
        v = v - gradient(v) * np.clip(d, -cell, cell)[:, None]
    n = gradient(v)
    fn_ = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    if (fn_ * n[f[:, 0]]).sum() < 0:
        f = f[:, ::-1]
    return v, f, n
