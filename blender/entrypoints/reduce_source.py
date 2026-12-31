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
`bake` (default false), `box` (optional, `[[x0, y0], [x1, y1]]` in plan, Z up: only what
stands inside it is kept, one thing out of a model of several), `close` (optional, needs `bake`: a
share of the longest side, such as 0.006). `close` wraps the raw
model's thousand loose scraps in one closed skin with cells of that size before thinning it: for heaps,
nests and rubble, which come back in pieces that collapse no further and are open below. `cut` (optional, boxes `[[x, y, z], [x, y, z]]`): what stands in
them is taken away. `remesh` (optional, needs `bake`: a share of the longest side, such as 0.004): a
thin skin round every sheet instead of a solid, for figures and furniture (mugs stay hollow, chairs stay chairs).
`folds` (optional, needs `bake`: a share of the longest side, such as 0.03): only what is nearer than that darkens
a spot. For things one looks into: without it the inside of a cask is black.
`lighten` (optional, needs `bake`: 0.5 to 1): the colours are raised to this power, for a model that came back too dark.
`fade` (optional, needs `bake`: 0 to 1): how much of their colour goes (1: grey), for stone that came back green.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from collections.abc import Mapping

import bpy
import numpy as np

from blender.generators.quadruped_generator.sdf import Grid, surface_nets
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


def _as_png(image: bpy.types.Image) -> None:
    """Some models come with WebP pictures; the generators read PNG, and a file keeps its own kind."""
    image.file_format = "PNG"
    image.pack()
    if not bytes(image.packed_file.data[:4]).startswith(b"\x89PNG"):
        raise RuntimeError(f"{image.name}: could not be packed as PNG")


def _bake(
    high: bpy.types.Object, low: bpy.types.Object, size: int, folds: float | None, lighten: float, fade: float
) -> dict[str, float]:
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
    figures = rebake.bake(high, low, size, folds, lighten, fade)
    bpy.data.objects.remove(high)
    activate(low)
    return {"charts": charts, "open_edges": open_edges, **figures}


def _spread(cells: np.ndarray) -> np.ndarray:
    """Every cell that is set, and its six neighbours."""
    out = cells.copy()
    for axis in range(3):
        ahead, behind = [slice(None)] * 3, [slice(None)] * 3
        ahead[axis], behind[axis] = slice(1, None), slice(None, -1)
        out[tuple(ahead)] |= cells[tuple(behind)]
        out[tuple(behind)] |= cells[tuple(ahead)]
    return out


def _close(low: bpy.types.Object, share: float) -> None:
    """One closed skin round everything: what no path from above or the sides reaches is inside. The
    model stands on the ground, so a heap that is open below comes out solid."""
    low.data.calc_loop_triangles()
    points = np.empty(len(low.data.vertices) * 3)
    low.data.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3)
    corners = np.empty(len(low.data.loop_triangles) * 3, dtype=np.int64)
    low.data.loop_triangles.foreach_get("vertices", corners)
    a, b, c = (points[corners.reshape(-1, 3)[:, k]] for k in range(3))
    step = share * max(low.dimensions)
    longest = max(np.linalg.norm(b - a, axis=1).max(), np.linalg.norm(c - a, axis=1).max(), np.linalg.norm(c - b, axis=1).max())
    parts = int(np.ceil(longest / step * 1.5)) + 1
    pad = 3
    lo = points.min(0) - pad * step
    shape = tuple(int(n) for n in np.ceil((points.max(0) - lo) / step).astype(int) + pad + 1)
    skin = np.zeros(shape, dtype=bool)
    # The large triangles take many samples, the small ones (nearly all) their corners.
    size = np.maximum(np.linalg.norm(b - a, axis=1), np.linalg.norm(c - a, axis=1))
    for n in range(1, parts + 1):
        now = np.ceil(size / step * 1.5).clip(1, parts).astype(int) == n
        if not now.any():
            continue
        for i in range(n + 1):
            for k in range(n + 1 - i):
                at = a[now] + (b[now] - a[now]) * (i / n) + (c[now] - a[now]) * (k / n)
                skin[tuple(((at - lo) / step).astype(int).T)] = True
    wall = _spread(skin)
    outside = np.zeros(shape, dtype=bool)
    outside[[0, -1], :, :] = outside[:, [0, -1], :] = outside[:, :, -1] = True
    wall[:, :, :pad] = True  # the ground
    outside &= ~wall
    while True:
        more = _spread(outside) & ~wall
        if (more == outside).all():
            break
        outside = more
    solid = ~_spread(outside) | skin
    solid[:, :, :pad] = False
    solid[[0, -1], :, :] = solid[:, [0, -1], :] = False
    field = solid.astype(np.float32)
    for axis in range(3):  # soft steps instead of blocks
        field = 0.5 * field + 0.25 * (np.roll(field, 1, axis) + np.roll(field, -1, axis))
    grid = Grid(lo + 0.5 * step, lo + 0.5 * step, step)  # its lowest corner and its step count here
    grid.values = 0.42 - field
    verts, faces = surface_nets(grid)
    skinned = bpy.data.meshes.new(low.data.name)
    skinned.from_pydata(verts.tolist(), [], faces.tolist())
    low.data = skinned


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
    for low, top in payload.get("cut") or []:  # type: ignore[attr-defined]
        inside = [v for v in welded.verts if all(a <= c <= b for a, c, b in zip(low, v.co, top, strict=True))]
        if not inside:
            raise RuntimeError(f"cut: nothing of {source.name} is in the box {low} to {top}")
        bmesh.ops.delete(welded, geom=inside, context="VERTS")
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
        if payload.get("close"):
            _close(mesh, float(payload["close"]))  # type: ignore[arg-type]
            # What lies inside the closed skin (the back of a shard, a pocket) is seen by nobody.
            crumbs += rebake.drop_crumbs(mesh.data, 0.05 * max(high.dimensions))
    if _triangles([mesh]) > budget:
        modifier = mesh.modifiers.new(name="Reduce", type="DECIMATE")
        modifier.decimate_type = "COLLAPSE"
        modifier.ratio = budget / _triangles([mesh])
        modifier.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    after = _triangles([mesh])

    if high is not None:
        folds = None if payload.get("folds") is None else float(payload["folds"])  # type: ignore[arg-type]
        lighten, fade = float(payload.get("lighten") or 1.0), float(payload.get("fade") or 0.0)  # type: ignore[arg-type]
        baked = _bake(high, mesh, size, folds, lighten, fade)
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
    for image in list(bpy.data.images):
        if image.size[0] == 0:
            continue
        w, h = image.size
        scale = min(1.0, size / max(w, h))
        if scale < 1.0:
            image.scale(max(1, round(w * scale)), max(1, round(h * scale)))
        resized.append(f"{image.name} {w}x{h} -> {image.size[0]}x{image.size[1]}")
        _as_png(image)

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
