"""From sewn shapes to a garment a game can wear: fewer triangles, one unwrap, baked maps, a .glb on the base body."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
from numba import njit, prange
from scipy import ndimage
from scipy.spatial import cKDTree

from tools.beasts import mesh
from tools.beasts.ship import Glb
from tools.beasts.skin import _raster, grow, tangents


@dataclass
class Part:
    """One surface. `v` is where it lies, `rest` where it was sewn (what the pattern is drawn on)."""

    name: str
    v: np.ndarray
    f: np.ndarray
    rest: np.ndarray | None = None
    n: np.ndarray | None = None  # true normals (hard parts); else from the triangles
    look: str = "cloth"  # which paint it gets
    triangles: int = 4000
    label: Callable | None = None  # rest points -> chart number (cloth); hard parts are unwrapped by angle
    density: float = 1.0  # texels across, against the garment's others
    marks: dict = field(default_factory=dict)  # per dense vertex values the paint reads

    def __post_init__(self):
        self.rest = self.v if self.rest is None else self.rest
        self.n = mesh.normals(self.v, self.f) if self.n is None else self.n


def join(parts, **kw):
    """Several pieces of one kind as one part."""
    at, v, f, r, n = 0, [], [], [], []
    for p in parts:
        v.append(p.v), f.append(p.f + at), r.append(p.rest), n.append(p.n)
        at += len(p.v)
    return Part(v=np.vstack(v), f=np.vstack(f), rest=np.vstack(r), n=np.vstack(n), **kw)


def mirrored(p: Part, name=None):
    m = np.array([-1.0, 1, 1])
    return Part(name or p.name, p.v * m, p.f[:, ::-1], p.rest * m, p.n * m, p.look, p.triangles, p.label, p.density, dict(p.marks))


def both(p: Part):
    """A part and its mirror image in one."""
    q = mirrored(p)
    o = join([p, q], name=p.name, look=p.look, triangles=p.triangles * 2, label=p.label, density=p.density)
    o.marks = {k: np.concatenate([x, x]) for k, x in p.marks.items()}
    return o


# --- cutting and thickness -----------------------------------------------------------------------------
def cut(v, f, d, *more):
    """Keep where d > 0, with a clean edge. `more` are per vertex arrays cut along with it."""
    inside = d > 0
    k = inside[f].sum(1)
    keep = f[k == 3]
    base, new, arrays = len(v), {}, [v, *more]
    extra = [[] for _ in arrays]

    def mid(a, b):
        key = (a, b) if a < b else (b, a)
        if key not in new:
            a, b = key
            t = np.clip(d[a] / (d[a] - d[b]), 0.02, 0.98)
            for e, x in zip(extra, arrays):
                e.append(x[a] * (1 - t) + x[b] * t)
            new[key] = base + len(new)
        return new[key]

    tris = []
    for t in f[(k == 1) | (k == 2)]:
        i = inside[t]
        if i.sum() == 1:
            j = int(np.argmax(i))
            a, b, c = t[j], t[(j + 1) % 3], t[(j + 2) % 3]
            tris.append((a, mid(a, b), mid(a, c)))
        else:
            j = int(np.argmin(i))
            a, b, c = t[j], t[(j + 1) % 3], t[(j + 2) % 3]
            p, q = mid(a, b), mid(a, c)
            tris += [(p, b, c), (p, c, q)]
    arrays = [np.concatenate([x, np.array(e).reshape(-1, *x.shape[1:])]) if e else x for x, e in zip(arrays, extra)]
    f = np.vstack([keep, np.array(tris, np.int64).reshape(-1, 3)])
    used, inv = np.unique(f, return_inverse=True)
    return [x[used] for x in arrays] + [inv.reshape(-1, 3)] if more else (arrays[0][used], inv.reshape(-1, 3))


def border(f):
    """Directed edges with a triangle on one side only."""
    e = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    n = f.max() + 1
    key, back = e[:, 0] * n + e[:, 1], e[:, 1] * n + e[:, 0]
    return e[~np.isin(key, back)]


def biggest(v, f, *more, least=400):
    """Without stray islands."""
    from scipy.sparse.csgraph import connected_components

    _, c = connected_components(mesh.adjacency(len(v), f), directed=False)
    ok = np.bincount(c)[c] >= least
    f = f[ok[f].all(1)]
    used, inv = np.unique(f, return_inverse=True)
    return [x[used] for x in (v, *more)] + [inv.reshape(-1, 3)]


def thicken(v, f, rest, thick=0.002, hem=0.02):
    """A hem turned in: every open edge gets its thickness and a strip of lining behind it (the rest stays single)."""
    from scipy.sparse.csgraph import dijkstra

    n = mesh.normals(v, f)
    b = border(f)
    if not len(b):
        return v, f, rest
    rim = np.unique(b)
    from scipy import sparse

    i = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    g = sparse.coo_matrix((np.linalg.norm(rest[i[:, 0]] - rest[i[:, 1]], axis=1), (i[:, 0], i[:, 1])), (len(v), len(v))).tocsr()
    d = dijkstra(g, directed=False, indices=rim, min_only=True, limit=hem * 1.5)
    inner = f[(d[f] < hem).all(1)]
    used, inv = np.unique(inner, return_inverse=True)
    at = len(v)
    look = np.full(len(v), -1)
    look[used] = at + np.arange(len(used))
    lining = inv.reshape(-1, 3)[:, ::-1] + at
    rn = mesh.normals(rest, f)
    strip = np.vstack([np.stack([b[:, 1], b[:, 0], look[b[:, 0]]], 1), np.stack([b[:, 1], look[b[:, 0]], look[b[:, 1]]], 1)])
    strip = strip[(strip >= 0).all(1)]
    return np.vstack([v, v[used] - n[used] * thick]), np.vstack([f, lining, strip]), np.vstack([rest, rest[used] - rn[used] * thick])


# --- the nearest place on the dense surface ---------------------------------------------------------------
@njit(cache=True, fastmath=True)
def _nearest(px, py, pz, a, b, c):
    """Closest point of a triangle: squared distance and its two weights."""
    abx, aby, abz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    acx, acy, acz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    apx, apy, apz = px - a[0], py - a[1], pz - a[2]
    d1, d2 = abx * apx + aby * apy + abz * apz, acx * apx + acy * apy + acz * apz
    d00, d01, d11 = abx * abx + aby * aby + abz * abz, abx * acx + aby * acy + abz * acz, acx * acx + acy * acy + acz * acz
    det = d00 * d11 - d01 * d01 + 1e-30
    u, w = (d11 * d1 - d01 * d2) / det, (d00 * d2 - d01 * d1) / det
    if u < 0 or w < 0 or u + w > 1:
        best, bu, bw = 1e30, 0.0, 0.0
        t = min(max(d1 / (d00 + 1e-30), 0.0), 1.0)
        for k in range(3):
            if k == 0:
                uu, ww = t, 0.0
            elif k == 1:
                s = min(max(d2 / (d11 + 1e-30), 0.0), 1.0)
                uu, ww = 0.0, s
            else:
                s = ((d11 - d01) - (d2 - d1) + 0.0) / (d00 + d11 - 2 * d01 + 1e-30)
                # along b -> c: weight of c
                s = ((px - b[0]) * (c[0] - b[0]) + (py - b[1]) * (c[1] - b[1]) + (pz - b[2]) * (c[2] - b[2])) / (d00 + d11 - 2 * d01 + 1e-30)
                s = min(max(s, 0.0), 1.0)
                uu, ww = 1 - s, s
            ex, ey, ez = apx - uu * abx - ww * acx, apy - uu * aby - ww * acy, apz - uu * abz - ww * acz
            q = ex * ex + ey * ey + ez * ez
            if q < best:
                best, bu, bw = q, uu, ww
        return best, bu, bw
    ex, ey, ez = apx - u * abx - w * acx, apy - u * aby - w * acy, apz - u * abz - w * acz
    return ex * ex + ey * ey + ez * ez, u, w


@njit(cache=True, parallel=True, fastmath=True)
def _project(p, pn, near, v, f, n, start, fans):
    m = len(p)
    tri, uw = np.zeros(m, np.int64), np.zeros((m, 2), np.float64)
    for i in prange(m):
        best = 1e30
        for j in near[i]:
            for k in range(start[j], start[j + 1]):
                t = fans[k]
                q, u, w = _nearest(p[i, 0], p[i, 1], p[i, 2], v[f[t, 0]], v[f[t, 1]], v[f[t, 2]])
                a = n[f[t, 0]]
                if a[0] * pn[i, 0] + a[1] * pn[i, 1] + a[2] * pn[i, 2] < 0.1:
                    q = q * 4 + 1e-4  # the far side of a fold or of the cloth
                if q < best:
                    best = q
                    tri[i], uw[i, 0], uw[i, 1] = t, u, w
    return tri, uw


class Dense:
    def __init__(self, p: Part):
        self.p = p
        self.tree = cKDTree(p.v)
        o = np.argsort(p.f.ravel(), kind="stable")
        self.fans = o // 3
        self.start = np.concatenate([[0], np.cumsum(np.bincount(p.f.ravel(), minlength=len(p.v)))])
        self.rest_n = mesh.normals(p.rest, p.f) if p.rest is not p.v else p.n

    def at(self, x, n):
        """For points on the game mesh: the same place on the dense one. Rest point, frames at rest and now, marks."""
        p = self.p
        near = self.tree.query(x, k=3, workers=-1)[1]
        tri, uw = _project(x, n, near, p.v, p.f, p.n, self.start, self.fans)
        t = p.f[tri]
        b = np.column_stack([1 - uw.sum(1), uw])
        mix = lambda a: (a[t] * (b[..., None] if a.ndim > 1 else b)).sum(1)
        unit = lambda a: a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-12)
        now, rest = unit(mix(p.n)), unit(mix(self.rest_n))
        e0, e1 = p.rest[t[:, 1]] - p.rest[t[:, 0]], p.v[t[:, 1]] - p.v[t[:, 0]]
        t0 = unit(e0 - rest * (e0 * rest).sum(1, keepdims=True))
        t1 = unit(e1 - now * (e1 * now).sum(1, keepdims=True))
        return {"rest": mix(p.rest), "n": now, "rn": rest, "t0": t0, "b0": np.cross(rest, t0), "t1": t1, "b1": np.cross(now, t1), **{k: mix(m) for k, m in p.marks.items()}}


def occlusion(parts, cell=0.004, reach=(0.006, 0.014, 0.03, 0.06)):
    """How open the air is over every dense vertex, from the distance to anything of the whole garment."""
    every = np.vstack([p.v for p in parts])
    lo, hi = every.min(0) - 0.08, every.max(0) + 0.08
    dims = np.ceil((hi - lo) / cell).astype(int)
    full = np.zeros(dims, bool)
    i = ((every - lo) / cell).astype(int)
    full[i[:, 0], i[:, 1], i[:, 2]] = True
    d = ndimage.distance_transform_edt(~full).astype(np.float32) * cell
    from tools.tailor.body import Grid

    g = Grid(d, lo + cell / 2, cell)
    for p in parts:
        dark = np.zeros(len(p.v))
        for k, r in enumerate(reach):
            dark += np.clip(1 - (g(p.v + p.n * (r + cell)) + cell * 0.4) / r, 0, 1) * (0.5, 0.5, 0.45, 0.4)[k]
        p.marks["ao"] = mesh.spread(np.clip(1 - dark * 0.75, 0.12, 1), mesh.adjacency(len(p.v), p.f), 3)


# --- the game mesh ------------------------------------------------------------------------------------------
def simplify(p: Part):
    import fast_simplification

    v, f = fast_simplification.simplify(p.v.astype(np.float32), p.f, target_count=min(p.triangles, len(p.f)), agg=3) if p.triangles < len(p.f) else (p.v, p.f)
    v, f = v.astype(float), f.astype(np.int64)
    return v, turn(v, f)


def turn(v, f, rounds=6, bend=0.94):
    """
    Long thin triangles turned away: the long edge is swapped for the other diagonal where that gives better shapes
    and the surface stays as it is. Leaving a flat one out instead would open a slit as soon as the cloth bends.
    """
    f = f.copy()

    def look(t):
        p = v[list(t)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        a = np.linalg.norm(n)
        e = ((p - np.roll(p, 1, 0)) ** 2).sum()
        return 3.46 * a / max(e, 1e-20), n / max(a, 1e-20)

    for _ in range(rounds):
        p = v[f]
        e = np.stack([p[:, (k + 2) % 3] - p[:, (k + 1) % 3] for k in range(3)], 1)  # opposite each corner
        le = (e**2).sum(2)
        shape = 3.46 * np.linalg.norm(np.cross(e[:, 0], e[:, 1]), axis=1) / np.maximum(le.sum(1), 1e-20)
        thin = np.nonzero(shape < 0.35)[0]
        sides = {}
        for i, t in enumerate(f.tolist()):
            for k in range(3):
                sides[t[k], t[(k + 1) % 3]] = i
        touched, done = set(), 0
        for i in thin[np.argsort(shape[thin])].tolist():
            k = int(le[i].argmax())
            c, a, b = (int(f[i, (k + j) % 3]) for j in range(3))
            j = sides.get((b, a))
            if j is None or i in touched or j in touched or len({c, a, b}) < 3:
                continue
            d = int(f[j].sum()) - a - b
            if d == c or (c, d) in sides or (d, c) in sides:
                continue
            (q0, n0), (q1, n1) = look((c, a, b)), look((d, b, a))
            (r0, m0), (r1, m1) = look((c, a, d)), look((d, b, c))
            if min(r0, r1) <= min(q0, q1) * 1.05 or min(m0 @ n1, m1 @ n1) < (bend if q0 > 0.02 else 0.8):
                continue
            f[i], f[j] = (c, a, d), (d, b, c)
            sides[c, d] = sides[d, c] = -1
            touched |= {i, j}
            done += 1
        if not done:
            break
    return f


def unwrap(pieces, size, margin=5):
    """One layout for all pieces: cloth opens along its labels, hard parts by angle. [(v, f, labels or None, density)]."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    at, vs, fs, ls, ds = 0, [], [], [], []
    for i, (v, f, lab, dens) in enumerate(pieces):
        vs.append(v), fs.append(f + at)
        ls.append(np.full(len(f), -1 - i) if lab is None else lab + 1000 * (i + 1))
        ds.append(np.full(len(f), dens))
        at += len(v)
    v, f, l, dens = np.vstack(vs), np.vstack(fs), np.concatenate(ls), np.concatenate(ds)
    me = bpy.data.meshes.new("m")
    me.from_pydata(v.tolist(), [], f.tolist())
    assert len(me.polygons) == len(f)
    o = bpy.data.objects.new("m", me)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    me.uv_layers.new(name="uv")
    # A seam wherever two labels meet.
    edge = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("edge_index", edge)
    lo, hi = np.full(len(me.edges), 10**9), np.full(len(me.edges), -(10**9))
    who = np.repeat(l, 3)
    np.minimum.at(lo, edge, who)
    np.maximum.at(hi, edge, who)
    me.edges.foreach_set("use_seam", lo != hi)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)

    def select(mask):
        bpy.ops.object.mode_set(mode="OBJECT")
        me.vertices.foreach_set("select", np.zeros(len(me.vertices), bool))
        me.edges.foreach_set("select", np.zeros(len(me.edges), bool))
        me.polygons.foreach_set("select", mask)
        bpy.ops.object.mode_set(mode="EDIT")

    if (l >= 0).any():
        select(l >= 0)
        bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.001)
        bpy.ops.uv.minimize_stretch(iterations=30)
    for i in np.unique(l[l < 0]):
        select(l == i)
        bpy.ops.uv.smart_project(angle_limit=1.05, island_margin=0.001, area_weight=0.3)
    select(np.ones(len(f), bool))
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    me.uv_layers[0].data.foreach_set("uv", (uv.reshape(-1, 2) * np.repeat(dens, 3)[:, None]).ravel().astype(np.float32))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=margin / size, margin_method="FRACTION", rotate=True, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 3, 2).astype(float)
    uv[..., 1] = 1 - uv[..., 1]
    out, at = [], 0
    for v, f, *_ in pieces:
        out.append(uv[at : at + len(f)])
        at += len(f)
    return out


