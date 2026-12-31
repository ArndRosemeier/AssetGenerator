"""A generated source mesh (an AI image-to-3D model), scaled, settled and rigged by the kit.

Some forms are faster to get from a picture than to sculpt: a monster with a skirt of a hundred
tendrils. `tools/fal3d.py` makes such a model from a recipe (a concept picture, then a 3D model
of it, reduced to game size) and commits it as `assets/sources/<id>/mesh.glb` with its textures.
This generator reads that file without Blender, turns it into the kit's frame and size, and
rigs it the way `organic.sculpt` rigs a sculpt: the spec places the bones and says which rough
shapes (`parts`: capsules, spheres, any sculpt node) each bone carries, and the kit derives the
skin weights from the distance to those shapes, so the weights do not depend on whatever the
model's maker guessed.

    "params": {
      "source": "assets/sources/creature_murkwatcher/mesh.glb",
      "slot": "hide",
      "height": 1.2,
      "parts": {"body": {"ellipsoid": {...}}, "tendril_a": {"capsule": {...}}},
      "rig": {"bones": {...}, "carry": {...}, "clips": {...}}
    }

`height` (metres) scales the model; `turn` (degrees about Z) turns it to face front (-Y); the
footprint is centred on the origin and the lowest point put on z = 0, then moved by `shift`
([x, y] metres; for a body held off centre by a staff or a lantern in one hand, so that its
middle is at x = 0 and the left side mirrors onto the right; such a spec sets
`qa.require_origin_at_base` false, as the origin is then the body's middle, not the footprint's),
and `parts` and `rig` are written in that final frame. The slot's material in the spec multiplies the textures (white,
roughness and metallic 1 keep them as they are). Optional `smooth` (default true). `tilt`
(degrees about X, first of all) lays down a model made upright from a top-down picture (a rug:
-90); `height` is then measured after the tilt. `flatten` (a factor) then scales heights
only: a lying hide whose model came out wavier than its size allows. A `pattern` on the slot's material paints its
layers over the model's own colour map (`assetkit/weather.py`: grime, soot, dust; no `relief`).
`glow` picks the parts that give light by their colour and height (`assetkit/glow.py`: a lamp's
glass, a crystal) and exports them as an emissive map.

A generated model often fuses parts that must move apart: a hand resting on a thigh, a tail
lying on a leg. `apart` (with a `rig`) lists pairs of bones whose flesh the model joined,
`[["hand.L", "thigh.L"], ...]` (a `.L` pair also stands for its `.R` twin): every triangle
that joins a vertex of one bone to a vertex of the other is cut away before the skin is bound,
so the weights do not blend across the join and the two pieces move apart without a sheet of
stretched skin between them. A vertex belongs to the bone whose part it is nearest. The cut
leaves a gap only where the two surfaces touched, usually hidden between them.

`drop` (boxes `[[x0, y0, z0], [x1, y1, z1]]` in the final frame) removes every triangle whose
middle lies inside one: a stray piece the model added, such as a tool floating beside a hand.
The model is placed before the cut, so the boxes and the parts are read off the same sheet; the
footprint left after the cut may be off centre (such a spec, like a shifted one, sets
`qa.require_origin_at_base` false).

`rejoin` (`[{"at": [x, y, z], "scale": 1.3, "move": [dx, dy, dz]}, ...]`, final frame) stretches and
moves the loose piece nearest `at` about that point: a leg the model left hanging short of its
hip, whose top then reaches into the body. `scale` is one number or three, `move` may be left out.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from assetkit import Asset, Mesh, Part, ShadeFlat, ShadeSmooth, Textures
from assetkit.glow import GlowError, glow
from assetkit.rest import rested
from assetkit.rigspec import RigError, build_rig
from assetkit.sculpt import SculptError, build_shape
from assetkit.skinning import bind
from assetkit.weather import WeatherError, weather
from assetkit.rig import Skin, twin_name
from blender.lib.glb import Glb
from blender.lib.spec import (
    AssetSpec,
    SpecError,
    as_bool,
    as_float,
    as_mapping,
    as_str,
    positive_float,
    reject_unknown,
    require_key,
    require_materials,
)

MATERIAL_SLOTS: tuple[str, ...] = ()  # from the spec: `slot`

_KEYS = ("source", "slot", "height", "tilt", "flatten", "turn", "shift", "smooth", "drop", "rejoin", "parts", "rig", "apart", "glow")
WELD = 1e-6  # metres: glTF splits vertices along UV seams; the skin treats them as one


@dataclass(frozen=True)
class SourceMaterial:
    """The spec's material values over the source's own images."""

    base_color: tuple[float, float, float, float]
    roughness: float
    metallic: float
    textures: Textures


@dataclass(frozen=True)
class Source:
    vertices: np.ndarray  # (V, 3), kit frame: Z up, front -Y
    triangles: np.ndarray  # (T, 3)
    uvs: np.ndarray  # (V, 2), glTF convention
    textures: Textures


def build(spec: AssetSpec) -> Asset:
    if "base" in spec.params:
        return _variant(spec)
    raw = spec.params
    reject_unknown(raw, _KEYS, "params")
    slot = as_str(require_key(raw, "slot", "params"), "params.slot")
    require_materials(spec.materials, (slot,), spec.generator)
    points, triangles, uvs, textures = _prepare(spec)
    m = spec.materials[slot]
    if m.pattern is not None:  # grime, soot, dust painted over the model's own colour map
        try:
            textures = weather(points, triangles, uvs, textures, m.pattern)
        except WeatherError as exc:
            raise SpecError(f"materials.{slot}.pattern: {exc}") from exc
    if "glow" in raw:
        textures = _glowing(points, triangles, uvs, textures, raw["glow"])
    materials = {slot: SourceMaterial(m.base_color, m.roughness, m.metallic, textures)}
    finish = (ShadeSmooth(),) if as_bool(raw.get("smooth", True), "params.smooth") else (ShadeFlat(),)
    if "rig" not in raw:
        if "apart" in raw:
            raise SpecError("params.apart: needs a params.rig (it names bones)")
        mesh = _mesh(points, triangles, uvs, slot)
        return Asset((Part(spec.asset_id, mesh, materials, finish),))
    height = positive_float(require_key(raw, "height", "params"), "params.height")
    return _rigged(spec.asset_id, raw, height, points, triangles, uvs, slot, materials, finish)


def _prepare(spec: AssetSpec) -> tuple[np.ndarray, np.ndarray, np.ndarray, Textures]:
    """The source read, placed in the kit's frame and size, and cut by `drop`."""
    raw = spec.params
    source_rel = as_str(require_key(raw, "source", "params"), "params.source")
    # The repo root holds the source: two levels above assets/specs/<id>.json, deeper for a
    # spec written elsewhere (a LOD level's spec under assets/out/).
    parents = spec.source_path.resolve().parents
    path = next((d / source_rel for d in parents if (d / source_rel).is_file()), parents[2] / source_rel)
    if not path.is_file():
        raise SpecError(f"params.source: no file {path}; make it with `python tools/fal3d.py {spec.asset_id}`")
    source = read_source(path)

    height = positive_float(require_key(raw, "height", "params"), "params.height")
    turn = math.radians(as_float(raw.get("turn", 0.0), "params.turn"))
    vertices = source.vertices
    tilt = math.radians(as_float(raw.get("tilt", 0.0), "params.tilt"))
    if tilt:  # about X before anything else: a model made upright from a top-down picture lies down
        c, s = math.cos(tilt), math.sin(tilt)
        vertices = vertices @ np.array([[1.0, 0.0, 0.0], [0.0, c, s], [0.0, -s, c]])
    points = _placed(vertices, height, turn, _shift(raw.get("shift", (0.0, 0.0))))
    if "flatten" in raw:  # heights only, after sizing: a rug or a hide whose model came out wavy
        points = points * np.array([1.0, 1.0, positive_float(raw["flatten"], "params.flatten")])
    if len(source.triangles) > spec.qa.max_triangles:
        raise SpecError(
            f"params.source: {len(source.triangles)} triangles, over qa.max_triangles "
            f"{spec.qa.max_triangles}; reduce it again with tools/fal3d.py --reduce"
        )

    triangles, uvs = source.triangles, source.uvs
    if raw.get("drop"):  # an empty list (a LOD level of a model cut by `drop`) cuts nothing
        points, triangles, uvs = _drop(points, triangles, uvs, raw["drop"])
    if raw.get("rejoin"):
        points = _rejoin(points, triangles, raw["rejoin"])
    # A thinned model may keep a triangle or two squeezed to a line: nobody sees one, and the gate refuses it.
    a, b, c = (points[triangles[:, k]] for k in range(3))
    flat = np.linalg.norm(np.cross(b - a, c - a), axis=1) < 4e-10
    if flat.any():
        points, triangles, uvs = _with_their_points(points, triangles[~flat], uvs)
    return points, triangles, uvs, source.textures


