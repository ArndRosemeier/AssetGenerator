"""Skin folds as a sculptor draws them: strokes laid on the surface, each a groove with soft lips either side."""

from __future__ import annotations

import numpy as np

from tools.beasts import crestback as cb
from tools.beasts.field import distance, unit


def outward(pack, start, direction, reach=1.2, steps=90):
    """The last place along each ray from inside where the body ends."""
    t = np.linspace(0.02, reach, steps)
    p = start[:, None] + direction[:, None] * t[None, :, None]
    d = distance(pack, p.reshape(-1, 3)).reshape(len(start), steps)
    first = np.argmax(d > 0, 1)
    ok = (first > 0) & (d[:, 0] < 0)
    i = np.arange(len(start))
    a, b = d[i, first - 1], d[i, first]
    at = t[first - 1] + (t[first] - t[first - 1]) * (-a / np.maximum(b - a, 1e-9))
    return start + direction * at[:, None], ok


class Strokes:
    def __init__(self, pack, seed=1):
        self.pack, self.rng, self.out = pack, np.random.default_rng(seed), []

    def lay(self, pts, ok, depth, width):
        """`pts` along a stroke: thinned out at both ends, resampled every 4 mm."""
        runs = np.split(np.arange(len(pts)), np.where(~ok)[0])
        for r in runs:
            r = r[ok[r]]
            if len(r) < 5:
                continue
            p = pts[r]
            step = np.linalg.norm(np.diff(p, axis=0), axis=1)
            cut = np.where(step > 0.12)[0]
            if len(cut):
                p, step = p[: cut[0] + 1], step[: cut[0]]
                if len(p) < 5:
                    continue
            t = np.concatenate([[0], np.cumsum(step)])
            n = max(int(t[-1] / 0.004), 6)
            u = np.linspace(0, t[-1], n)
            q = np.stack([np.interp(u, t, p[:, c]) for c in range(3)], 1)
            taper = np.clip(np.sin(np.linspace(0.02, np.pi - 0.02, n)), 0, 1) ** 0.6
            vary = 1 + 0.35 * np.interp(u, np.linspace(0, t[-1], 7), self.rng.uniform(-1, 1, 7))
            self.out.append(np.column_stack([q, depth * taper * vary, np.full(n, width) * (0.6 + 0.4 * taper)]))

    def ring(self, centre, axis, zero, a0, a1, depth, width, wobble=0.02, reach=1.2):
        """A fold round a limb: in the plane across `axis`, from angle a0 to a1 (degrees, 0 towards `zero`)."""
        axis = unit(axis)
        e0 = unit(np.asarray(zero, float) - axis * np.dot(zero, axis))
        e1 = np.cross(axis, e0)
        n = max(int(abs(a1 - a0) / 2.5), 8)
        a = np.radians(np.linspace(a0, a1, n))
        k = self.rng.uniform(1.5, 4, 2)
        ph = self.rng.uniform(0, 6.28, 2)
        off = wobble * (np.sin(a * k[0] + ph[0]) + 0.6 * np.sin(a * k[1] * 2 + ph[1]))
        start = np.asarray(centre, float) + off[:, None] * axis
        self.lay(*outward(self.pack, start, np.cos(a)[:, None] * e0 + np.sin(a)[:, None] * e1, reach), depth, width)

    def side(self, points, depth, width, wobble=0.0, x0=0.05):
        """A fold drawn in the side view: [[y, z], ...], laid on the body's left and right flanks."""
        points = np.asarray(points, float)
        from scipy.interpolate import CubicSpline
        t = np.linspace(0, 1, len(points))
        for s in (1, -1):
            cut = self.rng.uniform(0, 0.30, 2)
            u = np.linspace(cut[0], 1 - cut[1], 60)
            q = CubicSpline(t, points)(u)
            k, ph = self.rng.uniform(4, 11, 2), self.rng.uniform(0, 6.28, 2)
            q = q + wobble * np.stack([np.sin(u * k[0] + ph[0]), np.sin(u * k[1] + ph[1])], 1) + self.rng.normal(0, wobble * 0.5, (1, 2))
            start = np.column_stack([np.full(60, x0 * s), q])
            self.lay(*outward(self.pack, start, np.tile([float(s), 0, 0], (60, 1))), depth, width)


