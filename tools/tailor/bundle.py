"""
The finished garments as one folder Actors' importer takes in: each hung on the skin of the human pack's base body.

    python -m tools.tailor.bundle <built folder> <human pack> <bundle folder>

`tailored.json` lists the garments; `<name>.bin` holds their arrays; maps are WebP. Cloth is tied to the skin it lies
over; rigid parts (the suit's shell, pack and helmet) to three points of the chest, so that they move as one piece.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

from tools.beasts import mesh
from tools.tailor.body import Body
from tools.tailor.make import hides, lin
from tools.tailor.wardrobe import CUTS, SHOES

CHEST = "spine_03"
#            what, layer, body places it takes, fabric, tied to
SUIT = {
    "suit-body": ("Pressure suit", 3.0, ["top", "bottom", "jacket", "shoes"], "weave", None),
    "suit-gloves": ("Pressure suit gloves", 3.2, ["gloves"], "leather", None),
    "suit-shell": ("Pressure suit chest shell and pack", 3.6, ["suit-shell"], "smooth", "chest"),
    "suit-cap": ("Cap with headset", 3.0, ["hat"], "knit", "head"),
    "suit-helmet": ("Pressure suit helmet", 4.0, ["helmet"], "smooth", "neck"),
    "suit-visor": ("Pressure suit visor", 4.2, ["visor"], "smooth", "neck"),
}
SAYS = {"suit-body": "Quilted pressure suit with boots: bearings at neck, waist, arms and wrists, a small display on the left forearm.", "suit-helmet": "Goes with suit-visor.", "suit-shell": "Hard upper body with controls, hoses and the life-support pack."}


def closest(p, a, b, c):
    """Barycentric weights of the closest points of triangles abc to p."""
    ab, ac, ap = b - a, c - a, p - a
    d = lambda x, y: (x * y).sum(-1)
    d1, d2, d3, d4, d5 = d(ab, ab), d(ab, ac), d(ac, ac), d(ap, ab), d(ap, ac)
    den = np.maximum(d1 * d3 - d2 * d2, 1e-18)
    v, w = (d3 * d4 - d2 * d5) / den, (d1 * d5 - d2 * d4) / den
    u = 1 - v - w
    out = np.stack([u, v, w], -1)
    bad = (out < 0).any(-1)
    best, far = out.copy(), np.where(bad, np.inf, 0.0)
    for i, j, x, y in ((0, 1, a, b), (1, 2, b, c), (2, 0, c, a)):
        e = y - x
        t = np.clip(d(p - x, e) / np.maximum(d(e, e), 1e-18), 0, 1)
        r = np.linalg.norm(p - x - e * t[..., None], axis=-1)
        k = np.zeros_like(out)
        k[..., i], k[..., j] = 1 - t, t
        take = bad & (r < far)
        best[take], far[take] = k[take], r[take]
    return best


def on_skin(body: Body, v, near_to=None):
    """The skin triangle under each point (3 vertices, weights, the place on it); `near_to`: look from there instead."""
    f, b = body.f, body.v
    at0 = v if near_to is None else near_to
    near = cKDTree(b[f].mean(1)).query(at0, k=24)[1]
    p = np.repeat(at0[:, None], near.shape[1], 1)
    t = f[near]
    w = closest(p, b[t[..., 0]], b[t[..., 1]], b[t[..., 2]])
    at = (b[t] * w[..., None]).sum(2)
    fn = np.cross(b[t[..., 1]] - b[t[..., 0]], b[t[..., 2]] - b[t[..., 0]])
    fn /= np.maximum(np.linalg.norm(fn, axis=-1, keepdims=True), 1e-12)
    way = v[:, None] - at
    r = np.linalg.norm(p - at, axis=-1)
    side = (way * fn).sum(-1) / np.maximum(np.linalg.norm(way, axis=-1), 1e-6)
    i = np.argmin(r + 0.02 * (side < 0) * (np.linalg.norm(way, axis=-1) > 0.003), 1)  # skin that faces the cloth, not the other side of an armpit
    k = np.arange(len(v))
    return t[k, i], w[k, i], at[k, i]


def lining(v, f, cloth, thick=0.0045):
    """The points of a turned-in hem (make.thicken), each with the triangle of the cloth in front of it (-1: no lining)."""
    import bpy  # noqa: F401 (brings mathutils)
    from mathutils.bvhtree import BVHTree

    n, fn = mesh.normals(v, f), np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    tree = BVHTree.FromPolygons(v.tolist(), f.tolist())
    found = np.full(len(v), -1)
    for i in np.nonzero(cloth)[0]:
        _, _, k, _ = tree.ray_cast((v[i] - 0.0006 * n[i]).tolist(), (-n[i]).tolist(), thick)
        if k is not None and (fn[k] @ n[i]) < -0.5 * np.linalg.norm(fn[k]):
            found[i] = k
    return found


def ride(v, f, cloth, at):
    """A hem's lining hangs on the very skin its cloth hangs on: on two places the one would come through the other."""
    from tools.beasts.mesh import normals

    k = lining(v, f, cloth)
    out = (normals(v, f) * (v - at)).sum(1)  # of the two sides, the lining is the one that looks at the skin
    i = np.nonzero((k >= 0) & (out < 0))[0]
    a, b, c = (v[f[k[i], j]] for j in range(3))
    w = closest(v[i], a, b, c)
    at = at.copy()
    at[i] = (at[f[k[i]]] * w[..., None]).sum(1)
    back = np.zeros_like(v)  # and a little deeper than it was sewn, for bodies that bend more than ours
    back[i] = normals(v, f)[i] * 0.003
    return at, back