def _glowing(
    points: np.ndarray, triangles: np.ndarray, uvs: np.ndarray, textures: Textures, raw: object
) -> Textures:
    """`params.glow` read and applied."""
    where = "params.glow"
    spec = as_mapping(raw, where)
    reject_unknown(spec, ("hue", "saturation", "value", "above", "strength"), where)
    picks: dict = {"strength": positive_float(require_key(spec, "strength", where), f"{where}.strength")}
    for key in ("hue", "saturation", "value"):
        if key in spec:
            span = spec[key]
            if not (isinstance(span, (list, tuple)) and len(span) == 2):
                raise SpecError(f"{where}.{key}: [from, to]")
            picks[key] = tuple(as_float(v, f"{where}.{key}") for v in span)
    if "above" in spec:
        picks["above"] = as_float(spec["above"], f"{where}.above")
    try:
        return glow(points, triangles, uvs, textures, **picks)
    except GlowError as exc:
        raise SpecError(f"{where}: {exc}") from exc


def _rigged(
    asset_id: str,
    raw: dict,
    height: float,
    points: np.ndarray,
    triangles: np.ndarray,
    uvs: np.ndarray,
    slot: str,
    materials: dict,
    finish: tuple,
) -> Asset:
    parts = dict(as_mapping(raw.get("parts", {}), "params.parts"))
    try:
        rig = build_rig(
            raw["rig"],
            parts,
            lambda name: build_shape({"ref": name}, parts, f"params.rig (part '{name}')"),
            height,
            (0.0, 0.0, 0.0),
            "params.rig",
        )
        if "apart" in raw:
            triangles = _cut_apart(points, triangles, rig, _apart_pairs(raw["apart"], rig))
            points, triangles, uvs = _with_their_points(points, triangles, uvs)
        skin = _skin(points, triangles, rig)
    except (RigError, SculptError, ValueError) as exc:
        raise SpecError(str(exc)) from exc
    mesh = _mesh(points, triangles, uvs, slot)
    part = Part(asset_id, mesh, materials, finish, skin=skin)
    clips = rested(rig.clips, np.asarray(points, float), triangles, skin, rig.skeleton)
    return Asset((part,), skeleton=rig.skeleton, clips=clips)


