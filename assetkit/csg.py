"""Manifold CSG booleans and holed 2D extrusions backed by Apache-2.0 `manifold3d`.

Everything here produces guaranteed watertight, outward-wound triangle shells and `Mesh`
objects that flow straight into `prop.assembly`, material pattern baking, `assetview`,
and the Blender QA gates. `manifold3d` is imported lazily so bare stdlib callers that
never invoke CSG keep working without it.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from assetkit.mesh import Mesh, MeshBuilder
from assetkit.shells import Shell, Vec

_VALID_OPS = ("cut", "union", "intersect")
_OP_ALIASES = {
    "cut": "cut",
    "difference": "cut",
    "subtract": "cut",
    "union": "union",
    "add": "union",
    "intersect": "intersect",
    "intersection": "intersect",
}
_MIN_FACE_AREA = 1e-10


def _require_manifold() -> tuple[Any, Any]:
    """Import numpy and manifold3d lazily, with an actionable install message if absent."""
    try:
        import numpy as np
    except ImportError as exc:
        raise ImportError(
            "CSG booleans and holed extrusions require `numpy` and `manifold3d`: "
            "install with `pip install numpy manifold3d`"
        ) from exc
    try:
        import manifold3d
    except ImportError as exc:
        raise ImportError(
            "CSG booleans and holed extrusions require `manifold3d` (Apache-2.0): "
            "install with `pip install manifold3d`"
        ) from exc
    return np, manifold3d


def _poly_area_2d(pts: Sequence[tuple[float, float]]) -> float:
    return 0.5 * sum(
        x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, [*pts[1:], pts[0]], strict=True)
    )


def _signed_volume(verts: Sequence[Vec], faces: Sequence[Sequence[int]]) -> float:
    total = 0.0
    for face in faces:
        a = verts[face[0]]
        for k in range(1, len(face) - 1):
            b, c = verts[face[k]], verts[face[k + 1]]
            total += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6.0
    return total


def _triangulate_shell(
    shell: Shell,
    slot: str | Sequence[str],
) -> tuple[list[Vec], list[tuple[int, int, int]], list[str]]:
    """Fan-triangulate a closed shell's faces, ensuring outward winding and one slot per triangle."""
    verts, faces = shell
    if len(verts) < 4 or len(faces) < 4:
        raise ValueError(f"CSG input shell needs 4+ verts and 4+ faces, got {len(verts)}/{len(faces)}")
    if isinstance(slot, str):
        face_slots = [slot] * len(faces)
    else:
        face_slots = list(slot)
        if len(face_slots) != len(faces):
            raise ValueError(f"CSG input has {len(face_slots)} face slots for {len(faces)} faces")

    vol = _signed_volume(verts, faces)
    if abs(vol) < 1e-15:
        raise ValueError("CSG input shell has zero volume")
    flip = vol < 0.0

    tris: list[tuple[int, int, int]] = []
    tri_slots: list[str] = []
    for face, fslot in zip(faces, face_slots, strict=True):
        corners = list(reversed(face)) if flip else list(face)
        if len(corners) < 3:
            raise ValueError(f"CSG input face has fewer than 3 corners: {corners}")
        a = corners[0]
        for k in range(1, len(corners) - 1):
            b, c = corners[k], corners[k + 1]
            if a != b and b != c and c != a:
                tris.append((int(a), int(b), int(c)))
                tri_slots.append(fslot)
    return list(verts), tris, tri_slots


