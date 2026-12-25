"""Furniture, cut from one people's few habits of form (generator `prop.furnishing`).

The larger brother of assetkit/homeware.py: the same styles (`shape` by `line`), and a third
habit, how things are borne (`bearing`): on a `frame` with legs, as one `block` down to the floor,
or `hung` (then there is only what hangs; the ropes are the game's). A game stretches each piece to
the room it has, so everything is made at a middling size: see SIZES (half the width, half the
depth, the height). The top is level, reaches to the edges and lies exactly at that height, so
that things can be put down on it.

Metres, Z up, front -Y, feet on z = 0. Slots: `body` (what it is made of), `other` (drawers,
doors, panels), `accent` (inlays), `frame` (metal), `cloth` (a mattress), `throw`, `soil`.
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
}
# Where a rope takes hold of what hangs, in shares of half its width and depth. The game's ropes
# have to come down in the same places.
ROPES = {
    "box": ((-0.8, -0.8), (0.8, -0.8), (0.8, 0.8), (-0.8, 0.8)),
    "ball": ((-0.58, -0.58), (0.58, -0.58), (0.58, 0.58), (-0.58, 0.58)),
    "wedge": ((-0.6, -0.55), (0.6, -0.55), (0.0, 0.75)),
}
# These stand on their own foot, whoever makes them.
ALWAYS_BLOCK = ("locker", "chest", "planter")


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


THINGS: dict[str, Callable[[Joiner, str], None]] = {
    f.__name__: f for f in (table, bench, seat, bed, locker, chest, planter)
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
