"""Things of a household, all cut from one people's few habits of form (generator `prop.homeware`).

A style is a `shape` (what a thing is when seen from above) and a `line` (how its outline runs from
foot to rim). Every thing here is written once, as key places of its outline and what is fitted to
it, and every style draws it in its own way: a cup of hexagons and steps and a cup of balls and
curves come from the same few numbers. So a game whose peoples each have a style gets a whole
household for each, and a new thing is written once for all of them.

Metres, Z up, front -Y, feet at the origin (a wall lamp: its back at the origin, the wall behind it).
Slots say what a part is, not how it looks, so that a game can put its own colours and surfaces on:
`wall` (the main body), `other` (a second body), `accent` (inlays), `frame` (metal fittings),
`glass`, `lamp` (what shines), `throw` (soft things, fruit). Standard library only.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from assetkit.assembly import Piece, build_pieces
from assetkit.shells import Shell

SHAPES = ("box", "ball", "hexagon", "tube", "wedge")
LINES = ("straight", "curved", "stepped", "pointed")

Point = tuple[float, float]
Key = tuple[float, float]  # radius, height


@dataclass(frozen=True)
class Ring:
    """One turn of the outline. `mid`: turned by half a corner against the others, so that the
    faces between two rings are triangles, as on cut glass."""

    r: float
    z: float
    mid: bool = False


def _corners(count: int, start: float, wide: float) -> list[Point]:
    turn = [math.radians(start) + math.tau * i / count for i in range(count)]
    return [(wide * math.cos(a), wide * math.sin(a)) for a in turn]


def _cut(corners: list[Point], share: float, steps: int) -> list[Point]:
    """Corners cut off by `share` of an edge, in one plane or rounded in `steps`."""
    out: list[Point] = []
    n = len(corners)
    for i, c in enumerate(corners):
        a, b = corners[i - 1], corners[(i + 1) % n]
        p = tuple(c[k] + (a[k] - c[k]) * share for k in (0, 1))
        q = tuple(c[k] + (b[k] - c[k]) * share for k in (0, 1))
        for s in range(steps + 1):
            t = s / steps
            out.append(tuple((1 - t) ** 2 * p[k] + 2 * t * (1 - t) * c[k] + t * t * q[k] for k in (0, 1)))
    return out


class Style:
    def __init__(self, shape: str, line: str) -> None:
        if shape not in SHAPES or line not in LINES:
            raise ValueError(f"no style '{shape}' and '{line}': shapes are {SHAPES}, lines are {LINES}")
        self.shape, self.line = shape, line
        self.round = shape in ("ball", "tube") and line != "pointed"
        self.plan = self._plan()

    def _plan(self) -> list[Point]:
        """What a thing is when seen from above, about 1 wide each way from its middle."""
        cut, steps = {"straight": (0.09, 1), "curved": (0.3, 5), "stepped": (0.13, 1), "pointed": (0, 0)}[
            self.line
        ]
        if self.shape in ("hexagon", "box", "wedge"):
            sides, start, wide = {"hexagon": (6, 0, 1.06), "box": (4, 45, 1.22), "wedge": (3, 90, 1.36)}[
                self.shape
            ]
            corners = _corners(sides, start, wide)
            if self.shape == "wedge" and self.line == "pointed":
                # Three long edges and three short ones, or everything would be a splinter.
                return _cut(corners, 0.24, 1)
            return _cut(corners, cut, steps) if steps else corners
        if self.line == "pointed":
            return _corners(8 if self.shape == "ball" else 10, 22.5 if self.shape == "ball" else 18, 1.03)
        if self.shape == "ball":
            return _corners(32, 0, 1.0)
        # Pipes side by side, standing in a circle.
        pipes, each = 12, 3
        out = []
        for i in range(pipes * each):
            t = i / each
            bulge = math.sin(math.pi * (i % each) / each)
            r = 0.94 + 0.08 * bulge
            a = math.tau * t / pipes
            out.append((r * math.cos(a), r * math.sin(a)))
        return out

    def ring(self, mid: bool) -> list[Point]:
        if not mid:
            return self.plan
        n = len(self.plan)
        far = 1.0 / math.cos(math.pi / n) if n > 4 else 1.16
        return [
            tuple((self.plan[i][k] + self.plan[(i + 1) % n][k]) / 2 * far for k in (0, 1)) for i in range(n)
        ]

    def reach(self, degrees: float, mid: bool = False) -> float:
        """How far it is from the middle to the edge that way, for a ring of radius 1."""
        d = (math.cos(math.radians(degrees)), math.sin(math.radians(degrees)))
        plan = self.ring(mid)
        for i, a in enumerate(plan):
            b = plan[(i + 1) % len(plan)]
            e = (b[0] - a[0], b[1] - a[1])
            det = d[0] * -e[1] + d[1] * e[0]
            if abs(det) < 1e-12:
                continue
            t = (a[0] * -e[1] + a[1] * e[0]) / det
            s = (d[0] * a[1] - d[1] * a[0]) / det
            if t > 0 and -1e-9 <= s <= 1 + 1e-9:
                return t
        raise AssertionError("the plan is closed")

    def outline(self, keys: Sequence[Key]) -> list[Ring]:
        """The outline through its key places, foot first, drawn with this people's line."""
        if self.line == "pointed":
            return [Ring(r, z, i % 2 == 1) for i, (r, z) in enumerate(keys)]
        if self.line == "straight":
            return [Ring(r, z) for r, z in keys]
        out = [Ring(*keys[0])]
        if self.line == "curved":
            for i in range(len(keys) - 1):
                a, b = keys[i], keys[i + 1]
                p = keys[i - 1] if i else a
                n = keys[i + 2] if i + 2 < len(keys) else b
                far = math.dist(a, b)
                many = max(2, min(6, round(far / 0.012)))
                for s in range(1, many + 1):
                    t = s / many
                    r, z = (_curve(p[k], a[k], b[k], n[k], t) for k in (0, 1))
                    out.append(Ring(max(r, 0.001), min(max(z, a[1]), b[1])))
            return _rising(out)
        for a, b in zip(keys, keys[1:], strict=False):
            steps = min(4, max(1, round(abs(b[0] - a[0]) / 0.007)))
            for s in range(steps):
                r = a[0] + (b[0] - a[0]) * (s + 1) / steps
                z0 = a[1] + (b[1] - a[1]) * s / steps
                z1 = a[1] + (b[1] - a[1]) * (s + 1) / steps
                if abs(r - out[-1].r) > 1e-5:  # a ledge, a little out of level so no two rings meet
                    out.append(Ring(r, z0 + 0.0008))
                out.append(Ring(r, z1))
        return _rising(out)


