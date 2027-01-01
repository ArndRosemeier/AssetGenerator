"""Paints most garments share: painted shells, metal, rubber, straps. A look has `relief` and `colour` (see make.garment)."""

from __future__ import annotations

import numpy as np

from tools.beasts.skin import fbm, step
from tools.tailor.make import lin
from tools.tailor.weave import frame_uv, groove, mix, weave


class Hard:
    """Composite, metal or rubber. `lines(q) -> distance` draws panel gaps, `bolts` are (place, radius) dents."""

    def __init__(self, colour, rough=0.45, metal=0.0, lines=None, bolts=(), grain=0.00003, wear=0.5, under="#5b5f63", under_metal=0.0, extra=None, tint=None, dirt=0.35, gap=0.0011, glow=None):
        self.c, self.r, self.m, self.lines, self.bolts = lin(colour), rough, metal, lines, [(np.array(a, float), r) for a, r in bolts]
        self.grain, self.wear, self.under, self.um, self.extra, self.tint, self.dirt, self.gap, self.glow = grain, wear, lin(under), under_metal, extra, tint, dirt, gap, glow

    def bolt(self, q):
        h, ring = np.zeros(len(q)), np.zeros(len(q))
        for a, r in self.bolts:
            d = np.linalg.norm(q - a, axis=1)
            h += -0.0009 * np.exp(-(((d - r) / (r * 0.16)) ** 2)) + 0.0005 * (1 - step(r * 0.75, r * 0.95, d)) - 0.0012 * (1 - step(r * 0.35, r * 0.45, d))
            ring = np.maximum(ring, 1 - step(r * 0.85, r * 1.0, d))
        return h, ring

    def relief(self, q, s):
        h = self.grain * fbm(q, 900.0, 2, 5) + 0.00010 * fbm(q, 25.0, 2, 6)
        if self.lines is not None:
            h = h + groove(self.lines(q), self.gap, 0.0014)
        if self.extra is not None:
            h = h + self.extra(q)
        return h + self.bolt(q)[0]

    def colour(self, q, s, h, slope):
        n = len(q)
        wide, fine = fbm(q, 9.0, 3, 21), fbm(q, 120.0, 3, 22)
        c = np.tile(self.c, (n, 1)) * (1 + 0.05 * wide + 0.03 * fine)[:, None]
        if self.tint is not None:
            c = self.tint(q, c)
        r = np.full(n, self.r) + 0.06 * wide + 0.07 * fine
        m = np.full(n, float(self.m))
        ring = self.bolt(q)[1]
        c, r, m = mix(c, lin("#8d9196"), ring * 0.9), mix(r, np.full(n, 0.34), ring), mix(m, np.ones(n), ring * 0.9)
        edge = step(0.18, 0.62, s["bend"] + 0.22 * fine + 0.18 * wide) * self.wear
        c, r, m = mix(c, self.under, edge), r + 0.08 * edge, m + (self.um - m) * edge
        # Dust and hand marks sit where nothing rubs them off.
        low = np.clip(1 - s["ao"], 0, 1) ** 1.2 * self.dirt + 0.10 * self.dirt * step(0.1, 0.7, wide)
        if self.lines is not None:
            low = np.maximum(low, 0.75 * (1 - step(0.0, self.gap, np.abs(self.lines(q)))))
        c = mix(c, lin("#3a3835"), low)
        # Hairline scratches, few and short.
        u, v = frame_uv(q, s["rn"])
        scratch = step(0.72, 0.80, fbm(np.stack([u * 14 + v * 3, v * 240 - u * 90, 0 * u], 1), 1.0, 2, 77)) * step(0.0, 0.5, fbm(q, 16.0, 2, 78))
        c = mix(c, self.under, 0.30 * scratch * self.wear)
        r = r + 0.10 * low + 0.05 * scratch
        out = [np.clip(c, 0.004, 0.9), np.clip(r, 0.08, 0.95), np.clip(m, 0, 1)]
        if self.glow is not None:
            g = self.glow(q)
            out[0] = out[0] * (1 - np.clip(g.max(1), 0, 1))[:, None]
            out.append(g)
        return out


class Webbing:
    """A woven strap: ribbed across, two stitch rows near its edges."""

    def __init__(self, colour, along=None, across=None, rough=0.78):
        self.c, self.r, self.along, self.across = lin(colour), rough, along, across

    def relief(self, q, s):
        u, v = frame_uv(q, s["rn"])
        return 0.00022 * np.sin(2 * np.pi * (u + v) / 0.0019) * np.cos(2 * np.pi * (u - v) / 0.0011)

    def colour(self, q, s, h, slope):
        t = fbm(q, 40.0, 3, 3)
        c = self.c * (1 + 0.14 * t + 900 * h)[:, None]
        c = mix(c, lin("#2e2c2a"), 0.5 * np.clip(1 - s["ao"], 0, 1))
        return np.clip(c, 0.004, 0.9), np.clip(self.r + 0.06 * t, 0, 1), np.zeros(len(q))


class Ribbed:
    """Dark stretch fabric with ribs across `along` (metres)."""

    def __init__(self, colour, along, pitch=0.007, height=0.0016, rough=0.72):
        self.c, self.along, self.pitch, self.h, self.r = lin(colour), along, pitch, height, rough

    def relief(self, q, s):
        u, v = frame_uv(q, s["rn"])
        return self.h * np.abs(np.sin(np.pi * self.along(q) / self.pitch)) ** 0.7 + weave(u, v, 0.0012, 0.00014)

    def colour(self, q, s, h, slope):
        t = fbm(q, 30.0, 3, 4)
        deep = 1 - np.clip(h / self.h, 0, 1)
        c = self.c * (1 + 0.15 * t)[:, None] * (1 - 0.45 * deep)[:, None]
        c = mix(c, self.c * 2.2 + 0.01, 0.25 * step(0.75, 1.0, h / self.h))
        return np.clip(c, 0.004, 0.9), np.clip(self.r + 0.08 * deep, 0, 1), np.zeros(len(q))