def _shell_to_manifold(
    shell: Shell,
    slot: str | Sequence[str],
    slot_to_id: dict[str, int],
    np: Any,
    m3d: Any,
) -> Any:
    """Convert one closed shell with per-face slots into a Manifold preserving slot IDs."""
    verts, tris, tri_slots = _triangulate_shell(shell, slot)
    # Group triangles by slot so each material slot forms one contiguous run with its original_id.
    grouped: dict[str, list[tuple[int, int, int]]] = {}
    for tri, s in zip(tris, tri_slots, strict=True):
        grouped.setdefault(s, []).append(tri)

    ordered_tris: list[tuple[int, int, int]] = []
    run_index: list[int] = [0]
    run_original_id: list[int] = []
    for s, group in grouped.items():
        ordered_tris.extend(group)
        run_index.append(len(ordered_tris) * 3)
        run_original_id.append(slot_to_id[s])

    vert_arr = np.asarray(verts, dtype=np.float64)
    tri_arr = np.asarray(ordered_tris, dtype=np.uint64)
    mesh = m3d.Mesh64(
        vert_properties=vert_arr,
        tri_verts=tri_arr,
        run_index=np.asarray(run_index, dtype=np.uint64),
        run_original_id=np.asarray(run_original_id, dtype=np.uint32),
    )
    mani = m3d.Manifold(mesh)
    status = mani.status()
    if status != m3d.Error.NoError:
        raise ValueError(f"CSG input shell is not a valid closed 2-manifold ({status})")
    if mani.is_empty():
        raise ValueError("CSG input shell collapsed to empty manifold")
    return mani


def _clean_manifold(mani: Any, np: Any) -> Any:
    """Remove degenerate triangles and clean tiny sliver faces (< 1e-10 m^2) if any remain."""
    cleaned = mani.remove_degenerates()
    if cleaned.is_empty():
        return cleaned
    mesh = cleaned.to_mesh64()
    if len(mesh.tri_verts) == 0:
        return cleaned
    v = mesh.vert_properties[:, :3]
    t = mesh.tri_verts
    areas = 0.5 * np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)
    if float(areas.min()) < _MIN_FACE_AREA:
        for eps in (1e-6, 1e-5, 1e-4):
            cand = cleaned.simplify(eps).remove_degenerates()
            if cand.is_empty():
                break
            cm = cand.to_mesh64()
            cv, ct = cm.vert_properties[:, :3], cm.tri_verts
            careas = 0.5 * np.linalg.norm(
                np.cross(cv[ct[:, 1]] - cv[ct[:, 0]], cv[ct[:, 2]] - cv[ct[:, 0]]), axis=1
            )
            cleaned = cand
            if float(careas.min()) >= _MIN_FACE_AREA:
                break
    return cleaned


def _manifold_to_shell(
    mani: Any,
    id_to_slot: dict[int, str] | None = None,
    default_slot: str | None = None,
) -> tuple[Shell, str | tuple[str, ...] | None]:
    """Extract a closed outward `(verts, faces)` shell and optional per-face material slots."""
    if mani.is_empty():
        raise ValueError("CSG operation produced an empty mesh")
    mesh = mani.to_mesh64()
    verts: list[Vec] = [(float(r[0]), float(r[1]), float(r[2])) for r in mesh.vert_properties]
    faces: list[list[int]] = [[int(a), int(b), int(c)] for a, b, c in mesh.tri_verts]
    if len(verts) < 4 or len(faces) < 4:
        raise ValueError("CSG operation produced a degenerate mesh")

    if id_to_slot is None:
        return (verts, faces), default_slot

    face_slots: list[str] = [default_slot or next(iter(id_to_slot.values()))] * len(faces)
    run_idx = mesh.run_index
    run_ids = mesh.run_original_id
    for r, orig_id in enumerate(run_ids):
        slot_name = id_to_slot.get(int(orig_id), default_slot)
        if slot_name is None:
            continue
        start = int(run_idx[r]) // 3
        end = int(run_idx[r + 1]) // 3
        for fi in range(start, end):
            face_slots[fi] = slot_name

    unique_slots = set(face_slots)
    if len(unique_slots) == 1:
        return (verts, faces), face_slots[0]
    return (verts, faces), tuple(face_slots)


