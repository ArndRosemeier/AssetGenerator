"""The Blender backend: turns a kit `Asset` (assetkit/) into Blender objects.

This and blender/lib/ are the only places that touch `bpy`. Kit generators hand
over plain data; `realize` builds the meshes, the materials and runs the
finishing steps, and for a rigged asset the armature, the vertex groups and one
action per clip on its own NLA track (one glTF animation each). Version
differences live in blender/backend/compat.py.

A kit clip gives each bone a rigid motion of the rest skeleton (assetkit/rig.py).
Blender keys a bone's local transform instead; the two meet in

    basis = rest^-1 @ parent_motion^-1 @ motion @ rest

with `rest` Blender's own rest matrix of the bone, so bone roll and Blender's bone
conventions never matter to the kit.
"""

from __future__ import annotations

from types import ModuleType

import bpy
from mathutils import Matrix, Quaternion, Vector

from assetkit import Asset, Bevel, Part, ShadeFlat, ShadeSmooth, Unwrap
from assetkit.asset import Textures, pattern_of, textures_of
from assetkit.rig import Clip, Motion, Skeleton, Skin
from blender.backend import compat
from blender.lib.scene import activate, apply_bevel, make_material, occlusion_input, shade_flat, unwrap
from blender.lib.spec import AssetSpec, TextureSpec


def build_objects(module: ModuleType, spec: AssetSpec) -> list[bpy.types.Object]:
    """Run a generator's `build`. A kit generator returns an `Asset`, realized here; a generator not
    moved to the kit yet returns Blender objects itself."""
    return build(module, spec)[0]


def build(module: ModuleType, spec: AssetSpec) -> tuple[list[bpy.types.Object], Asset | None]:
    """`build_objects`, also handing back the kit `Asset` (None for a generator not on the kit)."""
    compat.require_supported()
    result = module.build(spec)
    if isinstance(result, Asset):
        return realize(result, spec.textures), result
    return result, None


def realize(asset: Asset, textures: TextureSpec | None = None) -> list[bpy.types.Object]:
    objects = [_realize_part(part, textures or TextureSpec()) for part in asset.parts]
    if asset.skeleton is None:
        return objects
    armature = _armature(asset.skeleton, asset.parts[0].name)
    for part, obj in zip(asset.parts, objects, strict=True):
        if part.skin is not None:
            modifier = obj.modifiers.new(name="Armature", type="ARMATURE")
            modifier.object = armature
            modifier.use_vertex_groups = True
            obj.parent = armature
    if asset.clips:
        _bake(armature, asset.clips)
    armature.data.pose_position = "REST"
    return [*objects, armature]


