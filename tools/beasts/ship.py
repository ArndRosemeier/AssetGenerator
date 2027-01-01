"""The finished animal as one .glb: skinned meshes with their maps, eyes, lids, teeth, tongue, skeleton and clips."""

from __future__ import annotations

import io
import json
import pickle
import struct
from pathlib import Path

import numpy as np

from tools.beasts import crestback as cb
from tools.beasts import mesh, motion
from tools.beasts.skin import fbm, step, tangents


def ball(radius, centre, out, up, rings=24, sectors=40, span=np.pi):
    """A sphere (or a cap of `span`) whose pole looks along `out`, mapped so that the pole is the picture's middle."""
    out = out / np.linalg.norm(out)
    up = up - out * (up @ out)
    up /= np.linalg.norm(up)
    left = np.cross(up, out)
    a = np.linspace(0, span, rings + 1)[:, None]
    b = np.linspace(0, 2 * np.pi, sectors + 1)[None]
    x, y, z = np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), np.cos(a) * np.ones_like(b)
    n = x[..., None] * left + y[..., None] * up + z[..., None] * out
    r = a / np.pi * 0.98
    uv = np.stack([0.5 + 0.5 * r * np.cos(b), 0.5 - 0.5 * r * np.sin(b)], -1)
    i = np.arange(rings)[:, None] * (sectors + 1) + np.arange(sectors)[None]
    f = np.concatenate([np.stack([i, i + sectors + 1, i + 1], -1).reshape(-1, 3), np.stack([i + 1, i + sectors + 1, i + sectors + 2], -1).reshape(-1, 3)])
    n = n.reshape(-1, 3)
    v, uv = centre + n * radius, uv.reshape(-1, 2)
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    f = f[np.linalg.norm(fn, axis=1) > 1e-12]
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    if (fn * n[f[:, 0]]).sum() < 0:
        f = f[:, ::-1]
    return v, n, uv, f


def eye_picture(size=1024):
    """An amber iris with a wide, sideways pupil (a grazer watches the whole horizon), in a dark brown white."""
    y, x = np.mgrid[0:size, 0:size]
    x, y = (x + 0.5) / size - 0.5, (y + 0.5) / size - 0.5
    r, a = np.hypot(x, y) / 0.5, np.arctan2(y, x)
    iris = 0.335
    p = np.stack([np.cos(a) * 3, np.sin(a) * 3, r * 2.2], -1).reshape(-1, 3)
    fibre = fbm(p, 5.0, 4, 3).reshape(size, size)
    fleck = fbm(np.stack([x, y, 0 * x], -1).reshape(-1, 3), 26.0, 3, 4).reshape(size, size)
    t = np.clip(r / iris, 0, 1)[..., None]
    col = np.array([0.72, 0.36, 0.045]) * (1 - t) + np.array([0.42, 0.13, 0.014]) * t
    col = col * (1 + 0.75 * fibre + 0.30 * fleck)[..., None]
    col *= (1 - 0.75 * step(0.80, 1.0, t[..., 0]))[..., None]
    pupil = np.hypot(x / 0.082, y / 0.046) + 0.06 * fibre
    col = col * step(0.86, 1.10, pupil)[..., None] + 0.004
    white = np.array([0.105, 0.060, 0.036]) * (1 + 0.5 * fleck[..., None]) * (1 - 0.5 * step(0.4, 0.7, r))[..., None]
    out = step(iris * 0.97, iris * 1.05, r)[..., None]
    return col * (1 - out) + white * out


