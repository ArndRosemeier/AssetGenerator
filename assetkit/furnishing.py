"""Furniture, cut from one people's few habits of form (generator `prop.furnishing`).

The larger brother of assetkit/homeware.py: the same styles (`shape` by `line`), and a third
habit, how things are borne (`bearing`): on a `frame` with legs, as one `block` down to the floor,
or `hung` (then there is only what hangs; the ropes are the game's). A game stretches each piece to
the room it has, so everything is made at a middling size: see SIZES (half the width, half the
depth, the height). The top is level, reaches to the edges and lies exactly at that height, so
that things can be put down on it.

Metres, Z up, front -Y, feet on z = 0. Slots: `body` (what it is made of), `other` (drawers,
doors, panels), `accent` (inlays), `frame` (metal), `cloth` (a mattress), `throw`, `soil`, `wall` (a second body), `water`, and `lamp` (what shines, if
anybody tends it).
"""

from __future__ import annotations

import math
from collections.abc import Callable

from assetkit.assembly import Piece
from assetkit.homeware import LINES, SHAPES, Maker, Ring, Style

BEARINGS = ("frame", "block", "hung")
SIZES = {
    "table": (0.80, 0.80, 0.75),
    "bench": (0.75, 0.38, 0.95),
    "seat": (0.55, 0.45, 0.45),
    "bed": (0.50, 0.95, 0.50),
    "locker": (0.45, 0.25, 1.90),
    "chest": (0.50, 0.45, 1.00),
    "planter": (0.42, 0.42, 0.55),
    "stove": (0.75, 0.38, 0.95),
    "stall": (1.00, 0.55, 2.10),
    "shrine": (0.50, 0.35, 1.60),
    "machine": (0.90, 0.60, 1.80),
    "shelf": (0.85, 0.24, 1.75),
    "basin": (0.60, 0.60, 0.70),
    "instrument": (0.65, 0.65, 1.50),
    "perch": (0.75, 0.15, 0.95),
    "leaner": (0.70, 0.20, 1.45),
    "holdfast": (0.24, 0.24, 1.20),
}
# Where a rope takes hold of what hangs, in shares of half its width and depth. The game's ropes
# have to come down in the same places.
ROPES = {
    "box": ((-0.8, -0.8), (0.8, -0.8), (0.8, 0.8), (-0.8, 0.8)),
    "ball": ((-0.58, -0.58), (0.58, -0.58), (0.58, 0.58), (-0.58, 0.58)),
    "wedge": ((-0.6, -0.55), (0.6, -0.55), (0.0, 0.75)),
}
# These stand on their own foot, whoever makes them.
ALWAYS_BLOCK = (
    "locker", "chest", "planter", "stove", "stall", "shrine", "machine", "shelf", "basin", "instrument",
    "perch", "leaner", "holdfast",
)
# How much of half its width is flat enough in front for doors and panels.
FLAT = {"box": 0.80, "hexagon": 0.50, "ball": 0.46, "tube": 0.46, "wedge": 0.72}


class _Large(Style):
    """The same plan with more corners where it is round, and with its sides 1 from the middle."""

    def _plan(self) -> list[tuple[float, float]]:
        if self.line != "pointed" and self.shape == "ball":
            return [(math.cos(math.tau * i / 64), math.sin(math.tau * i / 64)) for i in range(64)]
        if self.line != "pointed" and self.shape == "tube":
            pipes, each = 28, 4
            out = []
            for i in range(pipes * each):
                r = 0.965 + 0.035 * math.sin(math.pi * (i % each) / each)
                a = math.tau * i / (pipes * each)
                out.append((r * math.cos(a), r * math.sin(a)))
            return out
        far = {"box": 1.0 / (1.22 * math.sqrt(0.5)), "hexagon": 1.0 / (1.06 * math.sqrt(0.75))}.get(self.shape, 1.0)
        return [(x * far, y * far) for x, y in super()._plan()]