def tie(body: Body, v, f, part, main, rounds=14):
    """
    Per point its skin triangle (3 vertices), their weights, and the offset from there. Neighbours hang on neighbouring
    skin (their places are evened out over the cloth), so a fold keeps its shape on another body; what is sewn on
    (belts, buttons, soles, pads) hangs where the cloth under it does.
    """
    from scipy import sparse

    cloth = part == main
    t, w, at = on_skin(body, v)
    e = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]).astype(np.int64)
    a = sparse.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(v), len(v))).tocsr()
    a.data[:] = 1
    mean = sparse.diags(1 / np.maximum(np.asarray(a.sum(1)).ravel(), 1)) @ a
    for _ in range(rounds):
        at = 0.5 * at + 0.5 * (mean @ at)
    at, back = ride(v, f, cloth, at)
    t, w, at = on_skin(body, v, at)
    if not cloth.all():
        own = np.nonzero(cloth)[0]
        far, k = cKDTree(v[own]).query(v[~cloth], k=4)
        # the middle of the four nearest cloth points' places
        g = 1 / (far + 1e-3)
        mid = (at[own[k]] * (g / g.sum(1, keepdims=True))[..., None]).sum(1)
        t[~cloth], w[~cloth], at[~cloth] = on_skin(body, v[~cloth], mid)
    return t, w, v + back - at


def beneath(v, f, shell_v, shell_f, rim=0.022):
    """Which triangles of a garment lie well inside a rigid piece over it: it could come through there on another body."""
    import bpy  # noqa: F401 (brings mathutils)
    from mathutils.bvhtree import BVHTree

    n = mesh.normals(v, f)
    c, cn = v[f].mean(1), n[f].mean(1)
    tree = BVHTree.FromPolygons(shell_v.tolist(), shell_f.tolist())
    under = np.array([tree.ray_cast((p - 0.004 * d).tolist(), d.tolist(), 0.09)[0] is not None for p, d in zip(c, cn)])
    edge = cKDTree(c[~under]).query(c)[0]
    return under & (edge > rim) & (c[:, 1] < 0.40) & (c[:, 1] > shell_v[shell_f][..., 1].min() + 0.072) & (np.abs(c[:, 0]) < 0.15) & (c[:, 2] > 0.03)  # the neck opening stays, and the belly: the shell sits higher on a taller body


def rigid(body: Body, v, bones, where, top=1.0):
    """All points on the same three skin vertices, which follow `bones` and little else."""
    ids = [body.names.index(b) for b in bones]
    share = np.zeros(len(body.v))
    for k in range(4):
        share += np.isin(body.joints[:, k], ids) * body.weights[:, k]
    share /= max(body.weights[body.skin].sum(1).max(), 1e-9)
    skin = body.skin[share[body.skin] > 0.9 * share[body.skin].max()]
    refs = [skin[np.linalg.norm(body.v[skin] - at, axis=1).argmin()] for at in where]
    assert len(set(refs)) == 3, (bones, refs)
    w = np.full(3, 1 / 3)
    mid = (body.v[refs] * w[:, None]).sum(0)
    return np.tile(refs, (len(v), 1)), np.tile(w, (len(v), 1)), v - mid


