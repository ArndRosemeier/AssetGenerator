"""Give a reduced mesh a fresh unwrap and bake the full-detail model's looks into its maps.

An image-to-3D model comes with an unwrap of thousands of slivers. Thinning a mesh that keeps
those seams spends its triangles along them and leaves notches and blur. So the reducer thins the
bare shape, unwraps the result anew (xatlas: few, large charts) and bakes what the thinning lost:
colour, roughness, metallic, a tangent-space normal map that holds the shape of the original's
hundreds of thousands of triangles, and ambient occlusion for its folds.
"""

from __future__ import annotations

from typing import Any

import bpy
import numpy as np

from assetkit.baked import fill, in_uv_frame, shrink, widen
from blender.lib.scene import occlusion_input

#: Colour, normal and roughness are baked this many times finer than the maps, then averaged down.
OVERSAMPLE = 4
#: Occlusion is slow (many rays per texel), so it is baked this many times finer, with these rays.
OCCLUSION_OVERSAMPLE = 2
OCCLUSION_RAYS = 16
#: How far the two surfaces may lie apart, as a share of the model's longest side.
CAGE = 0.012
REACH = 0.03


def drop_crumbs(mesh: bpy.types.Mesh, smallest: float) -> int:
    """Remove loose shells no larger than `smallest` (metres) in any direction; the largest shell
    always stays. Returns the faces removed."""
    import bmesh  # after bpy: as a Python module, Blender offers it only then

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    seen: set[int] = set()
    shells: list[list[Any]] = []
    for face in bm.faces:
        if face.index in seen:
            continue
        seen.add(face.index)
        stack, shell = [face], []
        while stack:
            here = stack.pop()
            shell.append(here)
            for edge in here.edges:
                for other in edge.link_faces:
                    if other.index not in seen:
                        seen.add(other.index)
                        stack.append(other)
        shells.append(shell)
    shells.sort(key=len, reverse=True)
    crumbs = []
    for shell in shells[1:]:
        points = np.array([v.co[:] for face in shell for v in face.verts])
        if np.ptp(points, axis=0).max() < smallest:
            crumbs += shell
    bmesh.ops.delete(bm, geom=crumbs, context="FACES")
    bm.to_mesh(mesh)
    bm.free()
    return len(crumbs)


def unwrap(mesh: bpy.types.Mesh, texture_size: int) -> int:
    """A new unwrap in place of the mesh's UV layers (triangles only). Returns the chart count."""
    try:
        import xatlas
    except ImportError as exc:
        raise RuntimeError("baking a source needs xatlas: `pip install xatlas` in Blender's Python") from exc

    points = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3)
    corners = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("vertex_index", corners)
    if len(corners) != 3 * len(mesh.polygons):
        raise RuntimeError("unwrap: the mesh is not all triangles")

    atlas = xatlas.Atlas()
    atlas.add_mesh(points / np.ptp(points, axis=0).max(), corners.reshape(-1, 3).astype(np.uint32))
    charts, pack = xatlas.ChartOptions(), xatlas.PackOptions()
    charts.max_cost, charts.normal_deviation_weight, charts.max_iterations = 8.0, 0.5, 4
    pack.resolution, pack.padding, pack.bilinear = texture_size, 2, True
    atlas.generate(charts, pack)
    if atlas.atlas_count != 1:
        raise RuntimeError(f"unwrap: {atlas.atlas_count} atlases, expected one")
    _, indices, uvs = atlas[0]
    if len(indices) != len(mesh.polygons):
        raise RuntimeError("unwrap: xatlas dropped faces")

    for layer in list(mesh.uv_layers):
        mesh.uv_layers.remove(layer)
    layer = mesh.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", np.clip(uvs[indices.ravel()], 0.0, 1.0).astype(np.float32).ravel())
    return int(atlas.chart_count)


def _object_to_uv_frame(mesh: bpy.types.Mesh, baked: np.ndarray) -> np.ndarray:
    def read(data: bpy.types.bpy_prop_collection, name: str, width: int) -> np.ndarray:
        values = np.empty(len(data) * width, np.float32)
        data.foreach_get(name, values)
        return values.reshape(-1, width)

    corners = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("vertex_index", corners)
    uv = read(mesh.uv_layers.active.data, "uv", 2).reshape(-1, 3, 2).astype(np.float64)
    points, normals = read(mesh.vertices, "co", 3), read(mesh.vertex_normals, "vector", 3)
    return in_uv_frame(points, normals, corners.reshape(-1, 3), uv, baked)