def crestback_folds(pack):
    """Where this animal's skin creases: throat, neck, armpits, flanks, every joint, round the eyes."""
    s = Strokes(pack)
    r = s.rng
    from scipy.interpolate import CubicSpline
    neck = np.array([(0, 2.0, 0.75), (0, 2.03, 1.10), (0, 2.13, 1.42), (0, 2.27, 1.70), (0, 2.40, 1.95), (0, 2.46, 2.12)])
    c = CubicSpline(np.linspace(0, 1, 6), neck)
    down = (0, -1, 0)
    for i in range(46):  # neck: deep at the throat, fading towards the nape
        u = (i + r.uniform(-0.3, 0.3)) / 46
        mid, half = r.normal(0, 40), r.uniform(28, 95)
        deep = r.uniform(0.35, 1)
        s.ring(c(u), c(u, 1) + np.array([0, r.normal(0, 0.10), 0]), down, mid - half, mid + half, 0.011 * deep, 0.016 + 0.008 * deep, 0.018)
    for i in range(40):
        u, mid = r.uniform(0, 1), r.uniform(50, 130) * r.choice([-1, 1])
        h = r.uniform(12, 32)
        s.ring(c(u), c(u, 1) + np.array([0, r.normal(0, 0.16), 0]), down, mid - h, mid + h, 0.004 * r.uniform(0.5, 1.2), 0.010, 0.015)
    # Throat pouch: pleats that run lengthwise.
    pouch = cb.hp(0.18, -0.25)
    for i in range(15):
        a = (i - 7) * 9.5 + r.uniform(-2, 2)
        z = np.linspace(-0.30, 0.30, 50) * r.uniform(0.75, 1.1) + r.normal(0, 0.03)
        start = pouch + cb.HF * z[:, None]
        d = np.radians(a) + 0.05 * np.sin(z * 14 + i)
        direction = -cb.HU * np.cos(d)[:, None] + np.array([1.0, 0, 0]) * np.sin(d)[:, None]
        s.lay(*outward(pack, start, direction, 0.6), 0.006, 0.011)
    # Limbs: [joint above, joint, joint below, how far up and down, deep side]
    for m in (1, -1):
        f = np.array([m, 1, 1])
        for a, b, n, span, zero, depth in (
            (np.array(cb.SHOULDER), np.array(cb.ELBOW), 7, 0.55, (0, 0, 1), 0.007), (np.array(cb.ELBOW), np.array(cb.WRIST), 15, 1.0, (0, 0, 1), 0.005),
            (np.array(cb.WRIST), np.array(cb.KNUCKLE), 9, 1.0, (0, 0, 1), 0.0045), (np.array(cb.KNEE), np.array(cb.ANKLE), 16, 1.0, (0, 0, 1), 0.0065),
            (np.array(cb.ANKLE), np.array(cb.BALL), 11, 1.0, (0, 0, 1), 0.006)):
            for i in range(n):
                t = (i + r.uniform(-0.3, 0.3)) / max(n - 1, 1)
                near = abs(t - 0.5) * 2  # deepest by the joints
                mid, h = r.normal(0, 70), r.uniform(25, 80)
                s.ring((a + (b - a) * (1 - span + span * t)) * f, (b - a) * f + r.normal(0, 0.05, 3), zero, mid - h, mid + h, depth * (0.45 + 0.7 * near) * r.uniform(0.6, 1.1), 0.013, 0.010, 0.5)
    # Armpit, shoulder front, knee to belly, over the thigh: loose bundles, no two alike.
    def bundle(n, line, gap, depth, width):
        line = np.asarray(line, float)
        for i in range(n):
            bow = r.normal(0, abs(gap) * 0.55, line.shape)
            bow[:, 1] += i * gap * np.linspace(1.0, r.uniform(0.3, 1.1), len(line))
            s.side(line + bow, depth * r.uniform(0.25, 1) ** 1.3, width * r.uniform(0.7, 1.3), 0.016)

    bundle(9, [(1.18, 0.52), (1.42, 0.50), (1.68, 0.42), (1.92, 0.34)], -0.046, 0.0075, 0.015)
    bundle(5, [(1.25, 1.20), (1.45, 1.24), (1.70, 1.12)], -0.05, 0.005, 0.014)
    bundle(9, [(1.14, -0.44), (1.38, -0.36), (1.64, -0.40), (1.92, -0.52)], 0.050, 0.008, 0.016)
    bundle(6, [(1.28, -0.42), (1.20, -0.60), (1.24, -0.84)], 0.05, 0.005, 0.013)
    # Under the tail and behind the thigh; then rings all along the tail.
    for i in range(9):
        o = i * 0.05
        s.side([(1.35 + o, -1.24 - o * 0.8), (1.60 + o, -1.36 - o * 0.9), (1.90 + o * 0.6, -1.46 - o)], 0.009 * r.uniform(0.5, 1), 0.018, 0.012)
    tail = CubicSpline(np.linspace(0, 1, len(cb.TAIL)), np.array(cb.TAIL))
    for i in range(80):
        u = (i + r.uniform(-0.4, 0.4)) / 80 * 0.93
        mid, h = r.uniform(-180, 180), r.uniform(20, 75)
        s.ring(tail(max(u, 0)), tail(max(u, 0), 1), down, mid - h, mid + h, 0.006 * (1 - 0.65 * u) * r.uniform(0.4, 1), 0.014 - 0.007 * u, 0.012, 0.9)
    # Flanks: long shallow sags and short cross creases.
    for i in range(26):
        y, z = r.uniform(1.15, 1.75), r.uniform(-0.35, 0.45)
        l = r.uniform(0.10, 0.34)
        s.side([(y, z), (y - 0.05, z - l / 2), (y + r.uniform(-0.05, 0.05), z - l)], 0.0045 * r.uniform(0.5, 1), 0.016, 0.010)
    # Round the eyes, and at the corners of the mouth.
    for m in (1, -1):
        f = np.array([m, 1, 1])
        out = cb.EYE_OUT * f
        for i in range(7):
            rad = cb.EYE_R * (1.22 + 0.17 * i)
            a0, a1 = (200, 345) if i % 2 == 0 else (190 + r.uniform(0, 40), 330 + r.uniform(0, 30))
            if i in (1, 4):
                a0, a1 = 20, 150
            a = np.radians(np.linspace(a0, a1, 40))
            start = cb.EYE * f - out * 0.05 + cb.HF * (np.cos(a) * rad * 1.25)[:, None] + cb.HU * (np.sin(a) * rad)[:, None]
            s.lay(*outward(pack, start, np.tile(out, (40, 1)), 0.25), 0.0032, 0.0060)
        for i in range(4):  # the corner of the mouth: arcs behind it
            a = np.radians(np.linspace(125, 250, 30) + r.uniform(-15, 15))
            rad = 0.030 + 0.026 * i + 0.006 * np.sin(a * 5 + i)
            start = cb.hp(0.345, -0.072, 0.06 * m) + cb.HF * (np.cos(a) * rad)[:, None] + cb.HU * (np.sin(a) * rad * 1.3)[:, None]
            s.lay(*outward(pack, start, np.tile([float(m), 0, 0], (30, 1)), 0.4), 0.0034 * r.uniform(0.5, 1), 0.0085)
        for i in range(8):  # snout: creases over the nostril and along the lip
            a = 0.50 + i * 0.045
            b = np.linspace(-0.07, 0.035, 24)
            start = cb.hp(a, 0, 0.03 * m) + cb.HU * (b * cb.HS)[:, None] + cb.HF * (0.03 * np.sin(b * 30 + i))[:, None]
            s.lay(*outward(pack, start, np.tile([float(m), 0, 0], (24, 1)), 0.4), 0.0022, 0.0065)
    return np.vstack(s.out)