def _drop(
    points: np.ndarray, triangles: np.ndarray, uvs: np.ndarray, raw: object
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`params.drop`: boxes `[[x0, y0, z0], [x1, y1, z1]]` (final frame, metres); every triangle
    whose middle is inside one is removed, with the vertices only it used. For a stray piece the
    model added (a tool floating beside the hand) that no rig can carry convincingly."""
    if not isinstance(raw, list) or not raw:
        raise SpecError("params.drop: a list of boxes [[x0, y0, z0], [x1, y1, z1]]")
    middles = points[triangles].mean(axis=1)
    gone = np.zeros(len(triangles), bool)
    for i, box in enumerate(raw):
        try:
            lo, hi = np.asarray(box, float)
            assert lo.shape == (3,) and (hi > lo).all()
        except (ValueError, TypeError, AssertionError):
            raise SpecError(f"params.drop[{i}]: a box [[x0, y0, z0], [x1, y1, z1]] with x0 < x1, y0 < y1, z0 < z1") from None
        inside = ((middles >= lo) & (middles <= hi)).all(axis=1)
        if not inside.any():
            raise SpecError(f"params.drop[{i}]: no triangle has its middle inside this box")
        gone |= inside
    return _with_their_points(points, triangles[~gone], uvs)


def _rejoin(points: np.ndarray, triangles: np.ndarray, raw: object) -> np.ndarray:
    """`params.rejoin`: the loose piece nearest each `at` scaled about it and moved."""
    if not isinstance(raw, list):
        raise SpecError('params.rejoin: a list of {"at": [x, y, z], "scale": 1.3, "move": [x, y, z]}')
    _, weld = np.unique(np.round(points / WELD).astype(np.int64), axis=0, return_inverse=True)
    corners = weld.reshape(-1)[triangles]
    label = np.arange(corners.max() + 1)
    while True:  # every vertex takes the lowest number its triangles hold, until none changes
        lowest = label[corners].min(axis=1)
        new = label.copy()
        np.minimum.at(new, corners.ravel(), np.repeat(lowest, 3))
        new = new[new]
        if (new == label).all():
            break
        label = new
    piece = label[weld.reshape(-1)]
    points = points.copy()
    for i, entry in enumerate(raw):
        where = f"params.rejoin[{i}]"
        node = as_mapping(entry, where)
        reject_unknown(node, ("at", "scale", "move"), where)
        try:
            at = np.asarray(require_key(node, "at", where), float).reshape(3)
            scale = np.broadcast_to(np.asarray(node.get("scale", 1.0), float), 3)
            move = np.asarray(node.get("move", (0.0, 0.0, 0.0)), float).reshape(3)
        except (ValueError, TypeError):
            raise SpecError(f"{where}: `at` and `move` are three numbers, `scale` one or three") from None
        if not (scale > 0).all():
            raise SpecError(f"{where}.scale: must be over 0")
        mine = piece == piece[np.argmin(((points - at) ** 2).sum(axis=1))]
        if mine.all():
            raise SpecError(f"{where}: the model is all one piece there, so nothing hangs loose")
        points[mine] = (points[mine] - at) * scale + at + move
    return points


def _with_their_points(
    points: np.ndarray, triangles: np.ndarray, uvs: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Only the vertices `triangles` use: one left over by a cut counts in the size, but not in the .glb."""
    used = np.unique(triangles)
    index = np.full(len(points), -1, np.int64)
    index[used] = np.arange(len(used))
    return points[used], index[triangles], uvs[used]


def _mesh(points: np.ndarray, triangles: np.ndarray, uvs: np.ndarray, slot: str) -> Mesh:
    return Mesh(
        vertices=tuple(map(tuple, points.tolist())),
        faces=tuple(map(tuple, triangles.tolist())),
        face_slots=(0,) * len(triangles),
        slots=(slot,),
        uvs=tuple(map(tuple, uvs.tolist())),
    )


def _apart_pairs(raw: object, rig: object) -> set[frozenset[str]]:
    """`params.apart` as unordered bone pairs, each with its mirror image (`.L` and `.R` swapped;
    a pair across the middle, `["thigh.L", "thigh.R"]`, is its own mirror image)."""
    names = {b.name for b in rig.skeleton.bones}  # type: ignore[attr-defined]
    if not isinstance(raw, list):
        raise SpecError("params.apart: a list of [bone, bone] pairs")
    pairs: set[frozenset[str]] = set()
    for i, pair in enumerate(raw):
        if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(n, str) for n in pair)):
            raise SpecError(f"params.apart[{i}]: a pair of bone names")
        for name in pair:
            if name not in names:
                raise SpecError(f"params.apart[{i}]: no bone '{name}'")
        if pair[0] == pair[1]:
            raise SpecError(f"params.apart[{i}]: a bone cannot be apart from itself")
        pairs.add(frozenset(pair))
        twins = [twin_name(n) if n.endswith((".L", ".R")) else n for n in pair]
        if twins != pair and all(t in names for t in twins):
            pairs.add(frozenset(twins))  # type: ignore[arg-type]
    return pairs