class Joiner(Maker):
    """Makes one piece of furniture, `hx` by `hy` from its middle and `high`."""

    def __init__(self, style: Style, size: tuple[float, float, float]) -> None:
        super().__init__(style)
        self.hx, self.hy, self.high = size
        self.wide = (1.0, self.hy / self.hx)

    def edge(self, degrees: float, share: float) -> tuple[float, float]:
        """A place `share` of the way from the middle to the edge."""
        r = self.style.reach(degrees) * self.hx * share
        a = math.radians(degrees)
        return r * math.cos(a) * self.wide[0], r * math.sin(a) * self.wide[1]

    def corners(self) -> list[float]:
        if self.style.shape == "wedge":
            return [90, 210, 330]
        if self.style.shape == "hexagon":
            return [0, 60, 120, 180, 240, 300]
        return [45, 135, 225, 315]

    def slab(self, top: float, thick: float, slot: str = "body", inlay: bool = True) -> None:
        """A board with its upper side at `top`, its edge in the manner of the style."""
        r, low = self.hx, top - thick
        line = self.style.line
        if line == "curved":
            nose = [(0.045, 0), (0.018, 0.10), (0.004, 0.28), (0, 0.5), (0.003, 0.74), (0.012, 0.92), (0.024, 1)]
        elif line == "stepped":
            nose = [(0.09, 0), (0.09, 0.3), (0.045, 0.32), (0.045, 0.62), (0.0, 0.64), (0.0, 0.97), (0.004, 1)]
        elif line == "pointed":
            nose = [(0.075, 0), (0.0, 0.66), (0.0, 0.76), (0.014, 1)]
        else:
            nose = [(0.006, 0), (0.0, 0.1), (0.0, 0.9), (0.006, 1)]
        rings = [Ring(r - d, low + thick * h) for d, h in nose]
        self.turned(rings, slot, (0, 0, 0), self.wide)
        # A strip let into the edge.
        at = 0.8 if line == "stepped" else 0.71 if line == "pointed" else 0.5
        self.hoop(Ring(r, low + thick * at), 0.0022, min(0.012, thick * 0.2), "accent", (0, 0, 0), self.wide)
        if inlay:
            # And one into the top, all the way round.
            for share, broad in ((0.90, 0.010), (0.872, 0.0035)):
                self.flat(r * share, broad, top)

    def flat(self, r: float, broad: float, top: float, slot: str = "accent") -> None:
        """A ribbon lying in a level top, a hair proud of it."""
        section = [(r - broad, top - 0.004), (r, top - 0.004), (r, top + 0.0007), (r - broad, top + 0.0007)]
        plan = self.style.plan
        n, m = len(plan), len(section)
        verts = [(x * a * self.wide[0], y * a * self.wide[1], h) for x, y in plan for a, h in section]
        faces = [
            (i * m + k, (i + 1) % n * m + k, (i + 1) % n * m + (k + 1) % m, i * m + (k + 1) % m)
            for i in range(n)
            for k in range(m)
        ]
        self.shell((verts, faces), [slot] * len(faces))

    def leg(self, x: float, y: float, top: float, r: float) -> None:
        """One leg, turned as a small thing of the same style, in a shoe and under a collar."""
        line = self.style.line
        if line == "curved":
            keys = [(0.62, 0.03), (0.70, 0.2), (1.05, 0.62), (1.0, 0.8), (0.72, 0.93), (0.8, 1)]
        elif line == "stepped":
            keys = [(0.7, 0.03), (0.7, 0.45), (0.85, 0.47), (0.85, 0.75), (1.05, 0.77), (1.05, 1)]
        elif line == "pointed":
            keys = [(0.5, 0.03), (1.05, 0.55), (0.75, 0.86), (1.05, 1)]
        else:
            keys = [(0.72, 0.03), (0.95, 1)]
        small = Maker(Style(self.style.shape, line))
        plain = [Ring(a * r, z * top) for a, z in keys]
        if line == "pointed":
            plain = [Ring(q.r, q.z, i % 2 == 1) for i, q in enumerate(plain)]
        small.turned(plain, "body", (x, y, 0))
        a = keys[0][0] * r
        small.turned([Ring(a + 0.006, 0), Ring(a + 0.008, 0.004), Ring(a + 0.004, 0.05), Ring(a - 0.002, 0.054)],
                     "frame", (x, y, 0))
        b = keys[-1][0] * r
        small.turned([Ring(b + 0.004, top - 0.035), Ring(b + 0.007, top - 0.03), Ring(b + 0.007, top - 0.008),
                      Ring(b + 0.003, top - 0.004)], "frame", (x, y, 0))
        self.pieces += small.pieces

    def add(self, *nodes: dict) -> None:
        """As in homeware, but a box may ask for its edges to be taken off."""
        for node in nodes:
            box = node.get("box")
            if box and "bevel" in box:
                turn = node.get("rotate", [0, 0, 0])[2]
                self.board(box["size"], node["at"], box["bevel"], node["slot"], turn)
            else:
                super().add(node)

    def board(self, size: list[float], at: list[float], cut: float, slot: str, turn: float = 0) -> None:
        """A box with all its edges cut off."""
        x, y, z = (v / 2 for v in size)
        cut = min(cut, x * 0.45, y * 0.45, z * 0.45)
        rings = [(cut, -z), (0.0, -z + cut), (0.0, z - cut), (cut, z)]
        s, c = math.sin(math.radians(turn)), math.cos(math.radians(turn))
        verts = []
        for d, h in rings:
            a, b, e = x - d, y - d, cut
            for u, v in ((a, -b + e), (a, b - e), (a - e, b), (-a + e, b), (-a, b - e), (-a, -b + e), (-a + e, -b), (a - e, -b)):
                verts.append((c * u - s * v + at[0], s * u + c * v + at[1], h + at[2]))
        faces: list[tuple[int, ...]] = [tuple(range(7, -1, -1)), tuple(range(24, 32))]
        faces += [(k * 8 + i, k * 8 + (i + 1) % 8, (k + 1) * 8 + (i + 1) % 8, (k + 1) * 8 + i) for k in range(3) for i in range(8)]
        self.shell((verts, faces), [slot] * len(faces))

    def rail(self, a: tuple[float, float], b: tuple[float, float], z: float, high: float, deep: float, slot: str = "body") -> None:
        """A board on edge between two places."""
        far = math.dist(a, b)
        turn = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        self.add({"box": {"size": [far, deep, high], "bevel": min(high, deep) * 0.12}, "rotate": [0, 0, turn],
                  "at": [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z], "slot": slot})

    def body(self, low: float, top: float, inset: float) -> float:
        """A closed body with its foot drawn in, and a joint of shadow under what lies on it."""
        r = self.hx - inset
        line = self.style.line
        high = top - low
        if line == "curved":
            keys = [(-0.02, 0), (0, 0.06), (0.004, 0.5), (0, 0.94), (-0.02, 1)]
        elif line == "stepped":
            keys = [(0.03, 0), (0.03, 0.08), (0.014, 0.085), (0.014, 0.16), (0, 0.165), (0, 1)]
        elif line == "pointed":
            keys = [(-0.03, 0), (0.0, 0.16), (0.0, 0.84), (-0.03, 1)]
        else:
            keys = [(-0.004, 0), (0, 0.01), (0, 0.99), (-0.004, 1)]
        self.turned([Ring(r + d, low + high * h) for d, h in keys], "body", (0, 0, 0), self.wide)
        self.turned([Ring(r - 0.05, 0), Ring(r - 0.05, low + 0.01)], "frame", (0, 0, 0), self.wide)
        self.turned([Ring(r - 0.04, top - 0.01), Ring(r - 0.04, top + 0.03)], "frame", (0, 0, 0), self.wide)
        return r

    def front(self, inset: float) -> float:
        """How far in front the face of a body is that is drawn in so much."""
        return (self.hx - inset) * self.wide[1] * self.style.reach(270)

    def fronts(self, wide: float, low: float, top: float, rows: int, many: int, proud: float, face: float) -> None:
        """Drawers in a case that stands out in front, whatever the body is like."""
        y = -face
        gap = 0.012
        self.add({"box": {"size": [wide * 2, 0.10, top - low], "bevel": 0.004}, "at": [0, y + 0.05 - proud, (low + top) / 2],
                  "slot": "frame"})
        w, h = (wide * 2 - gap) / many - gap, (top - low - gap) / rows - gap
        for i in range(many):
            for k in range(rows):
                x = -wide + gap + w / 2 + i * (w + gap)
                z = low + gap + h / 2 + k * (h + gap)
                front = y - proud
                self.add({"box": {"size": [w, 0.022, h], "bevel": 0.004}, "at": [x, front - 0.004, z], "slot": "other"})
                self.pull(x, front - 0.015, z + h * 0.22, min(w * 0.36, 0.12))

    def pull(self, x: float, y: float, z: float, long: float) -> None:
        """What one takes a drawer by."""
        if self.style.line in ("curved", "stepped"):
            path = [[x - long / 2, y + 0.004, z], [x - long / 2, y - 0.024, z], [x + long / 2, y - 0.024, z], [x + long / 2, y + 0.004, z]]
            if self.style.line == "curved":
                path[1][0] += long * 0.12
                path[2][0] -= long * 0.12
            self.bent(path, 0.0052)
            for s in (-1, 1):
                self.add({"cylinder": {"a": [x + s * long / 2, y + 0.003, z], "b": [x + s * long / 2, y - 0.004, z], "radius": 0.010},
                          "slot": "frame"})
        else:
            small = Maker(Style(self.style.shape, self.style.line))
            small.turned([Ring(0.008, -0.004), Ring(0.008, 0.012), Ring(0.018, 0.018), Ring(0.018, 0.026), Ring(0.012, 0.030)],
                         "frame", (x, y, z), lie=True)
            self.pieces += small.pieces

    def eyes(self, z: float) -> None:
        """Where the ropes take hold: see ROPES."""
        for u, v in ROPES.get(self.style.shape, ROPES["ball"]):
            x, y = u * self.hx, v * self.hy
            self.add({"cylinder": {"a": [x, y, z - 0.004], "b": [x, y, z + 0.006], "radius": 0.030}, "slot": "frame"},
                     {"cylinder": {"a": [x, y, z + 0.004], "b": [x, y, z + 0.022], "radius": 0.021, "radius_b": 0.017}, "slot": "accent"})


def _legs(m: Joiner, share: float, top: float, r: float, low: float | None, apron: float) -> None:
    """Legs under a board, the rails that hold them and pins that keep the board off them."""
    feet = [m.edge(a, share) for a in m.corners()]
    for x, y in feet:
        m.leg(x, y, top - 0.018, r)
        m.add({"cylinder": {"a": [x, y, top - 0.03], "b": [x, y, top + 0.006], "radius": r * 0.42}, "slot": "accent"})
    for a, b in zip(feet, [*feet[1:], feet[0]], strict=True):
        m.rail(a, b, top - 0.022 - apron / 2, apron, 0.022)
        if low is not None:
            m.rail(a, b, low, 0.034, 0.020)


def table(m: Joiner, bearing: str) -> None:
    thick = 0.046 if m.style.line != "stepped" else 0.07
    m.slab(m.high, thick)
    under = m.high - thick
    if bearing == "frame":
        _legs(m, 0.74, under, 0.040, None, 0.075)
        # What holds the feet runs through the middle, out of the way of whoever sits there.
        ends = [m.edge(a, 0.74) for a in m.corners()]
        for x, y in ends:
            m.add({"cylinder": {"a": [x, y, 0.13], "b": [0, 0, 0.17], "radius": 0.013}, "slot": "frame"})
        m.turned(m.style.outline([(0.05, 0.135), (0.075, 0.15), (0.075, 0.19), (0.04, 0.21)]), "body")
        m.knob([0, 0, 0.208], 0.018)
    elif bearing == "block":
        r = m.hx
        keys = [(r * 0.62, 0.03), (r * 0.60, 0.07), (r * 0.36, 0.16), (r * 0.30, 0.38), (r * 0.38, 0.58), (r * 0.66, under - 0.012)]
        rings = m.style.outline(keys)
        m.turned(rings, "body", (0, 0, 0), m.wide)
        m.turned([Ring(r * 0.60, 0), Ring(r * 0.60, 0.034)], "frame", (0, 0, 0), m.wide)
        m.turned([Ring(r * 0.60, under - 0.02), Ring(r * 0.60, under + 0.01)], "frame", (0, 0, 0), m.wide)
        waist = min(rings, key=lambda q: abs(q.z - 0.38))
        m.hoop(waist, 0.007, 0.034, "accent", (0, 0, 0), m.wide)
        for z in (-0.024, 0.024):
            m.hoop(Ring(waist.r, waist.z + z, waist.mid), 0.005, 0.007, "frame", (0, 0, 0), m.wide)
    else:
        _hung(m, under)


def _hung(m: Joiner, under: float) -> None:
    m.eyes(m.high)
    # Two beams carry it from below, and what joins them.
    x, y = m.hx * 0.8, m.hy * 0.8
    if m.style.shape in ("ball", "wedge", "tube", "hexagon"):
        x, y = x * 0.82, y * 0.82
    for s in (-1, 1):
        m.rail((-x, s * y * 0.62), (x, s * y * 0.62), under - 0.02, 0.044, 0.05)
        m.rail((s * x * 0.7, -y * 0.62), (s * x * 0.7, y * 0.62), under - 0.03, 0.026, 0.028, "frame")