def boolean_shells(
    op: str,
    bases: Sequence[tuple[Shell, str | Sequence[str]]],
    tools: Sequence[tuple[Shell, str | Sequence[str]]],
) -> tuple[Shell, str | tuple[str, ...]]:
    """Run a watertight manifold CSG boolean (`cut`, `union`, `intersect`) on tagged shells.

    Material slots are preserved per face through `manifold3d`'s `original_id` tracking:
    faces originating from a tool keep that tool's slot, while base faces keep theirs.
    """
    canonical = _OP_ALIASES.get(op)
    if canonical is None:
        raise ValueError(f"Unknown boolean op {op!r}; expected one of {list(_VALID_OPS)}")
    if not bases:
        raise ValueError("CSG boolean requires at least one base shell")
    if not tools:
        raise ValueError("CSG boolean requires at least one tool shell")

    np, m3d = _require_manifold()

    # Collect deterministic slot ordering and reserve one manifold original_id per slot.
    slot_order: list[str] = []
    for _, slot in (*bases, *tools):
        items = (slot,) if isinstance(slot, str) else slot
        for s in items:
            if s not in slot_order:
                slot_order.append(s)

    first_id = int(m3d.Manifold.reserve_ids(len(slot_order)))
    slot_to_id = {s: first_id + i for i, s in enumerate(slot_order)}
    id_to_slot = {v: k for k, v in slot_to_id.items()}

    base_manis = [_shell_to_manifold(sh, sl, slot_to_id, np, m3d) for sh, sl in bases]
    tool_manis = [_shell_to_manifold(sh, sl, slot_to_id, np, m3d) for sh, sl in tools]

    base_combined = (
        base_manis[0] if len(base_manis) == 1 else m3d.Manifold.batch_boolean(base_manis, m3d.OpType.Add)
    )
    if canonical == "cut":
        tool_combined = (
            tool_manis[0]
            if len(tool_manis) == 1
            else m3d.Manifold.batch_boolean(tool_manis, m3d.OpType.Add)
        )
        result = base_combined - tool_combined
    elif canonical == "union":
        result = m3d.Manifold.batch_boolean([base_combined, *tool_manis], m3d.OpType.Add)
    else:  # intersect
        result = m3d.Manifold.batch_boolean([base_combined, *tool_manis], m3d.OpType.Intersect)

    result = _clean_manifold(result, np)
    if result.is_empty():
        raise ValueError(f"CSG '{canonical}' produced an empty mesh")
    shell, out_slot = _manifold_to_shell(result, id_to_slot, slot_order[0])
    assert out_slot is not None
    return shell, out_slot


def _mesh_to_tagged(mesh: Mesh) -> tuple[Shell, tuple[str, ...]]:
    verts = list(mesh.vertices)
    faces = [list(f) for f in mesh.faces]
    slots = tuple(mesh.slots[idx] for idx in mesh.face_slots)
    return (verts, faces), slots


def csg_boolean(
    op: str,
    base_meshes: Mesh | Sequence[Mesh],
    tool_meshes: Mesh | Sequence[Mesh],
    sharp_angle_deg: float = 35.0,
) -> Mesh:
    """Run a watertight manifold CSG boolean (`cut`, `union`, `intersect`) on `assetkit.Mesh` objects.

    Returns a new closed, outward-wound `Mesh` preserving material slots per face.
    `sharp_angle_deg` is validated for caller compatibility with shading finish passes.
    """
    if not (0.0 <= sharp_angle_deg <= 180.0):
        raise ValueError(f"sharp_angle_deg must be in 0..180, got {sharp_angle_deg}")
    bases_seq = [base_meshes] if isinstance(base_meshes, Mesh) else list(base_meshes)
    tools_seq = [tool_meshes] if isinstance(tool_meshes, Mesh) else list(tool_meshes)
    shell, out_slot = boolean_shells(
        op,
        [_mesh_to_tagged(m) for m in bases_seq],
        [_mesh_to_tagged(m) for m in tools_seq],
    )
    if isinstance(out_slot, str):
        builder = MeshBuilder([out_slot])
        builder.add(shell, out_slot)
        return builder.build()
    slot_names = list(dict.fromkeys(out_slot))
    builder = MeshBuilder(slot_names)
    builder.add_painted(shell[0], shell[1], out_slot)
    return builder.build()