def tooth(at, along, down, tall, wide):
    """One leaf-shaped cropping tooth, ridged down the middle."""
    along, down = along / np.linalg.norm(along), down / np.linalg.norm(down)
    out = np.cross(along, down)
    rows, v = ((0, 0.72, 0.5), (0.45, 1.0, 0.55), (0.78, 0.66, 0.38), (1.0, 0.08, 0.08)), []
    k = 8
    for h, w, d in rows:
        for j in range(k):
            a = 2 * np.pi * j / k
            v.append(at + down * tall * h + along * np.cos(a) * wide * w * 0.5 + out * np.sin(a) * wide * d * 0.5)
    f = []
    for i in range(len(rows) - 1):
        for j in range(k):
            a, b, c, d = i * k + j, i * k + (j + 1) % k, (i + 1) * k + j, (i + 1) * k + (j + 1) % k
            f += [(a, b, c), (b, d, c)]
    v = np.array(v)
    f = np.array(f)
    c = v.mean(0)
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    f = np.where(((fn * (v[f[:, 0]] - c)).sum(1) < 0)[:, None], f[:, ::-1], f)
    return v, f


def gum(s, bone, up):
    """The flesh a row of teeth stands in, a little swollen round every tooth."""
    a = np.linspace(0.425, 0.80, 120)
    b = np.interp(a, [0.46, 0.62, 0.80], [-0.096, -0.112, -0.128])
    x = (0.078 if bone == "head" else 0.058) * s
    end = np.sqrt(np.clip(1 - np.abs(np.linspace(-1, 1, len(a))) ** 6, 0, 1))
    swell = 1 + 0.10 * np.cos(2 * np.pi * (a - 0.455) / 0.0195)
    k = 14
    v = []
    for i in range(len(a)):
        c = cb.hp(a[i], b[i] - up * (0.030 if bone == "head" else 0.046), x)
        for j in range(k):
            t = 2 * np.pi * j / k
            v.append(c + np.array([1.0, 0, 0]) * np.cos(t) * 0.024 * end[i] * swell[i] + cb.HU * np.sin(t) * 0.032 * end[i] * swell[i])
    i, j = np.meshgrid(np.arange(len(a) - 1), np.arange(k), indexing="ij")
    p, q, r, t = i * k + j, i * k + (j + 1) % k, (i + 1) * k + j, (i + 1) * k + (j + 1) % k
    f = np.concatenate([np.stack([p, q, r], -1).reshape(-1, 3), np.stack([q, t, r], -1).reshape(-1, 3)])
    v = np.array(v)
    c = v.reshape(-1, k, 3).mean(1)[f[:, 0] // k]
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    return v, np.where(((fn * (v[f[:, 0]] - c)).sum(1) < 0)[:, None], f[:, ::-1], f)


def mouthful():
    """Teeth in both jaws, then the flesh: a tongue and four gums. [(v, f, bone, colour)]."""
    rng = np.random.default_rng(2)
    out = []
    for s in (1, -1):
        for i in range(17):
            a = 0.455 + i * 0.0195
            b = np.interp(a, [0.46, 0.62, 0.80], [-0.096, -0.112, -0.128])
            for bone, up in (("head", -1), ("mouth", 1)):
                x = (0.078 if bone == "head" else 0.058) * s
                tall = 0.034 * rng.uniform(0.85, 1.1)
                v, f = tooth(cb.hp(a + rng.normal(0, 0.001), b - up * 0.024, x), cb.HF, up * cb.HU + np.array([-0.18 * s * up * -1, 0, 0]), tall, 0.0225)
                out.append((v, f, bone, (0.50, 0.40, 0.24)))
    v, n, uv, f = ball(1.0, np.zeros(3), np.array([0, 0, 1.0]), np.array([0, 1.0, 0]), 24, 24)
    b = v[:, 2]
    narrow = np.sqrt(np.clip(1 - 0.25 * (b + 1), 0.2, 1))
    p = cb.hp(0.60, -0.150) + v[:, :1] * [0.050, 0, 0] * narrow[:, None] + (v[:, 1:2] * 0.019 + 0.014 * (b[:, None] ** 2)) * cb.HU + b[:, None] * 0.27 * cb.HF
    out.append((p, f, "mouth", (0.34, 0.10, 0.085)))
    for s in (1, -1):
        for bone, up in (("head", -1), ("mouth", 1)):
            out.append((*gum(s, bone, up), bone, (0.34, 0.10, 0.085)))
    return out


class Glb:
    def __init__(self):
        self.g = {"asset": {"version": "2.0", "generator": "AssetGenerator beasts"}, "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [], "skins": [], "animations": [],
                  "accessors": [], "bufferViews": [], "materials": [], "textures": [], "images": [], "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}]}
        self.blob = bytearray()

    def view(self, raw, target=None):
        while len(self.blob) % 4:
            self.blob.append(0)
        v = {"buffer": 0, "byteOffset": len(self.blob), "byteLength": len(raw)}
        if target:
            v["target"] = target
        self.blob += raw
        self.g["bufferViews"].append(v)
        return len(self.g["bufferViews"]) - 1

    def put(self, a, kind, target=None, bounds=False):
        types = {np.dtype("float32"): 5126, np.dtype("uint32"): 5125, np.dtype("uint16"): 5123, np.dtype("uint8"): 5121}
        a = np.ascontiguousarray(a)
        acc = {"bufferView": self.view(a.tobytes(), target), "componentType": types[a.dtype], "count": len(a), "type": kind}
        if bounds:
            acc["min"], acc["max"] = np.atleast_1d(a.min(0)).tolist(), np.atleast_1d(a.max(0)).tolist()
        self.g["accessors"].append(acc)
        return len(self.g["accessors"]) - 1

    def image(self, rgb, mime="image/jpeg", quality=93):
        from PIL import Image

        b = io.BytesIO()
        im = rgb if isinstance(rgb, Image.Image) else Image.fromarray(rgb)
        im.save(b, "JPEG", quality=quality, subsampling=0) if mime == "image/jpeg" else im.save(b, "PNG")
        self.g["images"].append({"bufferView": self.view(b.getvalue()), "mimeType": mime})
        self.g["textures"].append({"sampler": 0, "source": len(self.g["images"]) - 1})
        return len(self.g["textures"]) - 1

    def save(self, path):
        while len(self.blob) % 4:
            self.blob.append(0)
        self.g["buffers"] = [{"byteLength": len(self.blob)}]
        j = json.dumps(self.g, separators=(",", ":")).encode()
        j += b" " * (-len(j) % 4)
        with open(path, "wb") as h:
            h.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(self.blob)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(self.blob), b"BIN\0") + bytes(self.blob))