def bench(m: Joiner, bearing: str) -> None:
    thick = 0.05 if m.style.line != "stepped" else 0.07
    m.slab(m.high, thick)
    under = m.high - thick
    # How far in front the edge is there, and how broad a case fits below it.
    face = m.hy * m.style.reach(270)
    flat = {"box": 0.80, "hexagon": 0.50, "ball": 0.46, "tube": 0.46, "wedge": 0.72}[m.style.shape] * m.hx
    if bearing == "block":
        m.body(0.09, under - 0.02, 0.05)
        m.fronts(flat, 0.15, under - 0.05, 3, 3 if m.style.shape in ("box", "wedge") else 2, 0.0, m.front(0.05) + (0.024 if m.style.line == "stepped" else 0.010))
    elif bearing == "frame":
        _legs(m, 0.82, under, 0.034, None, 0.06)
        m.fronts(flat * 0.86, under - 0.20, under - 0.012, 1, 2, 0.0, face - 0.08)
        m.add({"box": {"size": [flat * 1.7, m.hy * 0.9, 0.17]}, "at": [0, 0.02, under - 0.105], "slot": "body"})
        # A board below for what is heavy.
        low = 0.24
        inner = _smaller(m, 0.80)
        inner.slab(low, 0.026, inlay=False)
        m.pieces += inner.pieces
    else:
        m.fronts(flat, under - 0.16, under - 0.010, 1, 3, 0.0, face - 0.06)
        m.add({"box": {"size": [flat * 1.96, m.hy * 0.9, 0.14]}, "at": [0, 0.02, under - 0.085], "slot": "body"})
        m.eyes(m.high)


def _smaller(m: Joiner, share: float) -> Joiner:
    return Joiner(m.style, (m.hx * share, m.hy * share, m.high))


def seat(m: Joiner, bearing: str) -> None:
    thick = 0.05 if m.style.line != "stepped" else 0.06
    m.slab(m.high, thick, inlay=False)
    under = m.high - thick
    if bearing == "frame":
        _legs(m, 0.78, under, 0.030, 0.12, 0.05)
    elif bearing == "block":
        r = m.body(0.05, under - 0.02, 0.055)
        for z in (0.14, 0.22, 0.30):
            m.hoop(Ring(r, z), 0.006, 0.014, "accent" if z == 0.22 else "frame", (0, 0, 0), m.wide)
    else:
        _hung(m, under)


def bed(m: Joiner, bearing: str) -> None:
    board = m.high - 0.13
    m.slab(board, 0.05, inlay=False)
    under = board - 0.05
    inner = _smaller(m, 0.94)
    r = inner.hx
    bulge = 0.02 if m.style.line == "curved" else 0.012
    soft = [Ring(r - 0.03, board - 0.005), Ring(r - 0.006, board + 0.02), Ring(r, board + 0.055), Ring(r - 0.004, m.high - 0.035),
            Ring(r - bulge, m.high - 0.010), Ring(r - bulge * 3, m.high)]
    inner.turned(soft, "cloth", (0, 0, 0), m.wide)
    for z in (board + 0.024, m.high - 0.020):
        inner.hoop(Ring(r - 0.004, z), 0.005, 0.010, "throw", (0, 0, 0), m.wide)
    m.pieces += inner.pieces
    # Their head lies in front.
    y = -m.hy * m.style.reach(270)
    broad = {"box": 0.96, "hexagon": 0.56, "ball": 0.5, "tube": 0.5, "wedge": 0.9}[m.style.shape] * m.hx
    m.add({"box": {"size": [broad * 2, 0.035, 0.36], "bevel": 0.012}, "at": [0, y - 0.012, board + 0.12], "slot": "body"},
          {"box": {"size": [broad * 1.8, 0.012, 0.13], "bevel": 0.004}, "at": [0, y + 0.007, board + 0.215], "slot": "other"},
          {"box": {"size": [broad * 2.02, 0.045, 0.016], "bevel": 0.004}, "at": [0, y - 0.012, board + 0.305], "slot": "accent"})
    if bearing == "frame":
        _legs(m, 0.84, under, 0.034, None, 0.06)
    elif bearing == "block":
        m.body(0.05, under - 0.02, 0.05)
        _side_drawers(m, 0.09, under - 0.035)
    else:
        _hung(m, under)


def _side_drawers(m: Joiner, low: float, top: float) -> None:
    """Drawers under a bed, on both long sides."""
    x = m.hx * m.style.reach(0) - 0.045
    broad = {"box": 0.62 if m.style.line == "curved" else 0.80, "hexagon": 0.0, "ball": 0.42, "tube": 0.42, "wedge": 0.0}[m.style.shape] * m.hy
    if not broad:
        return
    for s in (-1, 1):
        m.add({"box": {"size": [0.09, broad * 2, top - low], "bevel": 0.004}, "at": [s * (x - 0.045), 0, (low + top) / 2], "slot": "frame"})
        for k in (-1, 1):
            m.add({"box": {"size": [0.022, broad - 0.018, top - low - 0.024], "bevel": 0.004},
                   "at": [s * (x + 0.004), k * broad / 2, (low + top) / 2], "slot": "other"},
                  {"box": {"size": [0.016, 0.12, 0.014], "bevel": 0.003}, "at": [s * (x + 0.020), k * broad / 2, top - 0.05], "slot": "frame"})


def locker(m: Joiner, _bearing: str) -> None:
    m.slab(m.high, 0.045, inlay=False)
    m.body(0.10, m.high - 0.065, 0.035)
    face = m.front(0.035) + (0.020 if m.style.line == "stepped" else 0.004)
    flat = {"box": 0.84, "hexagon": 0.50, "ball": 0.5, "tube": 0.5, "wedge": 0.8}[m.style.shape] * m.hx
    low, top = 0.16, m.high - 0.12
    m.add({"box": {"size": [flat * 2, 0.10, top - low], "bevel": 0.004}, "at": [0, -face + 0.05, (low + top) / 2], "slot": "frame"})
    w = flat - 0.014
    for s in (-1, 1):
        x, y = s * (w / 2 + 0.004), -face - 0.006
        m.add({"box": {"size": [w - 0.004, 0.026, top - low - 0.024], "bevel": 0.005}, "at": [x, y, (low + top) / 2], "slot": "other"},
              {"box": {"size": [w * 0.74, 0.010, 0.62], "bevel": 0.003}, "at": [x, y - 0.012, low + 0.42], "slot": "body"})
        # Air for what is kept there.
        for k in range(7):
            m.add({"box": {"size": [w * 0.6, 0.012, 0.010]}, "rotate": [24, 0, 0], "at": [x, y - 0.014, top - 0.12 - 0.030 * k], "slot": "frame"})
        m.bent([[s * 0.030, y - 0.008, 0.95], [s * 0.030, y - 0.045, 0.97], [s * 0.030, y - 0.045, 1.13], [s * 0.030, y - 0.008, 1.15]], 0.0065)
        for z in (low + 0.15, (low + top) / 2 + 0.1, top - 0.05):
            hinge = s * (flat - 0.006)
            m.add({"cylinder": {"a": [hinge, y - 0.012, z - 0.035], "b": [hinge, y - 0.012, z + 0.035], "radius": 0.009}, "slot": "frame"})
    m.add({"box": {"size": [0.16, 0.010, 0.05], "bevel": 0.002}, "at": [-w / 2, -face - 0.022, 1.36], "slot": "accent"})


def chest(m: Joiner, _bearing: str) -> None:
    split = m.high * 0.74
    r = m.hx - 0.02
    m.turned([Ring(r - 0.004, 0.06), Ring(r, 0.066), Ring(r, split - 0.006), Ring(r - 0.005, split)], "body", (0, 0, 0), m.wide)
    m.turned([Ring(r - 0.03, split - 0.01), Ring(r - 0.03, split + 0.02)], "frame", (0, 0, 0), m.wide)
    m.turned([Ring(r - 0.005, split + 0.008), Ring(r, split + 0.014), Ring(r, m.high - 0.03)], "body", (0, 0, 0), m.wide)
    m.slab(m.high, 0.036)
    # Runners, bands and corners of metal.
    m.turned([Ring(r - 0.05, 0), Ring(r - 0.05, 0.07)], "frame", (0, 0, 0), m.wide)
    for z in (0.12, split - 0.05, split + 0.055):
        m.hoop(Ring(r, z), 0.006, 0.030, "frame", (0, 0, 0), m.wide)
    m.hoop(Ring(r, split * 0.52), 0.004, 0.075, "accent", (0, 0, 0), m.wide)
    for a in m.corners():
        for z in (0.12, split * 0.52, split - 0.05, split + 0.055):
            x, y = m.edge(a, (r + 0.004) / m.hx)
            m.add({"sphere": {"centre": [x, y, z], "radius": 0.013}, "slot": "frame", "segments": 10})
    face = -m.hy * m.style.reach(270) * r / m.hx
    for x in (-0.14, 0.14):
        m.add({"box": {"size": [0.060, 0.030, 0.17], "bevel": 0.004}, "at": [x, face - 0.004, split], "slot": "frame"},
              {"box": {"size": [0.036, 0.016, 0.070], "bevel": 0.003}, "at": [x, face - 0.022, split + 0.03], "slot": "accent"},
              {"cylinder": {"a": [x - 0.022, face - 0.022, split - 0.035], "b": [x + 0.022, face - 0.022, split - 0.035], "radius": 0.008},
               "slot": "frame"})
    m.add({"box": {"size": [0.17, 0.014, 0.12], "bevel": 0.002}, "at": [0, face - 0.003, split * 0.52], "slot": "other"})
    for s in (-1, 1):
        x = s * m.hx * m.style.reach(0 if s > 0 else 180) * r / m.hx
        z = split * 0.78
        m.bent([[x - s * 0.004, -0.10, z], [x + s * 0.034, -0.09, z], [x + s * 0.034, 0.09, z], [x - s * 0.004, 0.10, z]], 0.010)


