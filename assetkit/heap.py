"""Things dropped into a holder until they rest on each other (fruit in a crate, tubers in a basket).

Each thing is a few balls that keep their places to each other. They fall, push each other apart
and come to rest; what rolls over the rim is left out. So nothing stands in anything else, and
nothing hangs in the air. Same seed, same heap.
"""

from __future__ import annotations

import functools
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

Ball = tuple[float, float, float, float]  # x, y, z, radius


@dataclass(frozen=True)
class Hold:
    """What they lie in: a box (`half` two sizes) or a round dish (`half` one radius) with its
    floor at 0. `rim`: how high its walls are. `flare`: how much wider it is at the rim."""

    half: tuple[float, ...]
    rim: float
    flare: float = 0.0
    bowl: bool = False  # a round hollow: `half` is its radius at the rim

    def hollow(self) -> float:
        """The radius of the ball a bowl is cut from."""
        return (self.half[0] ** 2 + self.rim**2) / (2 * self.rim)


@dataclass(frozen=True)
class Rest:
    """Where a thing came to lie: its middle and its axes (rows: where its x, y and z go)."""

    at: tuple[float, float, float]
    turn: tuple[tuple[float, float, float], ...]

    def put(self, p: Sequence[float]) -> tuple[float, float, float]:
        return tuple(self.at[k] + sum(p[j] * self.turn[j][k] for j in range(3)) for k in range(3))


def settle(things: Sequence[Sequence[Ball]], hold: Hold, seed: int, lie: float = 1.0) -> list[Rest | None]:
    """See `_settle`. Kept, because every level of detail of a heap asks for the same one."""
    return _settle(tuple(tuple(tuple(b) for b in t) for t in things), hold, seed, lie)


