"""Hard-surface props as JSON: exact pieces, placed, repeated and mirrored.

Where a sculpt (assetkit/sculpt.py) is clay, an assembly is a kit of parts: each piece is a
closed shell with its own material slot (iron, glass, wax), exact to the millimetre, with crisp
edges. Pieces may overlap (a strut through a cap); each stays closed, so QA holds.

    {"cylinder": {"a": [0, 0, 0], "b": [0, 0, 0.3], "radius": 0.07}, "slot": "glass"}
    {"box": {"size": [0.016, 0.016, 0.32]}, "at": [0.085, 0, 0.18], "slot": "iron",
     "repeat": {"around": 4, "start": 45}}
    {"group": [...pieces...], "at": [0, 0, 0.4], "mirror": "x"}

Shapes (metres; Z up; front is -Y):

    box       {"size": [x, y, z]} round the origin, or {"lower": [..], "upper": [..]}
    cylinder  {"a": [..], "b": [..], "radius": r, "radius_b": r?}  a rod or cone between points
    sphere    {"centre": [..], "radius": r}
    torus     {"centre": [..], "radius": R, "thickness": t, "axis": "x" | "y" | "z"}  a ring, hoop, handle;
              {"section": [[out, up], ...]} for `thickness` turns any closed section about the ring
              (out from R, up the axis): a wheel's rim, a flat hoop, a moulded collar
    lathe     {"profile": [[r, z], ...]}  turned about Z: caps, bases, bottles, bowls (open ends
              are closed to the axis)
    tube      {"path": [[x, y, z], ...], "radius": r, "smooth": true?}  a bent rod along a path
    extrude   {"outline": [[x, y], ...], "height": h}  a flat outline raised from z = 0: plates,
              blades, brackets
    skin      {"rows": [[[x, y, z], ...], ...], "thickness": t?, "open": [[row, column], ...]?}
              a thin skin through a grid of points, torn where cells are open
    sheet     {"size": [w, h], "thickness": t?, "divisions": [nx, nz]?}  a thin panel facing -Y,
              divided so it can bend: cloth, banners, sails
    loft      {"sections": [[z, half_y, half_x, y?, x?], ...], "power": p?}  rounded sections
              stacked up Z (superellipses: power 2 an ellipse, 4 or more a rounded box; a half
              size of 0 closes to a point): grips, pommels, axe heads, stocks, guards;
              "flat": "front" | "back" cuts each section flat through its middle on the -Y | +Y
              side: a lute's bowl, a fiddle's neck, a half-round moulding
    blade     {"stations": [[z, front, back, thick, y?], ...], "edge": e?, "back": "edge" | "spine",
               "grind": g?, "round": bool?, "fuller": {"from", "to", "width", "depth", "at"?}?}
              a blade up Z, sharp toward the front (-Y): at each station it reaches `front`
              metres to the front edge and `back` to the back edge (or spine), `thick` through
              its middle, shifted by `y` (a curve); it narrows to `edge` metres at a sharp edge
              over the outer `grind` share of each half (1: a diamond; 0.3: flat with ground
              edges), rounded (`round`, a lens) or straight; a `fuller` is a groove down both
              flats; a station with front + back 0 is a point; `edge_slot` gives the ground edges
              their own material (a polished bevel); `curl` bends it across its width round a
              line that far off toward +X (a shield's dished board). Swords, daggers, axe bits,
              spears, shield boards
    boolean   {"op": "cut" | "union" | "intersect", "base": <piece_or_list>, "tools": <piece_or_list>}
              manifold CSG boolean (backed by `manifold3d`); preserves per-face material slots
              when tools carry their own slot, or inherits the boolean's slot

Every piece also takes:

    "name"     optional name so later pieces can stack or align against this piece's evaluated bounds
    "slot"     its material (required, except in a group/boolean whose children carry their own)
    "scale"    a number or [x, y, z], about the origin       applied first
    "rotate"   [x, y, z] degrees, X then Y then Z            then
    "align"    "<target>" (center X & Y) or {"to": "<target>", "x"|"y"|"z": "min"|"center"|"max",
               "offset": [dx, dy, dz]?}                      then
    "on"       "<target>" (with optional sibling "side"/"gap") or {"to": "<target>",
               "side": "top"|"bottom"|"left"|"right"|"front"|"back", "gap": float}
               stacks flush against target's bounds along the stack axis          then
    "at"       [x, y, z] metres                              then
    "cut"      a piece or list of pieces subtracted from this placed piece via manifold CSG
    "repeat"   {"count": n, "step": [dx, dy, dz]} or {"around": n, "start": degrees}  (round Z)
    "mirror"   "x" | "y": add the mirror image across that plane
    "segments" round shapes: sides of the circle (default from the size: 8..64, and at least 12
               on rods, tubes and rings so they shade round)
    "bevel"    true | false: bevel this piece (or group) or not; by default a piece is bevelled
               when 8 bevel widths thick or more (posts, caps), not when thinner (rivets, wires)
    "bone"     with a rig: the bone it moves with, rigidly (a drum, a crank, a lid)
    "bones"    with a rig: a chain of bones it bends along, blended by distance (cloth, rope)

A `group` is a list of pieces moved, repeated and mirrored together; `{"ref": "name"}` uses
a piece from the spec's `parts`. Standard library only except when `boolean`, `cut`, or
`extrude.holes` invokes `assetkit.csg` (`manifold3d`).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence

from assetkit.shells import Shell, Vec, lathe, ring, triangulate

SPACING = 0.012  # metres of arc per side of a round shape, by default
BEVEL_ROOM = 8.0  # a piece this many bevel widths thick (or more) is bevelled


class AssemblyError(ValueError):
    """An assembly that does not parse; the message names the path to the problem."""


Binding = str | tuple[str, ...] | None  # one bone (rigid), a chain (blended), or none
# A closed shell, its slot (or one per face), whether to bevel it, its bones.
Piece = tuple[Shell, str | tuple[str, ...], bool, Binding]
Bounds = tuple[Vec, Vec]


def build_pieces(
    pieces: object, parts: Mapping[str, object], path: str, detail: float = 1.0, bevel: float = 0.0
) -> list[Piece]:
    """Every closed shell of the assembly with its slot and whether to bevel it, in spec order.
    A piece is bevelled when it is at least BEVEL_ROOM bevel widths thick everywhere (a cap, a
    post), not when thinner (a rivet, a wire, a thin hoop: a bevel would collapse or bloat it);
    its `"bevel": true | false` decides instead."""
    opts = (detail, bevel)
    if not isinstance(pieces, list) or not pieces:
        raise AssemblyError(f"{path}: expected a non-empty list of pieces")
    named: dict[str, Bounds] = {}
    return _piece_list(pieces, parts, path, None, opts, depth=0, named=named)


_SHAPES = (
    "box",
    "cylinder",
    "sphere",
    "torus",
    "lathe",
    "tube",
    "extrude",
    "sheet",
    "skin",
    "loft",
    "blade",
    "boolean",
    "group",
    "ref",
)
_COMMON = (
    "name",
    "slot",
    "scale",
    "rotate",
    "align",
    "on",
    "side",
    "gap",
    "at",
    "cut",
    "repeat",
    "mirror",
    "segments",
    "bevel",
    "bone",
    "bones",
)


def _piece_list(
    nodes: list[object],
    parts: Mapping[str, object],
    path: str,
    slot: str | None,
    opts: tuple[float, float],
    depth: int,
    bevel: bool | None = None,
    binding: Binding = None,
    named: dict[str, Bounds] | None = None,
) -> list[Piece]:
    if named is None:
        named = {}
    out: list[Piece] = []
    # Pre-scan sibling names so forward/circular references get a clear diagnostic.
    sibling_names = [
        n["name"] for n in nodes if isinstance(n, dict) and isinstance(n.get("name"), str) and n["name"]
    ]
    seen_here: set[str] = set()
    for i, node in enumerate(nodes):
        own = node.get("name") if isinstance(node, dict) else None
        future = {s for s in sibling_names if s not in seen_here and s != own}
        out += _piece(
            node, parts, f"{path}[{i}]", slot, opts, depth, bevel, binding, named=named, future=future
        )
        if isinstance(own, str) and own:
            seen_here.add(own)
    return out


def _piece(
    node: object,
    parts: Mapping[str, object],
    path: str,
    slot: str | None,
    opts: tuple[float, float],
    depth: int,
    bevel: bool | None = None,
    binding: Binding = None,
    named: dict[str, Bounds] | None = None,
    future: set[str] | None = None,
) -> list[Piece]:
    if depth > 16:
        raise AssemblyError(f"{path}: groups and refs nest too deep (a ref to itself?)")
    if not isinstance(node, dict):
        raise AssemblyError(f"{path}: expected a piece object")
    if named is None:
        named = {}
    if future is None:
        future = set()
    kinds = [k for k in node if k in _SHAPES]
    if len(kinds) != 1:
        raise AssemblyError(
            f"{path}: a piece has exactly one shape key of {list(_SHAPES)}, got {kinds or 'none'}"
        )
    kind = kinds[0]
    unknown = sorted(set(node) - {kind, *_COMMON})
    if unknown:
        raise AssemblyError(f"{path}: unknown key(s) {unknown}; a piece takes {list(_COMMON)}")
    here = f"{path}.{kind}"

    piece_name: str | None = None
    if "name" in node:
        raw_name = node["name"]
        if not isinstance(raw_name, str) or not raw_name:
            raise AssemblyError(f"{path}.name: expected a non-empty string")
        if raw_name in named:
            raise AssemblyError(f"{path}.name: duplicate piece name {raw_name!r}")
        piece_name = raw_name

    if ("side" in node or "gap" in node) and "on" not in node:
        raise AssemblyError(f"{path}: `side` and `gap` require `on`")

    if "slot" in node:
        if not isinstance(node["slot"], str) or not node["slot"]:
            raise AssemblyError(f"{path}.slot: expected a material slot name")
        slot = node["slot"]
    if "bevel" in node:
        if not isinstance(node["bevel"], bool):
            raise AssemblyError(f"{path}.bevel: expected true or false")
        bevel = node["bevel"]
    if "bone" in node and "bones" in node:
        raise AssemblyError(f"{path}: give `bone` (moves rigidly with it) or `bones` (bends along them)")
    if "bone" in node:
        if not isinstance(node["bone"], str) or not node["bone"]:
            raise AssemblyError(f"{path}.bone: expected a bone name")
        binding = node["bone"]
    if "bones" in node:
        chain = node["bones"]
        if not isinstance(chain, list) or not chain or not all(isinstance(b, str) for b in chain):
            raise AssemblyError(f"{path}.bones: expected a list of bone names")
        binding = tuple(chain)

    auto_bevel = False
    if kind == "group":
        if not isinstance(node["group"], list) or not node["group"]:
            raise AssemblyError(f"{here}: expected a non-empty list of pieces")
        shells = _piece_list(
            node["group"], parts, here, slot, opts, depth + 1, bevel, binding, named=dict(named)
        )
    elif kind == "ref":
        ref_name = node["ref"]
        if not isinstance(ref_name, str) or ref_name not in parts:
            raise AssemblyError(f"{here}: no part named {ref_name!r} in params.parts ({sorted(parts)})")
        shells = _piece(
            parts[ref_name],
            parts,
            f"params.parts.{ref_name}",
            slot,
            opts,
            depth + 1,
            bevel,
            binding,
            named=dict(named),
        )
    elif kind == "boolean":
        shells = _boolean_piece(node[kind], parts, here, slot, opts, depth, bevel, binding, dict(named))
        auto_bevel = bevel is None
    else:
        if slot is None:
            raise AssemblyError(f"{path}: missing 'slot' (the piece's material)")
        segments = node.get("segments")
        if segments is not None and (
            isinstance(segments, bool) or not isinstance(segments, int) or segments < 3
        ):
            raise AssemblyError(f"{path}.segments: expected a whole number 3 or more")
        body = node[kind]
        if not isinstance(body, dict):
            raise AssemblyError(f"{here}: expected an object")
        made = _shape(kind, body, here, segments, opts)
        tags = made[2] if len(made) == 3 else None  # type: ignore[misc]
        shape: Shell = (made[0], made[1])
        if tags is not None:  # per-face slots (a blade's ground edges)
            edge_slot = body["edge_slot"]
            if not isinstance(edge_slot, str) or not edge_slot:
                raise AssemblyError(f"{here}.edge_slot: expected a material slot name")
            piece_slot: str | tuple[str, ...] = tuple(edge_slot if t else slot for t in tags)
        else:
            piece_slot = slot
        auto_bevel = bevel is None
        shells = [(shape, piece_slot, bool(bevel), binding)]

    shells = _place_pieces(shells, node, path, named, future, piece_name)

    if "cut" in node:
        shells = _apply_inline_cut(
            shells, node["cut"], parts, f"{path}.cut", slot, opts, depth, bevel, binding, named
        )
        if bevel is None:
            auto_bevel = True

    if auto_bevel:
        shells = [
            (sh, sl, _auto_bevel(sh, opts[1]), bn) for sh, sl, _, bn in shells
        ]

    shells = _arrange(shells, node, path)

    if piece_name is not None:
        named[piece_name] = _shells_bounds(shells)

    return shells


def _auto_bevel(shell: Shell, bevel_width: float) -> bool:
    verts = shell[0]
    lower = [min(v[k] for v in verts) for k in range(3)]
    upper = [max(v[k] for v in verts) for k in range(3)]
    return min(u - lo for lo, u in zip(lower, upper, strict=True)) >= BEVEL_ROOM * bevel_width


def _normalize_piece_nodes(raw: object, path: str) -> list[object]:
    if isinstance(raw, dict):
        return [raw]
    if isinstance(raw, list) and raw:
        return raw
    raise AssemblyError(f"{path}: expected a piece object or a non-empty list of pieces")


def _boolean_piece(
    body: object,
    parts: Mapping[str, object],
    path: str,
    slot: str | None,
    opts: tuple[float, float],
    depth: int,
    bevel: bool | None,
    binding: Binding,
    local_named: dict[str, Bounds],
) -> list[Piece]:
    if not isinstance(body, dict):
        raise AssemblyError(f"{path}: expected an object with 'op', 'base', and 'tools'")
    _only(body, ("op", "base", "tools"), path)
    op = body.get("op")
    if op not in ("cut", "union", "intersect"):
        raise AssemblyError(f"{path}.op: expected 'cut', 'union', or 'intersect', got {op!r}")
    if "base" not in body:
        raise AssemblyError(f"{path}: missing 'base'")
    if "tools" not in body:
        raise AssemblyError(f"{path}: missing 'tools'")
    base_nodes = _normalize_piece_nodes(body["base"], f"{path}.base")
    tool_nodes = _normalize_piece_nodes(body["tools"], f"{path}.tools")
    base_pieces = _piece_list(
        base_nodes, parts, f"{path}.base", slot, opts, depth + 1, bevel, binding, named=local_named
    )
    # Tools inherit the boolean's slot (or base's first slot) when they do not specify their own.
    tool_default_slot = slot
    if tool_default_slot is None and base_pieces:
        first_slot = base_pieces[0][1]
        tool_default_slot = first_slot if isinstance(first_slot, str) else first_slot[0]
    tool_pieces = _piece_list(
        tool_nodes,
        parts,
        f"{path}.tools",
        tool_default_slot,
        opts,
        depth + 1,
        bevel,
        binding,
        named=local_named,
    )
    from assetkit.csg import boolean_shells

    try:
        shell, out_slot = boolean_shells(
            op,
            [(sh, sl) for sh, sl, _, _ in base_pieces],
            [(sh, sl) for sh, sl, _, _ in tool_pieces],
        )
    except (ValueError, ImportError) as exc:
        raise AssemblyError(f"{path}: {exc}") from exc
    return [(shell, out_slot, bool(bevel), binding)]


def _apply_inline_cut(
    bases: list[Piece],
    raw_cut: object,
    parts: Mapping[str, object],
    path: str,
    slot: str | None,
    opts: tuple[float, float],
    depth: int,
    bevel: bool | None,
    binding: Binding,
    named: dict[str, Bounds],
) -> list[Piece]:
    tool_nodes = _normalize_piece_nodes(raw_cut, path)
    tool_default_slot = slot
    if tool_default_slot is None and bases:
        first_slot = bases[0][1]
        tool_default_slot = first_slot if isinstance(first_slot, str) else first_slot[0]
    tool_pieces = _piece_list(
        tool_nodes, parts, path, tool_default_slot, opts, depth + 1, bevel, binding, named=dict(named)
    )
    from assetkit.csg import boolean_shells

    try:
        shell, out_slot = boolean_shells(
            "cut",
            [(sh, sl) for sh, sl, _, _ in bases],
            [(sh, sl) for sh, sl, _, _ in tool_pieces],
        )
    except (ValueError, ImportError) as exc:
        raise AssemblyError(f"{path}: {exc}") from exc
    out_bevel = bases[0][2] if bevel is None and bases else bool(bevel)
    return [(shell, out_slot, out_bevel, binding)]


def _arrange(shells: list[Piece], node: dict, path: str) -> list[Piece]:
    """A placed piece's (or group's) repeats and mirror image."""
    if "repeat" in node:
        shells = _repeat(shells, node["repeat"], f"{path}.repeat")
    if "mirror" in node:
        axis = node["mirror"]
        if axis not in ("x", "y"):
            raise AssemblyError(f"{path}.mirror: expected 'x' or 'y'")
        k = "xyz".index(axis)
        shells = shells + [(_mirrored(shell, k), s, b, w) for shell, s, b, w in shells]
    return shells


# --------------------------------------------------------------------------------------------
# Shapes
# --------------------------------------------------------------------------------------------


def _section(raw: object, big: float, path: str) -> list[tuple[float, float]]:
    """A ring's section: [[out, up], ...] about its circle (out from the radius, up the axis), a
    closed loop, turned counter-clockwise; it must stay off the axis."""
    if not isinstance(raw, list) or len(raw) < 3:
        raise AssemblyError(f"{path}: expected [[out, up], ...], three points or more")
    pts = [_pair(p, f"{path}[{i}]") for i, p in enumerate(raw)]
    loop = [(big + o, u) for o, u in pts]
    if min(r for r, _ in loop) <= 0:
        raise AssemblyError(f"{path}: reaches the axis (an `out` of -radius or less)")
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, loop[1:] + loop[:1], strict=True))
    if abs(area) < 1e-12:
        raise AssemblyError(f"{path}: encloses no area")
    return loop if area > 0 else loop[::-1]


def _shape(kind: str, f: dict, path: str, segments: int | None, opts: tuple[float, float]) -> Shell:
    detail = opts[0]

    def sides(radius: float, fixed: int | None = segments, low: int = 8, high: int = 64) -> int:
        if fixed is not None:
            return fixed
        return max(low, min(high, round(math.tau * radius / SPACING * detail / 4) * 4))

    if kind == "box":
        _only(f, ("size", "lower", "upper"), path)
        if "size" in f:
            sx, sy, sz = (v / 2 for v in _vec(f, "size", path, positive=True))
            lower, upper = (-sx, -sy, -sz), (sx, sy, sz)
        else:
            lower, upper = _vec(f, "lower", path), _vec(f, "upper", path)
            if not all(u > lo for lo, u in zip(lower, upper, strict=True)):
                raise AssemblyError(f"{path}: `upper` must be above `lower` on every axis")
        return _box(lower, upper)
    if kind == "cylinder":
        _only(f, ("a", "b", "radius", "radius_b"), path)
        a, b = _vec(f, "a", path), _vec(f, "b", path)
        r = _num(f, "radius", path, positive=True)
        rb = _num(f, "radius_b", path, positive=False) if "radius_b" in f else r
        if rb < 0:
            raise AssemblyError(f"{path}.radius_b: must not be negative")
        length = _dist(a, b)
        if length < 1e-6:
            raise AssemblyError(f"{path}: `a` and `b` must differ")
        profile = (
            [(0.0, 0.0), (r, 0.0), (rb, length), (0.0, length)]
            if rb > 0
            else [(0.0, 0.0), (r, 0.0), (0.0, length)]
        )
        return _along(lathe(profile, sides(max(r, rb), low=12)), a, b)
    if kind == "sphere":
        _only(f, ("centre", "radius"), path)
        c, r = _vec(f, "centre", path), _num(f, "radius", path, positive=True)
        n = sides(r)
        rows = max(4, n // 2)
        profile = [
            (r * math.sin(math.pi * i / rows), -r * math.cos(math.pi * i / rows)) for i in range(rows + 1)
        ]
        profile[0], profile[-1] = (0.0, -r), (0.0, r)
        verts, faces = lathe(profile, n)
        return [(x + c[0], y + c[1], z + c[2]) for x, y, z in verts], faces
    if kind == "torus":
        _only(f, ("centre", "radius", "thickness", "axis", "section"), path)
        c = _vec(f, "centre", path)
        big = _num(f, "radius", path, positive=True)
        axis = f.get("axis", "z")
        if axis not in ("x", "y", "z"):
            raise AssemblyError(f"{path}.axis: expected 'x', 'y' or 'z'")
        if ("thickness" in f) == ("section" in f):
            raise AssemblyError(f"{path}: give `thickness` (a round ring) or `section` (any other)")
        if "section" in f:
            section = _section(f["section"], big, f"{path}.section")
        else:
            t = _num(f, "thickness", path, positive=True)
            if t / 2 >= big:
                raise AssemblyError(f"{path}: `thickness` must be under twice the `radius`")
            minor = sides(t / 2, None, low=12, high=16)
            section = [
                (big + t / 2 * math.cos(math.tau * k / minor), t / 2 * math.sin(math.tau * k / minor))
                for k in range(minor)
            ]
        verts, faces = ring(section, sides(big))
        verts = [_axis_from_z(v, axis) for v in verts]
        return [(x + c[0], y + c[1], z + c[2]) for x, y, z in verts], faces
    if kind == "lathe":
        _only(f, ("profile",), path)
        raw = f.get("profile")
        if not isinstance(raw, list) or len(raw) < 2:
            raise AssemblyError(f"{path}.profile: expected [[radius, z], ...], two points or more")
        profile = [_pair(p, f"{path}.profile[{i}]") for i, p in enumerate(raw)]
        if any(r < 0 for r, _ in profile):
            raise AssemblyError(f"{path}.profile: radii must not be negative")
        if profile[0][0] > 0:
            profile.insert(0, (0.0, profile[0][1]))
        if profile[-1][0] > 0:
            profile.append((0.0, profile[-1][1]))
        if profile[-1][1] < profile[0][1]:
            profile.reverse()  # bottom to top, so the faces point outward
        biggest = max(r for r, _ in profile)
        if biggest <= 0:
            raise AssemblyError(f"{path}.profile: needs a radius above 0")
        return lathe(profile, sides(biggest))
    if kind == "tube":
        _only(f, ("path", "radius", "smooth"), path)
        raw = f.get("path")
        if not isinstance(raw, list) or len(raw) < 2:
            raise AssemblyError(f"{path}.path: expected [[x, y, z], ...], two points or more")
        points = [_triple(p, f"{path}.path[{i}]") for i, p in enumerate(raw)]
        r = _num(f, "radius", path, positive=True)
        smooth = f.get("smooth", True)
        if not isinstance(smooth, bool):
            raise AssemblyError(f"{path}.smooth: expected true or false")
        if smooth and len(points) > 2:
            points = _catmull_rom(points, max(2, round(8 * detail)))
        return _tube(points, r, sides(r, low=12, high=16))
    if kind == "sheet":
        _only(f, ("size", "thickness", "divisions"), path)
        size = f.get("size")
        if not (isinstance(size, list) and len(size) == 2 and all(_is_number(v) and v > 0 for v in size)):
            raise AssemblyError(f"{path}.size: expected [width, height], positive")
        t = _num(f, "thickness", path, positive=True) if "thickness" in f else 0.004
        if "divisions" in f:
            div = f["divisions"]
            if not (
                isinstance(div, list) and len(div) == 2 and all(isinstance(v, int) and v >= 1 for v in div)
            ):
                raise AssemblyError(f"{path}.divisions: expected [across, down], whole numbers 1 or more")
            nx, nz = div
        else:  # about 6 cm squares, so it can bend smoothly
            nx = max(2, min(64, round(size[0] / 0.06 * detail)))
            nz = max(2, min(64, round(size[1] / 0.06 * detail)))
        return _sheet(float(size[0]), float(size[1]), t, nx, nz)
    if kind == "skin":
        _only(f, ("rows", "thickness", "open"), path)
        return _skin(f, path)
    if kind == "loft":
        _only(f, ("sections", "power", "flat"), path)
        return _loft(f, path, sides)
    if kind == "blade":
        keys = ("stations", "edge", "back", "grind", "round", "fuller", "samples", "edge_slot", "curl")
        _only(f, keys, path)
        return _blade(f, path)
    if kind == "extrude":
        _only(f, ("outline", "height", "holes", "bevel"), path)
        raw = f.get("outline")
        if not isinstance(raw, list) or len(raw) < 3:
            raise AssemblyError(f"{path}.outline: expected [[x, y], ...], three points or more")
        outline = [_pair(p, f"{path}.outline[{i}]") for i, p in enumerate(raw)]
        h = _num(f, "height", path, positive=True)
        holes: list[list[tuple[float, float]]] = []
        if "holes" in f:
            raw_holes = f["holes"]
            if not isinstance(raw_holes, list):
                raise AssemblyError(f"{path}.holes: expected a list of 2D polygon outlines")
            for hi, raw_hole in enumerate(raw_holes):
                if not isinstance(raw_hole, list) or len(raw_hole) < 3:
                    raise AssemblyError(
                        f"{path}.holes[{hi}]: expected [[x, y], ...], three points or more"
                    )
                holes.append([_pair(p, f"{path}.holes[{hi}][{pi}]") for pi, p in enumerate(raw_hole)])
        ex_bevel = _num(f, "bevel", path, positive=False) if "bevel" in f else 0.0
        if ex_bevel < 0:
            raise AssemblyError(f"{path}.bevel: must not be negative")
        if holes or ex_bevel > 0.0:
            from assetkit.csg import extrude_shell_with_holes

            try:
                return extrude_shell_with_holes(outline, holes, h, bevel=ex_bevel)
            except (ValueError, ImportError) as exc:
                raise AssemblyError(f"{path}: {exc}") from exc
        return _extrude(outline, h)
    raise AssertionError(kind)


def _stack(rings: list[list[Vec]], path: str, where: list[int] | None = None) -> Shell:
    """A closed shell through rings of equal size stacked in order; a ring whose points all
    coincide becomes a pole (a point), an open end gets a fan to its centre. `where`, if given,
    receives for every face the ring position it starts at."""
    n = len(rings[0])
    verts: list[Vec] = []
    index: list[list[int]] = []
    for ring_ in rings:
        if max(_dist(p, ring_[0]) for p in ring_) < 1e-7:
            verts.append(ring_[0])
            index.append([len(verts) - 1] * n)
        else:
            index.append(list(range(len(verts), len(verts) + n)))
            verts.extend(ring_)
    faces: list[list[int]] = []
    for lo, hi in zip(index, index[1:], strict=False):
        for k in range(n):
            k1 = (k + 1) % n
            face: list[int] = []
            for v in (lo[k], lo[k1], hi[k1], hi[k]):
                if v not in face:
                    face.append(v)
            if len(face) >= 3:
                faces.append(face)
                if where is not None:
                    where.append(k)
    for end, flip in ((index[0], True), (index[-1], False)):
        if len(set(end)) == 1:
            continue
        c = tuple(sum(verts[i][a] for i in end) / n for a in range(3))
        verts.append(c)  # type: ignore[arg-type]
        ci = len(verts) - 1
        for k in range(n):
            tri = [end[k], end[(k + 1) % n], ci]
            faces.append(tri[::-1] if flip else tri)
            if where is not None:
                where.append(-1)  # a cap
    if not faces:
        raise AssemblyError(f"{path}: encloses no volume")
    return _outward(verts, faces)


def _loft(f: dict, path: str, sides: Callable[..., int]) -> Shell:
    raw = f.get("sections")
    if not isinstance(raw, list) or len(raw) < 2:
        raise AssemblyError(f"{path}.sections: expected [[z, half_y, half_x, y?, x?], ...], two or more")
    secs = []
    for i, r in enumerate(raw):
        if not (isinstance(r, list) and 3 <= len(r) <= 5 and all(_is_number(v) for v in r)):
            raise AssemblyError(f"{path}.sections[{i}]: expected [z, half_y, half_x, y?, x?]")
        if r[1] < 0 or r[2] < 0:
            raise AssemblyError(f"{path}.sections[{i}]: half sizes must not be negative")
        secs.append([float(v) for v in r] + [0.0] * (5 - len(r)))
    if any(b[0] <= a[0] for a, b in zip(secs, secs[1:], strict=False)):
        raise AssemblyError(f"{path}.sections: z must rise from section to section")
    for i in range(1, len(secs) - 1):
        if secs[i][1] == 0 or secs[i][2] == 0:
            raise AssemblyError(f"{path}.sections[{i}]: only the first and last may close to a point")
    power = float(f.get("power", 2.0))
    if not 1.0 <= power <= 20.0:
        raise AssemblyError(f"{path}.power: expected 1..20")
    flat = f.get("flat")
    if flat not in (None, "front", "back"):
        raise AssemblyError(f"{path}.flat: expected 'front' (flat on the -Y side) or 'back' (+Y)")
    n = sides(max(max(s[1], s[2]) for s in secs), low=12)
    rings = []
    for z, hy, hx, oy, ox in secs:
        ring_ = []
        for k in range(n):
            a = math.tau * k / n
            c, s_ = math.cos(a), math.sin(a)
            x = math.copysign(abs(c) ** (2 / power), c) * hx
            y = math.copysign(abs(s_) ** (2 / power), s_) * hy
            if flat == "front":
                y = max(y, 0.0)
            elif flat == "back":
                y = min(y, 0.0)
            ring_.append((x + ox, y + oy, z))
        rings.append(ring_)
    return _stack(rings, path)


def _blade(f: dict, path: str) -> Shell:
    raw = f.get("stations")
    if not isinstance(raw, list) or len(raw) < 2:
        raise AssemblyError(f"{path}.stations: expected [[z, front, back, thick, y?], ...], two or more")
    sts = []
    for i, r in enumerate(raw):
        if not (isinstance(r, list) and 4 <= len(r) <= 5 and all(_is_number(v) for v in r)):
            raise AssemblyError(f"{path}.stations[{i}]: expected [z, front, back, thick, y?]")
        if min(r[1], r[2], r[3]) < 0:
            raise AssemblyError(f"{path}.stations[{i}]: front, back and thick must not be negative")
        sts.append([float(v) for v in r] + [0.0] * (5 - len(r)))
    edge = _num(f, "edge", path, positive=True) if "edge" in f else 0.0008
    back = f.get("back", "edge")
    if back not in ("edge", "spine"):
        raise AssemblyError(f"{path}.back: expected 'edge' (double-edged) or 'spine'")
    grind = float(f.get("grind", 1.0))
    if not 0.05 <= grind <= 1.0:
        raise AssemblyError(f"{path}.grind: expected 0.05..1")
    lens = f.get("round", False)
    if not isinstance(lens, bool):
        raise AssemblyError(f"{path}.round: expected true or false")
    fuller = f.get("fuller")
    if fuller is not None:
        if not isinstance(fuller, dict) or not {"from", "to", "width", "depth"} <= set(fuller):
            raise AssemblyError(f"{path}.fuller: expected from, to, width, depth (and at)")
        unknown = sorted(set(fuller) - {"from", "to", "width", "depth", "at"})
        if unknown:
            raise AssemblyError(f"{path}.fuller: unknown key(s) {unknown}")
    curl = float(f.get("curl", 0.0))  # bends the section about a line up Z, this far off (metres)
    samples = int(f.get("samples", 14))
    if not 4 <= samples <= 40:
        raise AssemblyError(f"{path}.samples: expected 4..40")
    for i in range(1, len(sts) - 1):
        if sts[i][1] + sts[i][2] < 1e-6:
            raise AssemblyError(f"{path}.stations[{i}]: only the first and last may close to a point")
    # Across the blade: fractions from the front edge (-1) through the middle (0) to the back (+1),
    # closer together toward the edges where the grind turns.
    fr = [-math.cos(math.pi * k / samples) for k in range(samples + 1)]
    for g in (grind, -grind):
        if all(abs(g - v) > 1e-3 for v in fr) and abs(g) < 1:
            fr.append(1 - g if g > 0 else -(1 - abs(g)))
    fr = sorted(set(round(v, 6) for v in fr))
    # Stations every 2 cm or closer (and where a fuller starts and stops), so the grind and the
    # fuller follow the outline; the outline between given stations is straight.
    marks = [float(fuller["from"]), float(fuller["to"])] if fuller is not None else []
    dense = [sts[0]]
    for a, b in zip(sts, sts[1:], strict=False):
        steps = max(1, math.ceil((b[0] - a[0]) / 0.02))
        cuts = {a[0] + (b[0] - a[0]) * k / steps for k in range(1, steps)}
        cuts |= {m for m in marks if a[0] + 1e-6 < m < b[0] - 1e-6}
        cuts = sorted(cuts)
        for z in cuts:
            t = (z - a[0]) / (b[0] - a[0])
            dense.append([z] + [a[k] + (b[k] - a[k]) * t for k in range(1, 5)])
        dense.append(b)
    sts = dense

    def half_thick(u: float, front: float, back_: float, thick: float, z: float) -> float:
        w = front if u < 0 else back_
        if w < 1e-9:
            return edge / 2
        t = abs(u) / w  # 0 in the middle, 1 at the edge
        if u > 0 and back == "spine":
            ht = thick / 2 * (1 - 0.25 * max(0.0, (t - 0.85) / 0.15))  # a slightly eased spine
        else:
            g0 = 1 - grind
            if t <= g0:
                ht = thick / 2
            else:
                s = (t - g0) / grind
                fall = 1 - (1 - s) ** 2 if lens else s
                ht = thick / 2 + (edge / 2 - thick / 2) * fall
        if fuller is not None:
            z0, z1 = float(fuller["from"]), float(fuller["to"])
            fw, depth = float(fuller["width"]) / 2, float(fuller["depth"])
            centre = float(fuller.get("at", 0.0))
            if z0 < z < z1:
                ramp = min(1.0, (z - z0) / max(fw, 1e-6), (z1 - z) / max(2 * fw, 1e-6))
                d = abs(u - centre)
                if d < fw:
                    ht -= depth * ramp * 0.5 * (1 + math.cos(math.pi * d / fw))
        return max(edge / 2 * 0.6, ht)

    rings = []
    for z, front, back_, thick, oy in sts:
        if front + back_ < 1e-6:
            rings.append([(0.0, oy, z)] * (2 * len(fr)))
            continue
        side_a, side_b = [], []
        for v in fr:
            u = v * (front if v < 0 else back_)
            h = half_thick(u, front, back_, thick, z)
            bend = u * u / (2 * curl) if curl else 0.0
            side_a.append((h + bend, u + oy, z))
            side_b.append((-h + bend, u + oy, z))
        rings.append(side_a + side_b[::-1])
    where: list[int] = []
    shell = _stack(rings, path, where)
    if "edge_slot" not in f:
        return shell
    # The ground edges (where the blade narrows to its edge) as their own material: a polished
    # bevel against the forged flat. Ring positions run the front edge to the back on one face,
    # then back again on the other.
    m = len(fr)
    cut = 1 - grind - 1e-6

    def ground(k: int) -> bool:
        v = fr[k] if k < m else fr[2 * m - 1 - k]
        return v <= -cut or (back == "edge" and v >= cut)

    n = 2 * m
    tags = tuple(k >= 0 and ground(k) and ground((k + 1) % n) for k in where)
    return shell[0], shell[1], tags  # type: ignore[return-value]


def _box(lower: Vec, upper: Vec) -> Shell:
    xs, ys, zs = (lower[0], upper[0]), (lower[1], upper[1]), (lower[2], upper[2])
    verts = [(xs[i & 1], ys[(i >> 1) & 1], zs[i >> 2]) for i in range(8)]
    faces = [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]]
    return verts, faces


def _along(shell: Shell, a: Vec, b: Vec) -> Shell:
    """A shell built along +Z from the origin, turned to run from `a` towards `b`."""
    d = _sub(b, a)
    z = _unit(d)
    helper = (1.0, 0.0, 0.0) if abs(z[0]) < 0.9 else (0.0, 1.0, 0.0)
    x = _unit(_cross(helper, z))
    y = _cross(z, x)
    verts, faces = shell
    return [
        (
            a[0] + vx * x[0] + vy * y[0] + vz * z[0],
            a[1] + vx * x[1] + vy * y[1] + vz * z[1],
            a[2] + vx * x[2] + vy * y[2] + vz * z[2],
        )
        for vx, vy, vz in verts
    ], faces


def _axis_from_z(v: Vec, axis: str) -> Vec:
    x, y, z = v
    if axis == "x":
        return (z, x, y)  # (x, y, z) -> (z, x, y) is a rotation: winding kept
    if axis == "y":
        return (y, z, x)
    return v


def _tube(points: list[Vec], r: float, n: int) -> Shell:
    """A round rod along `points`, capped, with frames carried along the path (no twisting)."""
    verts: list[Vec] = []
    faces: list[list[int]] = []
    m = len(points)
    tangent = [_unit(_sub(points[min(j + 1, m - 1)], points[max(j - 1, 0)])) for j in range(m)]
    helper = (0.0, 0.0, 1.0) if abs(tangent[0][2]) < 0.9 else (1.0, 0.0, 0.0)
    side = _unit(_cross(tangent[0], helper))
    for j in range(m):
        t = tangent[j]
        side = _unit(_sub(side, _mul(t, _dot(side, t))))  # carried: keep square to the path
        up = _cross(t, side)
        for k in range(n):
            a = math.tau * k / n
            verts.append(_add(points[j], _add(_mul(side, r * math.cos(a)), _mul(up, r * math.sin(a)))))
    for j in range(m - 1):
        for k in range(n):
            k1 = (k + 1) % n
            faces.append([j * n + k, j * n + k1, (j + 1) * n + k1, (j + 1) * n + k])
    # Caps as fans round a centre point: tris and quads only, so tangent frames (normal maps,
    # patterned slots) can be computed on every face.
    verts += [points[0], points[-1]]
    c0, c1 = m * n, m * n + 1
    for k in range(n):
        k1 = (k + 1) % n
        faces.append([c0, k1, k])
        faces.append([c1, (m - 1) * n + k, (m - 1) * n + k1])
    return _outward(verts, faces)


def _sheet(w: float, h: float, t: float, nx: int, nz: int) -> Shell:
    """A thin panel, `w` across X and `h` down Z round the origin, `t` thick along Y, its faces
    divided nx by nz so it can bend: cloth, banners, sails, paper, leather."""
    verts: list[Vec] = []
    faces: list[list[int]] = []
    for y in (-t / 2, t / 2):
        for j in range(nz + 1):
            for i in range(nx + 1):
                verts.append((-w / 2 + w * i / nx, y, h / 2 - h * j / nz))
    stride = (nx + 1) * (nz + 1)

    def at(side: int, i: int, j: int) -> int:
        return side * stride + j * (nx + 1) + i

    for j in range(nz):
        for i in range(nx):
            faces.append([at(0, i, j), at(0, i, j + 1), at(0, i + 1, j + 1), at(0, i + 1, j)])
            faces.append([at(1, i, j), at(1, i + 1, j), at(1, i + 1, j + 1), at(1, i, j + 1)])
    rim = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(nz)]
    rim += [(i, nz) for i in range(nx, 0, -1)] + [(0, j) for j in range(nz, 0, -1)]
    for k in range(len(rim)):
        (i0, j0), (i1, j1) = rim[k], rim[(k + 1) % len(rim)]
        faces.append([at(0, i0, j0), at(0, i1, j1), at(1, i1, j1), at(1, i0, j0)])
    return _outward(verts, faces)


def _skin(f: dict, path: str) -> Shell:
    """A thin skin through a grid of points, `open` where cells are torn out: a hide over ribs,
    a shed skin, a torn awning. Both sides and every torn edge are closed."""
    raw = f.get("rows")
    if not isinstance(raw, list) or len(raw) < 2 or not all(isinstance(r, list) and len(r) >= 2 for r in raw):
        raise AssemblyError(f"{path}.rows: expected two rows or more of two points [x, y, z] or more")
    if len({len(r) for r in raw}) != 1:
        raise AssemblyError(f"{path}.rows: every row needs as many points as the first")
    rows = [[_triple(p, f"{path}.rows[{i}][{j}]") for j, p in enumerate(r)] for i, r in enumerate(raw)]
    t = _num(f, "thickness", path, positive=True) if "thickness" in f else 0.004
    n, m = len(rows), len(rows[0])
    torn = f.get("open", [])
    if not isinstance(torn, list) or not all(
        isinstance(c, list) and len(c) == 2 and all(isinstance(v, int) for v in c) for c in torn
    ):
        raise AssemblyError(f"{path}.open: expected cells [[row, column], ...]")
    away = {(c[0], c[1]) for c in torn}
    cells = {(i, j) for i in range(n - 1) for j in range(m - 1)} - away
    if not cells:
        raise AssemblyError(f"{path}.open: leaves nothing of the skin")
    for i in range(1, n - 1):
        for j in range(1, m - 1):
            here = [(a, b) in cells for a, b in ((i - 1, j - 1), (i - 1, j), (i, j), (i, j - 1))]
            if here in ([True, False, True, False], [False, True, False, True]):
                raise AssemblyError(f"{path}.open: two cells meet only at the corner [{i}, {j}]")

    def normal(i: int, j: int) -> Vec:
        a, b = rows[max(i - 1, 0)][j], rows[min(i + 1, n - 1)][j]
        c, d = rows[i][max(j - 1, 0)], rows[i][min(j + 1, m - 1)]
        u, v = [q - p for p, q in zip(a, b, strict=True)], [q - p for p, q in zip(c, d, strict=True)]
        w = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        size = math.sqrt(sum(x * x for x in w))
        if size < 1e-12:
            raise AssemblyError(f"{path}.rows[{i}][{j}]: its neighbours lie on one line")
        return (w[0] / size, w[1] / size, w[2] / size)

    verts: list[Vec] = []
    ids: dict[tuple[int, int, int], int] = {}

    def at(side: int, i: int, j: int) -> int:
        if (side, i, j) not in ids:
            p, w, off = rows[i][j], normal(i, j), t * (side - 0.5)
            ids[(side, i, j)] = len(verts)
            verts.append((p[0] + w[0] * off, p[1] + w[1] * off, p[2] + w[2] * off))
        return ids[(side, i, j)]

    faces: list[list[int]] = []
    for i, j in sorted(cells):
        ring = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        faces.append([at(1, *c) for c in ring])
        faces.append([at(0, *c) for c in reversed(ring)])
        beside = [(i, j - 1), (i + 1, j), (i, j + 1), (i - 1, j)]
        for k, other in enumerate(beside):
            if other not in cells:
                a, b = ring[k], ring[(k + 1) % 4]
                faces.append([at(1, *b), at(1, *a), at(0, *a), at(0, *b)])
    return verts, faces


def _extrude(outline: list[tuple[float, float]], h: float) -> Shell:
    area = sum(
        x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(outline, outline[1:] + outline[:1], strict=True)
    )
    if abs(area) < 1e-12:
        raise AssemblyError("extrude: the outline has no area")
    if area < 0:
        outline = list(reversed(outline))
    n = len(outline)
    verts = [(x, y, 0.0) for x, y in outline] + [(x, y, h) for x, y in outline]
    # The caps as triangles (an outline may be concave; tangent frames need triangles or quads).
    try:
        caps = triangulate(outline)
    except ValueError as exc:
        raise AssemblyError(f"extrude: {exc}") from exc
    faces = [[c, b, a] for a, b, c in caps] + [[n + a, n + b, n + c] for a, b, c in caps]
    for k in range(n):
        k1 = (k + 1) % n
        faces.append([k, k1, n + k1, n + k])
    return verts, faces


def _catmull_rom(points: list[Vec], steps: int) -> list[Vec]:
    out: list[Vec] = []
    ext = [points[0], *points, points[-1]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for s in range(steps):
            t = s / steps
            t2, t3 = t * t, t * t * t
            out.append(
                tuple(  # type: ignore[arg-type]
                    0.5
                    * (
                        2 * p1[k]
                        + (-p0[k] + p2[k]) * t
                        + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                        + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3
                    )
                    for k in range(3)
                )
            )
    out.append(points[-1])
    return out


def _outward(verts: list[Vec], faces: list[list[int]]) -> Shell:
    """Flip every face if the shell's signed volume is negative."""
    volume = 0.0
    for face in faces:
        a = verts[face[0]]
        for k in range(1, len(face) - 1):
            b, c = verts[face[k]], verts[face[k + 1]]
            volume += _dot(a, _cross(b, c))
    if volume < 0:
        faces = [list(reversed(face)) for face in faces]
    return verts, faces