def skinned(out: Path, name):
    """The three texture sets of a level with each vertex's bones."""
    from scipy.spatial import cKDTree

    g, d = np.load(out / f"{name}.npz"), np.load(out / "dense.npz")
    sets = [{k: g[f"{k}{s}"] for k in ("v", "n", "uv", "f")} for s in range(3)]
    tree = cKDTree(d["v"])
    pouch = d["look"][:, list(d["names"]).index("pouch")]
    # Weights are found on the whole animal at once, welded, so that no seam opens.
    every = np.vstack([s["v"] for s in sets])
    key = np.round(every * 20000).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    off = np.cumsum([0] + [len(s["v"]) for s in sets])
    faces = inv[np.vstack([s["f"] + off[i] for i, s in enumerate(sets)])]
    joints, weight = motion.weights(every[first], faces, pouch[tree.query(every[first], workers=-1)[1]])
    for i, s in enumerate(sets):
        s["j"], s["w"] = joints[inv[off[i] : off[i + 1]]], weight[inv[off[i] : off[i + 1]]]
    return sets


def hide(sets):
    return motion.Hide(*(np.vstack([s[k] for s in sets]) for k in "vjw"))


# A calf is not a small adult: a big head, short in the snout's pouch, on the same skeleton and clips.
CALF = {"head": 1.30, "neck_top": 1.06, "pouch": 0.6}
ROUND = {"near": (24, 40), "mid": (8, 14), "far": (4, 8)}
# What of the eyes and the mouth each level keeps.
PARTS = {"near": ("eye", "lid", "mouth"), "mid": ("eye", "lid"), "far": ("eye",)}