def crestback_rolls(pack):
    """The big folds, deep enough to shape the mesh itself: rolls of the throat, the flank, behind the legs."""
    s = Strokes(pack, 4)
    r = s.rng
    from scipy.interpolate import CubicSpline
    neck = np.array([(0, 2.0, 0.75), (0, 2.03, 1.10), (0, 2.13, 1.42), (0, 2.27, 1.70), (0, 2.40, 1.95), (0, 2.46, 2.12)])
    c = CubicSpline(np.linspace(0, 1, 6), neck)
    down = (0, -1, 0)
    for i in range(11):
        u = 0.03 + 0.86 * (i + r.uniform(-0.2, 0.2)) / 10
        mid, half = r.normal(0, 26), r.uniform(55, 105)
        s.ring(c(u), c(u, 1) + np.array([0, r.normal(-0.06, 0.08), 0]), down, mid - half, mid + half, 0.018 * r.uniform(0.6, 1.1), 0.034 * r.uniform(0.8, 1.2), 0.024)
    for line, n, gap, depth in (([(1.20, -0.50), (1.40, -0.36), (1.66, -0.38), (1.90, -0.52)], 3, 0.085, 0.020), ([(1.10, 0.56), (1.35, 0.52), (1.62, 0.44), (1.88, 0.32)], 3, -0.085, 0.018),
                                ([(1.38, -1.22), (1.62, -1.36), (1.92, -1.48)], 3, -0.09, 0.016), ([(1.30, 1.16), (1.55, 1.22), (1.80, 1.04)], 2, -0.09, 0.012),
                                ([(1.05, 0.15), (0.98, -0.10), (1.06, -0.36)], 2, 0.0, 0.010)):
        for i in range(n):
            q = np.array(line) + r.normal(0, 0.014, (len(line), 2))
            q[:, 1] += i * gap
            s.side(q, depth * r.uniform(0.6, 1.1), 0.036 * r.uniform(0.8, 1.25), 0.014)
    for m in (1, -1):
        f = np.array([m, 1, 1])
        for a, b, zero, depth in ((cb.ELBOW, cb.WRIST, (0, 0, 1), 0.010), (cb.WRIST, cb.KNUCKLE, (0, 0, 1), 0.009), (cb.KNEE, cb.ANKLE, (0, 0, -1), 0.013), (cb.ANKLE, cb.BALL, (0, 0, 1), 0.013)):
            for t in (0.06, 0.17):
                h = r.uniform(50, 85)
                mid = r.normal(0, 20)
                s.ring((np.array(a) + (np.array(b) - a) * t) * f, (np.array(b) - a) * f, zero, mid - h, mid + h, depth * r.uniform(0.7, 1), 0.022, 0.010, 0.5)
    tail = CubicSpline(np.linspace(0, 1, len(cb.TAIL)), np.array(cb.TAIL))
    for i in range(12):
        u = 0.02 + i * 0.045 + r.uniform(-0.012, 0.012)
        mid, h = r.choice([-90, 90]) + r.normal(0, 30), r.uniform(40, 85)
        s.ring(tail(u), tail(u, 1), down, mid - h, mid + h, 0.011 * (1 - u) * r.uniform(0.5, 1), 0.028, 0.016, 0.9)
    return np.vstack(s.out)
