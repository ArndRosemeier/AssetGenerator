"""The skin: scales laid out on the surface, folds, colour and dirt, baked to colour, normal and ORM maps.

Scales are real places on the body (a seeded, packed scatter whose spacing follows the region), not a repeating
texture: pebbles on the flanks, fine grain round the eyes, big flat ones along the back, broad ones under the belly.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from numba import njit, prange
from scipy.spatial import cKDTree

from tools.beasts import crestback as cb
from tools.beasts.coats import COATS


# --- noise ------------------------------------------------------------------------------------------
@njit(cache=True, fastmath=True)
def _h(x, y, z, s):
    n = (x * 374761393 + y * 668265263 + z * 2147483647 + s * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 16)) * 2246822519) & 0xFFFFFFFF
    return ((n ^ (n >> 15)) & 0xFFFFFF) / 16777215.0


@njit(cache=True, fastmath=True)
def _vnoise(x, y, z, s):
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    fx, fy, fz = (t * t * t * (t * (t * 6 - 15) + 10) for t in (fx, fy, fz)) if False else (fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz))
    ix, iy, iz = int(ix), int(iy), int(iz)
    out = 0.0
    for a in range(2):
        wx = fx if a else 1 - fx
        for b in range(2):
            wy = fy if b else 1 - fy
            for c in range(2):
                wz = fz if c else 1 - fz
                out += wx * wy * wz * _h(ix + a, iy + b, iz + c, s)
    return out


@njit(cache=True, parallel=True, fastmath=True)
def fbm(p, scale, octaves, seed):
    """Noise, -1..1, features 1/scale metres across."""
    out = np.empty(len(p), np.float32)
    for i in prange(len(p)):
        total, amp, norm, s = 0.0, 1.0, 0.0, scale
        for o in range(octaves):
            total += amp * (2 * _vnoise(p[i, 0] * s + 31.7 * o, p[i, 1] * s + 11.3 * o, p[i, 2] * s, seed + o) - 1)
            norm += amp
            amp *= 0.5
            s *= 2.03
        out[i] = total / norm * 1.5
    return out


def step(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


# --- scales -----------------------------------------------------------------------------------------
@njit(cache=True)
def _scatter(p, r, order, lo, cell, dims, heads, nxt, taken, count):
    """Accept points in order where no accepted one is nearer than the sum of both radii (squeezed)."""
    for q in order:
        x, y, z = p[q]
        reach = (r[q] + 0.055) * 0.9
        c0 = int((x - lo[0]) / cell), int((y - lo[1]) / cell), int((z - lo[2]) / cell)
        n = int(reach / cell) + 1
        n = min(n, 3)
        free = True
        for i in range(max(c0[0] - n, 0), min(c0[0] + n + 1, dims[0])):
            for j in range(max(c0[1] - n, 0), min(c0[1] + n + 1, dims[1])):
                for k in range(max(c0[2] - n, 0), min(c0[2] + n + 1, dims[2])):
                    e = heads[i, j, k]
                    while e >= 0:
                        g = (r[q] + r[e]) * 0.84
                        if (p[e, 0] - x) ** 2 + (p[e, 1] - y) ** 2 + (p[e, 2] - z) ** 2 < g * g:
                            free = False
                            break
                        e = nxt[e]
                    if not free:
                        break
                if not free:
                    break
            if not free:
                break
        if free:
            taken[q] = True
            nxt[q] = heads[c0]
            heads[c0] = q
            count += 1
    return count


def scales(d, seed=3, density=1.0):
    """Centres and radii of every scale on the body."""
    v, f, look = d["v"], d["f"], dict(zip(d["names"], d["look"].T))
    rng = np.random.default_rng(seed)
    n = d["n"]
    along = (v - cb.HEAD_AT) @ cb.HF
    head = step(-0.25, 0.0, along)
    eye = np.minimum(np.linalg.norm(v - cb.EYE, axis=1), np.linalg.norm(v - cb.EYE * [-1, 1, 1], axis=1))
    under = step(-0.2, -0.75, n[:, 1]) * step(0.75, 1.0, v[:, 1])
    limb = step(1.25, 0.9, v[:, 1]) * (1 - under)
    back = step(0.35, 0.9, n[:, 1]) * step(1.5, 1.9, v[:, 1])
    tail = step(-1.6, -3.0, v[:, 2])
    r = 0.0098 + 0.0050 * back - 0.0022 * limb + 0.0045 * under - 0.0025 * tail + 0.0028 * step(0.35, 0.05, v[:, 1]) * (n[:, 2] > 0)
    r *= 1 + 0.30 * fbm(v, 3.0, 2, 71) + 0.15 * fbm(v, 11.0, 1, 72)
    r = r * (1 - head) + head * (0.0062 + 0.0040 * step(0.03, 0.3, eye) * step(0.0, 1.0, look["casque"] + 0.35) - 0.0012 * look["lip"])
    r = np.where(eye < 0.14, np.minimum(r, 0.0034 + 0.032 * np.maximum(eye - 0.055, 0)), r)
    r *= 1 - 0.35 * look["pouch"] - 0.25 * step(0.0, -0.02, look["bend"] * -1 * 0)  # the pouch stretches: finer
    r = np.clip(r, 0.0032, 0.022)
    # Candidates: seeded points on the triangles, many to a scale.
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    rf = r[f].mean(1)
    bare = np.maximum.reduce([look[k][f].mean(1) for k in ("beak", "nail", "inside")])
    want = area / (np.pi * rf**2) * 7.0 * density * (bare < 0.5)
    hits = np.floor(want + rng.random(len(f))).astype(int)
    t = np.repeat(np.arange(len(f)), hits)
    u, w = rng.random(len(t)), rng.random(len(t))
    flip = u + w > 1
    u[flip], w[flip] = 1 - u[flip], 1 - w[flip]
    p = a[t] + (b[t] - a[t]) * u[:, None] + (c[t] - a[t]) * w[:, None]
    rp = rf[t].copy()
    # Feature scales: sparse, large, in loose rows high on the sides, smaller down the limbs.
    m = len(p)
    pick = rng.random(m)
    side = step(1.15, 1.7, p[:, 1]) * step(1.95, 1.3, (p - cb.HEAD_AT) @ cb.HF * 0 + p[:, 2] * 0.0 + 1.0) * (rp > 0.0075)
    big = (pick < 0.006 * side) | (pick < 0.0016 * (rp > 0.0075))
    rp[big] *= rng.uniform(1.7, 2.9, big.sum())
    order = np.argsort(-rp * np.where(big, 10, 1) + rng.random(m) * 1e-2 * (~big), kind="stable").astype(np.int64)
    order = np.concatenate([order[: big.sum()], big.sum() + rng.permutation(m - big.sum())]) if False else np.concatenate([np.where(big)[0], rng.permutation(np.where(~big)[0])])
    cell, lo = 0.03, p.min(0) - 0.05
    dims = np.ceil((p.max(0) + 0.05 - lo) / cell).astype(np.int64)
    heads, nxt, taken = np.full(dims, -1, np.int64), np.full(m, -1, np.int64), np.zeros(m, bool)
    _scatter(p, rp, order, lo, cell, dims, heads, nxt, taken, 0)
    rp2 = rp * 0.62  # a second pass of small ones into the gaps
    rest = rng.permutation(np.where(~taken & ~big)[0])
    rp = np.where(taken, rp, rp2)
    _scatter(p, rp, rest, lo, cell, dims, heads, nxt, taken, 0)
    k = taken
    return p[k], rp[k], big[k]


@njit(cache=True, parallel=True, fastmath=True)
def _scale_height(p, n, near, c, r, big, flat, soft):
    """Height (in metres), edge (0 groove .. 1 top) and id of the scale each point lies on, from its nearest centres."""
    m = len(p)
    h, e, who = np.empty(m, np.float32), np.empty(m, np.float32), np.empty(m, np.int64)
    for i in prange(m):
        f1, f2, a = 1e9, 1e9, 0
        for j in near[i]:
            dx, dy, dz = p[i, 0] - c[j, 0], p[i, 1] - c[j, 1], p[i, 2] - c[j, 2]
            d = math.sqrt(dx * dx + dy * dy + dz * dz) / r[j]
            if d < f1:
                f2, f1, a = f1, d, j
            elif d < f2:
                f2 = d
        gap = min(max((f2 - f1) / soft, 0.0), 1.0)
        rim = gap * gap * (3 - 2 * gap)
        dome = max(1.0 - 0.60 * f1 * f1, 0.0)
        tall = r[a] * (0.36 if not big[a] else 0.38) * flat[i]
        h[i] = tall * rim * (0.35 + 0.65 * dome)
        e[i], who[i] = rim, a
    return h, e, who


@njit(cache=True, parallel=True, fastmath=True)
def _fold_height(p, near, dist, s, full=0.004):
    """Folds: the deepest groove at each point, with the skin swelling on either side of it."""
    out = np.zeros(len(p), np.float32)
    for i in prange(len(p)):
        deep, lift = 0.0, 0.0
        for q in range(near.shape[1]):
            j = near[i, q]
            if j >= len(s):
                continue
            w, t = s[j, 4], dist[i, q]
            x = t / w
            g = s[j, 3] * math.exp(-1.9 * x * x)
            if g > deep:
                deep = g
            b = 0.38 * s[j, 3] * math.exp(-1.6 * (x - 1.55) ** 2)
            if b > lift:
                lift = b
        out[i] = lift * max(1 - deep / full, 0.0) - deep
    return out


# --- the unwrapped mesh as texels ---------------------------------------------------------------------
@njit(cache=True)
def _raster(uv, f, size):
    who = np.full((size, size), -1, np.int32)
    bar = np.zeros((size, size, 2), np.float32)
    for t in range(len(f)):
        ax, ay = uv[f[t, 0], 0] * size - 0.5, uv[f[t, 0], 1] * size - 0.5
        bx, by = uv[f[t, 1], 0] * size - 0.5, uv[f[t, 1], 1] * size - 0.5
        cx, cy = uv[f[t, 2], 0] * size - 0.5, uv[f[t, 2], 1] * size - 0.5
        det = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(det) < 1e-12:
            continue
        x0, x1 = max(int(math.floor(min(ax, bx, cx) - 1)), 0), min(int(math.ceil(max(ax, bx, cx) + 1)), size - 1)
        y0, y1 = max(int(math.floor(min(ay, by, cy) - 1)), 0), min(int(math.ceil(max(ay, by, cy) + 1)), size - 1)
        # A texel just outside still belongs to the triangle if the filter can reach it.
        pad = 0.75 * max(math.hypot(bx - ax, by - ay), math.hypot(cx - bx, cy - by), math.hypot(ax - cx, ay - cy)) / abs(det)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                u = ((x - ax) * (cy - ay) - (cx - ax) * (y - ay)) / det
                w = ((bx - ax) * (y - ay) - (x - ax) * (by - ay)) / det
                inside = u >= 0 and w >= 0 and u + w <= 1
                if inside or (who[y, x] < 0 and u >= -pad and w >= -pad and u + w <= 1 + pad):
                    who[y, x], bar[y, x, 0], bar[y, x, 1] = t, u, w
    return who, bar


def tangents(v, n, uv, f):
    """Per vertex tangent with handedness, as glTF has it (V runs down the picture)."""
    e1, e2 = v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]
    d1, d2 = uv[f[:, 1]] - uv[f[:, 0]], uv[f[:, 2]] - uv[f[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    g = np.where(np.abs(det) < 1e-14, 0, 1 / np.where(det == 0, 1, det))[:, None]
    t, b = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) * g, (e2 * d1[:, :1] - e1 * d2[:, :1]) * g
    area = np.linalg.norm(np.cross(e1, e2), axis=1, keepdims=True)
    acc = lambda x: np.stack([sum(np.bincount(f[:, k], (x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-20) * area)[:, c], len(v)) for k in range(3)) for c in range(3)], 1)
    t, b = acc(t), acc(b)
    t = t - n * (t * n).sum(1, keepdims=True)
    l = np.linalg.norm(t, axis=1, keepdims=True)
    spare = np.cross(n, [0.3, 0.9, 0.31])
    t = np.where(l > 1e-9, t / np.maximum(l, 1e-20), spare / np.linalg.norm(spare, axis=1, keepdims=True))
    # glTF's bitangent is cross(n, t) * w and its green channel points up the picture: against V.
    w = np.where((np.cross(n, t) * -b).sum(1) < 0, -1.0, 1.0)
    return np.column_stack([t, w])


def grow(img, covered, rounds):
    """Fill round every island, so that no filter and no smaller mip reaches an empty texel."""
    from scipy.ndimage import distance_transform_edt

    i = distance_transform_edt(~covered, return_distances=False, return_indices=True)
    return img[i[0], i[1]]


class Skin:
    def __init__(self, out: Path):
        self.d = {k: v for k, v in np.load(out / "dense.npz").items()}
        self.tree = cKDTree(self.d["v"])
        self.folds = np.load(out / "folds.npy")
        self.fold_tree = cKDTree(self.folds[:, :3])
        self.c, self.r, self.big = scales(self.d)
        self.scale_tree = cKDTree(self.c)
        rng = np.random.default_rng(9)
        self.tone = rng.random((len(self.c), 2)).astype(np.float32)
        print(f"  {len(self.c)} scales, {int(self.big.sum())} of them large", flush=True)

    def sample(self, p):
        """What the dense surface is like at `p`: normal and marks, blended from the nearest places."""
        dist, i = self.tree.query(p, k=6, workers=-1)
        w = np.exp(-((dist / 0.0055) ** 2)) + 1e-9
        w /= w.sum(1, keepdims=True)
        n = (self.d["n"][i] * w[..., None]).sum(1)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        return n, (self.d["look"][i] * w[..., None]).sum(1)

    def height(self, p, n, flat, near_s, near_f, dist_f):
        """Fine relief at `p` in metres: scales, folds and the grain between them."""
        h, e, who = _scale_height(p, n, near_s, self.c, self.r, self.big, flat, 0.62)
        fold = _fold_height(p, near_f, dist_f, self.folds)
        return h, e, who, fold

    def texels(self, p, coats):
        """The colour of each coat, roughness, occlusion and the fine normal at each place."""
        n, marks = self.sample(p)
        m = dict(zip(self.d["names"], marks.T))
        bare = np.clip(np.maximum.reduce([m["beak"], m["nail"], m["inside"]]), 0, 1)
        plate = np.clip(m["plate"], 0, 1)
        boss = np.clip(m["boss"], 0, 1)
        eye = np.minimum(np.linalg.norm(p - cb.EYE, axis=1), np.linalg.norm(p - cb.EYE * [-1, 1, 1], axis=1))
        flat = ((1 - bare) * (1 - 0.85 * plate) * (1 - 0.8 * boss) * step(0.052, 0.075, eye)).astype(np.float32)
        near_s = self.scale_tree.query(p, k=7, workers=-1)[1]
        dist_f, near_f = self.fold_tree.query(p, k=24, distance_upper_bound=0.05, workers=-1)
        t = np.cross(n, np.where(np.abs(n[:, 1:2]) < 0.9, [[0.0, 1, 0]], [[1.0, 0, 0]]))
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        b = np.cross(n, t)
        eps = 0.0009
        fold_tip = self.folds[:, :3]

        def relief(q):
            dd = np.full(dist_f.shape, np.inf)
            ok = near_f < len(self.folds)
            dd[ok] = np.linalg.norm(q[np.nonzero(ok)[0]] - fold_tip[near_f[ok]], axis=1)
            h, e, who, fold = self.height(q, n, flat, near_s, near_f, dd)
            grain = 0.00045 * fbm(q, 260.0, 2, 5) + 0.0011 * fbm(q, 70.0, 2, 6)
            # Horn: growth rings across the plates, streaks down beak and nails.
            horn = np.maximum(np.maximum(plate, boss), np.clip(m["beak"] + m["nail"], 0, 1)).astype(np.float32)
            streak = 0.0016 * fbm(q * [1.0, 0.25, 1.0], 150.0, 2, 8) + 0.0012 * fbm(q, 45.0, 2, 9)
            wet = 0.0022 * fbm(q, 90.0, 2, 12) * m["inside"]
            return h + fold + grain * (1 - horn) + streak * horn + wet, e, who, fold

        h0, edge, who, fold = relief(p)
        h1, h2 = relief(p + t * eps)[0], relief(p + b * eps)[0]
        g1, g2 = np.clip((h1 - h0) / eps, -1.6, 1.6), np.clip((h2 - h0) / eps, -1.6, 1.6)
        fine = n - t * g1[:, None] - b * g2[:, None]
        fine /= np.linalg.norm(fine, axis=1, keepdims=True)
        out = [self.paint(COATS[c], p, n, m, edge * flat, who, fold, flat, eye) for c in coats]
        return [o[0] for o in out], out[0][1], out[0][2], fine

    def claws(self, coat):
        """Old wounds: rakes of three or four lines across the flanks, neck and haunches. [(x, y, z, width)], close together."""
        rng = np.random.default_rng(coat.life + 7)
        v, n = self.d["v"], self.d["n"]
        where = np.nonzero((np.abs(n[:, 0]) > 0.6) & (v[:, 1] > 1.25) & (v[:, 2] > -3.2) & (v[:, 2] < 2.0))[0]
        rows = []
        for _ in range(coat.scars):
            at = rng.choice(where)
            a = np.radians(rng.uniform(-75, 35))
            way = np.array([0, np.sin(a), np.cos(a)])
            way -= n[at] * (way @ n[at])
            aside = np.cross(n[at], way)
            long, wide = rng.uniform(0.18, 0.55), rng.uniform(0.004, 0.0085)
            for k in range(rng.integers(1, 5)):
                t = np.linspace(-0.5, 0.5, 260)
                bow = 0.10 * long * (t * 2) ** 2 * rng.uniform(0.4, 1)
                q = v[at] + np.outer(t * long * rng.uniform(0.7, 1), way) + np.outer(k * rng.uniform(0.032, 0.045) + bow, aside)
                q = v[self.tree.query(q, workers=-1)[1]]
                rows.append(np.column_stack([q, wide * np.sqrt(np.clip(1 - (2 * t) ** 2, 0.02, 1))]))
        return np.vstack(rows)

    def paint(self, coat, p, n, m, edge, who, fold, flat, eye):
        y, z = p[:, 1], p[:, 2]
        up = n[:, 1]
        tone, tone2 = self.tone[who, 0] * 2 - 1, self.tone[who, 1]
        big = self.big[who]
        wide, mid, fine = fbm(p, 1.6, 3, 21 + coat.life), fbm(p, 6.0, 3, 22 + coat.life), fbm(p, 30.0, 2, 23)
        mix = lambda a, c, t: a + (np.asarray(c, np.float32) - a) * np.clip(t, 0, 1)[:, None]
        along = (p - cb.HEAD_AT) @ cb.HF
        # Where on the animal: 1 along the spine, 0 halfway down the side, -1 under the belly.
        spine_y = np.interp(z, [-5.5, -4.1, -2.5, -1.4, -0.4, 0.5, 1.4, 2.1, 3.3], [1.47, 1.60, 1.97, 2.12, 1.95, 1.90, 2.02, 2.38, 2.05])
        tall = np.interp(z, [-5.5, -4.1, -2.5, -1.4, -0.4, 0.5, 1.4, 2.1, 3.3], [0.06, 0.17, 0.40, 0.55, 0.85, 0.72, 0.42, 0.28, 0.22])
        high = np.clip((y - spine_y) / tall, -1.3, 1.2) + 0.16 * wide + 0.08 * mid
        col = np.tile(np.array(coat.flank, np.float32), (len(p), 1))  # flank: olive ochre
        col = mix(col, coat.back, step(0.05, 0.85, high))  # back: dark umber
        col = mix(col, coat.belly, step(-0.25, -0.95, high))  # belly: pale clay
        col = mix(col, coat.drift, 0.50 * step(0.1, 0.9, wide + 0.3 * mid) * step(-0.6, 0.1, high))  # rusty drift
        # Saddles: dark bands from the back down the sides, ragged and paler at their rims.
        w = z + coat.life * 0.37 + 0.16 * fbm(p, 2.3, 3, 31 + coat.life) + 0.05 * fbm(p, 9.0, 2, 32) - 0.22 * np.maximum(0.8 - high, 0) * np.sign(-z - 0.4) * 0.5
        period = np.interp(z, [-5.5, -1.5, 2.0], [0.40, 0.56, 0.44]) * coat.spacing
        wave = np.cos(2 * np.pi * w / period) - coat.broken * (0.35 + 1.5 * fbm(p, 4.2, 2, 34 + coat.life))
        reach = step(-0.55, 0.25, high + 0.35 * fbm(p, 2.0, 2, 33)) * step(0.25, -0.15, along)
        band = step(0.15, 0.55, wave) * reach
        rim = step(-0.25, 0.12, wave) * (1 - step(0.12, 0.45, wave)) * reach
        col = mix(col, coat.rim, 0.60 * rim * min(coat.bands * 1.2, 1))
        col = mix(col, coat.band, 0.80 * band * coat.bands)
        # Legs: darker downwards, the inside paler.
        limb = step(1.25, 0.55, y) * (np.abs(p[:, 0]) > 0.18)
        col = mix(col, [0.120, 0.092, 0.046], 0.30 * limb)
        # Face: rust on the casque, a dark streak through the eye, pale lips, brick-red pouch.
        head = step(-0.22, 0.05, along)
        col = mix(col, coat.face, 0.55 * head)
        cas = np.clip(m["casque"] * 1.25, 0, 1) * step(-0.02, 0.10, (p - cb.HEAD_AT) @ cb.HU) * head
        col = mix(col, coat.casque, coat.casque_amount * cas * (0.72 + 0.35 * mid))
        col = mix(col, [0.045, 0.020, 0.014], 0.55 * step(0.27, 0.40, (p - cb.HEAD_AT) @ cb.HU + 0.03 * mid) * cas)
        b_ = ((p - cb.EYE) @ cb.HU) / cb.HS - 0.10 * ((p - cb.EYE) @ cb.HF) + 0.012 * mid
        a_ = (p - cb.EYE) @ cb.HF
        streak = np.exp(-((b_ / 0.040) ** 2)) * step(0.40, 0.05, a_) * step(-0.55, -0.15, a_) * head
        col = mix(col, [0.022, 0.018, 0.014], 0.82 * streak)
        col = mix(col, [0.300, 0.230, 0.140], 0.55 * np.clip(m["lip"], 0, 1) * head * (1 - m["beak"]))
        pouch = np.clip(m["pouch"] * 1.3, 0, 1) * step(-0.05, -0.18, (p - cb.HEAD_AT) @ cb.HU)
        col = mix(col, coat.pouch, 0.85 * pouch * (0.8 + 0.3 * mid))
        col = mix(col, [0.030, 0.024, 0.020], 0.8 * step(0.085, 0.060, eye))
        # Each scale its own shade; large ones paler, grooves dark.
        col = col * (1 + 0.16 * tone * flat + 0.10 * mid + 0.08 * fine)[:, None]
        col = mix(col, coat.big_scale, 0.36 * big * flat * (0.4 + 0.6 * tone2) * step(-0.5, 0.0, high))
        col = mix(col, [0.20, 0.155, 0.085], 0.22 * (tone2 > 0.93) * flat)
        groove = (1 - step(0.0, 0.75, edge)) * flat
        col = col * (1 - 0.50 * groove)[:, None]
        # Worn, paler crowns where the body sticks out, dark in the folds.
        bend = np.clip(-m["bend"] * 6, -1, 1)
        col = col * (1 + 0.16 * bend)[:, None]
        deep = np.clip(-fold / 0.006, 0, 1.2)
        col = col * (1 - 0.48 * deep)[:, None]
        rough = 0.62 - 0.12 * step(0.5, 1, edge) * flat + 0.16 * groove + 0.05 * mid + 0.10 * np.clip(deep, 0, 1)
        # Horn: beak, nails, bosses, plates.
        horn = np.clip(m["beak"], 0, 1)
        grain = fbm(p * [1.0, 0.3, 1.0], 60.0, 3, 41)
        col = mix(col, [0.060, 0.045, 0.032], 0.95 * horn)
        col = col * (1 + 0.35 * grain * horn)[:, None]
        col = mix(col, [0.190, 0.140, 0.080], 0.55 * horn * step(0.1, 0.7, grain + 0.4 * mid))
        rough = rough + (0.40 - rough) * horn * 0.9
        nail = np.clip(m["nail"], 0, 1)
        col = mix(col, [0.050, 0.038, 0.028], 0.95 * nail)
        col = col * (1 + 0.30 * grain * nail)[:, None]
        rough = rough + (0.50 - rough) * nail
        for k, c in (("plate", [0.085, 0.060, 0.036]), ("boss", [0.150, 0.110, 0.065])):
            x = np.clip(m[k], 0, 1)
            col = mix(col, c, 0.75 * x)
            col = col * (1 + 0.45 * grain * x)[:, None]
            rough = rough + (0.55 - rough) * x
        tip = np.clip(m["plate"], 0, 1) * step(0.05, 0.16, y - np.interp(z, [-4.7, -2.5, -1.5, -0.4, 0.3, 1.3, 2.0], [1.74, 2.33, 2.60, 2.79, 2.70, 2.47, 2.66]))
        col = mix(col, coat.plate_tip, 0.45 * tip)
        # Algae: nothing dries in this jungle. It sits in the grooves of the back and on the plates.
        damp = step(0.15, 0.85, up) * step(-0.05, 0.45, 0.6 * wide + 0.5 * mid + 0.25 * fine) * step(1.6, 2.0, y) * (1 - 0.8 * head) * coat.algae
        col = mix(col, [0.050, 0.070, 0.018], damp * (0.30 + 0.45 * groove + 0.25 * np.clip(deep, 0, 1)))
        rough = rough + 0.12 * damp
        if coat.scars:  # healed pale and smooth, with a dark lip
            s = self.claws(coat)
            far, i = cKDTree(s[:, :3]).query(p, distance_upper_bound=0.04, workers=-1)
            x = np.where(np.isfinite(far), far / s[np.minimum(i, len(s) - 1), 3], 9.0) * (1 + 0.25 * fine) + 0.15 * mid
            col = mix(col, col * 0.55, step(2.4, 1.4, x) * step(0.6, 1.3, x))
            col = mix(col, [0.400, 0.275, 0.205], 0.72 * step(1.25, 0.5, x))
        if coat.wallow:  # it has lain in mud, now drying: pale and cracked, gone where the skin works
            level = y + 0.16 * wide + 0.10 * mid + 0.05 * fine
            on = step(coat.wallow, coat.wallow - 0.16, level) * (1 - head) * (0.60 + 0.40 * step(-0.35, 0.15, mid + 0.6 * fine))
            dry = step(-0.3, 0.5, fbm(p, 3.1, 3, 52))[:, None]
            cake = np.array([0.100, 0.068, 0.042]) * (1 - dry) + np.array([0.235, 0.178, 0.118]) * dry
            col = col + (cake * (1 + 0.18 * fine - 0.45 * groove)[:, None] - col) * (0.86 * on * (1 - 0.35 * np.clip(-bend, 0, 1)))[:, None]
        # Mud: caked on the feet, splashed up the legs and the belly.
        splash = fbm(p, 14.0, 3, 51)
        mud = step(0.42, 0.05, y + 0.20 * wide + 0.10 * splash) + 0.8 * step(0.25, 0.5, splash) * step(1.15, 0.35, y)
        mud = np.clip(mud, 0, 1) * (0.55 + 0.45 * np.clip(groove + deep, 0, 1))
        col = mix(col, [0.105, 0.072, 0.042], 0.78 * mud)
        rough = rough + (0.86 - rough) * mud * 0.8
        # Inside the mouth and the nostril: wet flesh.
        flesh = np.clip(m["inside"], 0, 1)
        col = mix(col, np.array([0.240, 0.070, 0.058]), 0.95 * flesh)
        col = col * (1 + 0.15 * mid * flesh)[:, None]
        col = mix(col, [0.030, 0.019, 0.015], 0.90 * np.clip(m["seam"] * 1.4, 0, 1) * (1 - np.clip(m["beak"], 0, 1)))  # dark lips
        rough = rough + (0.26 - rough) * flesh
        wet_eye = step(0.075, 0.055, eye)
        rough = rough + (0.28 - rough) * wet_eye
        ao = np.clip(m["ao"], 0, 1) ** 0.9 * (1 - 0.38 * groove) * (1 - 0.45 * np.clip(deep, 0, 1))
        return np.clip(col, 0.004, 0.75), np.clip(rough, 0.15, 0.97), np.clip(ao, 0.05, 1)


def bake(skin: Skin, g, size, out: Path, name, coats=("bull",), chunk=1_500_000):
    """One texture set: a colour map for each coat (sRGB), one normal (glTF, green up) and one ORM for all of them."""
    from PIL import Image

    v, n, uv, f = g["v"], g["n"], g["uv"], g["f"]
    who, bar = _raster(uv, f, size)
    covered = who >= 0
    ys, xs = np.nonzero(covered)
    t4 = tangents(v, n, uv, f)
    cols = [np.zeros((size, size, 3), np.uint8) for _ in coats]
    nrm, orm = np.zeros((size, size, 3), np.uint8), np.zeros((size, size, 3), np.uint8)
    rng = np.random.default_rng(1)
    for s in range(0, len(ys), chunk):
        y, x = ys[s : s + chunk], xs[s : s + chunk]
        t = f[who[y, x]]
        u, w = bar[y, x, 0].astype(float), bar[y, x, 1].astype(float)
        b = np.stack([1 - u - w, u, w], 1)
        mixv = lambda a: (a[t] * b[..., None]).sum(1)
        p, gn, gt = mixv(v), mixv(n), mixv(t4[:, :3])
        gn /= np.linalg.norm(gn, axis=1, keepdims=True)
        gt -= gn * (gt * gn).sum(1, keepdims=True)
        gt /= np.maximum(np.linalg.norm(gt, axis=1, keepdims=True), 1e-9)
        gb = np.cross(gn, gt) * t4[t[:, 0], 3:4]
        cs, r, ao, fine = skin.texels(p, coats)
        local = np.stack([(fine * gt).sum(1), (fine * gb).sum(1), np.maximum((fine * gn).sum(1), 0.05)], 1)
        local /= np.linalg.norm(local, axis=1, keepdims=True)
        dither = rng.random((len(y), 3)) - 0.5
        for col, c in zip(cols, cs):
            srgb = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)
            col[y, x] = np.clip(srgb * 255 + 0.5 + dither * 0.6, 0, 255)
        nrm[y, x] = np.clip(local * 127.5 + 128, 0, 255)
        orm[y, x] = np.clip(np.stack([ao, r, 0 * r], 1) * 255 + 0.5, 0, 255)
    for img, kind in (*((col, f"{coat}_colour") for col, coat in zip(cols, coats)), (nrm, "normal"), (orm, "orm")):
        Image.fromarray(grow(img, covered, 0)).save(out / f"{name}_{kind}.png", compress_level=1)


if __name__ == "__main__":
    import sys
    import time

    # <out> <coat,coat..|all> <mesh:size> ...
    out, coats = Path(sys.argv[1]), list(COATS) if sys.argv[2] == "all" else sys.argv[2].split(",")
    t = time.time()
    skin = Skin(out)
    for job in sys.argv[3:]:
        mesh, size = job.split(":")
        g = np.load(out / f"{mesh}.npz")
        for s in range(3):
            bake(skin, {k: g[f"{k}{s}"] for k in ("v", "n", "uv", "f")}, int(size), out, f"{mesh}{s}", coats)
        print(f"  {mesh} at {size}: {time.time() - t:.0f} s", flush=True)
