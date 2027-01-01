"""Pictures of finished garments in Cycles, on the plain body. For looking only."""

from __future__ import annotations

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


if __name__ == "__main__":
    from tools.tailor.body import Body

    out, pack, names, views, to = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3].split(","), sys.argv[4].split(","), sys.argv[5]
    size = tuple(int(x) for x in (sys.argv[6] if len(sys.argv) > 6 else "800x1100").split("x"))
    studio(size)
    worn(out, names)
    if "bare" not in sys.argv:
        skin(Body(pack, out.parent), (lambda c: c[:, 1] < 0.60) if any("body" in n for n in names) else None)
    for v in views:
        shot.shoot(f"{to}-{v}.png", *VIEWS[v])
