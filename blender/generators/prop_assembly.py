"""prop.assembly: a hard-surface prop written in the spec as exact pieces (assetkit/assembly.py).

Lanterns, cages, chests, tools, furniture, fittings: anything made of turned, cut and bent parts
with crisp edges. A new prop is a new spec, not new code.

    "params": {
      "parts":  {"post": {"box": {"size": [0.016, 0.016, 0.3]}, "slot": "iron"}},
      "pieces": [
        {"lathe": {"profile": [[0.1, 0], [0.1, 0.02], [0.08, 0.03]]}, "slot": "iron"},
        {"ref": "post", "at": [0.08, 0, 0.18], "repeat": {"around": 4, "start": 45}},
        {"cylinder": {"a": [0, 0, 0.03], "b": [0, 0, 0.33], "radius": 0.07}, "slot": "glass"}
      ],
      "bevel": 0.002
    }

`bevel` (metres, default 0) rounds edges sharper than 30 degrees on pieces at least 8 bevels
thick (or marked `"bevel": true`), so edges catch light and wear patterns find them;
`sharp_angle` (default 35) keeps edges that turn more hard in the shading and rounds the rest;
`detail` (default 1) scales how many sides round shapes get; `settle` (default true) centres
the footprint on the origin and stands the prop on z = 0.
Material slots are the spec's materials, each used by some piece. Patterns on them are written
in the pieces' coordinates.

`marks` name frames a game attaches things to, written into the .glb as empty nodes
(assetkit/marks.py): a weapon's `grip`, `grip2`, `sheath`, `tip`, a bow's `nock`, a shield's
`strap`. Build a held item with its grip at the origin, the handle up Z and the edge to the
front (-Y), and `"settle": false`; a grip's `thickness` is measured from the mesh when left out.

    "marks": {"grip": {"at": [0, 0, 0]}, "tip": {"at": [0, 0, 0.71]}}

`separate` lists material slots whose pieces become their own mesh node, named after the slot,
so a game can hide or replace them: a bow's `string`, drawn live from `tip` to `tip2` through
the hand. `{"node": "bow", "slots": ["bow_stick", "bow_hair"]}` puts several slots in one node
(a fiddle's bow). Needs `"settle": false` and no `rig`.

A `rig` makes it move: a drum and its crank, a lid, a wheel, a banner.

    "rig": {
      "bones": {"frame": {"head": [0, 0, 0], "tail": [0, 0, 0.3]},
                "wheel": {"parent": "frame", "head": [-0.4, 0, 1], "tail": [0.4, 0, 1]}},
      "clips": {"Turn": {"seconds": 4, "motions": [{"spin": {"bone": "wheel", "turns": 1}}]}}
    }

A piece with `"bone": "wheel"` turns rigidly with it; one with `"bones": [...]` (a `sheet`,
a `tube`) bends along that chain, each vertex shared by the nearest bones over `softness`
metres (default 0.05); a piece with neither moves with the root bone. Clips use the motions
of assetkit/motion.py: `spin` turns a bone about its own axis, `wave` ripples a chain,
`keys` poses it.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from assetkit import Asset, Bevel, MeshBuilder, Part, ShadeSmooth, Unwrap
from assetkit.assembly import AssemblyError, bevelled_triangles, build_pieces
from assetkit.marks import HELD, Mark, MarkError, handle_width, parse_marks
from assetkit.mesh import Mesh
from assetkit.motion import MotionError, build_clips, read_legs
from assetkit.rig import Bone, Skeleton, Skin, Vec, add, dot, length, scale, sub
from blender.lib.spec import AssetSpec, SpecError, as_bool, as_float, as_mapping, reject_unknown, require_key

MATERIAL_SLOTS: tuple[str, ...] = ()  # from the spec: every slot a piece uses

_KEYS = ("pieces", "parts", "bevel", "sharp_angle", "detail", "settle", "rig", "marks", "separate")


def build(spec: AssetSpec) -> Asset:
    raw = spec.params
    reject_unknown(raw, _KEYS, "params")
    parts = dict(as_mapping(raw.get("parts", {}), "params.parts"))
    detail = as_float(raw.get("detail", 1.0), "params.detail")
    if not 0.25 <= detail <= 4.0:
        raise SpecError("params.detail: expected 0.25..4")
    bevel = as_float(raw.get("bevel", 0.0), "params.bevel")
    if bevel < 0:
        raise SpecError("params.bevel: must not be negative")
    try:
        pieces = build_pieces(require_key(raw, "pieces", "params"), parts, "params.pieces", detail, bevel)
    except AssemblyError as exc:
        raise SpecError(str(exc)) from exc

    return assemble(spec, pieces, raw)


def assemble(spec: AssetSpec, pieces: list, raw: dict) -> Asset:
    """The asset from its pieces (closed shells with their slots, bevel marks and bones) and the
    params that finish it (`bevel`, `sharp_angle`, `settle`, `rig`): shared with prop.boat."""
    bevel = as_float(raw.get("bevel", 0.0), "params.bevel")
    used = list(
        dict.fromkeys(s for _, slot, _, _ in pieces for s in ((slot,) if isinstance(slot, str) else slot))
    )
    unknown = [s for s in used if s not in spec.materials]
    if unknown:
        raise SpecError(
            f"params.pieces: slot(s) {unknown} have no material; materials are {sorted(spec.materials)}"
        )
    unused = sorted(set(spec.materials) - set(used))
    if unused:
        raise SpecError(f"materials: {unused} are used by no piece")

    separate = _separate(raw, pieces, used)  # slot -> node
    nodes = list(dict.fromkeys(separate.values()))
    builders = {n: MeshBuilder([s for s in used if separate.get(s) == n]) for n in nodes}
    builder = MeshBuilder([s for s in used if s not in separate])
    marks: list[float] = []
    apart_marks: dict[str, list[float]] = {n: [] for n in nodes}
    for shell, slot, bevelled, _ in pieces:
        if isinstance(slot, str) and slot in separate:
            builders[separate[slot]].add(shell, slot)
            apart_marks[separate[slot]] += [1.0 if bevelled else 0.0] * len(shell[0])
        elif isinstance(slot, str):
            builder.add(shell, slot)
            marks += [1.0 if bevelled else 0.0] * len(shell[0])
        else:
            builder.add_painted(shell[0], shell[1], slot)
            marks += [1.0 if bevelled else 0.0] * len(shell[0])
    builder.set_point_attribute("bevel", marks)
    mesh = builder.build()
    apart = []
    for name, b in builders.items():
        b.set_point_attribute("bevel", apart_marks[name])
        apart.append((name, b.build(), apart_marks[name]))
    expected = sum(
        m.triangle_count() + (bevelled_triangles(m, k) if bevel > 0 else 0)
        for m, k in ((mesh, marks), *((m, k) for _, m, k in apart))
    )
    if expected > spec.qa.max_triangles:
        raise SpecError(
            f"params.pieces: about {expected} triangles after the bevel ({mesh.triangle_count()} before), "
            f"over qa.max_triangles {spec.qa.max_triangles}: a lower `detail`, fewer `segments` on "
            "small round pieces, fewer pieces, or no bevel"
        )
    unsettled = mesh
    if as_bool(raw.get("settle", True), "params.settle"):
        mesh = mesh.settled()
    offset = tuple(a - b for a, b in zip(mesh.vertices[0], unsettled.vertices[0], strict=True))

    finish = (
        *((Bevel(width=bevel, segments=1, angle_deg=30.0, only="bevel"),) if bevel > 0 else ()),
        ShadeSmooth(sharp_angle_deg=as_float(raw.get("sharp_angle", 35.0), "params.sharp_angle")),
        Unwrap(),
    )
    marks = _marks(raw, mesh, offset)
    if "rig" not in raw:
        own = {k: v for k, v in spec.materials.items() if k not in separate}
        main = Part(spec.asset_id, mesh, own, finish, pattern_origin=offset)
        extra = tuple(Part(name, m, {s: spec.materials[s] for s in m.slots}, finish) for name, m, _ in apart)
        return Asset((main, *extra), marks=marks)
    try:
        skeleton, skin, clips = _rig(raw["rig"], pieces, mesh.vertices, offset, "params.rig")
    except (MotionError, ValueError) as exc:
        raise SpecError(str(exc)) from exc
    part = Part(spec.asset_id, mesh, spec.materials, finish, skin=skin, pattern_origin=offset)
    return Asset((part,), skeleton=skeleton, clips=tuple(clips), marks=marks)


def _separate(raw: dict, pieces: list, used: list) -> dict[str, str]:
    """`separate`: which material slots become their own mesh node, as slot -> node name. An
    entry is a slot (a node of its own name) or {"node": name, "slots": [slot, ...]}."""
    entries = raw.get("separate", [])
    if not isinstance(entries, list):
        raise SpecError("params.separate: expected a list of slots or {node, slots}")
    out: dict[str, str] = {}
    for i, e in enumerate(entries):
        if isinstance(e, str):
            node, slots = e, [e]
        elif isinstance(e, dict) and set(e) == {"node", "slots"} and isinstance(e["node"], str):
            node, slots = e["node"], e["slots"]
        else:
            raise SpecError(f"params.separate[{i}]: expected a slot name or {{node, slots}}")
        if not isinstance(slots, list) or not slots or not all(isinstance(s, str) for s in slots):
            raise SpecError(f"params.separate[{i}].slots: expected a list of slot names")
        for slot in slots:
            if slot in out:
                raise SpecError(f"params.separate: slot '{slot}' is in two nodes")
            out[slot] = node
    if not out:
        return {}
    if as_bool(raw.get("settle", True), "params.settle") or "rig" in raw:
        raise SpecError('params.separate: needs "settle": false and no rig')
    for name in out:
        if name not in used:
            raise SpecError(f"params.separate: slot '{name}' is used by no piece")
        if any(not isinstance(slot, str) and name in slot for _, slot, _, _ in pieces):
            raise SpecError(f"params.separate: slot '{name}' is painted on part of a piece (an edge_slot)")
    if len(out) == len(used):
        raise SpecError("params.separate: leaves nothing in the main mesh")
    return out


def _marks(raw: dict, mesh: Mesh, offset: Vec) -> tuple[Mark, ...]:
    """The spec's marks, moved with the mesh when it settles; a held grip without a `thickness`
    gets the handle's measured width, and one that names a thickness must match the mesh."""
    if "marks" not in raw:
        return ()
    try:
        marks = parse_marks(raw["marks"], "params.marks")
    except MarkError as exc:
        raise SpecError(str(exc)) from exc
    out = []
    for mark in (m.moved(offset) for m in marks):
        if mark.name in HELD and mark.measure:
            width = handle_width(mesh.vertices, mesh.faces, mark)
            given = mark.extras.get("thickness")
            if width is None:
                if given is None:
                    raise SpecError(
                        f"params.marks.{mark.name}: no handle within 3 cm of {list(mark.at)}; "
                        "give its `thickness` if the hand closes on nothing there (fist wraps)"
                    )
                out.append(mark)
                continue
            if given is not None and abs(given - width) > 0.25 * width:
                raise SpecError(
                    f"params.marks.{mark.name}: thickness {given:.4f} m, but the handle there is "
                    f"{width:.4f} m across: fix one"
                )
            if given is None:
                mark = mark.with_extras(thickness=round(width, 4))
        out.append(mark)
    return tuple(out)