# --------------------------------------------------------------------------------------------
# Placing
# --------------------------------------------------------------------------------------------


_SIDE_SPEC: dict[str, tuple[int, int]] = {
    "right": (0, 1),
    "left": (0, -1),
    "back": (1, 1),
    "front": (1, -1),
    "top": (2, 1),
    "bottom": (2, -1),
}
_ALIGN_MODES = ("min", "center", "centre", "max")


def _shells_bounds(shells: Sequence[Piece]) -> Bounds:
    xs = [v[0] for sh, _, _, _ in shells for v in sh[0]]
    ys = [v[1] for sh, _, _, _ in shells for v in sh[0]]
    zs = [v[2] for sh, _, _, _ in shells for v in sh[0]]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _translate_pieces(shells: list[Piece], delta: Vec) -> list[Piece]:
    dx, dy, dz = delta
    if dx == 0.0 and dy == 0.0 and dz == 0.0:
        return shells
    return [
        (([(x + dx, y + dy, z + dz) for x, y, z in verts], faces), s, b, w)
        for (verts, faces), s, b, w in shells
    ]


def _scale_rotate(shell: Shell, node: dict, path: str) -> Shell:
    verts, faces = shell
    flip = False
    if "scale" in node:
        raw = node["scale"]
        if _is_number(raw):
            sx = sy = sz = float(raw)
        else:
            sx, sy, sz = _vec(node, "scale", path)
        if min(abs(sx), abs(sy), abs(sz)) < 1e-9:
            raise AssemblyError(f"{path}.scale: must not be zero")
        flip = sx * sy * sz < 0
        verts = [(x * sx, y * sy, z * sz) for x, y, z in verts]
    if "rotate" in node:
        rx, ry, rz = (math.radians(v) for v in _vec(node, "rotate", path))
        verts = [_rot(v, rx, ry, rz) for v in verts]
    if flip:
        faces = [list(reversed(face)) for face in faces]
    return verts, faces


