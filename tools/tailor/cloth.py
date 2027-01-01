"""Cloth: a sewn shape is given more length than it has room for, then hangs and buckles over the body until it rests."""

from __future__ import annotations

import numpy as np
from numba import njit, prange

from tools.beasts import mesh


def edges_of(f):
    e = np.sort(np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    key = e[:, 0] * (f.max() + 1) + e[:, 1]
    _, first, inv = np.unique(key, return_index=True, return_inverse=True)
    return e[first], inv.ravel()


def bends_of(f):
    """Pairs of points facing each other over a shared edge."""
    e, inv = edges_of(f)
    opp = np.concatenate([f[:, 2], f[:, 0], f[:, 1]])
    order = np.argsort(inv, kind="stable")
    i, o = inv[order], opp[order]
    two = np.where(i[1:] == i[:-1])[0]
    return np.stack([o[two], o[two + 1]], 1)


@njit(cache=True)
def _colour(e, n):
    """Groups of constraints that share no point, so that each group can be solved on all cores."""
    used = np.zeros(n, np.uint64)
    c = np.zeros(len(e), np.int64)
    for i in range(len(e)):
        m = used[e[i, 0]] | used[e[i, 1]]
        k = 0
        while (m >> np.uint64(k)) & np.uint64(1):
            k += 1
        c[i] = k
        bit = np.uint64(1) << np.uint64(k)
        used[e[i, 0]] |= bit
        used[e[i, 1]] |= bit
    return c


def grouped(e, rest, stiff, push, n):
    c = _colour(e, n)
    o = np.argsort(c, kind="stable")
    return e[o].astype(np.int64), rest[o].astype(np.float64), stiff[o].astype(np.float64), push[o].astype(np.float64), np.concatenate([[0], np.cumsum(np.bincount(c))]).astype(np.int64)


@njit(cache=True, parallel=True, fastmath=True)
def _solve(x, w, e, rest, stiff, push, start):
    for g in range(len(start) - 1):
        for i in prange(start[g], start[g + 1]):
            a, b = e[i, 0], e[i, 1]
            dx, dy, dz = x[a, 0] - x[b, 0], x[a, 1] - x[b, 1], x[a, 2] - x[b, 2]
            l = (dx * dx + dy * dy + dz * dz) ** 0.5 + 1e-12
            c = l - rest[i]
            s = w[a] + w[b]
            if s == 0.0:
                continue
            k = (stiff[i] if c > 0 else push[i]) * c / l / s
            x[a, 0] -= w[a] * k * dx
            x[a, 1] -= w[a] * k * dy
            x[a, 2] -= w[a] * k * dz
            x[b, 0] += w[b] * k * dx
            x[b, 1] += w[b] * k * dy
            x[b, 2] += w[b] * k * dz


@njit(cache=True, parallel=True, fastmath=True)
def _collide(x, prev, w, g, lo, cell, gap, out, friction):
    """Out of the body by `gap` metres; no further from it than `out`."""
    nx, ny, nz = g.shape
    for i in prange(len(x)):
        if w[i] == 0:
            continue
        a = min(max((x[i, 0] - lo[0]) / cell, 1.0), nx - 2.001)
        b = min(max((x[i, 1] - lo[1]) / cell, 1.0), ny - 2.001)
        c = min(max((x[i, 2] - lo[2]) / cell, 1.0), nz - 2.001)
        ia, ib, ic = int(a), int(b), int(c)
        fa, fb, fc = a - ia, b - ib, c - ic
        v = 0.0
        gx = gy = gz = 0.0
        for p in range(2):
            wa = fa if p else 1 - fa
            for q in range(2):
                wb = fb if q else 1 - fb
                for r in range(2):
                    wc = fc if r else 1 - fc
                    k = g[ia + p, ib + q, ic + r]
                    v += wa * wb * wc * k
                    gx += (1 if p else -1) * wb * wc * k
                    gy += wa * (1 if q else -1) * wc * k
                    gz += wa * wb * (1 if r else -1) * k
        l = (gx * gx + gy * gy + gz * gz) ** 0.5 + 1e-9
        move = 0.0
        if v < gap[i]:
            move = gap[i] - v
        elif v > out[i]:
            move = out[i] - v
        if move != 0.0:
            x[i, 0] += gx / l * move
            x[i, 1] += gy / l * move
            x[i, 2] += gz / l * move
            if move > 0:  # skin and cloth rub
                for k in range(3):
                    x[i, k] -= friction * (x[i, k] - prev[i, k])


def drape(v, f, field, gap, *, grow=None, hold=None, out=None, steps=160, rounds=8, gravity=9.8, stretch=0.9, press=0.5, bend=0.12, friction=0.4, damp=0.06, dt=1 / 90, pressure=0.0, seed=1, quiet=True):
    """
    Let the cloth come to rest. `grow(edge middles, unit edge directions)` is the length each thread gets, as a
    factor; `hold` 0..1 per point (1 = sewn down); `gap`/`out` the nearest and furthest it may be from the skin.
    """
    n = len(v)
    e, _ = edges_of(f)
    d = v[e[:, 1]] - v[e[:, 0]]
    l = np.linalg.norm(d, axis=1)
    g = np.ones(len(e)) if grow is None else grow((v[e[:, 0]] + v[e[:, 1]]) / 2, d / l[:, None])
    b = bends_of(f)
    lb = np.linalg.norm(v[b[:, 1]] - v[b[:, 0]], axis=1)
    rest = l * g
    bg = np.ones(len(b)) if grow is None else grow((v[b[:, 0]] + v[b[:, 1]]) / 2, (v[b[:, 1]] - v[b[:, 0]]) / lb[:, None])
    s1 = grouped(e, rest, np.full(len(e), stretch), np.full(len(e), press), n)
    s2 = grouped(b, lb * bg, np.full(len(b), 0.0), np.full(len(b), bend), n)
    w = np.ones(n) if hold is None else 1.0 - np.clip(hold, 0, 1)
    gap = np.broadcast_to(np.asarray(gap, float), n).copy()
    out = np.full(n, 1.0) if out is None else np.broadcast_to(np.asarray(out, float), n).copy()
    a = mesh.adjacency(n, f)
    noise = np.random.default_rng(seed).normal(0, 1, n)
    for _ in range(6):
        noise = a @ noise
    x = v + mesh.normals(v, f) * (noise / noise.std() * 0.0006 * w)[:, None]
    vel = np.zeros_like(x)
    lo = np.asarray(field.lo, float)
    for t in range(steps):
        prev = x.copy()
        vel[:, 1] -= gravity * dt
        if pressure:
            vel += mesh.normals(x, f) * pressure * dt
        x = x + vel * dt * w[:, None]
        for _ in range(rounds):
            _solve(x, w, *s1)
            _solve(x, w, *s2)
        _collide(x, prev, w, field.g, lo, field.cell, gap, out, friction)
        vel = (x - prev) / dt * (1 - damp)
        sp = np.linalg.norm(vel, axis=1, keepdims=True)
        vel *= np.minimum(1, 1.2 / np.maximum(sp, 1e-9))
    if not quiet:
        print(f"    drape: still moving {np.linalg.norm(vel, axis=1).mean() * 1000:.1f} mm/s, moved {np.linalg.norm(x - v, axis=1).mean() * 1000:.1f} mm", flush=True)
    return x
