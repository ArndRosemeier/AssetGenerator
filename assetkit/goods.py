"""Goods for a market: fruit, vegetables and roots, each of its own shape, lying in crates, baskets
and bowls as they came to rest (generator `prop.goods`).

A kind is written once as a grown body: rings along a bent line, with lobes, tips and stalks.
No two of a heap are alike. `assetkit/heap.py` lays them. Metres, Z up, the holder's middle at the
origin. Slots: the kind's own (see `KINDS`), `stalk`, and the holder's `wood`, `wicker`, `tin`, `leaf`.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from assetkit.assembly import Piece, build_pieces
from assetkit.heap import Ball, Hold, Rest, settle
from assetkit.shells import Shell

V = tuple[float, float, float]


@dataclass
class Thing:
    """One fruit: closed shells with their slots (one for all faces, or one each), and the balls
    that fill it."""

    shells: list[tuple[Shell, str | tuple[str, ...]]]
    balls: list[Ball]


def _sub(a: V, b: V) -> V:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _unit(a: V) -> V:
    far = math.hypot(*a) or 1.0
    return (a[0] / far, a[1] / far, a[2] / far)


def _cross(a: V, b: V) -> V:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def body(
    line: Sequence[V],
    radii: Sequence[float],
    sides: int,
    shape: Callable[[float, float], float] = lambda a, t: 1.0,
    slot: Callable[[float, float], str] | str = "skin",
) -> tuple[Shell, str | tuple[str, ...]]:
    """A grown body along `line`, closed to a point at both ends: `radii` at its points, times
    `shape(angle, 0..1 along)`. `slot` may say which band a face belongs to."""
    n = len(line)
    verts: list[V] = []
    up: V = (0.13, 0.2, 1.0)
    for i in range(1, n - 1):
        t = _unit(_sub(line[i + 1], line[i - 1]))
        if abs(t[2]) > 0.9:
            up = (1.0, 0.1, 0.0)
        side = _unit(_cross(up, t))
        over = _cross(t, side)
        up = over
        for k in range(sides):
            a = math.tau * k / sides
            r = radii[i] * shape(a, i / (n - 1))
            x, y = r * math.cos(a), r * math.sin(a)
            verts.append(tuple(line[i][j] + side[j] * x + over[j] * y for j in range(3)))
    first, last = len(verts), len(verts) + 1
    verts += [line[0], line[-1]]
    faces: list[list[int]] = []
    slots: list[str] = []
    name = slot if callable(slot) else (lambda a, t, s=slot: s)
    for k in range(sides):
        k1 = (k + 1) % sides
        mid = math.tau * (k + 0.5) / sides
        faces.append([first, k1, k])
        slots.append(name(mid, 0.0))
        for i in range(n - 3):
            a, b = i * sides, (i + 1) * sides
            faces.append([a + k, a + k1, b + k1, b + k])
            slots.append(name(mid, (i + 1.5) / (n - 1)))
        a = (n - 3) * sides
        faces.append([a + k, a + k1, last])
        slots.append(name(mid, 1.0))
    return (verts, faces), (tuple(slots) if callable(slot) else slot)


def _bent(length: float, sag: float, n: int, side: float = 0.0) -> list[V]:
    """A line along X with its middle at the origin, its ends `sag` higher."""
    out = []
    for i in range(n):
        t = i / (n - 1) * 2 - 1
        out.append((t * length / 2, side * (1 - t * t), sag * (t * t - 0.5)))
    return out


def _round(n: int, power: float = 0.5) -> list[float]:
    """Radii of an egg from tip to tip, 0 to 1 to 0."""
    return [max(0.0, 1 - (i / (n - 1) * 2 - 1) ** 2) ** power for i in range(n)]


def _even(n: int, r: float) -> list[V]:
    """Places along X whose rings lie evenly over a ball."""
    return [(-r * math.cos(math.pi * i / (n - 1)), 0.0, 0.0) for i in range(n)]


def _stalk(a: V, b: V, r: float, sides: int = 5) -> tuple[Shell, str]:
    mid = tuple((a[k] + b[k]) / 2 for k in range(3))
    return body([a, tuple(a[k] * 0.9 + b[k] * 0.1 for k in range(3)), mid, tuple(b[k] * 0.97 + a[k] * 0.03 for k in range(3)), b],
                [0, r * 1.3, r * 0.85, r * 1.1, 0], sides, slot="stalk")


def _ball_kind(rng: random.Random, d: float, r: float, kind: str, sides: int, long: float, lump: float, stalk: float) -> Thing:
    r *= rng.uniform(0.86, 1.1)
    n = max(5, round(sides * 0.62 * d) | 1)
    s = max(6, round(sides * d))
    line = [(x * long, 0.0, 0.0) for x, _, _ in _even(n, r)]
    wave = [rng.uniform(0, math.tau) for _ in range(3)]
    radii = [r * math.sin(math.pi * i / (n - 1)) for i in range(n)]

    def shape(a: float, t: float) -> float:
        return 1 + lump * (math.sin(2 * a + wave[0] + 3 * t) + 0.6 * math.sin(3 * a + wave[1] - 5 * t))

    shells = [body(line, radii, s, shape, kind)]
    end = r * long
    if stalk and d > 0.3:
        shells.append(_stalk((end * 0.96, 0, 0), (end + stalk, stalk * 0.3, stalk * 0.2), r * 0.07 + 0.0012))
    balls: list[Ball] = [(0.0, 0.0, 0.0, r)] if long < 1.08 else [(-(end - r), 0.0, 0.0, r * 0.99), (end - r, 0.0, 0.0, r * 0.99)]
    if stalk:
        balls.append((end + stalk * 0.7, stalk * 0.2, stalk * 0.14, stalk * 0.3))
    return Thing(shells, balls)


def breadfruit(rng: random.Random, d: float) -> Thing:
    return _ball_kind(rng, d, 0.072, "breadfruit", 22, 1.12, 0.012, 0.035)


def plum(rng: random.Random, d: float) -> Thing:
    return _ball_kind(rng, d, 0.025, "plum", 14, 1.05, 0.008, 0.012)


def pod(rng: random.Random, d: float) -> Thing:
    """Long, ridged, pointed at both ends."""
    long, r = rng.uniform(0.17, 0.22), rng.uniform(0.016, 0.02)
    n, s = max(6, round(13 * d)), 10 if d > 0.5 else 5
    line = _bent(long, rng.uniform(0.006, 0.022), n, rng.uniform(-0.01, 0.01))
    radii = [r * max(0.0, 1 - abs(i / (n - 1) * 2 - 1) ** 2.6) for i in range(n)]
    ridge = (lambda a, t: 1 + 0.16 * math.cos(5 * a)) if s == 10 else (lambda a, t: 1.0)
    shells = [body(line, radii, s, ridge, lambda a, t: "pod" if t < 0.93 else "stalk")]
    return Thing(shells, _chain(line, [x * 0.97 for x in radii], 5))


def _chain(line: Sequence[V], radii: Sequence[float], count: int) -> list[Ball]:
    """Balls along a body."""
    out = []
    for k in range(count):
        f = (k + 0.5) / count * (len(line) - 1)
        i = min(int(f), len(line) - 2)
        t = f - i
        p = [line[i][j] + (line[i + 1][j] - line[i][j]) * t for j in range(3)]
        out.append((*p, max(0.004, radii[i] + (radii[i + 1] - radii[i]) * t)))
    return out


def banana(rng: random.Random, d: float) -> Thing:
    """A hand of short, fat, orange bananas on their crown."""
    shells, balls = [], []
    many = rng.randint(6, 8)
    for k in range(many):
        row = k % 2
        fan = (k - (many - 1) / 2) * 0.27 + rng.uniform(-0.05, 0.05)
        long, r = rng.uniform(0.105, 0.13), rng.uniform(0.0155, 0.0185)
        n, s = max(6, round(11 * d)), max(5, round(9 * d))
        line, radii = [], []
        for i in range(n):
            t = i / (n - 1)
            bend = 0.9 * t - 0.35
            x = 0.012 + long * t
            z = 0.018 * row + 0.034 * math.sin(math.pi * t) * (1 - 0.3 * row) - 0.012 * bend
            line.append((x * math.cos(fan) - 0.06, x * math.sin(fan), z))
            radii.append(r * (0.0 if i in (0, n - 1) else min(1.0, 0.45 + 2.6 * t, 0.42 + 5.0 * (1 - t))))
        edge = (lambda a, t: 1 + 0.045 * math.cos(5 * a)) if d > 0.5 else (lambda a, t: 1.0)
        shells.append(body(line, radii, s, edge, lambda a, t: "stalk" if t > 0.94 or t < 0.07 else "banana"))
        balls += _chain(line, [x * 0.96 for x in radii], 4)[1:]
    shells.append(body([(-0.078, 0, 0.004), (-0.07, 0, 0.005), (-0.055, 0, 0.007), (-0.036, 0, 0.008), (-0.03, 0, 0.008)],
                       [0, 0.011, 0.013, 0.015, 0], 7, slot="stalk"))
    balls.append((-0.058, 0.0, 0.006, 0.012))
    return Thing(shells, balls)


def gourd(rng: random.Random, d: float) -> Thing:
    """Long and striped, thicker at the blossom's end."""
    long, r = rng.uniform(0.25, 0.32), rng.uniform(0.036, 0.044)
    n, s = max(7, round(14 * d)), 20 if d > 0.5 else 8
    line = _bent(long, rng.uniform(0.0, 0.02), n, rng.uniform(-0.012, 0.012))
    radii = [r * max(0.0, 1 - abs(t * 2 - 1) ** 4) ** 0.5 * (0.74 + 0.26 * math.sin(math.pi * min(1.0, t * 0.9))) for t in (i / (n - 1) for i in range(n))]

    def stripe(a: float, t: float) -> str:
        return "gourd_pale" if int(a / math.tau * s) % 2 else "gourd"

    shells = [body(line, radii, s, lambda a, t: 1 + 0.03 * math.cos(s / 2 * a), stripe)]
    if d > 0.3:
        a, b = line[-1], line[-2]
        out = _unit(_sub(a, b))
        shells.append(_stalk(tuple(a[k] - out[k] * 0.004 for k in range(3)), tuple(a[k] + out[k] * 0.03 + (0.006 if k == 2 else 0) for k in range(3)), 0.006, 6))
    return Thing(shells, [*_chain(line, [x * 0.98 for x in radii], 6), (long / 2 + 0.018, 0.0, 0.0, 0.01)])