def _cut_apart(
    points: np.ndarray, triangles: np.ndarray, rig: object, pairs: set[frozenset[str]]
) -> np.ndarray:
    """`triangles` without those that join a vertex of one bone of a pair to one of the other;
    a vertex belongs to the bone whose carried part is nearest (seam copies welded)."""
    carriers = rig.carriers  # type: ignore[attr-defined]
    names = list(carriers)
    keys = np.round(points / WELD).astype(np.int64)
    _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    welded = points[first]
    distance = np.full((len(welded), len(names)), np.inf)
    for j, name in enumerate(names):
        for shape in carriers[name]:
            distance[:, j] = np.minimum(distance[:, j], shape(welded))
    owner = np.argmin(distance, axis=1)[inverse.reshape(-1)]
    cut = np.zeros((len(names), len(names)), dtype=bool)
    for pair in pairs:
        a, b = tuple(pair)
        if a in carriers and b in carriers:
            cut[names.index(a), names.index(b)] = cut[names.index(b), names.index(a)] = True
    o = owner[triangles]
    joins = cut[o[:, 0], o[:, 1]] | cut[o[:, 1], o[:, 2]] | cut[o[:, 2], o[:, 0]]
    return triangles[~joins]


def _shift(raw: object) -> tuple[float, float]:
    if not isinstance(raw, (list, tuple)) or len(raw) != 2:
        raise SpecError("params.shift: [x, y] in metres")
    return as_float(raw[0], "params.shift[0]"), as_float(raw[1], "params.shift[1]")


