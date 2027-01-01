"""Build a beast: field, dense mesh, game mesh, unwrap. Steps are cached in `out`, so each can be worked on alone."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

from tools.beasts import crestback as cb
from tools.beasts import field, folds, mesh

KERATIN = ("beak", "boss")


def dense(out: Path, cell=0.006):
    """The true surface at `cell`, smoothed where it is skin, with what every place on it is."""
    body = cb.sculpt()
    pack = body.pack()
    t = time.time()
    v, f = field.surface(body, (-1.0, -0.06, -5.75), (1.0, 3.2, 3.4), cell)
    print(f"  surface {len(v)} {time.time() - t:.0f} s", flush=True)
    a = mesh.adjacency(len(v), f)
    near = field.part_distance(body, lambda n: n.startswith(("lid", "socket", "mouth", "gullet", "nostril", "ear")), v)
    sharp = field.part_distance(body, lambda n: n.startswith("plate") or ".nail" in n or n.startswith("boss"), v)
    keep = np.clip(np.minimum(near / 0.05, 0.25 + sharp / 0.05), 0.10, 1)
    v = mesh.smooth(v, a, 24, keep)
    from scipy.spatial import cKDTree
    from tools.beasts.skin import _fold_height, step
    rolls = folds.crestback_rolls(pack)
    dist, i = cKDTree(rolls[:, :3]).query(v, k=32, distance_upper_bound=0.11, workers=-1)
    v = v + mesh.normals(v, f) * (_fold_height(v, i, dist, rolls, 0.016) * step(0.0, 0.05, sharp))[:, None]
    # Ground flat under the feet.
    v[:, 1] = np.where(v[:, 1] < 0.012, 0.012 + (v[:, 1] - 0.012) * 0.35, v[:, 1])
    v[:, 1] -= v[:, 1].min()
    n = mesh.normals(v, f)
    n = mesh.spread(n, a, 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)

    def at(match, reach):
        return np.clip(1 - np.maximum(field.part_distance(body, match, v), 0) / reach, 0, 1)

    whole = field.without(body, lambda q: q in ("mouth", "gullet"))
    inside = np.clip((-field.distance(whole, v) - 0.006) / 0.012, 0, 1) * (near < 0.05) * (v[:, 2] > 2.2)
    lap = a @ v - v
    bend = mesh.spread((lap * n).sum(1) / cell, a, 6)
    print(f"  smooth {time.time() - t:.0f} s", flush=True)
    look = {
        "ao": mesh.spread(field.occlusion(pack, v, n), a, 3),
        "bend": bend,
        "beak": beak(v),
        "nail": at(lambda q: ".nail" in q, 0.010),
        "boss": at(lambda q: q.startswith("boss"), 0.012),
        "plate": at(lambda q: q.startswith("plate"), 0.014),
        "casque": at(lambda q: q.startswith("casque"), 0.06),
        "pouch": at(lambda q: q == "pouch", 0.09),
        "lip": at(lambda q: q == "mouth", 0.030),
        "inside": inside,
        "seam": at(lambda q: q == "mouth", 0.011),
    }
    print(f"  look {time.time() - t:.0f} s", flush=True)
    np.savez(out / "dense.npz", v=v, f=f, n=n, names=np.array(list(look)), look=np.stack([mesh.spread(x, a, 2) for x in look.values()], 1).astype(np.float32))
    return len(v), len(f)


def creases(out: Path):
    """The fine folds: strokes only, for the skin to read."""
    s = folds.crestback_folds(cb.sculpt().pack())
    np.save(out / "folds.npy", s)
    return len(s)


def beak(v):
    """The horn of the beak: the front of both jaws, its edge running back along the lip."""
    from tools.beasts.skin import fbm, step

    a, b = (v - cb.HEAD_AT) @ cb.HF / cb.HS, (v - cb.HEAD_AT) @ cb.HU / cb.HS
    back = 0.855 + 0.9 * np.maximum(b + 0.11, 0) ** 1.0 - 0.10 * np.exp(-(((b + 0.135) / 0.03) ** 2)) + 0.010 * fbm(v, 30.0, 2, 77)
    return step(0.0, 0.010, a - back)


def region(c):
    """Which of the three texture sets a place belongs to: 0 head, 1 trunk and tail, 2 legs."""
    along = (c - cb.HEAD_AT) @ cb.HF
    head = along > -0.42 - 0.0 * c[:, 1]
    leg = (np.abs(c[:, 0]) > 0.16) & (c[:, 1] < np.where(c[:, 2] > 0.2, 1.22, 1.30)) & ((c[:, 2] > 0.48) | (c[:, 2] < -0.30)) & (c[:, 2] > -1.5)
    belly = (c[:, 1] > 0.93) & (np.abs(c[:, 0]) < 0.30)
    return np.where(head, 0, np.where(leg & ~belly, 2, 1))


def warp(v, back=False):
    """The head, blown up for the shrinking step so that it keeps more of the triangles."""
    o, g = np.array([0, 2.3, 2.25]), 2.3
    edge = 1.95
    z = v.copy()
    if not back:
        far = z[:, 2] > edge
        s = np.where(far, g - (g - 1) * np.exp(-(z[:, 2] - edge) / 0.25), 1.0)
        z[:, :2] = o[:2] + (z[:, :2] - o[:2]) * s[:, None]
        z[:, 2] = np.where(far, edge + (z[:, 2] - edge) * g, z[:, 2])
    else:
        far = z[:, 2] > edge
        zz = np.where(far, edge + (z[:, 2] - edge) / g, z[:, 2])
        s = np.where(far, g - (g - 1) * np.exp(-(zz - edge) / 0.25), 1.0)
        z[:, :2] = o[:2] + (z[:, :2] - o[:2]) / s[:, None]
        z[:, 2] = zz
    return z


def game(out: Path, triangles=90_000, size=4096, name="near"):
    """The mesh that ships: shrunk from the dense one, unwrapped into three texture sets."""
    import fast_simplification
    import xatlas
    from scipy.spatial import cKDTree

    d = np.load(out / "dense.npz")
    v, f = d["v"], d["f"]
    v2, f2 = fast_simplification.simplify(warp(v).astype(np.float32), f, target_count=triangles, agg=4)
    v2 = warp(v2.astype(float), back=True)
    f2 = f2.astype(np.int64)
    a, b, c = v2[f2[:, 0]], v2[f2[:, 1]], v2[f2[:, 2]]
    f2 = f2[np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-10]
    tree = cKDTree(v)
    n2 = d["n"][tree.query(v2, workers=-1)[1]]
    sets = region(v2[f2].mean(1))
    parts = []
    for s in range(3):
        fs = f2[sets == s]
        used, inv = np.unique(fs, return_inverse=True)
        at = xatlas.Atlas()
        at.add_mesh(v2[used].astype(np.float32), inv.reshape(-1, 3).astype(np.uint32), n2[used].astype(np.float32))
        co, po = xatlas.ChartOptions(), xatlas.PackOptions()
        co.max_cost, co.normal_deviation_weight, co.roundness_weight, co.straightness_weight, co.normal_seam_weight, co.max_iterations = 6.0, 1.0, 0.05, 2.0, 1.0, 2
        po.resolution, po.padding, po.bilinear, po.bruteForce = size, 8, True, False
        at.generate(co, po)
        vm, fi, uv = at[0]
        uv = uv * np.array([at.width, at.height]) / max(at.width, at.height)
        parts.append({"v": v2[used][vm], "n": n2[used][vm], "f": fi.astype(np.int64), "uv": uv})
        print(f"  set {s}: {len(fs)} triangles, {at.chart_count} charts, {at.width}x{at.height}, filled {at.utilization:.0%}")
    np.savez(out / f"{name}.npz", **{f"{k}{s}": p[k] for s, p in enumerate(parts) for k in p})


# Near is for where one can touch it; the others take over where its detail is finer than a pixel.
STEPS = {"dense": dense, "folds": creases, "near": lambda out: game(out, 90_000, 4096, "near"), "mid": lambda out: game(out, 16_000, 1024, "mid"), "far": lambda out: game(out, 3_000, 512, "far")}


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for step in sys.argv[2:]:
        t = time.time()
        print(step, STEPS[step](out), f"{time.time() - t:.0f} s", flush=True)