def planter(m: Joiner, _bearing: str) -> None:
    r, top = m.hx, m.high
    keys = [(r * 0.62, 0.03), (r * 0.70, 0.08), (r * 0.90, top * 0.45), (r * 0.97, top - 0.10), (r * 0.94, top - 0.02), (r * 0.98, top)]
    rings = m.style.outline(keys)
    rim = rings[-1]
    inner = [Ring(rim.r - 0.045, top, rim.mid), Ring(rim.r - 0.055, top - 0.05, rim.mid)]
    m.turned(rings + inner, lambda _i, k, _z, _up: "soil" if k == len(rings) + 1 else "body", (0, 0, 0), m.wide)
    m.turned([Ring(r * 0.60, 0), Ring(r * 0.60, 0.036)], "frame", (0, 0, 0), m.wide)
    exact = m.style.line == "pointed"
    band = min(rings, key=lambda q: abs(q.z - (top - 0.10)))
    m.hoop(band, 0.007, 0.030, "accent", (0, 0, 0), m.wide)
    if not exact:
        for z in (-0.024, 0.024):
            near = min(rings, key=lambda q: abs(q.z - (band.z + z)))
            m.hoop(Ring(min(near.r, band.r), band.z + z, band.mid), 0.005, 0.006, "frame", (0, 0, 0), m.wide)
    # A gauge that says when it is thirsty.
    y = -band.r * m.style.reach(270, band.mid) * m.wide[1]
    m.dial([0, y - 0.010, band.z], 0.030, 25)


def stove(m: Joiner, _bearing: str) -> None:
    """A range: plates that glow, an oven with a window, and what was put on to cook."""
    under = m.high - 0.045
    m.turned([Ring(m.hx - 0.004, under), Ring(m.hx, under + 0.005), Ring(m.hx, m.high - 0.005), Ring(m.hx - 0.004, m.high)],
             "frame", (0, 0, 0), m.wide)
    m.body(0.09, under - 0.012, 0.05)
    face = m.front(0.05) + (0.024 if m.style.line == "stepped" else 0.010)
    flat = FLAT[m.style.shape] * m.hx
    low, top = 0.14, under - 0.04
    m.add({"box": {"size": [flat * 2, 0.10, top - low], "bevel": 0.004}, "at": [0, 0.05 - face, (low + top) / 2], "slot": "frame"})
    # The oven door, with the fire behind its window.
    door, high = flat * 1.18, top - low - 0.17
    x, z = -flat + door / 2 + 0.02, low + 0.02 + high / 2
    m.add({"box": {"size": [door, 0.026, high], "bevel": 0.005}, "at": [x, -face - 0.004, z], "slot": "other"},
          {"box": {"size": [door * 0.7, 0.012, high * 0.46], "bevel": 0.004}, "at": [x, -face - 0.015, z - high * 0.06], "slot": "frame"},
          {"box": {"size": [door * 0.62, 0.010, high * 0.36], "bevel": 0.003}, "at": [x, -face - 0.0195, z - high * 0.06], "slot": "lamp"})
    m.pull(x, -face - 0.016, z + high * 0.38, door * 0.6)
    # Beside it what is kept warm.
    wide = flat * 2 - door - 0.05
    for k in range(3):
        each = high / 3
        at = low + 0.02 + each * (k + 0.5)
        m.add({"box": {"size": [wide, 0.026, each - 0.012], "bevel": 0.004}, "at": [flat - wide / 2 - 0.015, -face - 0.004, at], "slot": "other"})
        m.pull(flat - wide / 2 - 0.015, -face - 0.016, at + each * 0.14, wide * 0.5)
    # Knobs above, one for each plate.
    for i in range(4):
        a = -flat * 0.72 + flat * 0.40 * i
        z = top - 0.065
        m.add({"cylinder": {"a": [a, -face + 0.004, z], "b": [a, -face - 0.024, z], "radius": 0.020, "radius_b": 0.017}, "slot": "accent"},
              {"box": {"size": [0.004, 0.004, 0.018]}, "at": [a, -face - 0.024, z + 0.006], "slot": "other"})
    m.dial([flat * 0.74, -face - 0.003, top - 0.065], 0.030, 40)
    # Plates, and a pot and a pan on two of them.
    spots = [(-0.40, -0.18, 0.085), (0.34, -0.22, 0.070), (-0.30, 0.30, 0.070), (0.36, 0.26, 0.085)]
    if m.style.shape == "wedge":
        spots = [(-0.46, -0.32, 0.080), (0.42, -0.30, 0.080), (0.0, 0.34, 0.080)]
    for x, y, r in spots:
        at = (x * m.hx, y * m.hy)
        m.add({"cylinder": {"a": [*at, m.high - 0.004], "b": [*at, m.high + 0.004], "radius": r + 0.012}, "slot": "other"},
              {"cylinder": {"a": [*at, m.high], "b": [*at, m.high + 0.006], "radius": r}, "slot": "lamp"},
              {"torus": {"centre": [*at, m.high + 0.006], "radius": r * 0.62, "thickness": 0.006, "axis": "z"}, "slot": "frame"},
              {"torus": {"centre": [*at, m.high + 0.006], "radius": r * 0.98, "thickness": 0.006, "axis": "z"}, "slot": "frame"})
    small = Maker(Style(m.style.shape, m.style.line))
    at = (spots[0][0] * m.hx, spots[0][1] * m.hy, m.high + 0.011)
    pot = small.style.outline([(0.074, 0.0), (0.088, 0.02), (0.092, 0.09), (0.088, 0.125)])
    small.turned(pot, "wall", at)
    small.turned(small.style.outline([(0.092, 0.121), (0.094, 0.129), (0.060, 0.146), (0.014, 0.152)]), "accent", at)
    small.knob([at[0], at[1], at[2] + 0.153], 0.011)
    for s in (-1, 1):
        x = 0.088 * small.style.reach(0 if s > 0 else 180)
        small.bent([[at[0] + s * (x - 0.006), at[1] - 0.022, at[2] + 0.088], [at[0] + s * (x + 0.026), at[1] - 0.020, at[2] + 0.092],
                    [at[0] + s * (x + 0.026), at[1] + 0.020, at[2] + 0.092], [at[0] + s * (x - 0.006), at[1] + 0.022, at[2] + 0.088]], 0.0048)
    pan = (spots[-1][0] * m.hx, spots[-1][1] * m.hy, m.high + 0.011)
    rings = [Ring(0.076, 0.0), Ring(0.094, 0.036), Ring(0.089, 0.036), Ring(0.072, 0.007)]
    small.turned(rings, "frame", pan)
    small.turned([Ring(0.070, 0.004), Ring(0.0775, 0.016)], "throw", pan)
    small.add({"cylinder": {"a": [pan[0] - 0.080, pan[1] - 0.02, pan[2] + 0.026], "b": [pan[0] - 0.235, pan[1] - 0.06, pan[2] + 0.044],
                            "radius": 0.0085, "radius_b": 0.011}, "slot": "body"})
    m.pieces += small.pieces