def split(v, f, uvc, n):
    """One vertex per place and texture place."""
    key = np.column_stack([f.ravel(), np.round(uvc.reshape(-1, 2) * 65536).astype(np.int64)])
    u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    i = f.ravel()[first]
    return v[i], n[i], uvc.reshape(-1, 2)[first], inv.reshape(-1, 3)


def srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def lin(hexed):
    """A colour picked by eye, as linear light."""
    c = np.array([int(hexed[i : i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def garment(name, parts, paint, out: Path, size=2048, glow=False, chunk=1_200_000):
    """
    Build and bake. `paint[look]` has `relief(q, s) -> metres` and
    `colour(q, s, h, slope) -> (linear rgb, roughness, metal[, glow rgb])`; q are rest points, s what `Dense.at` gave.
    Writes <name>.npz and its maps; returns the finished mesh.
    """
    from PIL import Image

    occlusion(parts)
    dense = [Dense(p) for p in parts]
    low = [simplify(p) for p in parts]
    pieces = []
    for p, d, (v, f) in zip(parts, dense, low):
        lab = None
        if p.label is not None:
            c = v[f].mean(1)
            fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
            s = d.at(c, fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12))
            lab = p.label(s["rest"], s["rn"]).astype(np.int64)
        pieces.append((v, f, lab, p.density))
    uvs = unwrap(pieces, size)
    col, nrm, orm = np.zeros((size, size, 3), np.uint8), np.zeros((size, size, 3), np.uint8), np.zeros((size, size, 3), np.uint8)
    lit = np.zeros((size, size, 3), np.uint8)
    nrm[:] = (128, 128, 255)
    covered = np.zeros((size, size), bool)
    rng = np.random.default_rng(1)
    vs, ns, us, fs, ids, at = [], [], [], [], [], 0
    for k, (p, d, (v, f), uvc) in enumerate(zip(parts, dense, low, uvs)):
        # Actors works the normals out anew from the triangles of the fitted garment, so the map is baked against those.
        n = mesh.normals(v, f)
        v, n, uv, f = split(v, f, uvc, n)
        t4 = tangents(v, n, uv, f)
        who, bar = _raster(uv, f, size)
        ys, xs = np.nonzero((who >= 0) & ~covered)
        covered |= who >= 0
        look = paint[p.look]
        for c0 in range(0, len(ys), chunk):
            y, x = ys[c0 : c0 + chunk], xs[c0 : c0 + chunk]
            t = f[who[y, x]]
            u, w = bar[y, x, 0].astype(float), bar[y, x, 1].astype(float)
            b = np.stack([1 - u - w, u, w], 1)
            mix = lambda a: (a[t] * b[..., None]).sum(1)
            pos, gn, gt = mix(v), mix(n), mix(t4[:, :3])
            gn /= np.linalg.norm(gn, axis=1, keepdims=True)
            gt -= gn * (gt * gn).sum(1, keepdims=True)
            gt /= np.maximum(np.linalg.norm(gt, axis=1, keepdims=True), 1e-9)
            gb = np.cross(gn, gt) * t4[t[:, 0], 3:4]
            s = d.at(pos, gn)
            q, e = s["rest"], 0.00035
            h = look.relief(q, s)
            g1 = np.clip((look.relief(q + s["t0"] * e, s) - h) / e, -1.8, 1.8)
            g2 = np.clip((look.relief(q + s["b0"] * e, s) - h) / e, -1.8, 1.8)
            fine = s["n"] - s["t1"] * g1[:, None] - s["b1"] * g2[:, None]
            fine /= np.linalg.norm(fine, axis=1, keepdims=True)
            got = look.colour(q, s, h, np.hypot(g1, g2))
            c, r, m = got[:3]
            local = np.stack([(fine * gt).sum(1), (fine * gb).sum(1), np.maximum((fine * gn).sum(1), 0.06)], 1)
            local /= np.linalg.norm(local, axis=1, keepdims=True)
            col[y, x] = np.clip(srgb(np.clip(c, 0, 1)) * 255 + rng.random((len(y), 3)), 0, 255)
            nrm[y, x] = np.clip(local * 127.5 + 128, 0, 255)
            orm[y, x] = np.clip(np.stack([s["ao"], r, m], 1) * 255 + 0.5, 0, 255)
            if len(got) > 3:
                lit[y, x] = np.clip(srgb(np.clip(got[3], 0, 1)) * 255 + 0.5, 0, 255)
        vs.append(v), ns.append(n), us.append(uv), fs.append(f + at), ids.append(np.full(len(v), k))
        at += len(v)
    maps = {"colour": col, "normal": nrm, "orm": orm, **({"glow": lit} if glow else {})}
    for kind, img in maps.items():
        Image.fromarray(grow(img, covered, 0)).save(out / f"{name}_{kind}.png", compress_level=1)
    g = {"v": np.vstack(vs), "n": np.vstack(ns), "uv": np.vstack(us), "f": np.vstack(fs), "part": np.concatenate(ids)}
    np.savez(out / f"{name}.npz", names=np.array([p.name for p in parts]), **g)
    print(f"  {name}: {len(g['f'])} triangles, {len(g['v'])} vertices, maps {size}, filled {covered.mean():.0%}", flush=True)
    return g


def ship(name, out: Path, path: Path, extras=None, quality=92):
    """The garment on the base body as a .glb (no skeleton: whoever takes it in hangs it on the body)."""
    from PIL import Image

    g = np.load(out / f"{name}.npz")
    b = Glb()
    t = tangents(g["v"], g["n"], g["uv"], g["f"])
    pic = {k: b.image(Image.open(out / f"{name}_{k}.png"), quality=quality) for k in ("colour", "normal", "orm", "glow") if (out / f"{name}_{k}.png").exists()}
    m = {"name": name, "pbrMetallicRoughness": {"baseColorTexture": {"index": pic["colour"]}, "metallicRoughnessTexture": {"index": pic["orm"]}}, "normalTexture": {"index": pic["normal"]}, "occlusionTexture": {"index": pic["orm"]}}
    if "glow" in pic:
        m |= {"emissiveTexture": {"index": pic["glow"]}, "emissiveFactor": [1, 1, 1]}
    b.g["materials"].append(m)
    at = {"POSITION": b.put(g["v"].astype(np.float32), "VEC3", 34962, True), "NORMAL": b.put(g["n"].astype(np.float32), "VEC3", 34962), "TANGENT": b.put(t.astype(np.float32), "VEC4", 34962), "TEXCOORD_0": b.put(g["uv"].astype(np.float32), "VEC2", 34962)}
    b.g["meshes"].append({"name": name, "primitives": [{"attributes": at, "indices": b.put(g["f"].astype(np.uint32).ravel(), "SCALAR", 34963), "material": 0}]})
    b.g["nodes"].append({"name": name, "mesh": 0, "extras": extras or {}})
    b.g["scenes"][0]["nodes"] = [0]
    b.save(path)


def hides(body, v, f, reach=0.05, rim=0.028):
    """Skin nobody sees under this garment: cloth lies straight over it and no open edge is near."""
    n = mesh.normals(body.v, body.f)
    near = cKDTree(v)
    d, i = near.query(body.v)
    way = (v[i] - body.v) / np.maximum(d, 1e-9)[:, None]
    c = v[f].mean(1)
    rough = cKDTree(c).query(body.v + n * np.minimum(d, 0.03)[:, None])[0]
    on = (d < reach) & ((way * n).sum(1) > 0.5) & (rough < 0.03)
    on[np.setdiff1d(np.arange(len(body.v)), body.skin)] = False
    on &= ~((body.v[:, 1] > 0.565) & (np.abs(body.v[:, 0]) < 0.085))  # the neck shows in an open collar
    # Not near the edge of what is covered: a collar or a cuff lets one look in.
    skin = body.skin
    bare = skin[~on[skin]]
    on[skin] &= cKDTree(body.v[bare]).query(body.v[skin])[0] > rim
    return np.flatnonzero(on)
