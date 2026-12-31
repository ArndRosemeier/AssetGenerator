"""Reduce a generated source mesh (an AI image-to-3D model) to game size, keeping its UVs and textures.

`tools/fal3d.py` runs this once, right after a model comes back from fal.ai: the raw model is too
heavy to commit (hundreds of thousands of triangles, 4K maps), and the asset kit's own simplifier
needs a closed mesh, which such models are not. Blender's collapse decimation keeps the UV seams,
so the textures still fit. The file's split vertices are welded first: a .glb holds one vertex
per UV and normal, so the raw model arrives as thousands of loose patches, and collapsing those
one by one tears gaps between them that show the sky through a statue. The result is the committed source `assets/sources/<id>/mesh.glb`,
which the `mesh.source` generator reads without Blender.

With `bake` the reduced mesh gets a fresh unwrap and maps baked from the raw model instead of
its old seams and shrunk maps (`blender/lib/rebake.py`): sharper, with the raw shape in a normal
map and its folds in an occlusion map. Needs xatlas and takes a minute or two.

Payload: `in` (raw .glb), `out` (.glb), `max_triangles`, `texture_size` (longest side, pixels),
`bake` (default false), `remesh` (with `bake`; the detail kept, as a share of the longest side, such as 0.004), `box` (optional, `[[x0, y0], [x1, y1]]` in plan, Z up: only what
stands inside it is kept, one thing out of a model of several).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from collections.abc import Mapping

import bpy

from blender.lib import rebake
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


def _bake(high: bpy.types.Object, low: bpy.types.Object, size: int) -> dict[str, float]:
    """The reduced mesh smoothed, unwrapped and given maps baked from the raw one, which goes."""
    import bmesh  # after bpy: as a Python module, Blender offers it only then

    if low.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    shape = bmesh.new()
    shape.from_mesh(low.data)
    # Thinning leaves a needle without any area now and then, which the generate gate refuses.
    bmesh.ops.dissolve_degenerate(shape, edges=shape.edges, dist=1e-5 * max(low.dimensions))
    bmesh.ops.triangulate(shape, faces=[face for face in shape.faces if len(face.verts) > 3])
    bmesh.ops.recalc_face_normals(shape, faces=shape.faces)
    open_edges = sum(edge.is_boundary for edge in shape.edges)
    for face in shape.faces:
        face.smooth = True
    shape.to_mesh(low.data)
    shape.free()
    charts = rebake.unwrap(low.data, size)
    figures = rebake.bake(high, low, size)
    bpy.data.objects.remove(high)
    activate(low)
    return {"charts": charts, "open_edges": open_edges, **figures}


def handle(payload: Mapping[str, object]) -> Report:
    source, out = Path(str(payload["in"])), Path(str(payload["out"]))
    budget, size = int(payload["max_triangles"]), int(payload["texture_size"])  # type: ignore[arg-type]
    baking = bool(payload.get("bake", False))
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
    if payload.get("box"):
        (x0, y0), (x1, y1) = payload["box"]  # type: ignore[misc]
        outside = [v for v in welded.verts if not (x0 <= v.co.x <= x1 and y0 <= v.co.y <= y1)]
        bmesh.ops.delete(welded, geom=outside, context="VERTS")
        if not welded.faces:
            raise RuntimeError(f"nothing of {source.name} stands in the box {payload['box']}")
    loose = len(welded.verts)
    bmesh.ops.remove_doubles(welded, verts=welded.verts, dist=max(mesh.dimensions) * 1e-6)
    joined = loose - len(welded.verts)
    open_edges = sum(edge.is_boundary for edge in welded.edges)
    welded.to_mesh(mesh.data)
    welded.free()

    before = _triangles([mesh])
    high, crumbs = None, 0
    if baking:
        high = mesh
        mesh = high.copy()
        mesh.data = high.data.copy()
        bpy.context.scene.collection.objects.link(mesh)
        high.select_set(False)
        activate(mesh)
        # Seams in the UVs would steer the thinning along them.
        for layer in list(mesh.data.uv_layers):
            mesh.data.uv_layers.remove(layer)
        crumbs = rebake.drop_crumbs(mesh.data, 0.012 * max(high.dimensions))
        if payload.get("remesh"):
            # One closed skin round everything first: models of a thousand loose, crossing
            # pieces (Trellis) stop thinning far above the budget.
            voxel = float(payload["remesh"]) * max(high.dimensions)  # type: ignore[arg-type]
            # Sheets with an edge have no inside, and the skin would have holes there.
            sheet = mesh.modifiers.new(name="Sheet", type="SOLIDIFY")
            sheet.thickness, sheet.offset = 1.5 * voxel, 0.0
            bpy.ops.object.modifier_apply(modifier=sheet.name)
            skin = mesh.modifiers.new(name="Skin", type="REMESH")
            skin.mode, skin.voxel_size = "VOXEL", voxel
            bpy.ops.object.modifier_apply(modifier=skin.name)
            crumbs += rebake.drop_crumbs(mesh.data, 0.012 * max(high.dimensions))
    if _triangles([mesh]) > budget:
        modifier = mesh.modifiers.new(name="Reduce", type="DECIMATE")
        modifier.decimate_type = "COLLAPSE"
        modifier.ratio = budget / _triangles([mesh])
        modifier.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    after = _triangles([mesh])

    if high is not None:
        baked = _bake(high, mesh, size)
        export_glb([mesh], out, image_format="AUTO")
        checks = [
            check("within_budget", after <= budget * 1.02, f"{before} -> {after} triangles (budget {budget})"),
            check(
                "no_new_holes",
                baked["open_edges"] <= open_edges,
                f"{baked['open_edges']} open edges (the raw model: {open_edges})",
            ),
        ]
        return {
            "ok": not failed_checks(checks),
            "command": "reduce_source",
            "outputs": {"glb": str(out)},
            "stats": {
                "triangles_before": before,
                "triangles": after,
                "vertices_welded": joined,
                "crumbs_dropped": crumbs,
                "dimensions_m": [round(v, 4) for v in mesh.dimensions],
                "images": [f"baked {size}x{size}: {baked}"],
            },
            "checks": checks,
            "errors": [],
        }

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