def pepper(rng: random.Random, d: float) -> Thing:
    """Four blunt lobes, narrower to the tip, a hooked stalk."""
    long, r = rng.uniform(0.075, 0.1), rng.uniform(0.027, 0.033)
    n, s = max(6, round(10 * d)), 16 if d > 0.5 else 8
    line = _bent(long, 0.004, n, rng.uniform(-0.006, 0.006))
    form = [0, 0.55, 0.78, 0.9, 0.98, 1.0, 1.0, 0.94, 0.7, 0.0]
    radii = [r * form[round(i / (n - 1) * 9)] for i in range(n)]
    twist = rng.uniform(-0.5, 0.5)
    shells = [body(line, radii, s, lambda a, t: 1 + 0.1 * math.cos(4 * a + twist * t), "pepper")]
    if d > 0.3:
        e = long / 2
        shells.append(body([(e - 0.006, 0, 0.002), (e - 0.001, 0, 0.002), (e + 0.007, 0.002, 0.004), (e + 0.016, 0.006, 0.009), (e + 0.021, 0.012, 0.012), (e + 0.022, 0.013, 0.012)],
                           [0, 0.009, 0.0042, 0.0035, 0.0045, 0], 6, slot="pepper_stalk"))
    return Thing(shells, [*_chain(line, radii, 3), (long / 2 + 0.014, 0.006, 0.008, 0.008)])