def stall(m: Joiner, _bearing: str) -> None:
    """A counter under a roof of striped cloth. What is sold lies on it: the counter is level at 0.84."""
    counter = Joiner(m.style, (m.hx * 0.9, m.hy * 0.7, 0.84))
    counter.slab(0.84, 0.045)
    r = counter.body(0.07, 0.775, 0.05)
    counter.hoop(Ring(r, 0.42), 0.006, 0.16, "accent", (0, 0, 0), counter.wide)
    for z in (0.325, 0.515):
        counter.hoop(Ring(r, z), 0.008, 0.016, "frame", (0, 0, 0), counter.wide)
    m.pieces += counter.pieces
    eaves, ridge = 1.86, 2.07
    x, y = m.hx * 0.93, m.hy * 0.9
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.leg(sx * x, sy * y, eaves + 0.03, 0.026)
        m.rail((sx * x, -y), (sx * x, y), eaves - 0.02, 0.045, 0.026)
        # What holds the ridge.
        m.add({"cylinder": {"a": [sx * x, 0, eaves - 0.02], "b": [sx * x, 0, ridge - 0.014], "radius": 0.014}, "slot": "frame"})
    for sy in (-1, 1):
        m.rail((-x, sy * y), (x, sy * y), eaves - 0.02, 0.045, 0.026)
    m.add({"cylinder": {"a": [-m.hx, 0, ridge], "b": [m.hx, 0, ridge], "radius": 0.016}, "slot": "frame"})
    many, reach = 9, m.hy * 1.08
    slope = math.atan2(ridge - eaves - 0.03, reach)
    long = math.hypot(ridge - eaves - 0.03, reach)
    each = 2 * m.hx / many
    for i in range(many):
        a = -m.hx + each * (i + 0.5)
        slot = "cloth" if i % 2 else "throw"
        for s in (-1, 1):
            m.add({"box": {"size": [each - 0.001, long, 0.009]}, "rotate": [-s * math.degrees(slope), 0, 0],
                   "at": [a, s * reach / 2, (ridge + eaves + 0.03) / 2 + 0.016], "slot": slot})
            # It hangs over the edge, cut as they cut things.
            z, e, d = eaves + 0.044, each / 2 - 0.0005, 0.13
            cut = {
                "straight": [[-e, -d], [e, -d]],
                "curved": [[-e, -d * 0.6], [-e * 0.8, -d * 0.84], [-e * 0.4, -d], [e * 0.4, -d], [e * 0.8, -d * 0.84], [e, -d * 0.6]],
                "stepped": [[-e, -d * 0.6], [-e * 0.5, -d * 0.6], [-e * 0.5, -d], [e * 0.5, -d], [e * 0.5, -d * 0.6], [e, -d * 0.6]],
                "pointed": [[-e, -d * 0.45], [0, -d], [e, -d * 0.45]],
            }[m.style.line]
            m.add({"extrude": {"outline": [*cut, [e, 0], [-e, 0]], "height": 0.008}, "rotate": [90, 0, 0],
                   "at": [a, s * reach + 0.004, z], "slot": slot})
    # A lamp for the evening, and a board that says what there is.
    small = Maker(Style(m.style.shape, m.style.line))
    small.add({"cylinder": {"a": [0, 0, ridge], "b": [0, 0, 1.72], "radius": 0.004}, "slot": "frame"})
    small.turned(small.style.outline([(0.020, 1.55), (0.056, 1.585), (0.062, 1.63), (0.030, 1.68)]), "lamp")
    small.turned(small.style.outline([(0.070, 1.672), (0.064, 1.69), (0.016, 1.725)]), "frame")
    m.pieces += small.pieces
    m.add({"box": {"size": [m.hx * 0.72, 0.020, 0.15], "bevel": 0.004}, "at": [0, -y - 0.024, eaves - 0.135], "slot": "body"},
          {"box": {"size": [m.hx * 0.64, 0.008, 0.10], "bevel": 0.002}, "at": [0, -y - 0.035, eaves - 0.135], "slot": "accent"})
    for i in range(5):
        a = m.hx * (-0.24 + 0.12 * i)
        m.add({"box": {"size": [0.045 if i % 2 else 0.028, 0.004, 0.045 if i % 3 else 0.07]}, "at": [a, -y - 0.040, eaves - 0.135], "slot": "other"})


def shrine(m: Joiner, _bearing: str) -> None:
    """Shut, and not to be opened: doors on a high foot, a band across them and a seal."""
    foot = Joiner(m.style, (m.hx, m.hy, 0.70))
    foot.slab(0.70, 0.05)
    foot.body(0.10, 0.63, 0.045)
    for z in (0.18, 0.55):
        foot.hoop(Ring(m.hx - 0.045, z), 0.006, 0.020, "accent", (0, 0, 0), m.wide)
    m.pieces += foot.pieces
    upper = Joiner(m.style, (m.hx * 0.78, m.hy * 0.78, 1.36))
    r, low, top = upper.hx - 0.04, 0.70, 1.36
    upper.turned([Ring(r + 0.030, low - 0.01), Ring(r + 0.030, low + 0.03), Ring(r, low + 0.055), Ring(r, top - 0.03)], "wall", (0, 0, 0), m.wide)
    upper.slab(top + 0.02, 0.05, "body", inlay=False)
    # A roof that narrows upward, with a light that somebody keeps.
    keys = [(upper.hx * 0.90, top + 0.015), (upper.hx * 0.70, top + 0.055), (upper.hx * 0.32, top + 0.085), (upper.hx * 0.22, top + 0.10)]
    upper.turned(m.style.outline(keys), "body", (0, 0, 0), m.wide)
    small = Maker(Style(m.style.shape, m.style.line))
    small.turned(small.style.outline([(0.034, 1.455), (0.040, 1.47), (0.022, 1.485)]), "frame")
    small.turned(small.style.outline([(0.020, 1.482), (0.044, 1.51), (0.040, 1.55), (0.014, 1.585)]), "lamp")
    small.turned(small.style.outline([(0.030, 1.570), (0.026, 1.582), (0.006, 1.600)]), "frame")
    face = r * m.wide[1] * m.style.reach(270) + 0.012
    flat = FLAT[m.style.shape] * r
    a, b = low + 0.075, top - 0.05
    m.add({"box": {"size": [flat * 2 + 0.03, 0.09, b - a + 0.02], "bevel": 0.004}, "at": [0, 0.045 - face, (a + b) / 2], "slot": "frame"})
    for s in (-1, 1):
        x = s * (flat / 2 + 0.002)
        m.add({"box": {"size": [flat - 0.008, 0.022, b - a], "bevel": 0.004}, "at": [x, -face - 0.004, (a + b) / 2], "slot": "body"},
              {"box": {"size": [flat * 0.68, 0.010, (b - a) * 0.34], "bevel": 0.003}, "at": [x, -face - 0.014, a + (b - a) * 0.24], "slot": "other"},
              {"box": {"size": [flat * 0.68, 0.010, (b - a) * 0.34], "bevel": 0.003}, "at": [x, -face - 0.014, a + (b - a) * 0.76], "slot": "other"})
        for z in (a + 0.09, b - 0.09):
            hinge = s * (flat + 0.002)
            m.add({"cylinder": {"a": [hinge, -face - 0.012, z - 0.028], "b": [hinge, -face - 0.012, z + 0.028], "radius": 0.008}, "slot": "frame"})
    z = (a + b) / 2
    m.add({"box": {"size": [flat * 2 + 0.05, 0.014, 0.045], "bevel": 0.003}, "at": [0, -face - 0.020, z], "slot": "accent"})
    small.turned([Ring(0.050, 0.0), Ring(0.050, 0.014), Ring(0.043, 0.020), Ring(0.026, 0.020), Ring(0.022, 0.015)], "frame",
                 (0, -face - 0.024, z), lie=True)
    small.turned([Ring(0.019, 0.010), Ring(0.017, 0.022), Ring(0.006, 0.026)], "accent", (0, -face - 0.024, z), lie=True)
    # What was brought: a bowl, and small lights before it.
    y = -m.hy * m.style.reach(270) * 0.88
    for i, x in enumerate((-0.17, -0.12, 0.12, 0.17)):
        small.add({"cylinder": {"a": [x * m.hx * 1.6, y, 0.699], "b": [x * m.hx * 1.6, y, 0.722 + 0.012 * (i % 2)], "radius": 0.014}, "slot": "cloth"},
                  {"sphere": {"centre": [x * m.hx * 1.6, y, 0.730 + 0.012 * (i % 2)], "radius": 0.007}, "slot": "lamp", "segments": 8})
    m.pieces += upper.pieces + small.pieces


