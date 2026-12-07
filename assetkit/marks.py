"""Marks: named frames a game attaches things to (the hand on a grip, a sheath on the hip).

A mark is a point and two directions in the asset's own coordinates (metres, Z up, front -Y),
written into the .glb as an empty node of that name: glTF +Y along `along`, glTF +Z along
`edge`. A held item's marks (the convention agreed with Actors' grip system):

    grip    where the main hand holds: the middle of the handle inside the fist; `along` runs
            up the handle toward the business end, `edge` is the leading edge or striking face
            (a bow: toward the target; a shield: out of its face). `thickness` is the handle's
            narrow width there; measured from the mesh when the spec leaves it out, checked
            against it when given (`"measure": false` for a hand that closes on nothing)
    grip2   the second hand (two-handers, staffs, spears), same axes
    sheath  where it hangs on the body, same axes
    tip     the far end of the edge or head (weapon trails run grip to tip)
    nock    a bow's or crossbow's string centre, where the drawing hand pulls
    strap   a shield's forearm strap
    mouth   where the lips meet a wind instrument, as the player's head frame while playing:
            `along` the player's up, `edge` the way the player faces
    chin    a fiddle's chin rest, the same head frame

    "marks": {"grip": {"at": [0, 0, 0], "along": [0, 0, 1], "edge": [0, -1, 0]},
              "tip": {"at": [0, 0, 0.62]}}

`along` defaults to +Z and `edge` to the front (-Y). Standard library only.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

Vec = tuple[float, float, float]

KNOWN = ("grip", "grip2", "sheath", "tip", "tip2", "nock", "strap", "mouth", "chin")
#: Marks whose `thickness` the hand closes by (measured when not given).
HELD = ("grip", "grip2")


@dataclass(frozen=True)
class Mark:
    name: str
    at: Vec
    along: Vec = (0.0, 0.0, 1.0)
    edge: Vec = (0.0, -1.0, 0.0)
    extras: Mapping[str, float] = field(default_factory=dict)
    #: Whether a held mark's thickness is measured from the mesh (false: a fist wrap's grip).
    measure: bool = True

    def moved(self, offset: Vec) -> Mark:
        return Mark(self.name, _add(self.at, offset), self.along, self.edge, self.extras, self.measure)

    def with_extras(self, **extras: float) -> Mark:
        return Mark(self.name, self.at, self.along, self.edge, {**self.extras, **extras}, self.measure)

    def gltf_node(self) -> dict:
        """The empty node for the .glb (glTF is Y up: Blender's (x, y, z) is glTF's (x, z, -y))."""
        y = _unit(_yup(self.along))
        z = _yup(self.edge)
        z = _unit(_sub(z, _mul(y, _dot(z, y))))
        x = _cross(y, z)
        node: dict = {
            "name": self.name,
            "translation": [round(v, 6) for v in _yup(self.at)],
            "rotation": [round(v, 7) for v in _quaternion(x, y, z)],
        }
        if self.extras:
            node["extras"] = dict(self.extras)
        return node


class MarkError(ValueError):
    pass


def parse_marks(raw: object, path: str) -> tuple[Mark, ...]:
    if not isinstance(raw, dict):
        raise MarkError(f"{path}: expected {{name: {{at, along?, edge?, thickness?}}}}")
    out = []
    for name, f in raw.items():
        here = f"{path}.{name}"
        if not isinstance(name, str) or not name.replace("_", "").isalnum():
            raise MarkError(f"{here}: a mark name is letters, digits and _ ({', '.join(KNOWN)} are agreed)")
        if not isinstance(f, dict) or "at" not in f:
            raise MarkError(f"{here}: needs `at` [x, y, z]")
        unknown = sorted(set(f) - {"at", "along", "edge", "thickness", "measure"})
        if unknown:
            raise MarkError(
                f"{here}: unknown key(s) {unknown}; a mark takes at, along, edge, thickness, measure"
            )
        at = _vec(f["at"], f"{here}.at")
        along = _vec(f.get("along", [0, 0, 1]), f"{here}.along")
        edge = _vec(f.get("edge", [0, -1, 0]), f"{here}.edge")
        if _len(along) < 1e-9 or _len(edge) < 1e-9:
            raise MarkError(f"{here}: `along` and `edge` need a length")
        if _len(_cross(_unit(along), _unit(edge))) < 0.2:
            raise MarkError(f"{here}: `edge` must stand across `along`, not run with it")
        extras: dict[str, float] = {}
        if "thickness" in f:
            t = f["thickness"]
            if not isinstance(t, (int, float)) or not 0.005 <= t <= 0.12:
                raise MarkError(f"{here}.thickness: expected metres, 0.005..0.12")
            extras["thickness"] = float(t)
        measure = f.get("measure", True)
        if not isinstance(measure, bool) or (not measure and "thickness" not in f):
            raise MarkError(f"{here}.measure: false (the hand closes on nothing there) needs a `thickness`")
        out.append(Mark(name, at, along, edge, extras, measure))
    return tuple(out)


def handle_width(
    vertices: Sequence[Vec], faces: Sequence[Sequence[int]], mark: Mark, radius: float = 0.03
) -> float | None:
    """The narrow width of the mesh where a plane across `along` through the mark cuts it,
    counting only what lies within `radius` of the mark (the handle, not a shield's board): the
    thickness a hand closes around. None when nothing is there."""
    a = _unit(mark.along)
    e = _unit(_sub(mark.edge, _mul(a, _dot(mark.edge, a))))
    s = _cross(a, e)
    pts = []
    for face in faces:
        ring = [vertices[i] for i in face]
        for p, q in zip(ring, ring[1:] + ring[:1], strict=True):
            dp, dq = _dot(_sub(p, mark.at), a), _dot(_sub(q, mark.at), a)
            if (dp > 0) == (dq > 0) or dp == dq:
                continue
            t = dp / (dp - dq)
            c = _sub(_add(p, _mul(_sub(q, p), t)), mark.at)
            if _len(c) <= radius:
                pts.append((_dot(c, e), _dot(c, s)))
    if len(pts) < 3:
        return None
    return min(
        max(u for u, _ in pts) - min(u for u, _ in pts), max(v for _, v in pts) - min(v for _, v in pts)
    )


def _quaternion(x: Vec, y: Vec, z: Vec) -> tuple[float, float, float, float]:
    """[x, y, z, w] of the rotation whose matrix has columns x, y, z."""
    m00, m10, m20 = x
    m01, m11, m21 = y
    m02, m12, m22 = z
    tr = m00 + m11 + m22
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = ((m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s, 0.25 * s)
    elif m00 > m11 and m00 > m22:
        s = math.sqrt(1.0 + m00 - m11 - m22) * 2
        q = (0.25 * s, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s)
    elif m11 > m22:
        s = math.sqrt(1.0 + m11 - m00 - m22) * 2
        q = ((m01 + m10) / s, 0.25 * s, (m12 + m21) / s, (m02 - m20) / s)
    else:
        s = math.sqrt(1.0 + m22 - m00 - m11) * 2
        q = ((m02 + m20) / s, (m12 + m21) / s, 0.25 * s, (m10 - m01) / s)
    n = math.sqrt(sum(v * v for v in q))
    return tuple(v / n for v in q)  # type: ignore[return-value]


def _vec(v: object, path: str) -> Vec:
    if not (isinstance(v, list) and len(v) == 3 and all(isinstance(c, (int, float)) for c in v)):
        raise MarkError(f"{path}: expected [x, y, z]")
    return (float(v[0]), float(v[1]), float(v[2]))


def _yup(v: Vec) -> Vec:
    return (v[0], v[2], -v[1])


def _add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mul(a: Vec, s: float) -> Vec:
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _len(a: Vec) -> float:
    return math.sqrt(_dot(a, a))


def _unit(a: Vec) -> Vec:
    n = _len(a)
    return (a[0] / n, a[1] / n, a[2] / n)