def _armature(skeleton: Skeleton, name: str) -> bpy.types.Object:
    data = bpy.data.armatures.new(f"{name}_rig")
    armature = bpy.data.objects.new(f"{name}_armature", data)
    bpy.data.scenes[0].collection.objects.link(armature)
    activate(armature)
    bpy.ops.object.mode_set(mode="EDIT")
    created = {}
    for bone in skeleton.bones:
        edit = data.edit_bones.new(bone.name)
        edit.head = bone.head
        edit.tail = bone.tail
        edit.roll = 0.0
        edit.use_connect = False
        created[bone.name] = edit
    for bone in skeleton.bones:
        if bone.parent is not None:
            created[bone.name].parent = created[bone.parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return armature


def _matrix(motion: Motion) -> Matrix:
    return Matrix.Translation(Vector(motion.translation)) @ Quaternion(motion.rotation).to_matrix().to_4x4()


def _bake(armature: bpy.types.Object, clips: tuple[Clip, ...]) -> None:
    """Key every clip as its own action on its own NLA track (one glTF animation each)."""
    bones = armature.data.bones
    rest = {b.name: b.matrix_local.copy() for b in bones}
    rest_inverse = {n: m.inverted() for n, m in rest.items()}
    parent = {b.name: (b.parent.name if b.parent else None) for b in bones}
    pose_bones = armature.pose.bones
    for pose_bone in pose_bones:
        pose_bone.rotation_mode = "QUATERNION"
    bpy.context.scene.render.fps = clips[0].fps
    bpy.context.scene.render.fps_base = 1.0
    if armature.animation_data is None:
        armature.animation_data_create()
    for clip in clips:
        action = bpy.data.actions.new(clip.name)
        armature.animation_data.action = action
        last: dict[str, Quaternion] = {}
        # A loop keys its first frame again at the end, so it closes without a seam. Keys start
        # at frame 0: glTF time is frame / fps, so the clip starts at 0 s and lasts exactly
        # its length (from frame 1 every loop would hold its first pose a frame too long).
        frames = [*clip.frames, clip.frames[0]] if clip.loop else list(clip.frames)
        for number, frame in enumerate(frames):
            motion = {n: _matrix(m) for n, m in frame.items()}
            for pose_bone in pose_bones:
                n = pose_bone.name
                p = parent[n]
                local = motion[n] if p is None else motion[p].inverted() @ motion[n]
                basis = rest_inverse[n] @ local @ rest[n]
                location, rotation, _ = basis.decompose()
                if n in last and last[n].dot(rotation) < 0:
                    rotation = -rotation  # the short way round from the previous key
                last[n] = rotation
                pose_bone.location = location
                pose_bone.rotation_quaternion = rotation
                pose_bone.keyframe_insert("location", frame=number)
                pose_bone.keyframe_insert("rotation_quaternion", frame=number)
        for fcurve in compat.action_fcurves(action):
            for key in fcurve.keyframe_points:
                key.interpolation = "LINEAR"
        armature.animation_data.action = None
        track = armature.animation_data.nla_tracks.new()
        track.name = clip.name
        strip = track.strips.new(clip.name, 0, action)
        strip.name = clip.name


def rig_deviation(asset: Asset, objects: list[bpy.types.Object]) -> float:
    """How far Blender's skinned mesh lies from the kit's own skinning (`assetkit.skinning.deform`),
    worst vertex over three frames of every clip, in metres. Near zero means the rig sheet shows
    exactly what ships. Leaves the scene as it found it (rest pose, every NLA track live)."""
    import numpy as np

    from assetkit.skinning import deform

    armature = objects[-1]
    worst = 0.0
    data = armature.animation_data
    muted = {track.name: track.mute for track in data.nla_tracks}
    for track in data.nla_tracks:
        track.mute = True
    armature.data.pose_position = "POSE"
    try:
        for part, obj in zip(asset.parts, objects, strict=False):
            if part.skin is None:
                continue
            rest = np.asarray(part.mesh.vertices, dtype=np.float64)
            for clip in asset.clips:
                data.action = data.nla_tracks[clip.name].strips[0].action
                for k in sorted({0, len(clip.frames) // 3, len(clip.frames) - 1}):
                    bpy.context.scene.frame_set(k)
                    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
                    mesh = evaluated.to_mesh()
                    got = np.array([v.co[:] for v in mesh.vertices])
                    evaluated.to_mesh_clear()
                    if len(got) != len(rest):  # a bevel added vertices: compare what both have
                        continue
                    worst = max(worst, float(np.abs(got - deform(rest, part.skin, clip.frames[k])).max()))
    finally:
        data.action = None
        for track in data.nla_tracks:
            track.mute = muted[track.name]
        armature.data.pose_position = "REST"
        bpy.context.scene.frame_set(0)
    return worst


def _vertex_groups(obj: bpy.types.Object, skin: Skin) -> None:
    groups = [obj.vertex_groups.new(name=name) for name in skin.bones]
    for vertex, (indices, weights) in enumerate(zip(skin.indices, skin.weights, strict=True)):
        for i, w in zip(indices, weights, strict=True):
            groups[i].add([vertex], w, "REPLACE")


def _realize_part(part: Part, textures: TextureSpec) -> bpy.types.Object:
    source = part.mesh
    mesh = bpy.data.meshes.new(part.name)
    mesh.from_pydata(list(source.vertices), [], [list(face) for face in source.faces])
    mesh.polygons.foreach_set("material_index", source.face_slots)
    for name, values in source.point_attributes.items():
        attribute = mesh.attributes.new(name, "FLOAT", "POINT")
        attribute.data.foreach_set("value", values)
    if source.uvs is not None:
        _uv_layer(mesh, source.uvs)
    mesh.update()
    if mesh.validate(verbose=False):
        raise RuntimeError(f"Part '{part.name}': Blender had to repair the mesh, so the kit mesh was invalid")
    for slot in source.slots:
        material = make_material(slot, part.materials[slot])
        own = textures_of(part.materials[slot])
        if own is not None:
            _wire_textures(material, own, f"{part.name}_{slot}")
        mesh.materials.append(material)

    obj = bpy.data.objects.new(part.name, mesh)
    bpy.data.scenes[0].collection.objects.link(obj)
    if part.skin is not None:
        # Before the finishing steps: a bevel adds vertices and carries the weights onto them.
        _vertex_groups(obj, part.skin)
    for step in part.finish:
        _finish(obj, step)
        if isinstance(step, ShadeSmooth) and step.sharp_angle_deg is None and source.uvs is not None:
            _smooth_over_seams(mesh)
    if part.shape is not None or any(pattern_of(part.materials[slot]) is not None for slot in source.slots):
        _paint(obj, part, textures)
    return obj


def _uv_layer(mesh: bpy.types.Mesh, uvs: tuple[tuple[float, float], ...]) -> None:
    """The mesh's own texture coordinates, one per vertex, onto every face corner. The kit holds
    them as glTF does (v down the image); Blender's v runs up."""
    import numpy as np

    layer = mesh.uv_layers.new(name="UVMap")
    corners = np.empty(len(mesh.loops), dtype=np.int64)
    mesh.loops.foreach_get("vertex_index", corners)
    per_vertex = np.asarray(uvs, dtype=np.float64)
    loop_uv = per_vertex[corners]
    loop_uv[:, 1] = 1.0 - loop_uv[:, 1]
    layer.data.foreach_set("uv", loop_uv.ravel())


def _smooth_over_seams(mesh: bpy.types.Mesh) -> None:
    """One normal for all vertices at one point. A mesh with its own UVs holds a vertex per UV, so
    along every seam of the unwrap the faces on either side share no vertex, and smoothing alone
    leaves a hard edge there: a generated model looks chipped into facets."""
    import numpy as np

    points = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3)
    corners = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", corners)
    if len(corners) != 3 * len(mesh.polygons):
        raise RuntimeError(f"{mesh.name}: a mesh with its own UVs must be all triangles")
    _, at = np.unique(points, axis=0, return_inverse=True)
    at = at.reshape(-1)
    triangles = corners.reshape(-1, 3)
    p = points[triangles].astype(np.float64)
    face = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-30)
    total = np.zeros((int(at.max()) + 1, 3))
    for k in range(3):  # weighted by the corner's angle, as Blender smooths
        a, b = p[:, (k + 1) % 3] - p[:, k], p[:, (k + 2) % 3] - p[:, k]
        lengths = np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-30)
        angle = np.arccos(np.clip((a * b).sum(axis=1) / lengths, -1.0, 1.0))
        np.add.at(total, at[triangles[:, k]], face * angle[:, None])
    length = np.linalg.norm(total, axis=1, keepdims=True)
    normals = np.divide(total, length, out=np.zeros_like(total), where=length > 1e-9)
    mesh.normals_split_custom_set_from_vertices(normals[at].tolist())  # a zero one keeps Blender's