def tuber(rng: random.Random, d: float) -> Thing:
    """Brown, ringed, with root hairs and the cut stump of its leaves."""
    long, r = rng.uniform(0.1, 0.15), rng.uniform(0.032, 0.042)
    n, s = max(7, round(16 * d)), max(7, round(13 * d))
    line = _bent(long, rng.uniform(0, 0.012), n, rng.uniform(-0.01, 0.01))
    w = [rng.uniform(0, 6) for _ in range(2)]
    radii = [r * max(0.0, 1 - abs(t * 2 - 1) ** 2.8) ** 0.55 * (1.0 - 0.28 * t) * (1 + 0.04 * (i % 2) * (d > 0.5)) for i, t in ((i, i / (n - 1)) for i in range(n))]
    shells = [body(line, radii, s, lambda a, t: 1 + 0.05 * math.sin(2 * a + w[0] + 4 * t) + 0.03 * math.sin(5 * a + w[1]), lambda a, t: "stalk" if t < 0.02 else "tuber")]
    if d > 0.5:
        for _ in range(7):
            t, a = rng.uniform(0.25, 0.95), rng.uniform(0, math.tau)
            i = min(n - 2, max(1, round(t * (n - 1))))
            out = (0.35, math.cos(a), math.sin(a))
            base = tuple(line[i][k] + (radii[i] * 0.9 * out[k] if k else 0.0) for k in range(3))
            far = rng.uniform(0.012, 0.03)
            tip = (base[0] + far * 0.6, base[1] + out[1] * far * 0.5, base[2] + out[2] * far * 0.5)
            shells.append(_stalk(base, tip, 0.0011, 4))
    return Thing(shells, _chain(line, [x * 0.97 for x in radii], 4))