def _placed(
    vertices: np.ndarray, height: float, turn: float, shift: tuple[float, float] = (0.0, 0.0)
) -> np.ndarray:
    """Scaled to `height`, turned about Z, footprint centred on the origin, lowest point on z = 0,
    then moved by `shift` (x, y)."""
    lower, upper = vertices.min(axis=0), vertices.max(axis=0)
    span = upper[2] - lower[2]
    if span <= 0:
        raise SpecError("params.source: the model has no height")
    points = vertices * (height / span)
    c, s = math.cos(turn), math.sin(turn)
    points = points @ np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])
    lower, upper = points.min(axis=0), points.max(axis=0)
    centre = np.array([(lower[0] + upper[0]) / 2, (lower[1] + upper[1]) / 2, lower[2]])
    return points - centre + np.array([shift[0], shift[1], 0.0])


def _skin(points: np.ndarray, triangles: np.ndarray, rig: object) -> Skin:
    """The kit's weights, bound on the welded surface (vertices split along UV seams move as one)."""
    first, inverse = _seam_weld(points, triangles, rig)
    welded = bind(
        points[first],
        rig.carriers,  # type: ignore[attr-defined]
        rig.softness,  # type: ignore[attr-defined]
        rig.default_softness,  # type: ignore[attr-defined]
        parents={b.name: b.parent for b in rig.skeleton.bones},  # type: ignore[attr-defined]
        faces=inverse[triangles],
    )
    return Skin(
        welded.bones,
        tuple(welded.indices[i] for i in inverse),
        tuple(welded.weights[i] for i in inverse),
    )


SEAM = 0.25  # of the median edge: open edges this close are the two sides of one seam


def _seam_weld(points: np.ndarray, triangles: np.ndarray, rig: object) -> tuple[np.ndarray, np.ndarray]:
    """Which vertices share one skin weight: `(first, inverse)` as np.unique gives them.

    Copies at the same place (split along UV seams) are one. A reduced model also leaves seams
    whose two sides were thinned apart, so their vertices no longer meet: an open-edge vertex
    within `SEAM` of the median edge length of another open-edge vertex is welded to it too, if
    the bones they belong to are the same or touch (never across an `apart` cut). Without this
    the two sides get different weights and the seam opens into a crack when the body bends."""
    keys = np.round(points / WELD).astype(np.int64)
    _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.reshape(-1)
    welded = points[first]
    faces = inverse[triangles]
    edges = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1)
    edges = edges[edges[:, 0] != edges[:, 1]]
    unique, count = np.unique(edges, axis=0, return_counts=True)
    if not len(unique):
        return first, inverse
    lengths = np.linalg.norm(welded[unique[:, 0]] - welded[unique[:, 1]], axis=1)
    tol = SEAM * float(np.median(lengths))
    border = np.unique(unique[count == 1])
    if tol <= 0 or not len(border):
        return first, inverse
    carriers = rig.carriers  # type: ignore[attr-defined]
    parents = {b.name: b.parent for b in rig.skeleton.bones}  # type: ignore[attr-defined]
    names = list(carriers)
    distance = np.full((len(border), len(names)), np.inf)
    for j, name in enumerate(names):
        for shape in carriers[name]:
            distance[:, j] = np.minimum(distance[:, j], shape(welded[border]))
    owner = [names[k] for k in np.argmin(distance, axis=1)]
    cells: dict[tuple[int, int, int], list[int]] = {}
    cell = np.floor(welded[border] / tol).astype(np.int64)
    for i, c in enumerate(map(tuple, cell.tolist())):
        cells.setdefault(c, []).append(i)
    root = list(range(len(welded)))

    def find(v: int) -> int:
        while root[v] != v:
            root[v] = root[root[v]]
            v = root[v]
        return v

    for i, c in enumerate(map(tuple, cell.tolist())):
        best, best_d = -1, tol
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for k in cells.get((c[0] + dx, c[1] + dy, c[2] + dz), ()):
                        if k == i:
                            continue
                        d = float(np.linalg.norm(welded[border[i]] - welded[border[k]]))
                        if d < best_d:
                            best, best_d = k, d
        if best < 0:
            continue
        a, b = owner[i], owner[best]
        if a == b or parents.get(a) == b or parents.get(b) == a:
            ra, rb = find(int(border[i])), find(int(border[best]))
            if ra != rb:
                root[max(ra, rb)] = min(ra, rb)
    group = np.array([find(v) for v in range(len(welded))])
    _, rep, regroup = np.unique(group, return_index=True, return_inverse=True)
    return first[rep], regroup.reshape(-1)[inverse]


