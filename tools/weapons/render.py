"""Studio render of a held item .glb for review and icons (run with Blender's Python).

    $BLENDER_PYTHON tools/weapons/render.py <in.glb> <out.png> [--size 1600x900] [--angle 35]
        [--samples 96] [--transparent]

The item lies across the frame (its grip mark's up axis turned to screen right, tilted by
--angle), lit like a product shot: soft key above, two strip lights for long highlights on
metal, a warm rim behind, on a dark neutral ground.
"""

import argparse
import math
import sys

import bpy
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("glb")
ap.add_argument("out")
ap.add_argument("--size", default="1600x900")
ap.add_argument("--angle", type=float, default=20.0)
ap.add_argument("--samples", type=int, default=96)
ap.add_argument("--transparent", action="store_true")
ap.add_argument("--upright", action="store_true", help="keep the item standing (shields)")
ap.add_argument("--front-y", action="store_true", help="the item points along -Y, top up +Z (crossbows)")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:])
W, H = (int(v) for v in a.size.split("x"))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a.glb)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
root = bpy.data.objects.new("root", None)
bpy.context.scene.collection.objects.link(root)
for o in bpy.context.scene.objects:
    if o.parent is None and o is not root:
        o.parent = root
# Imported Y-up becomes Blender Z-up again: the handle runs up Z.
# Turn so the handle (local +Z) points to screen right (+X) with a slight upward tilt, edge down.
from mathutils import Euler, Matrix  # noqa: E402

if a.front_y:
    # Front (-Y) to screen left, its top tipped toward the camera so the prod shows.
    root.matrix_world = (
        Matrix.Rotation(math.radians(55), 4, "X")
        @ Matrix.Rotation(math.radians(-8), 4, "Y")
        @ Matrix.Rotation(math.radians(-90 - 20), 4, "Z")
    )
elif not a.upright:
    root.rotation_euler = Euler((0, 0, 0))
    m = Matrix.Rotation(math.radians(-90 + a.angle), 4, "Y") @ Matrix.Rotation(math.radians(90), 4, "Z")
    root.matrix_world = m
else:
    root.matrix_world = Matrix.Rotation(math.radians(-20), 4, "Z")
bpy.context.view_layer.update()

lo = Vector((1e9, 1e9, 1e9))
hi = Vector((-1e9, -1e9, -1e9))
for o in meshes:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        lo = Vector(map(min, lo, w))
        hi = Vector(map(max, hi, w))
centre = (lo + hi) / 2
size = hi - lo
root.location -= centre
bpy.context.view_layer.update()

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = a.samples
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.film_transparent = a.transparent
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

cam_data = bpy.data.cameras.new("cam")
cam_data.type = "ORTHO"
aspect = W / H
cam_data.ortho_scale = max(size.x, size.z * aspect) * 1.08
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
cam.location = (0, -3, 0)
cam.rotation_euler = (math.radians(90), 0, 0)
scene.camera = cam

world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
nt = world.node_tree
out = nt.nodes["World Output"]
bg = nt.nodes["Background"]
coord = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
ramp = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(coord.outputs["Generated"], sep.inputs[0])
nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
# A studio to reflect: dark floor, a bright soft band at the horizon, a dim ceiling.
cr = ramp.color_ramp
cr.elements[0].position, cr.elements[0].color = 0.0, (0.01, 0.01, 0.012, 1)
cr.elements[1].position, cr.elements[1].color = 1.0, (0.25, 0.26, 0.28, 1)
for pos, col in ((0.45, (0.05, 0.05, 0.055, 1)), (0.52, (1.6, 1.55, 1.5, 1)), (0.6, (0.12, 0.12, 0.13, 1))):
    e = cr.elements.new(pos)
    e.color = col
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.0
# The camera sees a quiet dark backdrop; reflections see the studio.
dark = nt.nodes.new("ShaderNodeBackground")
dark.inputs["Color"].default_value = (0.012, 0.013, 0.016, 1)
mix = nt.nodes.new("ShaderNodeMixShader")
lp = nt.nodes.new("ShaderNodeLightPath")
nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
nt.links.new(bg.outputs[0], mix.inputs[1])
nt.links.new(dark.outputs[0], mix.inputs[2])
nt.links.new(mix.outputs[0], out.inputs["Surface"])


def area(name: str, loc: tuple, rot: tuple, size_xy: tuple, energy: float, colour: tuple = (1, 1, 1)) -> None:
    d = bpy.data.lights.new(name, "AREA")
    d.shape = "RECTANGLE"
    d.size, d.size_y = size_xy
    d.energy = energy
    d.color = colour
    o = bpy.data.objects.new(name, d)
    o.location = loc
    o.rotation_euler = [math.radians(v) for v in rot]
    scene.collection.objects.link(o)


L = max(size.x, size.z)
area("key", (0.3 * L, -1.2 * L, 1.4 * L), (40, 0, 10), (1.2 * L, 1.2 * L), 25 * L * L)
area("strip_top", (0, -0.4 * L, 1.0 * L), (20, 0, 0), (3 * L, 0.12 * L), 30 * L * L)
area("strip_low", (0, -1.0 * L, -0.6 * L), (120, 0, 0), (3 * L, 0.1 * L), 10 * L * L)
area("rim", (-0.6 * L, 1.0 * L, 0.5 * L), (-60, 0, -30), (1.0 * L, 1.0 * L), 25 * L * L, (1.0, 0.85, 0.7))

if False:
    bpy.ops.mesh.primitive_plane_add(size=50, location=(0, 0.5, 0), rotation=(math.radians(90), 0, 0))
    plane = bpy.context.active_object
    mat = bpy.data.materials.new("ground")
    mat.use_nodes = True
    p = mat.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.03, 0.032, 0.036, 1)
    p.inputs["Roughness"].default_value = 0.8
    plane.data.materials.append(mat)

scene.render.filepath = a.out
bpy.ops.render.render(write_still=True)
print("wrote", a.out)
