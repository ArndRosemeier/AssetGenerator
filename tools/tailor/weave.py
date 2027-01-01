"""What cloth, metal and plastic look like close by: threads, stitches, seams, wear. Everything in metres on the rest shape."""

from __future__ import annotations

import numpy as np

from tools.beasts.skin import fbm, step


def line(d, width):
    """1 on a line (distance d from it), 0 a width away."""
    return np.clip(1 - np.abs(d) / width, 0, 1)


def groove(d, width, depth):
    x = np.clip(np.abs(d) / width, 0, 1)
    return -depth * (1 - x * x) ** 2


def seam(d, width=0.0035, depth=0.0011, swell=0.0007):
    """Two edges sewn together: a sharp dip, the cloth swelling on both sides."""
    return groove(d, width * 0.45, depth) + swell * np.exp(-(((np.abs(d) - width * 1.5) / width) ** 2))


def stitches(d, along, pitch=0.0032, width=0.0007, height=0.0005, gap=0.3):
    """A row of thread: short rounded bars at distance d = 0."""
    t = np.mod(along / pitch, 1.0)
    bar = np.clip(1 - ((t - 0.5) / (0.5 - gap / 2)) ** 2, 0, 1) ** 0.5
    return bar * np.sqrt(np.clip(1 - (d / width) ** 2, 0, 1)), height


def sew(h, d, along, **k):
    """The relief with a stitched row in it, and the thread's share of each place."""
    s, tall = stitches(d, along, **k)
    return h - 0.0006 * np.exp(-((d / 0.0016) ** 2)) + s * tall, s


def weave(u, v, pitch=0.0011, height=0.00016, twill=False):
    """Threads over and under; u, v in metres along them."""
    a, b = u / pitch, v / pitch
    if twill:
        w = np.sin(2 * np.pi * (a + b) * 0.5)
        return height * (0.7 * w + 0.3 * np.sin(2 * np.pi * (a - b)))
    i, j = np.floor(a), np.floor(b)
    over = np.mod(i + j, 2) == 0
    x, y = a - i - 0.5, b - j - 0.5
    return height * np.where(over, np.cos(np.pi * x) * (0.55 + 0.45 * np.cos(np.pi * y)), np.cos(np.pi * y) * (0.55 + 0.45 * np.cos(np.pi * x)))


def frame_uv(q, n):
    """Two lengths across the cloth for its threads, from the side it faces (good enough for threads)."""
    a = np.abs(n)
    u = np.where(a[:, 0] > a[:, 2], q[:, 2], q[:, 0])
    return u, q[:, 1] * 1.0


def mix(a, b, t):
    t = np.clip(t, 0, 1)
    return a * (1 - t[:, None]) + np.asarray(b) * t[:, None] if a.ndim > 1 else a * (1 - t) + b * t