def _normalize_ring(
    pts: Sequence[tuple[float, float]], label: str
) -> list[tuple[float, float]]:
    if len(pts) < 3:
        raise ValueError(f"{label}: expected 3 or more 2D points, got {len(pts)}")
    ring = [(float(x), float(y)) for x, y in pts]
    area = _poly_area_2d(ring)
    if abs(area) < 1e-12:
        raise ValueError(f"{label}: polygon has no area")
    if area < 0.0:
        ring.reverse()
    return ring


def _try_chamfered_extrude(
    cs: Any, cs_in: Any, depth: float, bevel: float, np: Any, m3d: Any
) -> Any | None:
    """Build a true 45-degree chamfered manifold when inset contours match 1-to-1 with outer contours."""
    polys_out = [np.asarray(p, dtype=np.float64) for p in cs.to_polygons()]
    polys_in = [np.asarray(p, dtype=np.float64) for p in cs_in.to_polygons()]
    if len(polys_out) != len(polys_in) or not polys_out:
        return None

    # Match each outer contour to its nearest same-length, same-sign inset contour.
    used: set[int] = set()
    matched: list[tuple[Any, Any]] = []
    for pout in polys_out:
        sign_out = math.copysign(1.0, _poly_area_2d([(float(x), float(y)) for x, y in pout]))
        c_out = pout.mean(axis=0)
        best_j = -1
        best_dist = float("inf")
        for j, pin in enumerate(polys_in):
            if j in used or len(pin) != len(pout):
                continue
            sign_in = math.copysign(1.0, _poly_area_2d([(float(x), float(y)) for x, y in pin]))
            if sign_in != sign_out:
                continue
            d = float(np.linalg.norm(pin.mean(axis=0) - c_out))
            if d < best_dist:
                best_dist = d
                best_j = j
        if best_j < 0:
            return None
        used.add(best_j)
        pin = polys_in[best_j]
        # Align cyclic starting vertex to minimize total edge distance.
        n = len(pout)
        best_shift = min(
            range(n),
            key=lambda s: float(np.linalg.norm(pout - np.roll(pin, -s, axis=0), axis=1).sum()),
        )
        matched.append((pout, np.roll(pin, -best_shift, axis=0)))

    # 4 vertical rings: z=0 (inset), z=bevel (outer), z=depth-bevel (outer), z=depth (inset).
    z_levels = (0.0, bevel, depth - bevel, depth)
    verts: list[tuple[float, float, float]] = []
    # Keep inset contour rings in exact order for triangulation of bottom & top caps.
    in_rings_2d: list[Any] = []
    ring_offsets: list[tuple[int, int, int, int, int]] = []  # (o0, o1, o2, o3, n)
    for pout, pin in matched:
        n = len(pout)
        o0 = len(verts)
        verts.extend((float(x), float(y), z_levels[0]) for x, y in pin)
        o1 = len(verts)
        verts.extend((float(x), float(y), z_levels[1]) for x, y in pout)
        o2 = len(verts)
        verts.extend((float(x), float(y), z_levels[2]) for x, y in pout)
        o3 = len(verts)
        verts.extend((float(x), float(y), z_levels[3]) for x, y in pin)
        in_rings_2d.append(pin)
        ring_offsets.append((o0, o1, o2, o3, n))

    # Triangulate the inset 2D cross-section once; map indices to bottom (z=0) and top (z=depth).
    cap_tris = m3d.triangulate(in_rings_2d)
    flat_bot: list[int] = []
    flat_top: list[int] = []
    for o0, _, _, o3, n in ring_offsets:
        flat_bot.extend(range(o0, o0 + n))
        flat_top.extend(range(o3, o3 + n))

    tris: list[tuple[int, int, int]] = []
    for a, b, c in cap_tris:
        ai, bi, ci = int(a), int(b), int(c)
        tris.append((flat_bot[ci], flat_bot[bi], flat_bot[ai]))  # bottom faces -Z
        tris.append((flat_top[ai], flat_top[bi], flat_top[ci]))  # top faces +Z

    for o0, o1, o2, o3, n in ring_offsets:
        for lo, hi in ((o0, o1), (o1, o2), (o2, o3)):
            for k in range(n):
                k1 = (k + 1) % n
                tris.append((lo + k, lo + k1, hi + k1))
                tris.append((lo + k, hi + k1, hi + k))

    mesh = m3d.Mesh64(
        vert_properties=np.asarray(verts, dtype=np.float64),
        tri_verts=np.asarray(tris, dtype=np.uint64),
    )
    mani = m3d.Manifold(mesh)
    if mani.status() != m3d.Error.NoError or mani.is_empty():
        return None
    return mani