def bake(
    high: bpy.types.Object, low: bpy.types.Object, size: int, folds: float | None = None, lighten: float = 1.0,
    fade: float = 0.0,
) -> dict[str, float]:
    """Bake `high` (its own material) into new maps of `low` and give it a material that shows
    them. `folds`: how far away something may stand and still darken a spot, as a share of the
    longest side (none: any distance, so the inside of a cask is black).
    `lighten`: the power the colours are raised to (under 1: lighter).
    `fade`: how much of their colour goes, from 0 (none) to 1 (grey). Returns figures for the report."""
    if size & (size - 1):
        raise RuntimeError(f"texture_size {size}: baking needs a power of two")
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    if len(high.data.materials) != 1:
        raise RuntimeError(f"baking needs one material, this model has {len(high.data.materials)}")
    tree = high.data.materials[0].node_tree
    principled = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    surface = next(node for node in tree.nodes if node.type == "OUTPUT_MATERIAL").inputs["Surface"]
    emission = tree.nodes.new("ShaderNodeEmission")

    material = bpy.data.materials.new("baked")
    material.use_nodes = True
    low.data.materials.clear()
    low.data.materials.append(material)
    target = material.node_tree.nodes.new("ShaderNodeTexImage")
    material.node_tree.nodes.active = target
    longest = max(high.dimensions)
    if folds is not None:
        scene.world = scene.world or bpy.data.worlds.new("World")
        scene.world.light_settings.distance = folds * longest

    def render(
        kind: str, socket: str | None, factor: int, rays: int, colorspace: str = "Non-Color"
    ) -> np.ndarray:
        if socket is None:
            tree.links.new(principled.outputs[0], surface)
        else:
            source = principled.inputs[socket]
            if source.links:
                tree.links.new(source.links[0].from_socket, emission.inputs["Color"])
            else:
                for link in list(emission.inputs["Color"].links):
                    tree.links.remove(link)
                value = source.default_value
                flat = (value, value, value, 1.0) if isinstance(value, float) else value
                emission.inputs["Color"].default_value = flat
            tree.links.new(emission.outputs[0], surface)
        side = size * factor
        image = bpy.data.images.new("bake", side, side, alpha=True, float_buffer=kind == "NORMAL")
        image.colorspace_settings.name = colorspace
        image.pixels.foreach_set(np.zeros((size * factor) ** 2 * 4, np.float32))  # no alpha: not baked
        target.image = image
        scene.cycles.samples = rays
        bpy.ops.object.select_all(action="DESELECT")
        high.select_set(True)
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        bpy.ops.object.bake(
            type=kind,
            use_selected_to_active=True,
            cage_extrusion=CAGE * longest,
            max_ray_distance=REACH * longest,
            margin=0,
            use_clear=False,
            normal_space="OBJECT",
        )
        pixels = np.empty((size * factor) ** 2 * 4, np.float32)
        image.pixels.foreach_get(pixels)
        bpy.data.images.remove(image)
        pixels = pixels.reshape(size * factor, size * factor, 4)
        return widen(shrink(_object_to_uv_frame(low.data, pixels) if kind == "NORMAL" else pixels, factor), 1)

    color = render("EMIT", "Base Color", OVERSAMPLE, 1, "sRGB")
    normal = render("NORMAL", None, OVERSAMPLE, 1)
    rough = render("EMIT", "Roughness", OVERSAMPLE, 1)
    metal = render("EMIT", "Metallic", OVERSAMPLE, 1)
    occlusion = render("AO", None, OCCLUSION_OVERSAMPLE, OCCLUSION_RAYS)

    if not 0.5 <= lighten <= 1.0:
        raise RuntimeError(f"lighten {lighten}: 0.5 to 1")
    color[..., :3] = np.clip(color[..., :3], 0.0, 1.0) ** lighten
    if not 0.0 <= fade <= 1.0:
        raise RuntimeError(f"fade {fade}: 0 to 1")
    grey = color[..., :3] @ np.array((0.2126, 0.7152, 0.0722), color.dtype)
    color[..., :3] += (grey[..., None] - color[..., :3]) * fade

    covered = float((color[..., 3] > 0).mean())
    vectors = fill(normal)[..., :3] * 2.0 - 1.0
    vectors /= np.maximum(np.linalg.norm(vectors, axis=2, keepdims=True), 1e-6)
    packed = np.ones((size, size, 4), np.float32)
    for channel, baked in enumerate((occlusion, rough, metal)):
        packed[..., channel] = fill(baked)[..., 0]

    def keep(name: str, pixels: np.ndarray, colorspace: str) -> bpy.types.Image:
        image = bpy.data.images.new(name, size, size, alpha=False)
        image.colorspace_settings.name = colorspace
        pixels[..., 3] = 1.0
        image.pixels.foreach_set(np.ascontiguousarray(pixels, np.float32).ravel())
        image.file_format = "PNG"
        image.pack()
        return image

    maps = {
        "color": keep("color", fill(color), "sRGB"),
        "normal": keep("normal", np.dstack([vectors * 0.5 + 0.5, np.ones((size, size))]), "Non-Color"),
        "orm": keep("occlusion_roughness_metallic", packed, "Non-Color"),
    }
    _show(material, maps)
    return {
        "covered": round(covered, 3),
        "occlusion": round(float(packed[..., 0].mean()), 3),
        "roughness": round(float(packed[..., 1].mean()), 3),
        "metallic": round(float(packed[..., 2].mean()), 3),
    }


def _show(material: bpy.types.Material, maps: dict[str, bpy.types.Image]) -> None:
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    output, shader = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeBsdfPrincipled")
    links.new(shader.outputs[0], output.inputs["Surface"])

    def texture(name: str) -> bpy.types.NodeSocket:
        node = nodes.new("ShaderNodeTexImage")
        node.image = maps[name]
        return node.outputs["Color"]

    links.new(texture("color"), shader.inputs["Base Color"])
    mapping = nodes.new("ShaderNodeNormalMap")
    links.new(texture("normal"), mapping.inputs["Color"])
    links.new(mapping.outputs["Normal"], shader.inputs["Normal"])
    split = nodes.new("ShaderNodeSeparateColor")
    links.new(texture("orm"), split.inputs["Color"])
    links.new(split.outputs["Red"], occlusion_input(nodes))
    links.new(split.outputs["Green"], shader.inputs["Roughness"])
    links.new(split.outputs["Blue"], shader.inputs["Metallic"])