def measures(body: Body, v, tied):
    """Three pairs of skin vertices whose distances along x, y and z say how large the wearer is here."""
    lo, hi = v.min(0), v.max(0)
    if tied in ("head", "neck"):
        near = body.skin[body.v[body.skin, 1] > 0.68]
    elif tied == "chest":
        near = body.skin[(body.v[body.skin, 1] > 0.15) & (body.v[body.skin, 1] < 0.56) & (np.abs(body.v[body.skin, 0]) < 0.17)]
    else:
        q = body.v[body.skin]
        near = body.skin[((q > lo) & (q < hi)).all(1)]
    p = body.v[near]
    return [[int(near[p[:, a].argmin()]), int(near[p[:, a].argmax()]), float(np.ptp(p[:, a]))] for a in range(3)]


def bundle(src: Path, pack: Path, out: Path, want=None):
    body = Body(pack, src.parent)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    shoes = {s.name: s for s in SHOES}
    cuts = {c.name: c for c in CUTS}
    for name in [*SUIT, *cuts, *shoes, "field-hat"]:
        if not (src / f"{name}.npz").exists() or (want and name not in want):
            continue
        g = np.load(src / f"{name}.npz")
        v, f = g["v"], g["f"].astype(np.uint32)
        row = {"name": name, "roughness": 0.8}
        if name == "suit-body":  # never worn without its shell
            s = np.load(src / "suit-shell.npz")
            part = np.isin(s["part"][s["f"][:, 0]], [s["names"].tolist().index(k) for k in ("chest",)])
            gone = beneath(v, f.astype(np.int64), s["v"], s["f"][part])
            f = f[~gone]
            used, f = np.unique(f, return_inverse=True)
            f = f.reshape(-1, 3).astype(np.uint32)
            g = {"v": v[used], "uv": g["uv"][used], "part": g["part"][used], "names": g["names"]}
            v = g["v"]
            print(f"  suit-body: {gone.sum()} triangles under the shell left out")
        if name == "suit-shell":  # its latches at the waist ring would hang in the air on a taller body
            low = (g["part"][f[:, 0]] == g["names"].tolist().index("latches")) & (v[f].mean(1)[:, 1] < 0.16)
            used, f = np.unique(f[~low], return_inverse=True)
            f = f.reshape(-1, 3).astype(np.uint32)
            g = {"v": v[used], "uv": g["uv"][used], "part": g["part"][used], "names": g["names"]}
            v = g["v"]
        tied = None
        if name in SUIT:
            row["label"], row["layer"], row["occupies"], row["fabric"], tied = SUIT[name]
            row["category"], row["says"] = "Space suit", SAYS.get(name, "")
        elif name in shoes:
            row |= {"label": name.replace("-", " ").capitalize(), "layer": 2.6 if shoes[name].gaiter else 1.2, "occupies": ["shoes"], "fabric": "leather", "category": "Near future", "says": shoes[name].says}
        elif name in cuts:
            c = cuts[name]
            under = c.kind == "top" and c.hem > 0.05
            row |= {"label": name.replace("-", " ").capitalize(), "fabric": {"wool": "weave", "twill": "weave", "linen": "weave", "knit": "knit", "shell": "smooth", "quilt": "smooth"}[c.fabric], "category": "Near future", "says": c.says}
            row["layer"] = 1.0 if under else 1.6 if c.kind == "legs" else 3.0 if c.ease[0] > 0.027 else 2.4
            row["occupies"] = ["top"] if under else ["bottom"] if c.kind == "legs" else ["jacket", "top", "bottom"] if c.kind == "all" else ["apron"] if c.bib else ["jacket"] if c.open or c.vee or not c.sleeve else ["jacket", "top"]
            if name == "long-dress":
                row["occupies"] = ["top", "bottom"]
            if c.kind == "top" and c.hem < -0.12:
                row["hangs"] = 0.45
        else:
            row |= {"label": "Field hat", "layer": 3, "occupies": ["hat"], "fabric": "weave", "category": "Near future", "says": "Wide-brimmed hat."}
            tied = "head"
        # One point per place: the texture's seams are only in the drawn mesh.
        key = np.round(v * 1e5).astype(np.int64)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        p = v[first]
        if tied == "head":
            r, w, o = rigid(body, p, ["head"], [[0, 0.849, 0.03], [0.078, 0.76, 0.03], [-0.078, 0.76, 0.03]])
        elif tied:
            r, w, o = rigid(body, p, [CHEST, "spine_02", "clavicle_l", "clavicle_r"] if tied == "neck" else [CHEST], [[0, 0.44, 0.12], [0.07, 0.44, -0.04], [-0.07, 0.44, -0.04]])
        else:
            part, names = g["part"][first], g["names"].tolist()
            main = next((i for i, n in enumerate(names) if n in ("cloth", "upper")), int(np.bincount(part).argmax()))
            r, w, o = tie(body, p, inv.ravel()[f.astype(np.int64)], part, main)
        hide = np.zeros(0, np.int64) if tied else hides(body, v, f.astype(np.int64))
        every = np.arange(len(body.v))  # the helpers too: other bodies find their skin by the nearest point of any kind
        if name == "suit-body":  # closed all round: only the head and the hands look out
            hands = [i for i, b in enumerate(body.names) if b.startswith(("hand_", "thumb_", "index_", "middle_", "ring_", "pinky_"))]
            share = (np.isin(body.joints, hands) * body.weights).sum(1)
            neck = (np.isin(body.joints, [i for i, b in enumerate(body.names) if b.startswith(("neck", "head"))]) * body.weights).sum(1)
            hide = np.union1d(hide, every[(share[every] < 0.3) & (neck[every] < 0.5) & (body.v[every, 1] < 0.60)])
        if name in cuts and cuts[name].kind != "top":  # between the legs no outward look meets the cloth
            y = body.v[every]
            hide = np.union1d(hide, every[(np.abs(y[:, 0]) < 0.09) & (y[:, 1] < 0.02) & (y[:, 1] > -0.25)])
        if "shoes" in row["occupies"]:  # the foot inside is never seen
            feet = [i for i, b in enumerate(body.names) if b.startswith(("foot_", "ball_"))]
            share = (np.isin(body.joints, feet) * body.weights).sum(1)
            hide = np.union1d(hide, every[(share[every] > 0.5) & (body.v[every, 1] < v[:, 1].max() - 0.03)])
        blob, refs = b"", {}
        for k, a in {"refs": r.astype(np.uint32), "weights": w.astype(np.float32), "offsets": o.astype(np.float32), "baseIndex": inv.ravel().astype(np.uint32), "uv": (g["uv"] * [1, -1] + [0, 1]).astype(np.float32), "indices": f, "hides": hide.astype(np.uint32)}.items():
            refs[k] = [len(blob), int(a.size)]
            blob += a.tobytes()
        (out / f"{name}.bin").write_bytes(blob)
        row |= {"points": len(p), "arrays": refs, "scaleRefs": measures(body, v, tied), "maps": {}}
        if tied:
            row["rigid"] = True
        if name == "suit-visor":
            row["glass"] = True
        if name in ("suit-cap", "field-hat"):
            row["hidesHair"] = name == "suit-cap"
        if name in ("suit-body", "long-dress") or (name in cuts and cuts[name].kind != "top"):
            row["covers"] = True
        limit = 4096 if name in ("suit-body", "suit-shell") else 2048
        for kind, to in (("colour", "color"), ("normal", "normal"), ("orm", "orm"), ("glow", "glow")):
            pic = src / f"{name}_{kind}.png"
            if not pic.exists():
                continue
            i = Image.open(pic).convert("RGB")
            if kind == "glow" and np.asarray(i).max() < 8:
                continue
            size = min(i.width, limit if kind in ("colour", "normal") else limit // 2, 1024 if kind == "glow" else 9999)
            if size < i.width:
                i = i.resize((size, size), Image.LANCZOS)
            if kind == "colour":
                row["color"] = [float(x) for x in np.asarray(i.resize((256, 256), Image.BOX)).reshape(-1, 3).mean(0) / 255]
            i.save(out / f"{name}_{to}.webp", quality=92 if kind == "normal" else 88, method=4)
            row["maps"][to] = f"{name}_{to}.webp"
        rows.append(row)
        print(f"  {name}: {len(p)} points, {len(f)} triangles, hides {len(hide)}, {sum((out / m).stat().st_size for m in row['maps'].values()) / 1e6:.1f} MB", flush=True)
    (out / "tailored.json").write_text(json.dumps({"format": 1, "body": int(len(body.v)), "garments": rows}, indent=1))


if __name__ == "__main__":
    bundle(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4].split(",") if len(sys.argv) > 4 else None)