def read_source(path: Path) -> Source:
    """The first mesh of a .glb (its node's transform applied) in the kit's frame, with the
    images of its first material. Standard library and numpy only."""
    glb = Glb(path)
    doc = glb.doc
    node = next((n for n in doc.get("nodes", []) if "mesh" in n), None)
    if node is None:
        raise SpecError(f"{path.name} holds no mesh")
    primitives = doc["meshes"][node["mesh"]]["primitives"]
    if len(primitives) != 1:
        raise SpecError(f"{path.name}: expected one primitive (one material), found {len(primitives)}")
    primitive = primitives[0]
    attributes = primitive["attributes"]
    if "TEXCOORD_0" not in attributes:
        raise SpecError(f"{path.name}: the mesh has no UVs")
    local = np.asarray(glb.values(attributes["POSITION"]), dtype=np.float64)
    world = local @ _node_matrix(node)[:3, :3].T + _node_matrix(node)[:3, 3]
    vertices = np.stack([world[:, 0], -world[:, 2], world[:, 1]], axis=1)  # glTF Y up, front +Z
    triangles = np.asarray([i[0] for i in glb.values(primitive["indices"])], dtype=np.int64).reshape(-1, 3)
    uvs = np.asarray(glb.values(attributes["TEXCOORD_0"]), dtype=np.float64)
    material = doc["materials"][primitive.get("material", 0)]
    pbr = material.get("pbrMetallicRoughness", {})

    def image(ref: dict | None) -> bytes | None:
        if ref is None:
            return None
        picture = doc["images"][doc["textures"][ref["index"]]["source"]]
        if picture.get("mimeType", "image/png") != "image/png":
            raise SpecError(f"{path.name}: image '{picture.get('name')}' is {picture.get('mimeType')}, not PNG")
        view = doc["bufferViews"][picture["bufferView"]]
        start = view.get("byteOffset", 0)
        return bytes(glb.binary[start : start + view["byteLength"]])

    color = image(pbr.get("baseColorTexture"))
    if color is None:
        raise SpecError(f"{path.name}: the material has no colour texture")
    packed, shade = pbr.get("metallicRoughnessTexture"), material.get("occlusionTexture")
    if shade is not None and (packed is None or shade["index"] != packed["index"]):
        raise SpecError(f"{path.name}: occlusion must sit in the red of the metallic-roughness image")
    textures = Textures(color, image(packed), image(material.get("normalTexture")), shade is not None)
    return Source(vertices, triangles, uvs, textures)


def _node_matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.asarray(node["matrix"], dtype=np.float64).reshape(4, 4).T
    x, y, z, w = node.get("rotation", [0.0, 0.0, 0.0, 1.0])
    rotation = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )
    matrix = np.eye(4)
    matrix[:3, :3] = rotation * np.asarray(node.get("scale", [1.0, 1.0, 1.0]))[None, :]
    matrix[:3, 3] = node.get("translation", [0.0, 0.0, 0.0])
    return matrix


from blender.generators.mesh_variant import variant as _variant  # noqa: E402  (it builds on this module)
