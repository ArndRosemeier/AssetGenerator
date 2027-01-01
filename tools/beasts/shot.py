"""Clay and textured pictures of a beast in Cycles (Blender as a module). For looking only: nothing it makes ships."""

from __future__ import annotations

import sys

import bpy
import numpy as np
from mathutils import Vector


def start(samples=32, size=(1600, 900), sun=(0.5, 0.75, 0.45), sky=0.55):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.render.resolution_x, s.render.resolution_y = size
    s.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("w")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.72, 0.85, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = sky
    light = bpy.data.lights.new("sun", "SUN")
    light.energy, light.angle = 3.6, 0.03
    light.color = (1, 0.93, 0.82)
    o = bpy.data.objects.new("sun", light)
    o.rotation_euler = Vector((-sun[0], sun[2], -sun[1])).to_track_quat("-Z", "Y").to_euler()
    s.collection.objects.link(o)
    bpy.ops.mesh.primitive_plane_add(size=120)
    g = bpy.data.materials.new("ground")
    g.use_nodes = True
    g.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.14, 0.11, 1)
    g.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    bpy.context.object.data.materials.append(g)
    return s


def to_blender(v):
    return np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)


def add_mesh(name, v, f, colour=(0.42, 0.38, 0.34), rough=0.6, colours=None):
    me = bpy.data.meshes.new(name)
    vb = to_blender(np.asarray(v))
    me.vertices.add(len(vb))
    me.vertices.foreach_set("co", vb.astype(np.float32).ravel())
    me.loops.add(len(f) * 3)
    me.loops.foreach_set("vertex_index", np.asarray(f, np.int32).ravel())
    me.polygons.add(len(f))
    me.polygons.foreach_set("loop_start", np.arange(0, len(f) * 3, 3, dtype=np.int32))
    me.update()
    me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*colour, 1)
    p.inputs["Roughness"].default_value = rough
    if colours is not None:
        a = me.color_attributes.new("c", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.hstack([colours, np.ones((len(colours), 1))]).astype(np.float32).ravel())
        n = m.node_tree.nodes.new("ShaderNodeVertexColor")
        n.layer_name = "c"
        m.node_tree.links.new(n.outputs[0], p.inputs["Base Color"])
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def shoot(path, eye, at, lens=50):
    s = bpy.context.scene
    c = bpy.data.cameras.new("c")
    c.lens, c.clip_start = lens, 0.02
    o = bpy.data.objects.new("c", c)
    e, a = (Vector((p[0], -p[2], p[1])) for p in (eye, at))
    o.location = e
    o.rotation_euler = (a - e).to_track_quat("-Z", "Y").to_euler()
    s.collection.objects.link(o)
    s.camera = o
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(o)


VIEWS = {
    "side": ((15, 1.9, -1.2), (0, 1.45, -1.2), 52),
    "front": ((6.0, 2.0, 8.5), (0, 1.5, -0.3), 45),
    "back": ((-6.5, 3.2, -8.5), (0, 1.5, -0.8), 45),
    "head": ((1.75, 2.35, 4.35), (0, 2.25, 2.45), 62),
    "face": ((1.30, 2.50, 2.95), (0.10, 2.40, 2.45), 50),
    "headside": ((3.2, 2.45, 2.5), (0, 2.28, 2.5), 62),
    "legs": ((3.4, 0.9, 1.0), (0.3, 0.85, -0.2), 30),
    "dead front": ((0, 1.9, 12), (0, 1.5, 0), 62),
    "top": ((0.01, 16, -1.2), (0, 1.5, -1.2), 52),
}


def add_textured(name, v, n, uv, f, folder, prefix):
    """A game mesh with its baked maps."""
    o = add_mesh(name, v, f)
    me = o.data
    layer = me.uv_layers.new(name="uv")
    c = uv[np.asarray(f).ravel()]
    layer.data.foreach_set("uv", np.stack([c[:, 0], 1 - c[:, 1]], 1).astype(np.float32).ravel())
    me.normals_split_custom_set_from_vertices(to_blender(np.asarray(n)))
    m = me.materials[0]
    t, l = m.node_tree.nodes, m.node_tree.links
    p = t["Principled BSDF"]

    def image(kind, raw):
        i = t.new("ShaderNodeTexImage")
        i.image = bpy.data.images.load(f"{folder}/{prefix}_{kind}.png")
        if raw:
            i.image.colorspace_settings.name = "Non-Color"
        return i

    col, nrm, orm = image("colour", False), image("normal", True), image("orm", True)
    l.new(col.outputs[0], p.inputs["Base Color"])
    nm = t.new("ShaderNodeNormalMap")
    l.new(nrm.outputs[0], nm.inputs["Color"])
    l.new(nm.outputs[0], p.inputs["Normal"])
    sep = t.new("ShaderNodeSeparateColor")
    l.new(orm.outputs[0], sep.inputs[0])
    l.new(sep.outputs[1], p.inputs["Roughness"])
    return o
