"""Pictures of finished garments in Cycles, on the plain body. For looking only."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy
import numpy as np

from tools.beasts import shot

VIEWS = {  # eye, target, lens, from the body's own origin
    "front": ((0.0, 0.10, 3.6), (0, 0.03, 0.03), 62),
    "quarter": ((1.9, 0.35, 3.0), (0, 0.03, 0.03), 62),
    "side": ((3.6, 0.10, 0.1), (0, 0.03, 0.03), 62),
    "back": ((-1.0, 0.30, -3.4), (0, 0.03, 0.03), 62),
    "bust": ((0.55, 0.72, 1.35), (0, 0.56, 0.05), 62),
    "chest": ((0.35, 0.45, 1.0), (0, 0.38, 0.08), 62),
    "pack": ((-0.5, 0.6, -1.3), (0, 0.42, -0.05), 62),
    "leg": ((0.7, -0.35, 1.2), (0.17, -0.42, 0.02), 62),
    "boot": ((0.75, -0.50, 0.75), (0.22, -0.74, 0.06), 62),
    "hand": ((0.85, 0.35, 0.95), (0.43, 0.25, 0.20), 80),
}


def studio(size, samples=24):
    s = shot.start(samples, size, sun=(0.35, 0.7, 0.62), sky=0.0)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    w = s.world.node_tree.nodes["Background"]
    w.inputs[0].default_value, w.inputs[1].default_value = (0.75, 0.78, 0.82, 1), 0.45

    def area(at, aim, size, power, colour=(1, 1, 1)):
        from mathutils import Vector

        l = bpy.data.lights.new("a", "AREA")
        l.energy, l.size, l.color = power, size, colour
        o = bpy.data.objects.new("a", l)
        at, aim = (Vector((p[0], -p[2], p[1])) for p in (at, aim))
        o.location, o.rotation_euler = at, (aim - at).to_track_quat("-Z", "Y").to_euler()
        s.collection.objects.link(o)

    area((2.2, 2.2, 2.6), (0, 0, 0), 1.6, 95, (1, 0.97, 0.93))
    area((-2.8, 1.0, 1.6), (0, 0, 0), 2.2, 32, (0.88, 0.94, 1))
    area((-1.2, 2.0, -2.8), (0, 0.2, 0), 1.4, 80)
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, -0.832))
    g = bpy.data.materials.new("ground")
    g.use_nodes = True
    g.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.32, 0.33, 0.34, 1)
    g.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    bpy.context.object.data.materials.append(g)
    return s


def worn(out: Path, names):
    for name in names:
        g = np.load(out / f"{name}.npz")
        o = shot.add_textured(name, g["v"], g["n"], g["uv"], g["f"], str(out), name)
        m = o.data.materials[0]
        t, l = m.node_tree.nodes, m.node_tree.links
        p = t["Principled BSDF"]
        orm = next(x for x in t if x.type == "TEX_IMAGE" and x.image.name.startswith(f"{name}_orm"))
        sep = next(x for x in t if x.type == "SEPARATE_COLOR")
        l.new(sep.outputs[2], p.inputs["Metallic"])
        if name.endswith("visor"):
            p.inputs["Transmission Weight"].default_value = 1.0
            p.inputs["IOR"].default_value = 1.05
            p.inputs["Specular IOR Level"].default_value = 1.0
            p.inputs["Coat Weight"].default_value = 0.35
            p.inputs["Coat Roughness"].default_value = 0.02
        if (out / f"{name}_glow.png").exists():
            i = t.new("ShaderNodeTexImage")
            i.image = bpy.data.images.load(f"{out}/{name}_glow.png")
            l.new(i.outputs[0], p.inputs["Emission Color"])
            p.inputs["Emission Strength"].default_value = 2.5


def skin(body, hide=None):
    f = body.f
    if hide is not None:
        f = f[~hide(body.v[f].mean(1))]
    o = shot.add_mesh("skin", body.v, f, (0.50, 0.30, 0.21), 0.5)
    return o


class Pack:
    """Garments of an Actors pack on its base body, for pictures together with ours."""

    def __init__(self, folder, body):
        self.dir, self.body = Path(folder), body
        self.m = json.loads((self.dir / "manifest.json").read_text())
        self.base = (self.dir / self.m["blob"]).read_bytes()

    def read(self, ref, blob):
        raw = (self.dir / blob).read_bytes() if blob else self.base
        return np.frombuffer(raw, {"u32": np.uint32, "f32": np.float32, "u16": np.uint16}[ref["type"]], ref["count"], ref["offset"])

    def garment(self, name):
        x = next(g for g in self.m["meshes"] if g["name"] == name)
        p = next(g for g in self.m["proxies"] if g["name"] == x["source"]["proxy"])
        r = lambda k: self.read(p[k], p.get("blob") or x.get("blob")).reshape(-1, 3)
        b = self.body.v
        scale = [abs(b[i][a] - b[j][a]) / rest for a, (i, j, rest) in enumerate(p["scaleRefs"])]
        v = (b[r("refs")] * r("weights")[:, :, None]).sum(1) + r("offsets") * scale
        q = lambda k: self.read(x[k], x.get("blob"))
        f = q("indices").reshape(-1, 3).astype(np.int64)
        v = v[q("baseIndex")]
        hide = self.read(x["hidesBaseVertices"], x.get("blob")) if "hidesBaseVertices" in x else []
        return x, v, q("uv").reshape(-1, 2), f, hide


def tinted(o, pic, colour, lift=1.0):
    """The garment's own texture, in another colour when one is given (its light and dark kept)."""
    t, l = o.data.materials[0].node_tree.nodes, o.data.materials[0].node_tree.links
    i = t.new("ShaderNodeTexImage")
    i.image = bpy.data.images.load(str(pic))
    out = i.outputs[0]
    if colour:
        from tools.tailor.make import lin

        bw, mx = t.new("ShaderNodeRGBToBW"), t.new("ShaderNodeVectorMath")
        l.new(out, bw.inputs[0])
        mean = np.asarray(i.image.pixels[:], np.float32).reshape(-1, 4)
        mean = float(np.median(mean[mean[:, 3] > 0.5][:, :3] @ [0.21, 0.72, 0.07]) ** 2.2) + 1e-3
        mx.operation = "MULTIPLY"
        mx.inputs[1].default_value = lin(colour) / mean
        l.new(bw.outputs[0], mx.inputs[0])
        out = mx.outputs[0]
    l.new(out, t["Principled BSDF"].inputs["Base Color"])