def _resolve_target(
    target: object,
    path: str,
    named: Mapping[str, Bounds],
    future: set[str],
    own_name: str | None,
) -> Bounds:
    if not isinstance(target, str) or not target:
        raise AssemblyError(f"{path}: expected a target piece name")
    if own_name is not None and target == own_name:
        raise AssemblyError(f"{path}: piece {target!r} cannot reference itself (circular reference)")
    if target in future:
        raise AssemblyError(
            f"{path}: target {target!r} is defined later in the list "
            "(define it before referencing it; forward/circular reference)"
        )
    if target not in named:
        raise AssemblyError(f"{path}: unknown target {target!r}; named pieces so far: {sorted(named)}")
    return named[target]


def _align_delta(
    raw: object,
    piece_bounds: Bounds,
    path: str,
    named: Mapping[str, Bounds],
    future: set[str],
    own_name: str | None,
) -> Vec:
    if isinstance(raw, str):
        target_bounds = _resolve_target(raw, path, named, future, own_name)
        axes: dict[str, str] = {"x": "center", "y": "center"}
        offset: Vec = (0.0, 0.0, 0.0)
    elif isinstance(raw, dict):
        _only(raw, ("to", "x", "y", "z", "offset"), path)
        if "to" not in raw:
            raise AssemblyError(f"{path}: missing 'to' (the target piece name)")
        target_bounds = _resolve_target(raw["to"], f"{path}.to", named, future, own_name)
        axes = {}
        for axis in ("x", "y", "z"):
            if axis in raw:
                mode = raw[axis]
                if mode not in _ALIGN_MODES:
                    raise AssemblyError(f"{path}.{axis}: expected 'min', 'center', or 'max', got {mode!r}")
                axes[axis] = mode
        if not axes:
            axes = {"x": "center", "y": "center"}
        offset = _vec(raw, "offset", path) if "offset" in raw else (0.0, 0.0, 0.0)
    else:
        raise AssemblyError(f"{path}: expected a target name or {{'to', 'x'|'y'|'z', 'offset'?}}")

    p_lo, p_hi = piece_bounds
    t_lo, t_hi = target_bounds
    delta = [0.0, 0.0, 0.0]
    for k, axis in enumerate(("x", "y", "z")):
        mode = axes.get(axis)
        if mode == "min":
            delta[k] = t_lo[k] - p_lo[k]
        elif mode in ("center", "centre"):
            delta[k] = 0.5 * (t_lo[k] + t_hi[k]) - 0.5 * (p_lo[k] + p_hi[k])
        elif mode == "max":
            delta[k] = t_hi[k] - p_hi[k]
        delta[k] += offset[k]
    return (delta[0], delta[1], delta[2])