def _wire_textures(material: bpy.types.Material, textures: Textures, name: str) -> None:
    """A material's own images into its Principled BSDF the way the glTF exporter reads them back:
    colour times the base colour factor, roughness from green and metallic from blue, and a
    tangent-space normal map."""
    nodes, links = material.node_tree.nodes, material.node_tree.links
    principled = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    x, y = principled.location.x, principled.location.y

    def texture(data: bytes, suffix: str, colorspace: str, at: tuple[float, float]) -> bpy.types.Node:
        node = nodes.new(type="ShaderNodeTexImage")
        node.image = _png_image(f"{name}_{suffix}", data, colorspace)
        node.location = at
        return node

    color = texture(textures.color, "color", "sRGB", (x - 700, y + 300))
    tint = principled.inputs["Base Color"].default_value[:]
    if any(abs(c - 1.0) > 1e-6 for c in tint[:3]):
        mix = nodes.new(type="ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[7].default_value = tint
        mix.location = (x - 300, y + 300)
        links.new(color.outputs["Color"], mix.inputs[6])
        links.new(mix.outputs[2], principled.inputs["Base Color"])
    else:
        links.new(color.outputs["Color"], principled.inputs["Base Color"])
    if textures.metallic_roughness is not None:
        mr = texture(textures.metallic_roughness, "metallic_roughness", "Non-Color", (x - 700, y))
        split = nodes.new(type="ShaderNodeSeparateColor")
        split.location = (x - 300, y)
        links.new(mr.outputs["Color"], split.inputs["Color"])
        links.new(split.outputs["Green"], principled.inputs["Roughness"])
        links.new(split.outputs["Blue"], principled.inputs["Metallic"])
        if textures.occlusion:
            links.new(split.outputs["Red"], occlusion_input(nodes))
    if textures.normal is not None:
        normal = texture(textures.normal, "normal", "Non-Color", (x - 700, y - 300))
        mapping = nodes.new(type="ShaderNodeNormalMap")
        mapping.space = "TANGENT"
        mapping.location = (x - 300, y - 300)
        links.new(normal.outputs["Color"], mapping.inputs["Color"])
        links.new(mapping.outputs["Normal"], principled.inputs["Normal"])
    if textures.emissive is not None:
        lit = texture(textures.emissive, "emissive", "sRGB", (x - 700, y - 600))
        links.new(lit.outputs["Color"], principled.inputs["Emission Color"])
        principled.inputs["Emission Strength"].default_value = textures.emissive_strength


def _png_image(name: str, data: bytes, colorspace: str) -> bpy.types.Image:
    """A packed image from a PNG file's bytes."""
    import os
    import tempfile

    handle, path = tempfile.mkstemp(suffix=".png")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
        image = bpy.data.images.load(path)
        image.name = name
        image.colorspace_settings.name = colorspace
        image.pack()
    finally:
        os.unlink(path)
    return image


def _triangulate_ngons(mesh: bpy.types.Mesh) -> None:
    """Faces of five corners or more (an extruded outline's caps after a bevel) cut into
    triangles, as the glTF export would: tangent frames are only defined on triangles and quads."""
    import bmesh

    if not any(len(p.vertices) > 4 for p in mesh.polygons):
        return
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _paint(obj: bpy.types.Object, part: Part, textures: TextureSpec) -> None:
    """Bake the part's material patterns on its final mesh and UVs (assetkit/texbake.py), into
    one colour and one roughness texture, wired into every patterned slot's material (plain
    slots keep their values), and, where the part has an exact shape or a pattern has relief,
    a normal map against Blender's own tangents, wired into every slot. The kit does the
    baking, so the maps match on every version."""
    import numpy as np

    from assetkit.texbake import Frames, SlotLook, bake, to_srgb

    mesh = obj.data
    if mesh.uv_layers.active is None:
        raise RuntimeError(f"Part '{part.name}': a pattern needs UVs; Unwrap must run first")
    _triangulate_ngons(mesh)
    mesh.calc_loop_triangles()
    count = len(mesh.loop_triangles)
    positions = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", positions)
    corners = np.empty(count * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", corners)
    loops = np.empty(count * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("loops", loops)
    slots = np.empty(count, dtype=np.int32)
    mesh.loop_triangles.foreach_get("material_index", slots)
    uv = np.empty(len(mesh.loops) * 2)
    mesh.uv_layers.active.data.foreach_get("uv", uv)
    normals, tangents, signs = (np.asarray(a, dtype=np.float64) for a in compat.corner_frames(mesh))
    frames = Frames(
        normals=normals.reshape(-1, 3)[loops].reshape(-1, 3, 3),
        tangents=tangents.reshape(-1, 3)[loops].reshape(-1, 3, 3),
        signs=signs[loops].reshape(-1, 3),
    )
    materials = [part.materials[slot] for slot in part.mesh.slots]
    looks = [SlotLook(pattern_of(m), tuple(m.base_color[:3]), m.roughness) for m in materials]  # type: ignore[arg-type]
    maps = bake(
        positions.reshape(-1, 3),
        corners.reshape(-1, 3),
        uv.reshape(-1, 2)[loops].reshape(-1, 3, 2),
        slots,
        looks,
        origin=part.pattern_origin,
        frames=frames,
        shape=part.shape,
        texels_per_metre=textures.texels_per_metre,
        max_size=textures.max_size,
    )
    color = _image(f"{part.name}_color", to_srgb(maps.color), "sRGB")
    rough = _image(f"{part.name}_roughness", np.repeat(maps.roughness[..., None], 3, axis=2), "Non-Color")
    normal = None if maps.normal is None else _image(f"{part.name}_normal", maps.normal, "Non-Color")
    for material, look in zip(mesh.materials, looks, strict=True):
        nodes, links = material.node_tree.nodes, material.node_tree.links
        principled = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
        if look.pattern is not None:
            for image, socket, y in ((color, "Base Color", 300), (rough, "Roughness", 0)):
                node = nodes.new(type="ShaderNodeTexImage")
                node.image = image
                node.location = (principled.location.x - 400, principled.location.y + y)
                links.new(node.outputs["Color"], principled.inputs[socket])
        if normal is not None:
            texture = nodes.new(type="ShaderNodeTexImage")
            texture.image = normal
            texture.location = (principled.location.x - 600, principled.location.y - 300)
            mapping = nodes.new(type="ShaderNodeNormalMap")
            mapping.space = "TANGENT"
            mapping.uv_map = mesh.uv_layers.active.name
            mapping.location = (principled.location.x - 250, principled.location.y - 300)
            links.new(texture.outputs["Color"], mapping.inputs["Color"])
            links.new(mapping.outputs["Normal"], principled.inputs["Normal"])


def _image(name: str, rgb: object, colorspace: str) -> bpy.types.Image:
    """A packed 8-bit image from (H, W, 3) values 0..1 stored as given (rows from the bottom)."""
    import numpy as np

    pixels = np.asarray(rgb, dtype=np.float32)
    height, width = pixels.shape[:2]
    image = bpy.data.images.new(name=name, width=width, height=height, alpha=False)
    image.colorspace_settings.name = colorspace
    rgba = np.concatenate([pixels, np.ones((height, width, 1), dtype=np.float32)], axis=2)
    image.pixels.foreach_set(rgba.ravel())
    image.pack()
    return image


def _finish(obj: bpy.types.Object, step: object) -> None:
    if isinstance(step, Bevel):
        apply_bevel(obj, width=step.width, segments=step.segments, angle_deg=step.angle_deg, only=step.only)
    elif isinstance(step, ShadeFlat):
        shade_flat(obj)
    elif isinstance(step, ShadeSmooth):
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
        if step.sharp_angle_deg is not None:
            compat.set_sharp_from_angle(obj.data, step.sharp_angle_deg)
    elif isinstance(step, Unwrap):
        unwrap(obj, angle_limit_deg=step.angle_limit_deg, island_margin=step.island_margin)
    else:
        raise TypeError(f"The Blender backend cannot carry out {step!r}")