def machine(m: Joiner, _bearing: str) -> None:
    """It does something with great patience: a housing with a panel, two vessels, and pipes between."""
    top = 0.96
    house = Joiner(m.style, (m.hx, m.hy, top))
    house.slab(top, 0.05, "wall", inlay=False)
    r = house.body(0.10, top - 0.07, 0.05)
    for z in (0.17, 0.80):
        house.hoop(Ring(r, z), 0.007, 0.022, "frame", (0, 0, 0), m.wide)
    m.pieces += house.pieces
    face = m.front(0.05) + 0.030
    flat = FLAT[m.style.shape] * m.hx
    low, high = 0.24, 0.74
    m.add({"box": {"size": [flat * 2, 0.12, high - low], "bevel": 0.006}, "at": [0, 0.06 - face, (low + high) / 2], "slot": "frame"},
          {"box": {"size": [flat * 1.92, 0.012, high - low - 0.05], "bevel": 0.003}, "at": [0, -face, (low + high) / 2], "slot": "other"})
    y = -face - 0.007
    m.dial([-flat * 0.62, y, high - 0.15], 0.072, -52)
    m.dial([-flat * 0.12, y, high - 0.13], 0.050, 20)
    m.dial([-flat * 0.12, y, high - 0.27], 0.040, 75)
    # A window to look in by.
    x, z = flat * 0.52, high - 0.17
    m.add({"box": {"size": [flat * 0.66, 0.018, 0.21], "bevel": 0.005}, "at": [x, y - 0.002, z], "slot": "frame"},
          {"box": {"size": [flat * 0.58, 0.010, 0.17], "bevel": 0.003}, "at": [x, y - 0.0085, z], "slot": "glass"})
    for k in range(4):
        m.add({"box": {"size": [flat * (0.42 - 0.07 * (k * 7 % 4)), 0.004, 0.012]}, "at": [x - flat * 0.03, y - 0.0135, z + 0.052 - 0.034 * k], "slot": "lamp"})
    for i in range(6):
        a = -flat * 0.80 + flat * 0.17 * i
        m.add({"cylinder": {"a": [a, y + 0.004, low + 0.075], "b": [a, y - 0.014, low + 0.075], "radius": 0.015, "radius_b": 0.013},
               "slot": "accent" if i % 3 == 0 else "wall"},
              {"cylinder": {"a": [a, y + 0.004, low + 0.115], "b": [a, y - 0.004, low + 0.115], "radius": 0.006},
               "slot": "lamp" if i % 2 else "glass"})
    for k in range(5):
        m.add({"box": {"size": [flat * 0.56, 0.012, 0.011]}, "rotate": [24, 0, 0], "at": [x, y - 0.003, low + 0.05 + 0.026 * k], "slot": "frame"})
    # The vessels, a broad one and a slim one with a window of its own.
    fat = Joiner(Style(m.style.shape, m.style.line), (0.30, 0.30, 0.6))
    keys = [(0.24, top - 0.004), (0.30, top + 0.06), (0.30, top + 0.36), (0.22, top + 0.50), (0.09, top + 0.56)]
    rings = m.style.outline(keys)
    at = (-m.hx * 0.36, 0.0, 0.0)
    fat.turned(rings, "wall", at)
    if m.style.line != "pointed":
        for z, slot, h in ((top + 0.10, "frame", 0.024), (top + 0.21, "accent", 0.07), (top + 0.32, "frame", 0.024)):
            near = min(rings, key=lambda q: abs(q.z - z))
            fat.hoop(Ring(near.r, z, near.mid), 0.006, h, slot, at)
    fat.turned([Ring(0.075, top + 0.54), Ring(0.095, top + 0.555), Ring(0.095, top + 0.59), Ring(0.06, top + 0.60)], "frame", at)
    slim = (m.hx * 0.42, 0.02, 0.0)
    fat.turned([Ring(0.15, top - 0.004), Ring(0.15, top + 0.05), Ring(0.13, top + 0.06)], "frame", slim)
    fat.turned([Ring(0.115, top + 0.05), Ring(0.115, top + 0.55)], "glass", slim)
    fat.turned([Ring(0.060, top + 0.052), Ring(0.060, top + 0.40), Ring(0.03, top + 0.43)], "lamp", (slim[0], slim[1] - 0.075, 0))
    fat.turned([Ring(0.13, top + 0.54), Ring(0.15, top + 0.55), Ring(0.15, top + 0.60), Ring(0.09, top + 0.64)], "frame", slim)
    for i in range(4):
        a = math.radians(45 + 90 * i)
        x, y = slim[0] + 0.128 * math.cos(a), slim[1] + 0.128 * math.sin(a)
        fat.add({"cylinder": {"a": [x, y, top + 0.04], "b": [x, y, top + 0.56], "radius": 0.010}, "slot": "frame"})
    m.pieces += fat.pieces
    # From one to the other, and down behind.
    over = 1.72
    m.bent([[at[0], 0, top + 0.58], [at[0], 0, over], [slim[0], 0.02, over], [slim[0], 0.02, top + 0.62]], 0.034)
    m.bent([[at[0] - 0.02, 0.24, top + 0.20], [at[0] - 0.02, m.hy * 0.8, top + 0.20], [at[0] - 0.02, m.hy * 0.8, top - 0.05]], 0.022, "accent")
    m.bent([[slim[0] + 0.10, 0.04, top + 0.12], [m.hx * 0.74, 0.04, top + 0.12], [m.hx * 0.74, 0.04, top - 0.03]], 0.018)
    for x in (at[0], slim[0]):
        m.add({"cylinder": {"a": [x, 0.01, over - 0.10], "b": [x, 0.01, over - 0.06], "radius": 0.050}, "slot": "frame", "segments": 6})
    # A wheel to shut it with.
    x = (at[0] + slim[0]) / 2
    m.add({"cylinder": {"a": [x, 0.01, over], "b": [x, -0.10, over], "radius": 0.011}, "slot": "frame"},
          {"torus": {"centre": [x, -0.10, over], "radius": 0.066, "thickness": 0.018, "axis": "y"}, "slot": "accent"})
    for i in range(3):
        a = math.radians(30 + 60 * i)
        dx, dz = 0.066 * math.cos(a), 0.066 * math.sin(a)
        m.add({"cylinder": {"a": [x - dx, -0.10, over - dz], "b": [x + dx, -0.10, over + dz], "radius": 0.006}, "slot": "accent"})


def shelf(m: Joiner, _bearing: str) -> None:
    """Boards by a wall, with leaves bound and unbound, slabs and rolls."""
    x, y = m.hx, m.hy
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.leg(sx * (x - 0.035), sy * (y - 0.035), m.high - 0.03, 0.028)
        for z in (0.30, 0.95, 1.55):
            m.rail((sx * (x - 0.035), -y + 0.03), (sx * (x - 0.035), y - 0.03), z, 0.030, 0.016, "frame")
    m.add({"box": {"size": [2 * x, 2 * y, 0.036], "bevel": 0.006}, "at": [0, 0, m.high - 0.018], "slot": "body"},
          {"box": {"size": [2 * x - 0.10, 0.014, m.high - 0.22]}, "at": [0, y - 0.022, m.high / 2 + 0.05], "slot": "other"},
          {"box": {"size": [2 * x - 0.12, 0.010, 0.014]}, "at": [0, -y - 0.001, m.high - 0.018], "slot": "accent"})
    boards = [0.12, 0.52, 0.92, 1.32]
    for z in boards:
        m.add({"box": {"size": [2 * x - 0.05, 2 * y - 0.05, 0.026], "bevel": 0.004}, "at": [0, 0, z - 0.013], "slot": "body"})
    # Always the same few numbers, or it would be another shelf every time.
    seed = 7
    slots = ("wall", "other", "accent", "body", "wall", "throw", "cloth")
    for row, z in enumerate(boards):
        along = -x + 0.09
        while along < x - 0.13:
            seed = seed * 73 % 1009
            kind, tall = seed % 11, 0.20 + 0.011 * (seed % 10)
            thick = 0.020 + 0.004 * (seed % 7)
            slot = slots[seed % 7]
            if kind == 0:
                along += 0.10
            elif kind == 1 and along < x - 0.36:
                # A pile that lies.
                for k in range(3):
                    m.add({"box": {"size": [0.21 - 0.02 * k, 0.27 - 0.02 * k, 0.032], "bevel": 0.004}, "rotate": [0, 0, 6 * k - 5],
                           "at": [along + 0.115, -0.01, z + 0.016 + 0.0325 * k], "slot": slots[(seed + k) % 7]})
                along += 0.25
            elif kind == 2 and along < x - 0.30:
                # Rolls.
                for k, (a, h) in enumerate(((0.036, 0.034), (0.106, 0.034), (0.071, 0.094))):
                    m.add({"cylinder": {"a": [along + a, -y + 0.06, z + h], "b": [along + a, y - 0.06, z + h], "radius": 0.033}, "slot": "cloth"},
                          {"cylinder": {"a": [along + a, -y + 0.054, z + h], "b": [along + a, y - 0.10, z + h], "radius": 0.014}, "slot": "accent"})
                along += 0.16
            elif kind == 3 and along < x - 0.26:
                pot = Maker(Style(m.style.shape, m.style.line))
                at = (along + 0.075, -0.02, z)
                pot.turned(pot.style.outline([(0.045, 0.0), (0.066, 0.05), (0.060, 0.12), (0.036, 0.16), (0.042, 0.18)]), "accent", at)
                m.pieces += pot.pieces
                along += 0.16
            else:
                lean = 9 if kind == 4 else 0
                at = [along + thick / 2 + (0.02 if lean else 0), -0.03, z + tall / 2 + (0.0012 if lean else 0)]
                if lean:
                    m.add({"box": {"size": [thick, 0.25, tall]}, "rotate": [0, lean, 0], "at": at, "slot": slot})
                else:
                    m.add({"box": {"size": [thick, 0.25, tall], "bevel": 0.003}, "at": at, "slot": slot})
                    for h in (0.18, 0.80):
                        m.add({"box": {"size": [thick + 0.0024, 0.02, 0.010]}, "at": [at[0], -0.1465, z + tall * h], "slot": "frame"})
                along += thick + (0.055 if lean else 0.004)