def extrude_shell_with_holes(
    outer: Sequence[tuple[float, float]],
    holes: Sequence[Sequence[tuple[float, float]]] = (),
    depth: float = 1.0,
    bevel: float = 0.0,
) -> Shell:
    """Extrude a 2D polygon with optional inner hole loops along +Z from z=0 to z=depth.

    Both CCW and CW hole loops are accepted (every hole is subtracted via 2D CrossSection
    boolean difference). Returns a watertight, outward-wound `Shell`.
    """
    if depth <= 0.0:
        raise ValueError(f"extrude depth must be positive, got {depth}")
    if bevel < 0.0:
        raise ValueError(f"extrude bevel must not be negative, got {bevel}")
    if bevel > 0.0 and bevel >= depth * 0.5:
        raise ValueError(f"extrude bevel ({bevel}) must be less than half the depth ({depth})")

    outer_ccw = _normalize_ring(outer, "extrude.outline")
    hole_rings = [_normalize_ring(h, f"extrude.holes[{i}]") for i, h in enumerate(holes)]

    np, m3d = _require_manifold()
    cs = m3d.CrossSection([outer_ccw])
    for h in hole_rings:
        cs = cs - m3d.CrossSection([h])
    if cs.is_empty() or cs.area() < 1e-12:
        raise ValueError("extrude: holes removed the entire outline")

    if bevel == 0.0:
        mani = cs.extrude(float(depth))
    else:
        cs_in = cs.offset(-float(bevel), join_type=m3d.JoinType.Miter, miter_limit=4.0)
        if cs_in.is_empty() or cs_in.area() < 1e-12:
            raise ValueError(f"extrude: bevel {bevel} is too large for the outline/holes")
        mani = _try_chamfered_extrude(cs, cs_in, float(depth), float(bevel), np, m3d)
        if mani is None:
            core = cs.extrude(float(depth) - 2.0 * float(bevel)).translate([0.0, 0.0, float(bevel)])
            caps = cs_in.extrude(float(depth))
            mani = core + caps

    mani = _clean_manifold(mani, np)
    shell, _ = _manifold_to_shell(mani)
    return shell


def extrude_with_holes(
    outer: Sequence[tuple[float, float]],
    holes: Sequence[Sequence[tuple[float, float]]] = (),
    depth: float = 1.0,
    bevel: float = 0.0,
    slot: str = "default",
) -> Mesh:
    """Extrude a 2D polygon with optional inner holes into a closed, outward `assetkit.Mesh`."""
    shell = extrude_shell_with_holes(outer, holes, depth, bevel=bevel)
    builder = MeshBuilder([slot])
    builder.add(shell, slot)
    return builder.build()