def _on_delta(
    node: dict,
    piece_bounds: Bounds,
    path: str,
    named: Mapping[str, Bounds],
    future: set[str],
    own_name: str | None,
) -> Vec:
    raw = node["on"]
    if isinstance(raw, str):
        target_bounds = _resolve_target(raw, f"{path}.on", named, future, own_name)
        side = node.get("side", "top")
        side_path = f"{path}.side"
        gap = _num(node, "gap", path, positive=False) if "gap" in node else 0.0
    elif isinstance(raw, dict):
        _only(raw, ("to", "side", "gap"), f"{path}.on")
        if "to" not in raw:
            raise AssemblyError(f"{path}.on: missing 'to' (the target piece name)")
        if "side" in node and "side" in raw:
            raise AssemblyError(f"{path}: give `side` either inside `on` or beside it, not both")
        if "gap" in node and "gap" in raw:
            raise AssemblyError(f"{path}: give `gap` either inside `on` or beside it, not both")
        target_bounds = _resolve_target(raw["to"], f"{path}.on.to", named, future, own_name)
        side = raw.get("side", node.get("side", "top"))
        side_path = f"{path}.on.side" if "side" in raw else f"{path}.side"
        if "gap" in raw:
            gap = _num(raw, "gap", f"{path}.on", positive=False)
        elif "gap" in node:
            gap = _num(node, "gap", path, positive=False)
        else:
            gap = 0.0
    else:
        raise AssemblyError(f"{path}.on: expected a target name or {{'to', 'side'?, 'gap'?}}")

    if not isinstance(side, str) or side not in _SIDE_SPEC:
        raise AssemblyError(f"{side_path}: expected one of {list(_SIDE_SPEC)}, got {side!r}")
    axis, direction = _SIDE_SPEC[side]
    p_lo, p_hi = piece_bounds
    t_lo, t_hi = target_bounds
    delta = [0.0, 0.0, 0.0]
    if direction > 0:
        delta[axis] = (t_hi[axis] + gap) - p_lo[axis]
    else:
        delta[axis] = (t_lo[axis] - gap) - p_hi[axis]
    return (delta[0], delta[1], delta[2])