def _curve(p: float, a: float, b: float, n: float, t: float) -> float:
    return 0.5 * (2 * a + (b - p) * t + (2 * p - 5 * a + 4 * b - n) * t * t + (3 * a - p - 3 * b + n) * t**3)


def _rising(rings: list[Ring]) -> list[Ring]:
    out = [rings[0]]
    for r in rings[1:]:
        if math.dist((r.r, r.z), (out[-1].r, out[-1].z)) > 1e-4:
            out.append(r)
    return out


# Of a face: its number round the body, the ring it starts at (-1 the foot), its height, and
# whether it stands on its base.
Paint = Callable[[int, int, float, bool], str]


class Maker:
    """Collects the pieces of one thing."""

    def __init__(self, style: Style) -> None:
        self.style = style
        self.pieces: list[Piece] = []

    def add(self, *nodes: dict) -> None:
        self.pieces += build_pieces(list(nodes), {}, "homeware")

    def turned(
        self,
        rings: Sequence[Ring],
        slot: str | Paint,
        at: tuple[float, float, float] = (0, 0, 0),
        wide: tuple[float, float] = (1, 1),
        turn: float = 0,
        lie: bool = False,
    ) -> None:
        """A closed body from rings, bottom to top and then, for what is hollow, down inside.
        `lie`: its axis points to the front, not up."""
        n = len(self.style.plan)
        verts: list[tuple[float, float, float]] = [(0, 0, rings[0].z)]
        for ring in rings:
            verts += [(x * ring.r * wide[0], y * ring.r * wide[1], ring.z) for x, y in self.style.ring(ring.mid)]
        verts.append((0, 0, rings[-1].z))
        faces: list[tuple[int, ...]] = []
        slots: list[str] = []
        paint = (lambda *_: slot) if isinstance(slot, str) else slot

        def face(corners: tuple[int, ...], i: int, up: bool, k: int = -1) -> None:
            faces.append(corners)
            slots.append(paint(i, k, sum(verts[c][2] for c in corners) / len(corners), up))

        def v(ring: int, i: int) -> int:
            return 1 + ring * n + i % n

        for i in range(n):
            face((0, v(0, i + 1), v(0, i)), i, True)
        for k, (a, b) in enumerate(zip(rings, rings[1:], strict=False)):
            for i in range(n):
                if a.mid == b.mid:
                    face((v(k, i), v(k, i + 1), v(k + 1, i + 1), v(k + 1, i)), i, True, k)
                elif b.mid:
                    face((v(k, i), v(k, i + 1), v(k + 1, i)), i, True, k)
                    face((v(k, i + 1), v(k + 1, i + 1), v(k + 1, i)), i, False, k)
                else:
                    face((v(k, i), v(k + 1, i + 1), v(k + 1, i)), i, False, k)
                    face((v(k, i), v(k, i + 1), v(k + 1, i + 1)), i, True, k)
        last = len(rings) - 1
        for i in range(n):
            face((v(last, i), v(last, i + 1), len(verts) - 1), i, True, last)
        s, c = math.sin(math.radians(turn)), math.cos(math.radians(turn))
        placed = []
        for x, y, z in verts:
            if lie:
                x, y, z = x, -z, y
            placed.append((c * x - s * y + at[0], s * x + c * y + at[1], z + at[2]))
        self.shell((placed, faces), slots)

    def shell(self, shell: Shell, slots: list[str]) -> None:
        one = slots[0] if len(set(slots)) == 1 else tuple(slots)
        self.pieces.append((shell, one, False, None))

    def hoop(
        self,
        ring: Ring,
        out: float,
        high: float,
        slot: str,
        at: tuple[float, float, float] = (0, 0, 0),
        wide: tuple[float, float] = (1, 1),
    ) -> None:
        """A band laid round a body: it stands `out` proud and is sunk into it as deep."""
        r, z = ring.r, ring.z
        deep = max(out * 1.6, 0.0016)
        section = [
            (r - deep, z - high * 0.42),
            (r + out * 0.55, z - high * 0.5),
            (r + out, z - high * 0.22),
            (r + out, z + high * 0.22),
            (r + out * 0.55, z + high * 0.5),
            (r - deep, z + high * 0.42),
        ]
        plan = self.style.ring(ring.mid)
        n, m = len(plan), len(section)
        verts = [
            (x * a * wide[0] + at[0], y * a * wide[1] + at[1], h + at[2]) for x, y in plan for a, h in section
        ]
        faces = [
            (i * m + k, (i + 1) % n * m + k, (i + 1) % n * m + (k + 1) % m, i * m + (k + 1) % m)
            for i in range(n)
            for k in range(m)
        ]
        self.shell((verts, faces), [slot] * len(faces))

    def sleeve(self, section: list[Ring], slot: str, at: tuple[float, float, float]) -> None:
        """A ring of any section, lying with its axis to the front."""
        n, k = len(self.style.plan), len(section)
        verts = []
        for i in range(n):
            for ring in section:
                x, y = self.style.ring(ring.mid)[i]
                verts.append((x * ring.r + at[0], -ring.z + at[1], y * ring.r + at[2]))
        faces = [
            (i * k + j, (i + 1) % n * k + j, (i + 1) % n * k + (j + 1) % k, i * k + (j + 1) % k)
            for i in range(n)
            for j in range(k)
        ]
        self.shell((verts, faces), [slot] * len(faces))

    def bent(self, path: list[list[float]], radius: float, slot: str = "frame") -> None:
        """A rod along a path: bent by whoever draws curves, in straight lengths by all others."""
        smooth = self.style.line == "curved"
        if smooth or len(path) < 3:
            self.add({"tube": {"path": path, "radius": radius, "smooth": smooth}, "slot": slot})
            return
        square = self.style.line == "stepped"
        for a, b in zip(path, path[1:], strict=False):
            self.add({"cylinder": {"a": a, "b": b, "radius": radius}, "slot": slot, "segments": 6 if square else 12})
        for p in path[1:-1]:
            size = radius * (1.25 if square else 1.12)
            self.add({"sphere": {"centre": p, "radius": size}, "slot": slot, "segments": 12})

    def knob(self, at: list[float], radius: float, slot: str = "frame") -> None:
        """What one takes a lid by, in the style's own form."""
        keys = [(0.5, -0.25), (0.42, 0.35), (1.0, 1.1), (0.62, 1.75), (0.2, 1.95)]
        self.turned(self.style.outline([(r * radius, z * radius) for r, z in keys]), slot, tuple(at))

    def rivets(self, ring: Ring, count: int, size: float, start: float = 0, slot: str = "frame") -> None:
        for i in range(count):
            a = start + 360 * i / count
            r = ring.r * self.style.reach(a, ring.mid)
            x, y = r * math.cos(math.radians(a)), r * math.sin(math.radians(a))
            self.add(
                {"sphere": {"centre": [x, y, ring.z], "radius": size}, "slot": slot, "segments": 8},
            )

    def dial(self, at: list[float], radius: float, needle: float) -> None:
        """A round gauge that looks to the front: a rim, a face, marks and a needle."""
        x, y, z = at
        self.add(
            {"cylinder": {"a": [x, y + 0.006, z], "b": [x, y - 0.003, z], "radius": radius}, "slot": "other"},
            {
                "torus": {"centre": [x, y - 0.003, z], "radius": radius, "thickness": radius * 0.22, "axis": "y"},
                "slot": "frame",
            },
        )
        for i in range(9):
            a = math.radians(-120 + 30 * i)
            far = radius * 0.74
            size = [radius * 0.06, 0.0012, radius * (0.24 if i % 4 == 0 else 0.14)]
            self.add(
                {
                    "box": {"size": size},
                    "rotate": [0, math.degrees(a), 0],
                    "at": [x + math.sin(a) * far, y - 0.0033, z + math.cos(a) * far],
                    "slot": "frame",
                }
            )
        a = math.radians(needle)
        tip = [x + math.sin(a) * radius * 0.6, y - 0.0048, z + math.cos(a) * radius * 0.6]
        self.add(
            {"cylinder": {"a": [x, y - 0.0048, z], "b": tip, "radius": radius * 0.05, "radius_b": 0.0002}, "slot": "accent"},
            {"cylinder": {"a": [x, y - 0.002, z], "b": [x, y - 0.0066, z], "radius": radius * 0.13}, "slot": "frame"},
        )