def lineup(out, pack, body, outfits, gap=0.95):
    """People side by side, each `a+b+@pack-garment:#colour`."""
    shelf = Pack(pack, body)
    for k, line in enumerate(outfits):
        before = set(bpy.data.objects)
        gone = np.zeros(len(body.v), bool)
        for one in line.split("+"):
            if one.startswith("@"):
                name, _, colour = one[1:].partition(":")
                x, v, uv, f, hide = shelf.garment(name)
                o = shot.add_mesh(name, v, f, x["material"]["color"], x["material"].get("roughness", 0.8))
                layer = o.data.uv_layers.new(name="uv")
                layer.data.foreach_set("uv", (uv[f.ravel()] * [1, -1] + [0, 1]).astype(np.float32).ravel())
                if "color" in x.get("textures", {}):
                    tinted(o, Path(pack) / x["textures"]["color"], colour)
                gone[np.asarray(hide, int)] = True
            else:
                worn(out, [one])
                from tools.tailor.make import hides

                g = np.load(out / f"{one}.npz")
                gone[hides(body, g["v"], g["f"])] = True
        f = body.f[~gone[body.f].all(1)]
        shot.add_mesh("skin", body.v, f, (0.50, 0.30, 0.21), 0.5)
        for o in set(bpy.data.objects) - before:
            o.location.x += (k - (len(outfits) - 1) / 2) * gap


if __name__ == "__main__":
    from tools.tailor.body import Body

    out, pack, names, views, to = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3].split(","), sys.argv[4].split(","), sys.argv[5]
    size = tuple(int(x) for x in (sys.argv[6] if len(sys.argv) > 6 else "800x1100").split("x"))
    studio(size)
    if "lineup" in sys.argv:
        lineup(out, pack, Body(pack, out.parent), names)
        w = (len(names) - 1) * 0.95
        far = max(3.4, (w + 1.3) * 62 / 36 * max(1, size[1] / size[0] * 1.0))
        VIEWS.update({"row": ((0.0, 0.25, far), (0, 0.02, 0), 62), "rowback": ((0.0, 0.25, -far), (0, 0.02, 0), 62)})
    else:
        worn(out, names)
        if "bare" not in sys.argv:
            skin(Body(pack, out.parent), (lambda c: c[:, 1] < 0.60) if any("body" in n for n in names) else None)
    for v in views:
        shot.shoot(f"{to}-{v}.png", *VIEWS[v])