def _place_pieces(
    shells: list[Piece],
    node: dict,
    path: str,
    named: Mapping[str, Bounds],
    future: set[str],
    own_name: str | None,
) -> list[Piece]:
    if "scale" in node or "rotate" in node:
        shells = [(_scale_rotate(sh, node, path), s, b, w) for sh, s, b, w in shells]
    if "align" in node:
        delta = _align_delta(node["align"], _shells_bounds(shells), f"{path}.align", named, future, own_name)
        shells = _translate_pieces(shells, delta)
    if "on" in node:
        delta = _on_delta(node, _shells_bounds(shells), path, named, future, own_name)
        shells = _translate_pieces(shells, delta)
    if "at" in node:
        shells = _translate_pieces(shells, _vec(node, "at", path))
    return shells


def _rot(v: Vec, rx: float, ry: float, rz: float) -> Vec:
    x, y, z = v
    y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
    x, z = x * math.cos(ry) + z * math.sin(ry), -x * math.sin(ry) + z * math.cos(ry)
    x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
    return (x, y, z)


def _repeat(shells: list[Piece], raw: object, path: str) -> list[Piece]:
    if not isinstance(raw, dict):
        raise AssemblyError(f"{path}: expected {{'count', 'step'}} or {{'around', 'start'}}")
    out: list[Piece] = []
    if "around" in raw:
        _only(raw, ("around", "start"), path)
        n = raw["around"]
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise AssemblyError(f"{path}.around: expected a whole number 1 or more")
        start = math.radians(_num(raw, "start", path, positive=False)) if "start" in raw else 0.0
        for k in range(n):
            a = start + math.tau * k / n
            for (verts, faces), slot, bevel, binding in shells:
                out.append((([_rot(v, 0.0, 0.0, a) for v in verts], faces), slot, bevel, binding))
        return out
    _only(raw, ("count", "step"), path)
    n = raw.get("count")
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise AssemblyError(f"{path}.count: expected a whole number 1 or more")
    dx, dy, dz = _vec(raw, "step", path)
    for k in range(n):
        for (verts, faces), slot, bevel, binding in shells:
            out.append(
                (([(x + k * dx, y + k * dy, z + k * dz) for x, y, z in verts], faces), slot, bevel, binding)
            )
    return out