# ---------------------------------------------------------------------------------------------
# What most things are: a body on a foot, with a band and a rim
# ---------------------------------------------------------------------------------------------


def _near(rings: Sequence[Ring], z: float, exact: bool) -> Ring:
    """The outline at a height: between two rings if both lie alike, else the nearer ring."""
    if not exact:
        for a, b in zip(rings, rings[1:], strict=False):
            if a.z <= z <= b.z and b.z > a.z:
                t = (z - a.z) / (b.z - a.z)
                return Ring(a.r + (b.r - a.r) * t, z, a.mid)
    return min(rings, key=lambda r: abs(r.z - z))


def _split(rings: list[Ring], heights: Sequence[float]) -> list[Ring]:
    out = list(rings)
    for z in heights:
        if all(abs(r.z - z) > 1e-4 for r in out):
            at = _near(out, z, False)
            out.insert(next(i for i, r in enumerate(out) if r.z > z), at)
    return out


def _vessel(
    m: Maker,
    keys: Sequence[Key],
    wall: float,
    band: tuple[float, float],
    *,
    rim: float = 0.0022,
    foot: bool = True,
    slot: str = "wall",
    wide: tuple[float, float] = (1, 1),
    at: tuple[float, float, float] = (0, 0, 0),
) -> list[Ring]:
    """An open body with a painted band between two wires, a metal foot and a metal rim.
    Whoever cuts facets paints every other one instead."""
    pointed = m.style.line == "pointed"
    rings = m.style.outline(keys)
    low, high = band
    if not pointed:
        rings = _split(rings, band)
    floor = rings[0].z + max(wall * 1.4, 0.0085)
    inner = [Ring(max(r.r - wall, 0.002), r.z, r.mid) for r in reversed(rings) if r.z > floor + 0.002]
    base = next((r for r in rings if r.z > floor), rings[-1])
    inner.append(Ring(max(base.r - wall * 1.5, 0.0015), floor, inner[-1].mid))

    def paint(i: int, k: int, z: float, up: bool) -> str:
        if not 0 <= k < len(rings) - 1:
            return slot  # the foot and all of the inside
        if pointed:
            return "accent" if up and (i + k // 2) % 3 == 0 else slot
        return "accent" if low < z < high else slot

    m.turned(rings + inner, paint, at, wide)
    if not pointed:
        for z in band:
            m.hoop(_near(rings, z, False), 0.0011, 0.0022, "frame", at, wide)
    if rim:
        top = rings[-1]
        m.hoop(Ring(top.r - wall / 2, top.z, top.mid), wall / 2 + rim * 0.45, rim * 2, "frame", at, wide)
    if foot:
        f = rings[0]
        r = f.r
        lip = [Ring(r * 0.9, -0.0008 + f.z, f.mid), Ring(r + 0.003, f.z - 0.0004, f.mid)]
        lip += [Ring(r + 0.0036, f.z + 0.003, f.mid), Ring(r + 0.0012, f.z + 0.0055, f.mid)]
        m.turned(lip, "frame", at, wide)
    return rings


def _handle(m: Maker, rings: Sequence[Ring], low: float, high: float, out: float, radius: float) -> None:
    exact = m.style.line == "pointed"
    a, b = _near(rings, high, exact), _near(rings, low, exact)
    xa, xb = a.r * m.style.reach(0, a.mid) - 0.002, b.r * m.style.reach(0, b.mid) - 0.002
    far = max(xa, xb) + out
    middle = a.z * 0.45 + b.z * 0.55
    if m.style.line == "curved":
        path = [[xa, 0, a.z], [xa + out * 0.7, 0, a.z + out * 0.22], [far, 0, a.z * 0.7 + b.z * 0.3]]
        path += [[far - out * 0.25, 0, middle * 0.6 + b.z * 0.4], [xb, 0, b.z]]
    elif m.style.line == "pointed":
        path = [[xa, 0, a.z], [far, 0, a.z + out * 0.1], [far + out * 0.12, 0, middle], [xb, 0, b.z]]
    else:
        path = [[xa, 0, a.z], [far, 0, a.z], [far, 0, b.z + out * 0.35], [far - out * 0.5, 0, b.z], [xb, 0, b.z]]
    m.bent(path, radius)
    for x, z in ((xa, a.z), (xb, b.z)):
        m.add({"cylinder": {"a": [x - 0.003, 0, z], "b": [x + 0.005, 0, z], "radius": radius * 1.7}, "slot": "frame"})


def _lid(m: Maker, rim: Ring, rise: float, knob: float, z: float, wide: tuple[float, float] = (1, 1)) -> None:
    r = rim.r
    keys = [(r + 0.003, z), (r + 0.002, z + rise * 0.3), (r * 0.72, z + rise * 0.72), (r * 0.3, z + rise)]
    rings = m.style.outline(keys)
    if m.style.line == "pointed":
        rings = [Ring(q.r, q.z, q.mid != rim.mid) for q in rings]
        m.turned(rings, lambda i, _k, _z, up: "accent" if up and i % 2 else "wall", (0, 0, 0), wide)
    else:
        m.turned(rings, "wall", (0, 0, 0), wide)
        m.hoop(_near(rings, z + rise * 0.72, False), 0.0012, 0.0028, "accent", (0, 0, 0), wide)
    m.hoop(rings[0], 0.0012, 0.0026, "frame", (0, 0, 0), wide)
    m.knob([0, 0, rings[-1].z - 0.0005], knob)


# ---------------------------------------------------------------------------------------------
# The things
# ---------------------------------------------------------------------------------------------


def cup(m: Maker) -> None:
    keys = [(0.027, 0.004), (0.030, 0.014), (0.041, 0.040), (0.040, 0.068), (0.043, 0.088)]
    rings = _vessel(m, keys, 0.0032, (0.046, 0.060), rim=0.0014)
    _handle(m, rings, 0.030, 0.070, 0.026, 0.0038)


def bowl(m: Maker) -> None:
    keys = [(0.052, 0.005), (0.056, 0.018), (0.108, 0.046), (0.126, 0.074), (0.128, 0.092)]
    _vessel(m, keys, 0.0055, (0.060, 0.078), rim=0.0018)
    # What was picked this morning.
    fruit = [(0, 0, 0.052, 0.036), (0.062, 0.012, 0.062, 0.032), (-0.052, 0.034, 0.060, 0.034)]
    fruit += [(-0.012, -0.064, 0.062, 0.033), (0.016, 0.064, 0.064, 0.029), (0.004, 0.006, 0.098, 0.031)]
    room = min(1.0, min(m.style.reach(5 * a) for a in range(72)))
    for i, (x, y, z, r) in enumerate(fruit):
        # Smaller where the corners leave less room, and so a little higher.
        x, y, z, r = x * room, y * room, z + (1 - room) * 0.05, r * room
        # Round, with a hollow where the stalk is.
        around = [math.pi * k / 12 for k in range(13)]
        profile = [[r * math.sin(a), -r * 0.9 * math.cos(a) * (1 - 0.22 * (a / math.pi) ** 6)] for a in around]
        m.add(
            {"lathe": {"profile": profile}, "rotate": [18 * (i % 3) - 14, 23 * (i % 2), 0], "at": [x, y, z],
             "slot": "throw", "segments": 16},
            {"cylinder": {"a": [x, y, z + r * 0.62], "b": [x + 0.004, y, z + r * 1.0], "radius": 0.0015},
             "slot": "frame", "segments": 6},
        )


def jug(m: Maker) -> None:
    keys = [(0.046, 0.005), (0.054, 0.022), (0.078, 0.078), (0.070, 0.132), (0.046, 0.188), (0.052, 0.226)]
    rings = _vessel(m, keys, 0.0042, (0.082, 0.112), rim=0.0018)
    _handle(m, rings, 0.092, 0.200, 0.050, 0.0066)
    # It pours to the left: a lip that hangs over the rim.
    top = rings[-1]
    x = -top.r * m.style.reach(180, top.mid)
    lip = [[0.020, -0.012], [0.020, 0.012], [-0.026, 0.0035], [-0.026, -0.0035]]
    m.add(
        {"extrude": {"outline": lip, "height": 0.004}, "rotate": [0, 24, 0], "at": [x, 0, top.z - 0.008], "slot": "frame"},
        {"loft": {"sections": [[-0.034, 0.002, 0.002, 0, 0.012], [-0.016, 0.010, 0.008, 0, 0.004],
                               [0, 0.0125, 0.017, 0, -0.004]], "power": 2}, "at": [x, 0, top.z - 0.004], "slot": "wall"},
    )


def dish(m: Maker) -> None:
    keys = [(0.070, 0.005), (0.078, 0.014), (0.128, 0.030), (0.146, 0.046)]
    wide = (1.18, 0.86) if m.style.shape in ("ball", "box") else (1, 1)
    rings = _vessel(m, keys, 0.005, (0.033, 0.042), wide=wide)
    _lid(m, rings[-1], 0.046, 0.0125, 0.047, wide)
    for side in (0, 180):
        x = rings[-1].r * m.style.reach(side, rings[-1].mid) * wide[0] * (1 if side == 0 else -1)
        way = 1 if side == 0 else -1
        path = [[x - way * 0.004, -0.024, 0.040], [x + way * 0.020, -0.019, 0.044]]
        m.bent([*path, [x + way * 0.020, 0.019, 0.044], [x - way * 0.004, 0.024, 0.040]], 0.0038)


def vase(m: Maker) -> None:
    keys = [(0.040, 0.005), (0.046, 0.020), (0.070, 0.088), (0.060, 0.160), (0.030, 0.226), (0.040, 0.268)]
    rings = _vessel(m, keys, 0.0042, (0.120, 0.152), rim=0.0018, slot="other")
    exact = m.style.line == "pointed"
    if not exact:
        m.hoop(_near(rings, 0.226, False), 0.0012, 0.006, "accent")
        m.hoop(_near(rings, 0.044, False), 0.0012, 0.0024, "frame")
    m.rivets(_near(rings, 0.136, exact), 6 if m.style.shape == "hexagon" else 8, 0.0028, 30)


def jar(m: Maker) -> None:
    keys = [(0.058, 0.005), (0.066, 0.020), (0.088, 0.062), (0.088, 0.126), (0.066, 0.168)]
    rings = _vessel(m, keys, 0.005, (0.036, 0.058))
    exact = m.style.line == "pointed"
    if not exact:
        upper = _near(rings, 0.134, False)
        m.hoop(upper, 0.0018, 0.011, "accent")
        m.hoop(Ring(upper.r, upper.z - 0.007, upper.mid), 0.0012, 0.0022, "frame")
        m.hoop(Ring(upper.r, upper.z + 0.007, upper.mid), 0.0012, 0.0022, "frame")
    _lid(m, rings[-1], 0.044, 0.013, 0.170)
    at = _near(rings, 0.112, exact)
    for way in (1, -1):
        x = way * at.r * m.style.reach(0 if way > 0 else 180, at.mid)
        low = at.z - 0.020
        m.add({"box": {"size": [0.012, 0.030, 0.012]}, "at": [x, 0, at.z], "slot": "frame"})
        m.bent([[x, -0.010, at.z], [x + way * 0.013, -0.015, low], [x + way * 0.013, 0.015, low], [x, 0.010, at.z]], 0.0028)
    # How full it is.
    y = -at.r * m.style.reach(270, at.mid)
    m.add(
        {"box": {"size": [0.020, 0.008, 0.058]}, "at": [0, y - 0.002, 0.095], "slot": "frame"},
        {"box": {"size": [0.011, 0.006, 0.046]}, "at": [0, y - 0.0044, 0.095], "slot": "glass"},
    )


def lamp(m: Maker) -> None:
    keys = [(0.060, 0.005), (0.062, 0.014), (0.038, 0.030), (0.044, 0.062), (0.040, 0.084), (0.018, 0.100)]
    rings = m.style.outline(keys)
    pointed = m.style.line == "pointed"
    m.turned(rings, (lambda i, _k, _z, up: "accent" if up and i % 2 == 0 else "other") if pointed else "other")
    m.hoop(rings[0], 0.0028, 0.006, "frame")
    if not pointed:
        m.hoop(_near(rings, 0.062, False), 0.0026, 0.010, "accent")
    m.add({"cylinder": {"a": [0, 0, 0.094], "b": [0, 0, 0.150], "radius": 0.0062}, "slot": "frame"})
    m.knob([0.0, 0, 0.114], 0.010)
    # What shines, between a cup below and a hood above.
    shine = [(0.022, 0.148), (0.056, 0.172), (0.070, 0.214), (0.056, 0.256), (0.026, 0.276)]
    glow = m.style.outline(shine)
    m.turned(glow, "lamp")
    below = m.style.outline([(0.014, 0.139), (0.030, 0.142), (0.040, 0.158)])
    m.turned(below, "frame")
    top = m.style.outline([(0.068, 0.247), (0.066, 0.258), (0.040, 0.282), (0.012, 0.296)])
    if pointed:
        top = [Ring(r.r, r.z, not r.mid) for r in top]
    m.turned(top, (lambda i, _k, _z, up: "accent" if up and i % 2 else "wall") if pointed else "wall")
    m.hoop(top[0], 0.0016, 0.004, "frame")
    m.knob([0, 0, 0.295], 0.007)
    # Ribs that carry the hood.
    for i in range(3):
        a = math.radians(90 + 120 * i)
        far = [0.040, 0.079, 0.084, 0.066]
        high = [0.152, 0.182, 0.230, 0.254]
        path = [[r * math.cos(a), r * math.sin(a), z] for r, z in zip(far, high, strict=True)]
        m.bent(path, 0.0024)


def sconce(m: Maker) -> None:
    """The wall is at y = 0 and it stands out to the front."""
    plate = [Ring(0.080, -0.010), Ring(0.080, 0.010), Ring(0.072, 0.016), Ring(0.050, 0.018)]
    m.turned(plate, "wall", wide=(0.86, 1.3), lie=True)
    # Round its edge.
    trim = [Ring(0.086, -0.010), Ring(0.086, 0.004), Ring(0.080, 0.007)]
    m.turned(trim, "frame", wide=(0.86, 1.3), lie=True)
    for z in (-0.074, 0.074):
        m.add({"cylinder": {"a": [0, -0.012, z], "b": [0, -0.021, z], "radius": 0.005}, "slot": "frame"})
    m.bent([[0, -0.012, -0.045], [0, -0.070, -0.066], [0, -0.092, -0.046]], 0.0065)
    y = -0.092
    glow = m.style.outline([(0.020, -0.034), (0.042, -0.016), (0.050, 0.018), (0.042, 0.050), (0.022, 0.066)])
    m.turned(glow, "lamp", (0, y, 0))
    m.turned(m.style.outline([(0.012, -0.051), (0.0275, -0.0425), (0.0355, -0.0225)]), "frame", (0, y, 0))
    hood = m.style.outline([(0.052, 0.043), (0.050, 0.052), (0.030, 0.071), (0.010, 0.080)])
    m.turned(hood, "accent", (0, y, 0))
    m.hoop(hood[0], 0.0016, 0.0036, "frame", (0, y, 0))
    m.bent([[0, -0.012, 0.050], [0, -0.055, 0.066], [0, y, 0.066]], 0.0042)


def leaves(m: Maker) -> None:
    """Thin plates that hold writing, one on the other and none quite straight."""
    turns = (0, 5, -4, 9, -2, -13)
    each = 0.0112
    for k, turn in enumerate(turns):
        z = k * each
        r = 0.098 - 0.003 * (k % 2)
        wide = (1.16, 0.84)
        body = [Ring(r - 0.003, z), Ring(r, z + 0.0022), Ring(r, z + 0.0068), Ring(r - 0.003, z + 0.0092)]
        off = (0.004 * math.sin(k * 2.1), 0.004 * math.cos(k * 1.7), 0)
        m.turned(body, "other" if k % 3 == 1 else "wall", off, wide, turn)
        edge = [Ring(r + 0.0004, z + 0.0034), Ring(r + 0.0012, z + 0.0040), Ring(r + 0.0012, z + 0.0052)]
        m.turned([*edge, Ring(r + 0.0004, z + 0.0058)], "accent" if k % 2 else "frame", off, wide, turn)
    # On the last one is a pane, with a seal beside it and lines under the glass.
    z = (len(turns) - 1) * each + 0.0092
    s, c = math.sin(math.radians(turns[-1])), math.cos(math.radians(turns[-1]))
    pane = [Ring(0.076, z - 0.002), Ring(0.076, z + 0.0008), Ring(0.074, z + 0.0014)]
    m.turned(pane, "glass", (0, 0, 0), (1.16, 0.84), turns[-1])
    for i in range(5):
        y, long = 0.024 - 0.012 * i, (0.070, 0.082, 0.056, 0.078, 0.036)[i]
        x = -0.041 + long / 2
        m.add({"box": {"size": [long, 0.0026, 0.0012]}, "rotate": [0, 0, turns[-1]],
               "at": [c * x - s * y, s * x + c * y, z + 0.0016], "slot": "accent" if i == 0 else "frame"})


def casket(m: Maker) -> None:
    wide = (1.25, 0.88)
    keys = [(0.074, 0.014), (0.082, 0.022), (0.090, 0.046), (0.088, 0.070)]
    rings = _vessel(m, keys, 0.006, (0.040, 0.052), rim=0, foot=False, wide=wide)
    m.hoop(rings[-1], 0.0018, 0.0056, "frame", (0, 0, 0), wide)
    keys = [(0.090, 0.072), (0.090, 0.084), (0.070, 0.106), (0.034, 0.114)]
    lid = m.style.outline(keys)
    if m.style.line == "pointed":
        lid = [Ring(r.r, r.z, r.mid != rings[-1].mid) for r in lid]
        m.turned(lid, lambda i, _k, _z, up: "accent" if up and i % 2 else "wall", (0, 0, 0), wide)
    else:
        m.turned(lid, "wall", (0, 0, 0), wide)
        m.hoop(_near(lid, 0.106, False), 0.0012, 0.003, "accent", (0, 0, 0), wide)
        m.hoop(_near(lid, 0.082, False), 0.0012, 0.0022, "frame", (0, 0, 0), wide)
    y = -rings[-1].r * m.style.reach(270, rings[-1].mid) * wide[1]
    m.add(
        {"box": {"size": [0.030, 0.010, 0.034]}, "at": [0, y - 0.002, 0.071], "slot": "frame"},
        {"box": {"size": [0.020, 0.006, 0.010]}, "at": [0, y - 0.0075, 0.078], "slot": "accent"},
        {"cylinder": {"a": [0, y - 0.004, 0.063], "b": [0, y - 0.0105, 0.063], "radius": 0.0045}, "slot": "frame"},
    )
    top = lid[-1].z
    m.bent([[-0.030, 0, top - 0.002], [-0.024, 0, top + 0.016], [0.024, 0, top + 0.016], [0.030, 0, top - 0.002]], 0.0036)
    for a in (45, 135, 225, 315):
        r = 0.074 * min(m.style.reach(a), 1.05) * 0.82
        x, y = r * math.cos(math.radians(a)) * wide[0], r * math.sin(math.radians(a)) * wide[1]
        m.add({"cylinder": {"a": [x, y, 0], "b": [x, y, 0.020], "radius": 0.0075, "radius_b": 0.0105}, "slot": "frame"})


def tool(m: Maker) -> None:
    """A fine cutter, lying in its rest and pointing to the front."""
    z = 0.030
    parts: list[tuple[list[Key], str]] = [
        ([(0.0088, -0.108), (0.0112, -0.100), (0.0118, -0.060), (0.0098, -0.020), (0.0112, 0.010)], "wall"),
        ([(0.0092, 0.008), (0.0106, 0.012), (0.0106, 0.030), (0.0086, 0.034)], "frame"),
        ([(0.0072, 0.032), (0.0084, 0.038), (0.0070, 0.060), (0.0040, 0.070)], "other"),
    ]
    for keys, slot in parts:
        m.turned(m.style.outline(keys), slot, (0, 0, z), lie=True)
    m.add(
        {"cylinder": {"a": [0, -0.068, z], "b": [0, -0.082, z], "radius": 0.0034}, "slot": "frame"},
        {"cylinder": {"a": [0, -0.082, z], "b": [0, -0.106, z], "radius": 0.0030, "radius_b": 0.0004}, "slot": "frame"},
        {"cylinder": {"a": [0, 0.106, z], "b": [0, 0.114, z], "radius": 0.0070}, "slot": "accent"},
        {"torus": {"centre": [0, 0.121, z], "radius": 0.0075, "thickness": 0.0032, "axis": "x"}, "slot": "frame"},
    )
    for y in (-0.014, -0.018, -0.022, -0.026):
        m.add({"torus": {"centre": [0, y, z], "radius": 0.0104, "thickness": 0.0016, "axis": "y"}, "slot": "accent"})
    m.add({"box": {"size": [0.005, 0.016, 0.004]}, "at": [0, 0.052, z + 0.0118], "slot": "accent"})
    # The rest: a plate with two forks.
    plate = [Ring(0.050, 0), Ring(0.052, 0.003), Ring(0.052, 0.007), Ring(0.047, 0.011)]
    m.turned(plate, "other", (0, 0.010, 0), (0.62, 1.5))
    m.hoop(Ring(0.052, 0.005), 0.001, 0.0022, "frame", (0, 0.010, 0), (0.62, 1.5))
    for y in (-0.030, 0.062):
        for way in (1, -1):
            m.bent([[way * 0.005, y, 0.008], [way * 0.0135, y, 0.020], [way * 0.0135, y, 0.036]], 0.0026)
        m.add({"box": {"size": [0.028, 0.006, 0.010]}, "at": [0, y, 0.0135], "slot": "frame"})


def lens(m: Maker) -> None:
    """An eye on an arm, to look at small things with."""
    base = m.style.outline([(0.056, 0.004), (0.058, 0.012), (0.046, 0.026), (0.022, 0.036)])
    pointed = m.style.line == "pointed"
    m.turned(base, (lambda i, _k, _z, up: "accent" if up and i % 2 else "other") if pointed else "other")
    m.hoop(base[0], 0.0024, 0.0052, "frame")
    if not pointed:
        m.hoop(_near(base, 0.018, False), 0.0012, 0.003, "accent")
    foot, elbow, head = (0.0, 0.012, 0.048), (0.0, 0.066, 0.130), (0.0, 0.006, 0.206)
    m.add({"cylinder": {"a": [0, 0.012, 0.028], "b": [0, 0.012, 0.050], "radius": 0.009}, "slot": "frame"})
    for a, b in ((foot, elbow), (elbow, head)):
        for x in (-0.0095, 0.0095):
            m.add({"cylinder": {"a": [x, a[1], a[2]], "b": [x, b[1], b[2]], "radius": 0.0036}, "slot": "frame"})
        p, q = ([a[k] + (b[k] - a[k]) * t for k in range(3)] for t in (0.2, 0.8))
        m.add({"cylinder": {"a": p, "b": q, "radius": 0.0056}, "slot": "wall"})
    for x, y, z in (foot, elbow, head):
        m.add(
            {"cylinder": {"a": [-0.016, y, z], "b": [0.016, y, z], "radius": 0.0105}, "slot": "frame"},
            {"cylinder": {"a": [-0.019, y, z], "b": [0.019, y, z], "radius": 0.0062}, "slot": "accent"},
        )
    # The eye looks to the front and a little down.
    at = (0.0, -0.006, 0.222)
    m.add({"cylinder": {"a": [0, 0.006, 0.206], "b": [0, 0.0, 0.222], "radius": 0.008}, "slot": "frame"})
    tube = m.style.outline([(0.016, -0.034), (0.021, -0.028), (0.026, 0.002), (0.034, 0.036), (0.036, 0.052)])
    lying = Maker(m.style)
    wall = [Ring(r.r - 0.0035, r.z, r.mid) for r in reversed(tube) if r.z > 0.030]
    lying.turned([*tube, *wall], "wall", at, lie=True)
    y = at[1]
    mid = tube[-1].mid
    lying.turned([Ring(0.031, 0.036, mid), Ring(0.033, 0.040, mid), Ring(0.022, 0.046, mid)], "glass", at, lie=True)
    for far, r, slot in ((0.050, 0.0375, "frame"), (0.012, 0.0295, "accent"), (-0.026, 0.0225, "frame")):
        ring = _near(tube, far, pointed)
        r = ring.r + 0.0014 if not pointed else r
        band = [Ring(r - 0.003, ring.z - 0.004, ring.mid), Ring(r, ring.z - 0.003, ring.mid)]
        band += [Ring(r, ring.z + 0.003, ring.mid), Ring(r - 0.003, ring.z + 0.004, ring.mid)]
        if far > 0.04:
            band = [Ring(r, ring.z - 0.004, ring.mid), Ring(r, ring.z + 0.001, ring.mid),
                    Ring(r - 0.007, ring.z + 0.001, ring.mid), Ring(r - 0.007, ring.z - 0.004, ring.mid)]
            lying.sleeve(band, slot, at)
        else:
            lying.turned(band, slot, at, lie=True)
    lying.add({"cylinder": {"a": [0.022, y, at[2]], "b": [0.042, y, at[2]], "radius": 0.007}, "slot": "frame"},
              {"cylinder": {"a": [0.040, y, at[2]], "b": [0.047, y, at[2]], "radius": 0.0098}, "slot": "accent"})
    m.pieces += tilted(lying.pieces, 16, (at[1], at[2]))


def tilted(pieces: list[Piece], degrees: float, at: tuple[float, float]) -> list[Piece]:
    """Pieces nodding to the front about a line through y, z = `at`."""
    s, c = math.sin(math.radians(degrees)), math.cos(math.radians(degrees))

    def nod(p: tuple[float, float, float]) -> tuple[float, float, float]:
        y, z = p[1] - at[0], p[2] - at[1]
        return (p[0], c * y - s * z + at[0], s * y + c * z + at[1])

    return [(([nod(p) for p in shell[0]], shell[1]), slot, bevel, bone) for shell, slot, bevel, bone in pieces]


def machine(m: Maker) -> None:
    """Something that hums on a bench: a housing, a panel to read and to set, and pipes."""
    keys = [(0.092, 0.012), (0.098, 0.024), (0.096, 0.120), (0.076, 0.168), (0.040, 0.188)]
    wide = (1.12, 0.96)
    rings = m.style.outline(keys)
    pointed = m.style.line == "pointed"
    m.turned(rings, (lambda i, _k, _z, up: "accent" if up and i % 2 else "wall") if pointed else "wall", wide=wide)
    if not pointed:
        for z, slot, high in ((0.034, "accent", 0.008), (0.042, "frame", 0.0022), (0.118, "frame", 0.004)):
            m.hoop(_near(rings, z, False), 0.0014, high, slot, (0, 0, 0), wide)
    foot = [Ring(0.092, 0), Ring(0.104, 0.003), Ring(0.104, 0.012), Ring(0.096, 0.017)]
    m.turned(foot, "frame", wide=wide)
    # The panel stands out in front, whatever the housing is like.
    y = -0.098 * m.style.reach(270) * wide[1]
    front = Maker(m.style)
    front.add(
        {"extrude": {"outline": [[-0.062, 0], [0.062, 0], [0.062, 0.088], [0.050, 0.100], [-0.050, 0.100], [-0.062, 0.088]],
                     "height": 0.050, "bevel": 0.002}, "rotate": [90, 0, 0], "at": [0, y + 0.036, 0.036], "slot": "other"},
        {"extrude": {"outline": [[-0.055, 0], [0.055, 0], [0.055, 0.080], [0.046, 0.088], [-0.046, 0.088], [-0.055, 0.080]],
                     "height": 0.004, "bevel": 0.001}, "rotate": [90, 0, 0], "at": [0, y - 0.0125, 0.042], "slot": "frame"},
    )
    face = y - 0.0165
    front.dial([-0.022, face, 0.098], 0.024, -38)
    front.dial([0.030, face, 0.106], 0.015, 62)
    for i, x in enumerate((-0.036, -0.012, 0.012)):
        front.add(
            {"cylinder": {"a": [x, face + 0.002, 0.056], "b": [x, face - 0.011, 0.056], "radius": 0.0078, "radius_b": 0.0066},
             "slot": "accent" if i == 1 else "wall"},
            {"box": {"size": [0.0016, 0.002, 0.007]}, "at": [x, face - 0.011, 0.0595], "slot": "frame"},
        )
    for z in (0.052, 0.062, 0.072):
        front.add({"cylinder": {"a": [0.038, face + 0.003, z], "b": [0.038, face - 0.003, z], "radius": 0.0034},
                   "slot": "lamp" if z == 0.062 else "glass"})
    for x in (-0.050, 0.050):
        for z in (0.047, 0.122):
            front.add({"sphere": {"centre": [x, face, z], "radius": 0.0026}, "slot": "other", "segments": 8})
    m.pieces += front.pieces
    # Pipes from its side over its back, and a grille of fins.
    for i, z in enumerate((0.074, 0.104)):
        r = _near(rings, z, pointed)
        x = r.r * m.style.reach(0, r.mid) * wide[0]
        far, top = x + 0.026 - 0.010 * i, 0.206 - 0.022 * i
        m.bent([[x - 0.012, 0.010, r.z], [far, 0.012, r.z], [far, 0.020, top - 0.03], [far - 0.028, 0.026, top], [0.020, 0.030, top],
                [0.012, 0.030, 0.165]], 0.0058 - 0.001 * i)
        m.add({"cylinder": {"a": [x - 0.004, 0.010, r.z], "b": [x + 0.007, 0.0105, r.z], "radius": 0.0105}, "slot": "frame", "segments": 6})
    r = _near(rings, 0.080, pointed)
    x = -r.r * m.style.reach(180, r.mid) * wide[0]
    for i in range(7):
        m.add({"box": {"size": [0.020, 0.052, 0.0032]}, "at": [x + 0.004, 0.004, 0.058 + 0.0085 * i], "slot": "frame"})


THINGS: dict[str, Callable[[Maker], None]] = {
    f.__name__: f for f in (cup, bowl, jug, dish, vase, jar, lamp, sconce, leaves, casket, tool, lens, machine)
}


def homeware(thing: str, shape: str, line: str) -> list[Piece]:
    """The closed pieces of a thing in a style, each with its slot."""
    if thing not in THINGS:
        raise ValueError(f"no thing '{thing}': there are {sorted(THINGS)}")
    maker = Maker(Style(shape, line))
    THINGS[thing](maker)
    return maker.pieces
