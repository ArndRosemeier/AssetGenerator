"""Reduce a generated source mesh (an AI image-to-3D model) to game size, keeping its UVs and textures.

`tools/fal3d.py` runs this once, right after a model comes back from fal.ai: the raw model is too
heavy to commit (hundreds of thousands of triangles, 4K maps), and the asset kit's own simplifier
needs a closed mesh, which such models are not. Blender's collapse decimation keeps the UV seams,
so the textures still fit. The file's split vertices are welded first: a .glb holds one vertex
per UV and normal, so the raw model arrives as thousands of loose patches, and collapsing those
one by one tears gaps between them that show the sky through a statue. The result is the committed source `assets/sources/<id>/mesh.glb`,
which the `mesh.source` generator reads without Blender.

Payload: `in` (raw .glb), `out` (.glb), `max_triangles`, `texture_size` (longest side, pixels).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from collections.abc import Mapping

import bpy

from blender.lib.export import export_glb
from blender.lib.report import Report, check, failed_checks
from blender.lib.runner import execute
from blender.lib.scene import activate, reset_scene


def _triangles(objects: list[bpy.types.Object]) -> int:
    total = 0
    for obj in objects:
        obj.data.calc_loop_triangles()
        total += len(obj.data.loop_triangles)
    return total


def handle(payload: Mapping[str, object]) -> Report:
    source, out = Path(str(payload["in"])), Path(str(payload["out"]))
    budget, size = int(payload["max_triangles"]), int(payload["texture_size"])  # type: ignore[arg-type]
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=str(source))
    meshes = [obj for obj in bpy.data.objects if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"{source.name} holds no mesh")
    # Bake the importer's Y-up rotation and any parent transforms into the mesh.
    for obj in meshes:
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
    for obj in bpy.data.objects:
        obj.select_set(obj.type == "MESH")
    activate(meshes[0])
    if len(meshes) > 1:
        bpy.ops.object.join()
    mesh = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for obj in [o for o in bpy.data.objects if o is not mesh]:
        bpy.data.objects.remove(obj)

    # Weld what the file format split (UVs and normals sit on face corners in Blender, so
    # the seams stay where they are).
    import bmesh  # after bpy: as a Python module, Blender offers it only then

    welded = bmesh.new()
    welded.from_mesh(mesh.data)
    loose = len(welded.verts)
    bmesh.ops.remove_doubles(welded, verts=welded.verts, dist=max(mesh.dimensions) * 1e-6)
    joined = loose - len(welded.verts)
    welded.to_mesh(mesh.data)
    welded.free()

    before = _triangles([mesh])
    if before > budget:
        modifier = mesh.modifiers.new(name="Reduce", type="DECIMATE")
        modifier.decimate_type = "COLLAPSE"
        modifier.ratio = budget / before
        modifier.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    after = _triangles([mesh])

    # Generated models put a few UVs a hair outside the unit square (seen: -0.0002), which
    # the generate gate refuses; pull those (less than a texel at 4096) back onto the edge.
    for layer in mesh.data.uv_layers:
        for loop_uv in layer.data:
            u, v = loop_uv.uv
            if -1e-3 < u < 0.0 or 1.0 < u < 1.001 or -1e-3 < v < 0.0 or 1.0 < v < 1.001:
                loop_uv.uv = (min(1.0, max(0.0, u)), min(1.0, max(0.0, v)))

    resized = []
    for image in bpy.data.images:
        if image.size[0] == 0:
            continue
        w, h = image.size
        scale = min(1.0, size / max(w, h))
        if scale < 1.0:
            image.scale(max(1, round(w * scale)), max(1, round(h * scale)))
        image.file_format = "PNG"
        resized.append(f"{image.name} {w}x{h} -> {image.size[0]}x{image.size[1]}")

    export_glb([mesh], out, image_format="AUTO")
    checks = [
        check("within_budget", after <= budget * 1.02, f"{before} -> {after} triangles (budget {budget})"),
        check("has_uvs", mesh.data.uv_layers.active is not None, "UVs kept"),
    ]
    return {
        "ok": not failed_checks(checks),
        "command": "reduce_source",
        "outputs": {"glb": str(out)},
        "stats": {
            "triangles_before": before,
            "triangles": after,
            "vertices_welded": joined,
            "dimensions_m": [round(v, 4) for v in mesh.dimensions],
            "images": resized,
        },
        "checks": checks,
        "errors": [],
    }


execute("reduce_source", handle)