def _mirrored(shell: Shell, k: int) -> Shell:
    verts, faces = shell
    return (
        [tuple(-c if i == k else c for i, c in enumerate(v)) for v in verts],  # type: ignore[misc]
        [list(reversed(face)) for face in faces],
    )


def bevelled_triangles(mesh: object, marks: Sequence[float] | None = None, angle_deg: float = 30.0) -> int:
    """About how many triangles a one-segment bevel of edges sharper than `angle_deg` (between
    vertices marked 0.5 or more, with `marks`) adds to a mesh (`assetkit.Mesh`): a strip of two
    per edge, a corner patch where three meet."""
    verts = mesh.vertices  # type: ignore[attr-defined]
    normals = []
    for face in mesh.faces:  # type: ignore[attr-defined]
        n = (0.0, 0.0, 0.0)
        for k in range(len(face)):  # Newell's method: right for any planar polygon
            a, b = verts[face[k]], verts[face[(k + 1) % len(face)]]
            n = _add(
                n,
                ((a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]), (a[0] - b[0]) * (a[1] + b[1])),
            )
        normals.append(_unit(n))
    owners: dict[tuple[int, int], list[int]] = {}
    for f, face in enumerate(mesh.faces):  # type: ignore[attr-defined]
        for k in range(len(face)):
            a, b = face[k], face[(k + 1) % len(face)]
            owners.setdefault((min(a, b), max(a, b)), []).append(f)
    limit = math.cos(math.radians(angle_deg))
    sharp = [
        e
        for e, fs in owners.items()
        if len(fs) == 2
        and _dot(normals[fs[0]], normals[fs[1]]) < limit
        and (marks is None or (marks[e[0]] >= 0.5 and marks[e[1]] >= 0.5))
    ]
    corners: dict[int, int] = {}
    for a, b in sharp:
        corners[a] = corners.get(a, 0) + 1
        corners[b] = corners.get(b, 0) + 1
    return 2 * len(sharp) + 2 * sum(1 for n in corners.values() if n >= 3)