def basin(m: Joiner, _bearing: str) -> None:
    """Still water in a broad bowl on a foot."""
    r, top = m.hx, m.high
    keys = [(r * 0.62, 0.03), (r * 0.58, 0.08), (r * 0.30, 0.17), (r * 0.27, 0.32), (r * 0.55, 0.43), (r * 0.88, 0.54), (r * 0.98, top)]
    rings = m.style.outline(keys)
    rim = rings[-1]
    inner = [Ring(rim.r - 0.05, top, rim.mid), Ring(rim.r - 0.07, top - 0.07, rim.mid), Ring(r * 0.40, top - 0.16, rim.mid)]
    m.turned(rings + inner, "wall")
    m.turned([Ring(r * 0.60, 0), Ring(r * 0.60, 0.034)], "frame")
    m.turned([Ring(r * 0.55, top - 0.13, rim.mid), Ring(rim.r - 0.060, top - 0.045, rim.mid)], "water")
    m.hoop(Ring(rim.r - 0.025, top - 0.001, rim.mid), 0.030, 0.016, "frame")
    waist = min(rings, key=lambda q: abs(q.z - 0.25))
    m.hoop(waist, 0.008, 0.050, "accent")
    band = min(rings, key=lambda q: abs(q.z - 0.62)) if m.style.line != "pointed" else rim
    m.hoop(Ring(band.r, band.z - (0.05 if band is rim else 0), band.mid), 0.005, 0.030, "accent")
    # It never stands quite still: a spout, and where what is too much goes.
    y = r * m.style.reach(90) * 0.90
    m.bent([[0, y, top - 0.02], [0, y, top + 0.16], [0, y - 0.05, top + 0.20], [0, y - 0.17, top + 0.18], [0, y - 0.19, top + 0.13]], 0.014)
    m.add({"cylinder": {"a": [0, y, top - 0.02], "b": [0, y, top + 0.02], "radius": 0.028}, "slot": "frame"},
          {"cylinder": {"a": [0, y - 0.19, top + 0.125], "b": [0, y - 0.19, top - 0.05], "radius": 0.005}, "slot": "water"})


def instrument(m: Joiner, _bearing: str) -> None:
    """Rings in rings round a light, to find something out."""
    r = m.hx
    foot = m.style.outline([(r * 0.62, 0.03), (r * 0.60, 0.07), (r * 0.30, 0.14), (r * 0.16, 0.24), (r * 0.12, 0.40), (r * 0.17, 0.46)])
    m.turned(foot, "body")
    m.turned([Ring(r * 0.60, 0), Ring(r * 0.60, 0.034)], "frame")
    m.hoop(min(foot, key=lambda q: abs(q.z - 0.24)), 0.007, 0.030, "accent")
    # A table round it to write on, with marks.
    table = [Ring(r * 0.40, 0.455), Ring(r * 0.52, 0.462), Ring(r * 0.52, 0.485), Ring(r * 0.505, 0.49)]
    m.turned(table, "wall")
    m.flat(r * 0.48, 0.006, 0.49)
    for i in range(24):
        a = math.radians(15 * i)
        far = r * 0.43 * m.style.reach(15 * i)
        m.add({"box": {"size": [0.034 if i % 6 == 0 else 0.018, 0.004, 0.003]}, "rotate": [0, 0, 15 * i],
               "at": [far * math.cos(a), far * math.sin(a), 0.4908], "slot": "frame"})
    # A fork carries the rings.
    c, wide = 1.02, 0.46
    m.add({"cylinder": {"a": [0, 0, 0.48], "b": [0, 0, c - wide - 0.02], "radius": 0.030, "radius_b": 0.022}, "slot": "frame"})
    m.knob([0, 0, c - wide - 0.026], 0.018, "accent")
    m.add({"torus": {"centre": [0, 0, c], "radius": wide, "thickness": 0.026, "axis": "y"}, "slot": "frame", "segments": 56})
    for tilt, turn, far, slot in ((90, 0, wide - 0.028, "accent"), (62, 40, wide - 0.075, "frame"), (24, 100, wide - 0.135, "accent"), (75, 150, wide - 0.205, "frame")):
        m.add({"torus": {"centre": [0, 0, 0], "radius": far, "thickness": 0.017, "axis": "z"}, "rotate": [tilt, 0, turn], "at": [0, 0, c], "slot": slot, "segments": 40})
        # Something runs on it.
        a, t, u = math.radians(turn + 70), math.radians(tilt), math.radians(turn)
        x, y, z = far * math.cos(a), far * math.sin(a) * math.cos(t), far * math.sin(a) * math.sin(t)
        spot = [x * math.cos(u) - y * math.sin(u), x * math.sin(u) + y * math.cos(u), c + z]
        m.add({"sphere": {"centre": spot, "radius": 0.028 if slot == "accent" else 0.021}, "slot": "wall" if slot == "accent" else "accent", "segments": 14})
    m.add({"cylinder": {"a": [0, 0, c - wide], "b": [0, 0, c + wide], "radius": 0.006}, "slot": "frame"},
          {"sphere": {"centre": [0, 0, c], "radius": 0.085}, "slot": "lamp", "segments": 24})
    m.knob([0, 0, c + wide + 0.002], 0.015)
    m.turned([Ring(r * 0.05, c - 0.10), Ring(r * 0.08, c - 0.075), Ring(r * 0.06, c - 0.07)], "frame")


def _bar(m: Joiner, rings: list[Ring], slot: str, y: float, z: float, tilt: float = 0) -> None:
    """Something turned that lies along x, `Ring.z` from the middle."""
    small = Maker(m.style)
    small.turned(rings, slot)
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    for (verts, faces), *rest in small.pieces:
        # Its flat side is up: a box or a hexagon would else lie on an edge.
        laid = [(w, u * s + v * c + y, v * s - u * c + z) for u, v, w in verts]
        m.pieces.append(((laid, faces), *rest))


def perch(m: Joiner, _bearing: str) -> None:
    """A bar for feet that hold on, wound with cloth where they do."""
    x, thick = m.hx, 0.046
    z = m.high - thick * m.style.reach(180)
    line = m.style.line
    foot = 0.62 * x
    for s in (-1, 1):
        # The ends of it, by which one knows whose it is.
        ends = {
            "straight": [(0.92, 0.056), (0.925, 0.060), (0.985, 0.060), (0.99, 0.054)],
            "curved": [(0.90, 0.046), (0.92, 0.060), (0.95, 0.066), (0.98, 0.058), (1.0, 0.030)],
            "stepped": [(0.90, 0.052), (0.93, 0.052), (0.932, 0.060), (0.965, 0.060), (0.967, 0.068), (1.0, 0.068)],
            "pointed": [(0.90, 0.044), (0.93, 0.066), (1.0, 0.014)],
        }[line]
        rings = [Ring(r, s * a * x) for a, r in ends]
        _bar(m, rings if s > 0 else rings[::-1], "accent", 0, z)
        # A post, on a foot that reaches forward and back.
        m.leg(s * foot, 0, z - thick * 0.5, 0.034)
        m.add({"box": {"size": [0.055, 2 * m.hy, 0.036], "bevel": 0.008}, "at": [s * foot, 0, 0.018], "slot": "body"})
        for y in (-1, 1):
            m.add({"box": {"size": [0.062, 0.030, 0.044], "bevel": 0.004}, "at": [s * foot, y * (m.hy - 0.016), 0.022], "slot": "frame"})
            m.add({"cylinder": {"a": [s * foot, y * m.hy * 0.72, 0.03], "b": [s * foot, y * 0.012, 0.25], "radius": 0.010}, "slot": "frame"})
        m.add({"box": {"size": [0.080, 0.080, 0.030], "bevel": 0.006}, "at": [s * foot, 0, z - thick - 0.012], "slot": "frame"})
    _bar(m, [Ring(thick - 0.006, -0.92 * x), Ring(thick - 0.006, 0.92 * x)], "body", 0, z)
    # Wound round it, turn by turn, in two places.
    each = 0.026
    for s in (-1, 1):
        many = 11
        rows = [(s * x * 0.34 + (i - (many - 1) / 2) * each) for i in range(many)]
        for slot, some in (("throw", rows[:1]), ("cloth", rows[1:-1]), ("throw", rows[-1:])):
            wound = [Ring(thick - 0.005, some[0] - each * 0.48)]
            for a in some:
                wound += [Ring(thick, a - each * 0.2), Ring(thick, a + each * 0.2), Ring(thick - 0.005, a + each * 0.48)]
            _bar(m, wound, slot, 0, z)
    # A lower bar to step up by, and a shallow dish for what one has with one.
    m.rail((-foot, 0), (foot, 0), m.high * 0.36, 0.040, 0.026)
    dish = Maker(Style(m.style.shape, line))
    top = m.high * 0.36 + 0.020
    dish.turned([Ring(0.030, top - 0.004), Ring(0.030, top + 0.014), Ring(0.085, top + 0.022), Ring(0.115, top + 0.042),
                 Ring(0.108, top + 0.042), Ring(0.080, top + 0.030)], "other")
    m.pieces += dish.pieces


