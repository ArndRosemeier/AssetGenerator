"""Mesh steps between the field and the skin: smoothing, curvature, shrinking and unwrapping."""

from __future__ import annotations

import numpy as np
from scipy import sparse


def adjacency(n, f):
    i = np.concatenate([f[:, 0], f[:, 1], f[:, 2], f[:, 1], f[:, 2], f[:, 0]])
    j = np.concatenate([f[:, 1], f[:, 2], f[:, 0], f[:, 0], f[:, 1], f[:, 2]])
    a = sparse.coo_matrix((np.ones(len(i), np.float32), (i, j)), (n, n)).tocsr()
    a.data[:] = 1
    return sparse.diags(1 / np.maximum(np.asarray(a.sum(1)).ravel(), 1)) @ a


def normals(v, f):
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    n = np.stack([sum(np.bincount(f[:, k], fn[:, c], len(v)) for k in range(3)) for c in range(3)], 1)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)


def smooth(v, a, rounds, amount):
    """`amount` 0..1 per vertex: how much of each round it takes. Taubin's pair of steps, so it does not shrink."""
    amount = np.asarray(amount)[:, None]
    for _ in range(rounds):
        v = v + 0.5 * amount * (a @ v - v)
        v = v - 0.52 * amount * (a @ v - v)
    return v


def spread(x, a, rounds):
    for _ in range(rounds):
        x = 0.5 * x + 0.5 * (a @ x)
    return x