def mushroom(rng: random.Random, d: float) -> Thing:
    """A wavy, pale brown cap on a thick stem."""
    r, tall = rng.uniform(0.027, 0.042), rng.uniform(0.03, 0.045)
    s = max(8, round(18 * d))
    w = [rng.uniform(0, 6) for _ in range(2)]
    prof = [(0.0, 0.0), (0.45, 0.004), (0.8, -0.001), (0.98, -0.008), (1.0, -0.004), (0.9, 0.006), (0.62, 0.0135), (0.3, 0.0165), (0.0, 0.0175)]
    if d < 0.5:
        prof = [prof[i] for i in (0, 2, 4, 6, 8)]
    wave = lambda a, t: 1 + 0.07 * math.sin(3 * a + w[0]) + 0.04 * math.sin(5 * a + w[1])  # noqa: E731
    verts: list[V] = []
    for f, z in prof[1:-1]:
        for k in range(s):
            a = math.tau * k / s
            far = f * r * wave(a, 0)
            verts.append((far * math.cos(a), far * math.sin(a), z + f * f * 0.005 * math.sin(3 * a + w[1])))
    verts += [(0, 0, prof[0][1]), (0, 0, prof[-1][1])]
    rows = len(prof) - 2
    faces, slots = [], []
    for k in range(s):
        k1 = (k + 1) % s
        faces.append([rows * s, k1, k])
        slots.append("gill")
        for i in range(rows - 1):
            faces.append([i * s + k, i * s + k1, (i + 1) * s + k1, (i + 1) * s + k])
            slots.append("gill" if i < rows // 2 - 1 else "mushroom")
        faces.append([(rows - 1) * s + k, (rows - 1) * s + k1, rows * s + 1])
        slots.append("mushroom")
    shells: list = [((verts, faces), tuple(slots))]
    lean = rng.uniform(-0.01, 0.01)
    shells.append(body([(0, 0, 0.006), (0, 0, 0.002), (lean * 0.5, 0, -tall * 0.5), (lean, 0, -tall + 0.003), (lean, 0, -tall)],
                       [0, r * 0.3, r * 0.26, r * 0.36, 0], max(6, round(9 * d)), slot="gill"))
    balls: list[Ball] = [(0, 0, 0.004, 0.012), (lean, 0, -tall + 0.012, 0.012)]
    balls += [(r * 0.72 * math.cos(a), r * 0.72 * math.sin(a), 0.003, 0.009) for a in (0, 1.57, 3.14, 4.71)]
    return Thing(shells, balls)


def greens(rng: random.Random, d: float) -> Thing:
    """Dark leaves in a bunch, tied round the stems."""
    shells: list = []
    many = 13 if d > 0.5 else 7
    for k in range(many):
        a, far = math.tau * k / many + rng.uniform(-0.2, 0.2), rng.uniform(0.35, 1.0)
        cy, cz = math.cos(a) * far, math.sin(a) * far
        long = rng.uniform(0.14, 0.19)
        line = []
        for i in range(6):
            t = i / 5
            open_ = 0.006 + 0.052 * t**1.3
            line.append((-0.03 + long * t, cy * open_, cz * open_ + 0.004 * math.sin(5 * t + k)))
        side = _unit((0.15, -cz - 0.05, cy + 0.12))
        (shell, _, _, _) = leaf(rng, line, rng.uniform(0.045, 0.066), side, 0.4, "greens")
        shells.append((shell, "greens"))
        if d > 0.5:
            shells.append(_stalk((-0.1, cy * 0.011, cz * 0.011), (-0.024, cy * 0.007, cz * 0.007), 0.0028, 5))
    shells.append(body([(-0.052, 0, 0), (-0.0515, 0, 0), (-0.044, 0, 0), (-0.0435, 0, 0)], [0, 0.0135, 0.0135, 0], 9, slot="twine"))
    if d <= 0.5:
        shells.append(_stalk((-0.1, 0, 0), (-0.024, 0, 0), 0.009, 6))
    return Thing(shells, [(-0.08, 0, 0, 0.014), (-0.04, 0, 0, 0.013), (0.0, 0, 0, 0.024), (0.045, 0, 0, 0.034), (0.09, 0, 0, 0.042), (0.13, 0, 0, 0.038)])


KINDS: dict[str, Callable[[random.Random, float], Thing]] = {
    "breadfruit": breadfruit, "plum": plum, "pod": pod, "banana": banana, "gourd": gourd,
    "pepper": pepper, "tuber": tuber, "mushroom": mushroom, "greens": greens,
}  # fmt: skip


def leaf(rng: random.Random, line: Sequence[V], wide: float, across: V, detail: float, slot: str = "leaf") -> Piece:
    """A big leaf laid along `line`: a thin closed skin, folded a little along its rib, wavy."""
    cols = 7 if detail > 0.5 else 3
    n = len(line)
    top, low = [], []
    w = rng.uniform(0, 6)
    for i, p in enumerate(line):
        t = i / (n - 1)
        half = wide / 2 * max(0.05, math.sin(math.pi * min(0.985, 0.14 + 0.86 * t)) ** 0.8)
        b = line[min(i + 1, n - 1)]
        a = line[max(i - 1, 0)]
        up = _unit(_cross(_unit(_sub(b, a)), across))
        for c in range(cols):
            s = c / (cols - 1) * 2 - 1
            lift = 0.006 * abs(s) + 0.005 * math.sin(9 * t + 3 * s + w) * abs(s)
            q = tuple(p[k] + across[k] * s * half + up[k] * lift for k in range(3))
            top.append(q)
            low.append(tuple(q[k] - up[k] * 0.0012 for k in range(3)))
    m = len(top)
    verts = top + low
    faces = []
    for i in range(n - 1):
        for c in range(cols - 1):
            a, b = i * cols + c, (i + 1) * cols + c
            faces.append([a, a + 1, b + 1, b])
            faces.append([m + a, m + b, m + b + 1, m + a + 1])
    ring = [c for c in range(cols)] + [i * cols + cols - 1 for i in range(1, n)]
    ring += [(n - 1) * cols + c for c in range(cols - 2, -1, -1)] + [i * cols for i in range(n - 2, 0, -1)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        faces.append([b, a, m + a, m + b])
    return _outward((verts, faces)), slot, False, None


def _outward(shell: Shell) -> Shell:
    verts, faces = shell
    volume = 0.0
    for f in faces:
        a = verts[f[0]]
        for b, c in zip(f[1:], f[2:]):
            volume += sum(a[k] * _cross(verts[b], verts[c])[k] for k in range(3))
    return shell if volume > 0 else (verts, [f[::-1] for f in faces])


def _crate(size: Sequence[float], rng: random.Random, detail: float) -> tuple[list[Piece], Hold]:
    """Slats nailed to corner posts, none quite straight."""
    x, y, z = size
    thick, gap = 0.009, 0.014
    rows = max(1, round(z / 0.055))
    high = (z - gap * (rows - 1)) / rows
    nodes: list[dict] = []

    def slat(lower: V, upper: V, tip: float) -> None:
        mid = [(a + b) / 2 for a, b in zip(lower, upper)]
        half = [b - a for a, b in zip(lower, upper)]
        long = 0 if half[0] > half[1] else 1
        turn = [0.0, tip, 0.0] if long == 0 else [tip, 0.0, 0.0]
        nodes.append({"box": {"size": half}, "slot": "wood", "rotate": turn, "at": mid, "bevel": True})

    for k in range(rows):
        lo = 0.012 + k * (high + gap)
        for s in (-1, 1):
            a = s * (y / 2 + thick / 2)
            slat((-x / 2 - thick, a - thick / 2, lo), (x / 2 + thick, a + thick / 2, lo + high), rng.uniform(-0.5, 0.5))
            a = s * (x / 2 + thick / 2)
            slat((a - thick / 2, -y / 2, lo), (a + thick / 2, y / 2, lo + high), rng.uniform(-0.5, 0.5))
    many = max(2, round(y / 0.09))
    each = (y - 0.01 * (many - 1)) / many
    for k in range(many):
        lo = -y / 2 + k * (each + 0.01)
        nodes.append({"box": {"lower": [-x / 2, lo, 0.0055], "upper": [x / 2, lo + each, 0.012]}, "slot": "wood", "bevel": False})
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = sx * (x / 2 - 0.0095), sy * (y / 2 - 0.0095)
            nodes.append({"box": {"size": [0.022, 0.022, z + 0.012 + rng.uniform(0, 0.006)]}, "at": [px, py, (z + 0.02) / 2], "slot": "wood", "bevel": True})
            if detail > 0.5:
                for k in range(rows):
                    at = 0.012 + k * (high + gap) + high / 2
                    nodes.append({"sphere": {"centre": [px, sy * (y / 2 + thick), at + 0.012], "radius": 0.0028}, "slot": "nail", "segments": 6})
                    nodes.append({"sphere": {"centre": [px, sy * (y / 2 + thick), at - 0.014], "radius": 0.0028}, "slot": "nail", "segments": 6})
    return build_pieces(nodes, {}, "crate", detail, 0.0015), Hold((x / 2, y / 2), z)


def _basket(size: Sequence[float], rng: random.Random, detail: float) -> tuple[list[Piece], Hold]:
    """Strands woven round stakes, a plaited rim."""
    r, z = size
    flare = 0.22
    pieces: list[Piece] = []
    stakes = 22
    rows = max(4, round(z / 0.0105)) if detail > 0.5 else 4
    thick = z / rows * 0.56
    around = stakes * 2 if detail > 0.5 else 16
    for k in range(rows):
        t = (k + 0.5) / rows
        far = r * (1 + flare * t ** 0.8) + thick
        ring, sides = [], 5 if detail > 0.5 else 4
        for i in range(around):
            a = math.tau * i / around
            out = far + (0.0032 * (1 if (i // 1 + k * 1) % 2 else -1) if detail > 0.5 else 0.0)
            z0 = z * t + 0.0016 * math.sin(a * 2 + 1)
            for s in range(sides):
                b = math.tau * (s + 0.5) / sides
                rr = out + thick * 0.72 * math.cos(b)
                ring.append((rr * math.cos(a), rr * math.sin(a), z0 + thick * (1.08 if detail > 0.5 else 1.3) * math.sin(b)))
        faces = []
        for i in range(around):
            i1 = (i + 1) % around
            for s in range(sides):
                s1 = (s + 1) % sides
                faces.append([i * sides + s, i1 * sides + s, i1 * sides + s1, i * sides + s1])
        pieces.append((_outward((ring, faces)), "wicker", False, None))
    nodes: list[dict] = [{"cylinder": {"a": [0, 0, 0.0], "b": [0, 0, 0.007], "radius": r + 0.004}, "slot": "wicker", "segments": 28 if detail > 0.5 else 12}]
    top = r * (1 + flare) + thick
    nodes.append({"torus": {"centre": [0, 0, z + 0.003], "radius": top, "thickness": 0.0085}, "slot": "wicker", "segments": 36 if detail > 0.5 else 14})
    if detail > 0.5:
        for i in range(44):
            a = math.tau * i / 44
            b = a + 0.1
            nodes.append({"cylinder": {"a": [(top - 0.009) * math.cos(a), (top - 0.009) * math.sin(a), z + 0.011],
                                       "b": [(top + 0.009) * math.cos(b), (top + 0.009) * math.sin(b), z + 0.004], "radius": 0.0032}, "slot": "wicker", "segments": 5})
    return pieces + build_pieces(nodes, {}, "basket", 1.0, 0.0), Hold((r,), z, flare)


def _bowl(size: Sequence[float], rng: random.Random, detail: float) -> tuple[list[Piece], Hold]:
    """Beaten metal with a rolled rim."""
    r, z = size
    hold = Hold((r,), z, bowl=True)
    ball = hold.hollow()
    deep = math.asin(min(1.0, r / ball))
    inner = [(ball * math.sin(deep * f), ball - ball * math.cos(deep * f)) for f in (1.0, 0.85, 0.7, 0.55, 0.38, 0.2)]
    outer = [(x * (1 + 0.003 / ball), y - 0.003) for x, y in inner[::-1]]
    lip = r
    prof = [[0.0, -0.0035], *map(list, outer), [lip + 0.006, z - 0.002], [lip + 0.008, z + 0.002], [lip + 0.004, z + 0.004], *map(list, inner), [0.0, 0.0]]
    nodes = [{"lathe": {"profile": prof}, "slot": "tin", "segments": 40 if detail > 0.5 else 14},
             {"torus": {"centre": [0, 0, -0.003], "radius": r * 0.42, "thickness": 0.0035}, "slot": "tin", "segments": 24 if detail > 0.5 else 10}]
    return build_pieces(nodes, {}, "bowl", 1.0, 0.0), hold


HOLDERS = {"crate": _crate, "basket": _basket, "bowl": _bowl}


def goods(kind: str, holder: str, size: Sequence[float], count: int, seed: int, detail: float = 1.0, lining: bool = False) -> list[Piece]:
    """A filled holder. What does not fit falls out and is left away."""
    if holder == "none" and kind == "sack":
        return [(shell, slot, False, None) for shell, slot in sack(random.Random(seed), detail).shells]
    if kind not in KINDS or holder not in HOLDERS:
        raise ValueError(f"no '{kind}' in a '{holder}': kinds are {sorted(KINDS)}, holders {sorted(HOLDERS)}")
    pieces, hold = HOLDERS[holder](size, random.Random(seed), detail)
    # (The heap is that of the finest level at every detail, so that levels change without a jump.)
    full = [KINDS[kind](random.Random(seed * 1000 + i), 1.0) for i in range(count)]
    drawn = full if detail == 1.0 else [KINDS[kind](random.Random(seed * 1000 + i), detail) for i in range(count)]
    floor = 0.014 if holder == "crate" else 0.008 if holder == "basket" else 0.0005
    if kind == "greens":
        rests: list = _standing(hold, count, random.Random(seed))
    else:
        rests = settle([t.balls for t in full], hold, seed, 0.0 if kind in ("breadfruit", "plum") else 0.9 if kind in ("mushroom", "pepper", "tuber") else 1.0)
    for thing, rest in zip(drawn, rests):
        if rest is None:
            continue
        for (verts, faces), slot in thing.shells:
            put = [rest.put(v) for v in verts]
            pieces.append((([(x, y, z + floor) for x, y, z in put], faces), slot, False, None))
    if lining:
        pieces += _lining(holder, size, random.Random(seed + 5), detail)
    return pieces


def sack(rng: random.Random, d: float) -> Thing:
    """A full sack, its neck tied: it bulges over what is in it, and folds run into the neck."""
    w = [rng.uniform(0, 6) for _ in range(6)]
    form = [(0, 0), (0.001, 0.5), (0.004, 0.86), (0.03, 0.99), (0.08, 1.05), (0.14, 1.06), (0.2, 1.03), (0.26, 1.0), (0.32, 0.95), (0.38, 0.84),
            (0.425, 0.66), (0.455, 0.44), (0.475, 0.24), (0.488, 0.165), (0.5, 0.17), (0.52, 0.25), (0.55, 0.34), (0.565, 0.36), (0.56, 0.2), (0.545, 0)]  # fmt: skip
    line = [(0.05 * max(0.0, z - 0.2), 0.03 * max(0.0, z - 0.25), z) for z, _ in form]
    sides = 44 if d > 0.5 else 14

    def shape(a: float, t: float) -> float:
        z = form[min(len(form) - 1, round(t * (len(form) - 1)))][0]
        full = max(0.0, 1 - abs(z - 0.18) / 0.3)
        lump = 0.05 * math.sin(2 * a + w[0] + 9 * z) + 0.035 * math.sin(3 * a + w[1] - 17 * z) + 0.028 * math.sin(5 * a + w[2] + 26 * z)
        neck = max(0.0, min(1.0, (z - 0.27) / 0.2))
        fold = neck * (0.1 * math.cos(9 * a + w[3]) + 0.06 * math.cos(14 * a + w[4]))
        foot = 0.05 * max(0.0, 1 - z / 0.06) * math.cos(4 * a + w[5])
        return (1 + full * lump + fold + foot) * (1 + 0.16 * math.cos(2 * a) * (1 - neck))

    shells: list = [body(line, [0.2 * r for _, r in form], sides, shape, "burlap")]
    for z in (0.484, 0.493):
        ring = [(0.0145 + 0.037 * math.cos(b), 0.0072 + 0.037 * math.sin(b), z + 0.003 * math.sin(b + z * 300)) for b in (math.tau * k / 16 for k in range(17))]
        shells.append(body([ring[0], *ring[:-1], ring[-1], ring[-1]], [0, *[0.0055] * 17, 0], 6, slot="twine"))
    return Thing(shells, [])


def _standing(hold: Hold, count: int, rng: random.Random) -> list[Rest]:
    """Bunches side by side with their stems down, as somebody puts them: each leans a little."""
    x, y = hold.half[0], hold.half[-1]
    rows = 2
    each = math.ceil(count / rows)
    rests = []
    for i in range(count):
        row, k = divmod(i, each)
        at = ((k + 0.5) / each * 2 - 1, (row + 0.5) / rows * 2 - 1)
        lean = (at[0] * 0.3 + rng.uniform(-0.14, 0.14), at[1] * 0.3 - 0.1 + rng.uniform(-0.1, 0.1))
        up = _unit((lean[0], lean[1], 1.0))
        a = rng.uniform(0, math.tau)
        side = _unit(_cross(up, (math.cos(a), math.sin(a), 0.0)))
        over = _cross(up, side)
        foot = (at[0] * (x - 0.03), at[1] * (y - 0.035), 0.0)
        rests.append(Rest(tuple(foot[j] + up[j] * 0.102 for j in range(3)), (up, side, over)))
    return rests


def _lining(holder: str, size: Sequence[float], rng: random.Random, detail: float) -> list[Piece]:
    """Leaves between the goods and the walls, hanging over the rim."""
    out = []
    x, y, z = size if holder == "crate" else (size[0] * 2.3, size[0] * 2.3, size[1])
    n = 9 if detail > 0.5 else 5
    sides = [((0, -1, 0), (1, 0, 0), y, x), ((0, 1, 0), (-1, 0, 0), y, x), ((1, 0, 0), (0, 1, 0), x, y), ((-1, 0, 0), (0, -1, 0), x, y)]
    for way, across, deep, wide in sides:
        many = max(1, round(wide / 0.2))
        for k in range(many):
            off = ((k + 0.5) / many - 0.5) * wide * 0.86 + rng.uniform(-0.02, 0.02)
            hang, rise = rng.uniform(0.03, 0.075), rng.uniform(0.012, 0.028)
            line = []
            for i in range(n):
                t = i / (n - 1)
                if t < 0.45:
                    far, up = deep / 2 - 0.006, z * 0.45 + (z * 0.55 + rise * 0.6) * (t / 0.45)
                else:
                    a = (t - 0.45) / 0.55
                    far = deep / 2 - 0.006 + 0.055 * math.sin(a * math.pi / 2)
                    up = z + rise * (0.6 + math.sin(a * math.pi) * 0.5) - hang * a * a
                line.append((way[0] * far + across[0] * off, way[1] * far + across[1] * off, up))
            out.append(leaf(rng, line, rng.uniform(0.13, 0.19), across, detail))
    return out