def leaner(m: Joiner, _bearing: str) -> None:
    """A padded back without a seat, for whoever rests on their feet."""
    x, lean = m.hx, 9.0
    c, s = math.cos(math.radians(lean)), math.sin(math.radians(lean))
    low, top = 0.40, m.high - 0.07

    def at(along: float, up: float, out: float) -> list[float]:
        """A place on the board: `up` along it from its foot, `out` toward whoever leans on it."""
        return [along, -0.075 + up * s - out * c, low + up * c + out * s]

    long = (top - low) / c
    tilt = [-lean, 0, 0]
    # The board and what stands round it.
    m.add({"box": {"size": [2 * x - 0.14, 0.024, long]}, "rotate": tilt, "at": at(0, long / 2, 0), "slot": "body"})
    for k in (-1, 1):
        m.add({"box": {"size": [0.060, 0.056, long + 0.02]}, "rotate": tilt, "at": at(k * (x - 0.040), long / 2, 0), "slot": "body"})
        # It stands on a foot before and a strut behind.
        a, b = at(k * (x - 0.040), 0.03, 0), at(k * (x - 0.040), long * 0.72, -0.02)
        m.add({"box": {"size": [0.058, 2 * m.hy, 0.036], "bevel": 0.008}, "at": [k * (x - 0.040), 0, 0.018], "slot": "body"},
              {"cylinder": {"a": [a[0], a[1], 0.02], "b": a, "radius": 0.022}, "slot": "frame"},
              {"cylinder": {"a": [b[0], m.hy - 0.035, 0.02], "b": b, "radius": 0.014}, "slot": "frame"})
        for y in (-1, 1):
            m.add({"box": {"size": [0.066, 0.034, 0.044], "bevel": 0.004}, "at": [k * (x - 0.040), y * (m.hy - 0.018), 0.022], "slot": "frame"})
    m.rail((-x + 0.04, m.hy - 0.035), (x - 0.04, m.hy - 0.035), 0.05, 0.034, 0.020, "frame")
    # Upright rolls side by side, held by a band, and a thicker one across for the neck.
    inner, many = 2 * x - 0.17, 9
    each = inner / many
    for i in range(many):
        a = -inner / 2 + each * (i + 0.5)
        m.add({"cylinder": {"a": at(a, 0.03, 0.0), "b": at(a, long - 0.13, 0.0), "radius": each * 0.52}, "slot": "cloth", "segments": 20},
              {"sphere": {"centre": at(a, 0.03, 0.0), "radius": each * 0.519}, "slot": "cloth", "segments": 20})
    for up in (0.24, 0.52):
        m.add({"box": {"size": [inner + 0.03, 0.016, 0.034]}, "rotate": tilt, "at": at(0, up, each * 0.52), "slot": "accent"})
    m.add({"cylinder": {"a": at(-inner / 2, long - 0.13, 0.040), "b": at(inner / 2, long - 0.13, 0.040), "radius": 0.078}, "slot": "throw", "segments": 28})
    for k in (-1, 1):
        m.add({"cylinder": {"a": at(k * (inner / 2 - 0.004), long - 0.13, 0.040), "b": at(k * (inner / 2 + 0.010), long - 0.13, 0.040),
                            "radius": 0.050}, "slot": "accent"})
    # A rail along the top, to lay an arm or whatever it is over.
    y, z = at(0, long, 0)[1:]
    r = 0.044
    rings = {
        "straight": [Ring(r, -x), Ring(r, x)],
        "curved": [Ring(r * 0.5, -x), Ring(r * 0.9, -x + 0.02), Ring(r, -x + 0.05), Ring(r, x - 0.05), Ring(r * 0.9, x - 0.02), Ring(r * 0.5, x)],
        "stepped": [Ring(r * 0.7, -x), Ring(r * 0.7, -x + 0.04), Ring(r, -x + 0.041), Ring(r, x - 0.041), Ring(r * 0.7, x - 0.04), Ring(r * 0.7, x)],
        "pointed": [Ring(r * 0.2, -x), Ring(r, -x + 0.07), Ring(r, x - 0.07), Ring(r * 0.2, x)],
    }[m.style.line]
    _bar(m, rings, "body", y, z + 0.022)
    for k in (-1, 1):
        a = k * (x - 0.13)
        _bar(m, [Ring(r + 0.004, a - 0.012), Ring(r + 0.004, a + 0.012)], "accent", y, z + 0.022)


def holdfast(m: Joiner, _bearing: str) -> None:
    """A post with rings and loops to take hold of, for whoever would drift off."""
    r = m.hx
    foot = m.style.outline([(r * 0.96, 0.03), (r * 0.92, 0.07), (r * 0.45, 0.13), (r * 0.22, 0.22)])
    m.turned(foot, "body")
    m.turned([Ring(r * 0.94, 0), Ring(r * 0.94, 0.034)], "frame")
    m.turned([Ring(r * 0.19, 0.20), Ring(r * 0.16, 0.60), Ring(r * 0.16, m.high - 0.12)], "body")
    m.hoop(foot[-1], 0.008, 0.026, "accent")
    for i, (z, far) in enumerate(((0.46, 0.80), (0.72, 0.90), (0.98, 0.70))):
        big = r * far
        small = Maker(m.style)
        # A ring held by its spokes, wound with cloth between them.
        small.turned([Ring(r * 0.16 + 0.010, z - 0.030), Ring(r * 0.16 + 0.016, z - 0.022), Ring(r * 0.16 + 0.016, z + 0.022),
                      Ring(r * 0.16 + 0.010, z + 0.030)], "frame")
        m.pieces += small.pieces
        # As their people draw a round.
        for u in range(3):
            a = 90 + 120 * u + 60 * (i % 2)
            q = big * (m.style.reach(a) if m.style.shape in ("ball", "hexagon") else 1.0)
            m.add({"cylinder": {"a": [0, 0, z], "b": [q * math.cos(math.radians(a)), q * math.sin(math.radians(a)), z], "radius": 0.009},
                   "slot": "frame"})
        m.add({"torus": {"centre": [0, 0, z], "radius": big, "thickness": 0.026, "axis": "z"}, "slot": "cloth" if i != 1 else "throw", "segments": 40})
        for u in range(3):
            a = math.radians(90 + 120 * u + 60 * (i % 2))
            m.add({"sphere": {"centre": [big * math.cos(a), big * math.sin(a), z], "radius": 0.021}, "slot": "accent", "segments": 12})
    # A light to find it by.
    top = m.high
    m.turned(m.style.outline([(r * 0.20, top - 0.13), (r * 0.30, top - 0.115), (r * 0.26, top - 0.10)]), "frame")
    m.turned(m.style.outline([(r * 0.16, top - 0.105), (r * 0.27, top - 0.075), (r * 0.25, top - 0.040), (r * 0.12, top - 0.018)]), "lamp")
    m.turned(m.style.outline([(r * 0.20, top - 0.028), (r * 0.17, top - 0.012), (r * 0.05, top)]), "frame")


THINGS: dict[str, Callable[[Joiner, str], None]] = {
    f.__name__: f
    for f in (table, bench, seat, bed, locker, chest, planter, stove, stall, shrine, machine, shelf, basin, instrument, perch, leaner, holdfast)
}


def bearings(thing: str) -> tuple[str, ...]:
    """The ways in which it can be borne."""
    return ("block",) if thing in ALWAYS_BLOCK else BEARINGS


def furnishing(thing: str, bearing: str, shape: str, line: str) -> list[Piece]:
    """The closed pieces of one piece of furniture, each with its slot."""
    if thing not in THINGS or bearing not in bearings(thing):
        raise ValueError(f"no {bearing} '{thing}': there are {sorted(THINGS)}, borne by {BEARINGS}")
    if shape not in SHAPES or line not in LINES:
        raise ValueError(f"no style '{shape}' and '{line}'")
    joiner = Joiner(_Large(shape, line), SIZES[thing])
    THINGS[thing](joiner, bearing)
    return joiner.pieces