def _rig(
    raw: object, pieces: list, vertices: Sequence[Vec], offset: Vec, path: str
) -> tuple[Skeleton, Skin, list]:
    """Bones, each vertex's weights and the clips. A piece with `bone` moves rigidly with it; one
    with `bones` bends along them, each vertex shared by the nearest of them over `softness`
    metres; a piece with neither moves with the root bone."""
    if not isinstance(raw, dict):
        raise MotionError(f"{path}: expected an object with `bones` and `clips`")
    unknown = sorted(set(raw) - {"bones", "legs", "softness", "fps", "clips"})
    if unknown:
        raise MotionError(f"{path}: unknown key(s) {unknown}; a rig takes bones, legs, softness, fps, clips")
    bones_raw = raw.get("bones")
    if not isinstance(bones_raw, dict) or not bones_raw:
        raise MotionError(f"{path}.bones: a rig needs bones")
    bones = []
    for name, fields in bones_raw.items():
        here = f"{path}.bones.{name}"
        if not isinstance(fields, dict) or "head" not in fields or "tail" not in fields:
            raise MotionError(f"{here}: needs `head` and `tail` (and a `parent`, but for the root)")
        extra = sorted(set(fields) - {"head", "tail", "parent"})
        if extra:
            raise MotionError(f"{here}: unknown key(s) {extra}")
        head, tail = (_vec3(fields[k], f"{here}.{k}") for k in ("head", "tail"))
        bones.append(Bone(name, add(head, offset), add(tail, offset), fields.get("parent")))
    try:
        skeleton = Skeleton.with_twins(bones)
    except ValueError as exc:
        raise MotionError(f"{path}.bones: {exc}") from exc
    roots = [b.name for b in skeleton.bones if b.parent is None]
    softness = raw.get("softness", 0.05)
    if isinstance(softness, bool) or not isinstance(softness, int | float) or softness <= 0:
        raise MotionError(f"{path}.softness: expected metres, positive")
    index = {name: i for i, name in enumerate(skeleton.names)}
    indices: list[tuple[int, ...]] = []
    weights: list[tuple[float, ...]] = []
    at = 0
    for shell, _, _, binding in pieces:
        count = len(shell[0])
        points = vertices[at : at + count]
        at += count
        if binding is None:
            if len(roots) != 1:
                raise MotionError(
                    f"{path}: pieces without a `bone` move with the root, but there are "
                    f"{len(roots)} roots {roots}"
                )
            binding = roots[0]
        if isinstance(binding, str):
            if binding not in index:
                raise MotionError(f"{path}: a piece names bone '{binding}'; bones are {list(skeleton.names)}")
            indices += [(index[binding],)] * count
            weights += [(1.0,)] * count
            continue
        for name in binding:
            if name not in index:
                raise MotionError(f"{path}: a piece names bone '{name}'; bones are {list(skeleton.names)}")
        segments = [(skeleton[name].head, skeleton[name].tail) for name in binding]
        for p in points:
            near = [_to_segment(p, a, b) for a, b in segments]
            nearest = min(near)
            share = [math.exp(-(d - nearest) / softness) for d in near]
            picked = sorted(range(len(share)), key=lambda k: -share[k])[:4]
            kept = [k for k in picked if share[k] >= 0.01 * share[picked[0]]]
            total = math.fsum(share[k] for k in kept)
            normed = [share[k] / total for k in kept]
            normed[-1] = 1.0 - math.fsum(normed[:-1])
            indices.append(tuple(index[binding[k]] for k in kept))
            weights.append(tuple(normed))
    skin = Skin(bones=tuple(skeleton.names), indices=tuple(indices), weights=tuple(weights))
    legs = read_legs(raw.get("legs", {}), skeleton, f"{path}.legs")
    clips = build_clips(raw, skeleton, legs, path)
    if resting := [c.name for c in clips if c.rest]:
        raise MotionError(f"{path}.clips.{resting[0]}.rest: only a skinned body comes to rest")
    return skeleton, skin, clips


def _vec3(value: object, path: str) -> Vec:
    if not (isinstance(value, list) and len(value) == 3 and all(isinstance(v, int | float) for v in value)):
        raise MotionError(f"{path}: expected [x, y, z]")
    return (float(value[0]), float(value[1]), float(value[2]))


def _to_segment(p: Vec, a: Vec, b: Vec) -> float:
    ab = sub(b, a)
    t = max(0.0, min(1.0, dot(sub(p, a), ab) / max(dot(ab, ab), 1e-18)))
    return length(sub(p, add(a, scale(ab, t))))