@functools.lru_cache(maxsize=64)
def _settle(things: tuple, hold: Hold, seed: int, lie: float) -> list[Rest | None]:
    """Drops `things` (each its balls round its own middle) into `hold`. `lie`: how flat they begin
    (1: their x and y level, as somebody lays them; 0: any way). None for one that fell out."""
    import numpy as np

    rng = random.Random(seed)
    most = max(len(t) for t in things)
    n = len(things)
    own = np.zeros((n, most, 3))
    rad = np.zeros((n, most))
    there = np.zeros((n, most), bool)
    for i, t in enumerate(things):
        for k, b in enumerate(t):
            own[i, k], rad[i, k], there[i, k] = b[:3], b[3], True
    weight = np.where(there, rad**3 + 1e-12, 0.0)
    weight /= weight.sum(1, keepdims=True)
    mid = (own * weight[..., None]).sum(1)
    q = np.where(there[..., None], own - mid[:, None], 0.0)
    size = (np.linalg.norm(q, axis=2) + rad).max(1)

    def half_at(z: np.ndarray) -> np.ndarray:
        up = np.clip(z / hold.rim, 0.0, 1.0)
        return 1.0 if hold.flare == 0 else 1.0 + hold.flare * up

    # They begin in layers over the holder.
    wide = float(size.max()) * 1.02
    rx, ry = (hold.half[0], hold.half[-1])
    nx = max(1, int((rx * 2) // (wide * 2)))
    ny = max(1, int((ry * 2) // (wide * 2)))
    pos = np.zeros((n, most, 3))
    turn = np.zeros((n, 3, 3))
    for i in range(n):
        layer, k = divmod(i, nx * ny)
        a, b = k % nx, k // nx
        at = np.array(
            [
                (a + 0.5) / nx * 2 * rx - rx + rng.uniform(-1, 1) * wide * 0.1,
                (b + 0.5) / ny * 2 * ry - ry + rng.uniform(-1, 1) * wide * 0.1,
                hold.rim * 0.5 + wide * (1.0 + 1.3 * layer),
            ]
        )
        yaw = rng.uniform(-math.pi, math.pi) if lie < 0.99 else rng.gauss(0, 0.12) + math.pi * rng.randrange(2)
        tip, roll = (rng.uniform(-math.pi, math.pi) * (1 - lie) for _ in range(2))
        cy, sy, ct, st, cr, sr = (f(v) for v in (yaw, tip, roll) for f in (math.cos, math.sin))
        m = (
            np.array([[cy, sy, 0], [-sy, cy, 0], [0, 0, 1]])
            @ np.array([[1, 0, 0], [0, ct, st], [0, -st, ct]])
            @ np.array([[cr, 0, -sr], [0, 1, 0], [sr, 0, cr]])
        )
        pos[i] = at + q[i] @ m
        turn[i] = m
    flat = there.reshape(-1)
    who = np.repeat(np.arange(n), most)[flat]
    r = rad.reshape(-1)[flat]
    apart = (r[:, None] + r[None]) * (who[:, None] != who[None])
    vel = np.zeros_like(pos)
    dt, steps = 1 / 120, 620
    for step in range(steps):
        vel = vel * 0.965
        vel[..., 2] -= 9.81 * dt
        was = pos.copy()
        pos = pos + vel * dt
        tent = step < steps * 0.62
        for _ in range(7):
            p = pos.reshape(-1, 3)[flat]
            d = p[:, None] - p[None]
            far = np.sqrt((d * d).sum(2)) + 1e-9
            deep = np.clip(apart - far, 0.0, None)
            push = (d / far[..., None] * (deep * 0.5)[..., None]).sum(1)
            count = np.maximum((deep > 0).sum(1), 1)
            p = p + push / np.sqrt(count)[:, None]
            # The walls, and above them a tent at the slope a heap keeps, until it has settled.
            z = p[:, 2]
            over = np.clip(z - hold.rim, 0.0, None)
            limit = half_at(z)
            inward = over * 1.35 if tent else np.where(over > r * 0.3, -1e3, 0.0)
            if len(hold.half) == 1:
                out = np.hypot(p[:, 0], p[:, 1]) + 1e-9
                most_out = np.maximum(hold.half[0] * limit - r - inward, r * 0.2)
                p[:, :2] *= np.minimum(1.0, most_out / out)[:, None]
            else:
                for k in (0, 1):
                    most_out = np.maximum(hold.half[k] * limit - r - inward, r * 0.2)
                    p[:, k] = np.clip(p[:, k], -most_out, most_out)
            if hold.bowl:
                ball = np.array([0.0, 0.0, hold.hollow()])
                away = p - ball
                far = np.linalg.norm(away, axis=1) + 1e-9
                back = np.where(p[:, 2] < hold.rim + r, np.minimum(1.0, (ball[2] - r) / far), 1.0)
                p = ball + away * back[:, None]
            outside = np.zeros(len(p), bool)
            for k in range(len(hold.half)):
                reach = np.abs(p[:, k]) if len(hold.half) > 1 else np.hypot(p[:, 0], p[:, 1])
                outside |= reach > hold.half[k] * (1 + hold.flare) + r
            p[:, 2] = np.where(outside & (not tent), p[:, 2], np.maximum(p[:, 2], r))
            pos.reshape(-1, 3)[flat] = p
            # Each keeps its form: the nearest turn of it to where its balls are now.
            c = (pos * weight[..., None]).sum(1)
            a = np.einsum("nmi,nmj,nm->nij", q, pos - c[:, None], weight)
            a += turn * (size[:, None, None] ** 2 * 1e-4)
            u, _, vt = np.linalg.svd(a)
            sign = np.sign(np.linalg.det(u @ vt))
            u[:, :, 2] *= sign[:, None]
            turn = u @ vt
            pos = c[:, None] + np.einsum("nmi,nij->nmj", q, turn)
        vel = (pos - was) / dt
        fast = np.linalg.norm(vel, axis=2, keepdims=True)
        vel = vel * np.minimum(1.0, 1.6 / np.maximum(fast, 1e-9))
        if step > steps * 0.8:
            vel *= 0.8
    rests: list[Rest | None] = []
    for i in range(n):
        c = (pos[i] * weight[i][:, None]).sum(0) - mid[i] @ turn[i]
        reach = np.hypot(c[0], c[1]) / rx if len(hold.half) == 1 else max(abs(c[0]) / rx, abs(c[1]) / ry)
        gone = reach > 1.05 + hold.flare or pos[i, there[i], 2].min() < 0
        rests.append(None if gone else Rest(tuple(c.tolist()), tuple(tuple(row) for row in turn[i].tolist())))
    return rests


def deepest(things: Sequence[Sequence[Ball]], rests: Sequence[Rest | None]) -> float:
    """How far two of them stand in each other at most, in metres."""
    balls = [[(*r.put(b[:3]), b[3]) for b in t] for t, r in zip(things, rests) if r]
    worst = 0.0
    for i, a in enumerate(balls):
        for b in balls[:i]:
            for x in a:
                for y in b:
                    worst = max(worst, x[3] + y[3] - math.dist(x[:3], y[:3]))
    return worst