def ship(out: Path, sets, clips, path: Path, level, coat="bull", texture=4096, build=None):
    """One .glb: a level of detail in one coat. `build`: bones with a size of their own."""
    from PIL import Image

    b = Glb()
    bones = motion.NAMES
    bi = motion.INDEX
    for i, n in enumerate(bones):
        p = motion.PARENT[i]
        at = motion.HEADS[i] - (motion.HEADS[p] if p >= 0 else 0)
        kids = [k for k in range(len(bones)) if motion.PARENT[k] == i]
        b.g["nodes"].append({"name": n, "translation": at.tolist(), **({"scale": [build[n]] * 3} if build and n in build else {}), **({"children": kids} if kids else {})})
    ibm = np.tile(np.eye(4, dtype=np.float32), (len(bones), 1, 1))
    ibm[:, 3, :3] = -motion.HEADS
    b.g["skins"].append({"joints": list(range(len(bones))), "skeleton": 0, "inverseBindMatrices": b.put(ibm.reshape(-1, 16), "MAT4")})
    prims = []

    def prim(v, n, uv, f, j, w, material):
        t = tangents(v, n, uv, f)
        prims.append({"attributes": {"POSITION": b.put(v.astype(np.float32), "VEC3", 34962, True), "NORMAL": b.put(n.astype(np.float32), "VEC3", 34962), "TANGENT": b.put(t.astype(np.float32), "VEC4", 34962),
                                     "TEXCOORD_0": b.put(uv.astype(np.float32), "VEC2", 34962), "JOINTS_0": b.put(j.astype(np.uint8), "VEC4", 34962), "WEIGHTS_0": b.put(w.astype(np.float32), "VEC4", 34962)},
                      "indices": b.put(f.astype(np.uint32).ravel(), "SCALAR", 34963), "material": material})

    def one(v, bone):
        j, w = np.zeros((len(v), 4), np.uint8), np.zeros((len(v), 4), np.float32)
        j[:, 0], w[:, 0] = bi[bone], 1
        return j, w

    def picture(file, quality):
        im = Image.open(file)
        return b.image(im if im.width <= texture else im.resize((texture, texture), Image.LANCZOS), quality=quality)

    for s, what in enumerate(("head", "trunk", "legs")):
        c, n, o = picture(out / f"{level}{s}_{coat}_colour.png", 92), picture(out / f"{level}{s}_normal.png", 95), picture(out / f"{level}{s}_orm.png", 90)
        b.g["materials"].append({"name": what, "pbrMetallicRoughness": {"baseColorTexture": {"index": c}, "metallicRoughnessTexture": {"index": o}, "metallicFactor": 0.0}, "normalTexture": {"index": n}, "occlusionTexture": {"index": o}})
        prim(sets[s]["v"], sets[s]["n"], sets[s]["uv"], sets[s]["f"], sets[s]["j"], sets[s]["w"], s)
    srgb = lambda c: (np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055).clip(0, 1) * 255 + 0.5).astype(np.uint8)
    b.g["materials"].append({"name": "eye", "pbrMetallicRoughness": {"baseColorTexture": {"index": b.image(srgb(eye_picture(1024 if level == "near" else 128)), quality=94)}, "metallicFactor": 0.0, "roughnessFactor": 0.06}})
    b.g["materials"].append({"name": "lid", "pbrMetallicRoughness": {"baseColorFactor": [0.050, 0.038, 0.026, 1], "metallicFactor": 0.0, "roughnessFactor": 0.42}})
    for side, m in (("l", 1), ("r", -1)):
        q = np.array([m, 1, 1])
        out_, at = cb.EYE_OUT * q, (cb.EYE + cb.EYE_OUT * 0.007) * q
        v, n, uv, f = ball(cb.EYE_R, at, out_, cb.HU, *ROUND[level])
        prim(v, n, uv, f, *one(v, f"eye_{side}"), 3)
        up = np.cos(np.radians(96)) * out_ + np.sin(np.radians(96)) * (cb.HU - out_ * (cb.HU @ out_))
        v, n, uv, f = ball(cb.EYE_R * 1.02, at, up, -out_, *ROUND[level], span=np.radians(62))
        if "lid" not in PARTS[level]:
            continue
        prim(v, n, uv, f, *one(v, f"lid_{side}"), 4)
    parts = mouthful() if "mouth" in PARTS[level] else []
    for which, colour, rough in ((slice(0, -5), (0.50, 0.40, 0.24), 0.35), (slice(-5, None), (0.34, 0.10, 0.085), 0.28)) if parts else ():
        k = len(b.g["materials"])
        b.g["materials"].append({"name": ("teeth", "tongue")[k - 5], "pbrMetallicRoughness": {"baseColorFactor": [*colour, 1], "metallicFactor": 0.0, "roughnessFactor": rough}})
        vs, fs, js, ws, at = [], [], [], [], 0
        for v, f, bone, _ in parts[which]:
            j, w = one(v, bone)
            vs, fs, js, ws, at = [*vs, v], [*fs, f + at], [*js, j], [*ws, w], at + len(v)
        v, f = np.vstack(vs), np.vstack(fs)
        prim(v, mesh.normals(v, f), np.column_stack([v[:, 2] % 1, v[:, 1] % 1]), f, np.vstack(js), np.vstack(ws), k)
    b.g["meshes"].append({"name": "crestback", "primitives": prims})
    b.g["nodes"].append({"name": "crestback", "mesh": 0, "skin": 0})
    b.g["scenes"][0]["nodes"] = [0, len(bones)]
    for clip, c in clips.items():
        n = len(c["shift"])
        time = b.put((np.arange(n) / motion.FPS).astype(np.float32), "SCALAR", None, True)
        a = {"name": clip, "channels": [], "samplers": []}

        def channel(bone, what, data, kind):
            a["samplers"].append({"input": time, "output": b.put(data.astype(np.float32), kind), "interpolation": "LINEAR"})
            a["channels"].append({"sampler": len(a["samplers"]) - 1, "target": {"node": bi[bone], "path": what}})

        for bone, q in c["turn"].items():
            q = q.copy()
            flip = np.cumprod(np.where((q[1:] * q[:-1]).sum(1) < 0, -1, 1))
            q[1:] *= flip[:, None]
            if bone != "root":
                channel(bone, "rotation", q, "VEC4")
        channel("hips", "translation", c["shift"], "VEC3")
        for bone, x in c["scale"].items():
            channel(bone, "scale", x * (build or {}).get(bone, 1), "VEC3")
        b.g["animations"].append(a)
    b.save(path)
    print(f"  {path.name}: {path.stat().st_size / 1e6:.0f} MB, {sum(len(s['f']) for s in sets)} triangles, {len(bones)} bones", flush=True)


if __name__ == "__main__":
    import sys

    # <out> <horse.glb> clips | <out> <horse.glb> <level:coat:texture> ...
    out, horse, jobs = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    kept = out / "clips.pickle"
    if jobs[0] == "clips":
        kept.write_bytes(pickle.dumps(motion.clips(horse, hide(skinned(out, "far")))))
        jobs = jobs[1:]
    clips, levels = pickle.loads(kept.read_bytes()), {}
    for job in jobs:
        level, coat, texture = job.split(":")
        levels.setdefault(level, None)
        levels[level] = levels[level] or skinned(out, level)
        ship(out, levels[level], clips, out / f"crestback_{coat}_{level}.glb", level, coat, int(texture), CALF if coat == "calf" else None)