# --------------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------------


def _only(f: dict, keys: Sequence[str], path: str) -> None:
    unknown = sorted(set(f) - set(keys))
    if unknown:
        raise AssemblyError(f"{path}: unknown key(s) {unknown}; allowed are {list(keys)}")


def _is_number(v: object) -> bool:
    return not isinstance(v, bool) and isinstance(v, int | float)


def _num(f: dict, key: str, path: str, positive: bool) -> float:
    if key not in f:
        raise AssemblyError(f"{path}: missing '{key}'")
    v = f[key]
    if not _is_number(v):
        raise AssemblyError(f"{path}.{key}: expected a number, got {v!r}")
    if positive and v <= 0:
        raise AssemblyError(f"{path}.{key}: must be positive")
    return float(v)


def _vec(f: dict, key: str, path: str, positive: bool = False) -> Vec:
    if key not in f:
        raise AssemblyError(f"{path}: missing '{key}'")
    v = f[key]
    if not (isinstance(v, list) and len(v) == 3 and all(_is_number(c) for c in v)):
        raise AssemblyError(f"{path}.{key}: expected [x, y, z]")
    if positive and min(v) <= 0:
        raise AssemblyError(f"{path}.{key}: every value must be positive")
    return (float(v[0]), float(v[1]), float(v[2]))


def _pair(v: object, path: str) -> tuple[float, float]:
    if not (isinstance(v, list) and len(v) == 2 and all(_is_number(c) for c in v)):
        raise AssemblyError(f"{path}: expected [a, b]")
    return (float(v[0]), float(v[1]))


def _triple(v: object, path: str) -> Vec:
    if not (isinstance(v, list) and len(v) == 3 and all(_is_number(c) for c in v)):
        raise AssemblyError(f"{path}: expected [x, y, z]")
    return (float(v[0]), float(v[1]), float(v[2]))


def _sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a: Vec, s: float) -> Vec:
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dist(a: Vec, b: Vec) -> float:
    return math.sqrt(_dot(_sub(a, b), _sub(a, b)))


def _unit(a: Vec) -> Vec:
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else (0.0, 0.0, 1.0)
