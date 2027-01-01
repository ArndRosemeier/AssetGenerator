"""
The crew space suit: a soft pressure suit, a hard upper body with the controls, a flat life-support pack, clear helmet,
gloves and boots. Real parts for real reasons: bellows where a limb bends, bearings where it turns, latches where it opens.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

from tools.beasts import mesh
from tools.beasts.skin import fbm, step
from tools.tailor import clay, cloth, make
from tools.tailor.body import Body, limbs, mirror
from tools.tailor.clay import box, cylinder, smax, smin, surface, tube, union
from tools.tailor.looks import Hard, Ribbed, Webbing
from tools.tailor.make import Part, both, join, lin
from tools.tailor.weave import frame_uv, groove, mix, seam, sew, weave

WHITE, SHELL, DARK, ORANGE, STEEL = "#dcdad3", "#c3c8c8", "#2b2d30", "#cf6420", "#a5a9ad"
LO, HI = (-0.62, -0.86, -0.28), (0.62, 0.95, 0.42)
ELBOW, KNEE = (0.165, 0.300), (0.345, 0.500)  # where the bellows are, metres down the limb
WAIST, WRIST, BICEP, SHIN = 0.118, 0.438, 0.128, -0.640


def outline(x, y, corners, r):
    """2D distance to a polygon given for x >= 0 (mirrored), rounded by r."""
    c = np.asarray(corners, float)
    a, b = c, np.roll(c, -1, 0)
    d = np.full(len(x), 1e9)
    odd = np.zeros(len(x), bool)
    for (ax, ay), (bx, by) in zip(a, b):
        ex, ey = bx - ax, by - ay
        t = np.clip(((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, np.hypot(x - ax - t * ex, y - ay - t * ey))
        hit = (ay > y) != (by > y)
        odd ^= hit & (x < ex * (y - ay) / (ey if ey else 1e-12) + ax)
    return np.where(odd, -d, d) - r


class Suit:
    def __init__(self, body: Body):
        self.b, self.F, self.L = body, body.field, limbs(body)
        self.S, self.T = self.F.blurred(0.014), self.F.blurred(0.026)
        self.arm, self.leg = self.L["arm"], self.L["leg"]
        self.neck = np.array([0, 0.598, 0.030])
        self.tilt = clay.axes([0, 0.975, 0.222])
        self.head = np.array([0, 0.748, 0.062])
        self.look = np.array([0, 0.16, 0.987])
        self.look /= np.linalg.norm(self.look)
        y, z = np.meshgrid(np.linspace(-0.25, 0.05, 121), np.linspace(-0.08, 0.10, 46), indexing="ij")
        skin = self.F(np.stack([0 * y, y, z], -1).reshape(-1, 3)).reshape(y.shape).min(1)
        self.crotch = y[:, 0][skin < 0].min()
        self.fine = True  # threads are drawn only where the map can hold them

    # --- places ---
    def on_arm(self, q):
        s, r, a = self.arm(q)
        return step(0.150, 0.185, q[:, 0] + 0.35 * np.maximum(0.50 - q[:, 1], 0)) * (q[:, 1] > 0.05) * (r < 0.20), s, a

    def on_leg(self, q):
        s, r, a = self.leg(q)
        return step(0.02, -0.06, q[:, 1]), s, a

    def inseam(self, p, d):
        """Two legs from just under the crotch on: cloth grown together between them would web when the legs part."""
        gap = np.maximum(np.abs(p[:, 0]) - 0.006, p[:, 1] - self.crotch + 0.014)
        return smax(d, -gap, 0.004)

    # --- the soft suit -------------------------------------------------------------------------------------
    def hull(self, p):
        q = mirror(p)
        sa, ra, _ = self.arm(q)
        arm = (ra < 0.26) & (q[:, 0] > 0.27)
        t = 0.017 + 0.006 * step(0.05, -0.1, q[:, 1]) + 0.004 * step(0.45, 0.2, np.abs(q[:, 1] - 0.3))
        t = t - 0.007 * np.exp(-(((q[:, 1] - WAIST) / 0.05) ** 2))
        d = self.S(p) - t
        d = smax(d, np.where(arm, sa - (WRIST + 0.006), -1), 0.004)
        d = self.inseam(p, smax(d, SHIN - 0.02 - p[:, 1], 0.004))
        return smax(d, (p - self.neck) @ self.tilt[1] + 0.004, 0.004)

    def soft_relief(self, q0, s):
        q = mirror(q0)
        arm, sa, aa = self.on_arm(q)
        leg, sl, al = self.on_leg(q)
        torso = (1 - arm) * (1 - leg)
        u, v = frame_uv(q0, s["rn"])
        h = weave(u, v, 0.0022, 0.00016) if self.fine else np.zeros(len(u))
        # Bellows at elbow and knee, each fold a soft ridge; they fade out towards their ends.
        e = arm * step(ELBOW[0] - 0.006, ELBOW[0] + 0.02, sa) * step(ELBOW[1] + 0.006, ELBOW[1] - 0.02, sa)
        k = leg * step(KNEE[0] - 0.006, KNEE[0] + 0.02, sl) * step(KNEE[1] + 0.006, KNEE[1] - 0.02, sl)
        ridge = lambda x, pitch: np.abs(np.sin(np.pi * x / pitch)) ** 0.65
        h = h + e * 0.0042 * ridge(sa + 0.0012 * np.sin(3 * aa), 0.0145) + k * 0.0050 * ridge(sl + 0.0015 * np.sin(2 * al), 0.0170)
        # Quilted: shoulders and upper arms in rings, thighs in channels down the front.
        pad = lambda d: np.sqrt(np.clip(1 - (2 * np.mod(d, 1.0) - 1) ** 2, 0, 1))
        up = arm * step(ELBOW[0] - 0.005, ELBOW[0] - 0.02, sa) * step(-0.07, -0.05, sa)
        h = h + up * 0.0030 * pad(sa / 0.0235)
        th = self.thigh(q, sl, al, leg)
        h = h + step(0.0, 0.004, th) * (0.0024 * pad(al * 0.088 / 0.0190) + 0.0016)
        low = arm * step(ELBOW[1] + 0.004, ELBOW[1] + 0.016, sa)
        h = h + low * 0.0014 * pad((aa + 0.5) / 1.05)
        for d, along, on in self.seams(q, sa, aa, sl, al, arm, leg, torso):
            h = h + on * seam(d)
            for side in (-0.0042, 0.0042):
                h, _ = sew(h, np.where(on > 0.5, d - side, 1.0), along)
        return h

    def thigh(self, q, sl, al, leg):
        """The padded panel on the front of the thigh: > 0 inside."""
        return np.where(leg > 0.3, np.minimum.reduce([sl - 0.085 - 0.03 * al, 0.325 - sl, (0.98 - np.abs(al - 0.25)) * 0.085]), -1.0)

    def seams(self, q, sa, aa, sl, al, arm, leg, torso):
        yield (np.abs(aa) - 1.57) * 0.045, sa, arm * step(0.02, 0.03, sa) * (1 - step(ELBOW[0] - 0.01, ELBOW[0], sa) * step(ELBOW[1] + 0.01, ELBOW[1], sa))
        yield sa - 0.018, aa * 0.07, arm
        yield sa - (ELBOW[0] - 0.004), aa * 0.045, arm
        yield sa - (ELBOW[1] + 0.004), aa * 0.045, arm
        yield (np.abs(al - 0.1) - 1.57) * 0.08, sl, leg * (1 - step(KNEE[0] - 0.01, KNEE[0], sl) * step(KNEE[1] + 0.01, KNEE[1], sl))
        yield self.thigh(q, sl, al, leg), sl + al * 0.08, leg * step(0.06, 0.07, sl)
        yield sl - (KNEE[0] - 0.005), al * 0.07, leg
        yield sl - (KNEE[1] + 0.005), al * 0.06, leg

    def dark(self, q):
        """Where the suit is ribbed stretch fabric: under the shell, the sides, armpits, crook of the elbow, hollow of the knee."""
        arm, sa, aa = self.on_arm(q)
        leg, sl, al = self.on_leg(q)
        arm = step(0.47, 0.53, arm)
        side = (1 - leg) * (1 - arm) * step(WAIST - 0.004, WAIST + 0.004, q[:, 1]) * step(0.545, 0.530, q[:, 1])
        pit = arm * step(1.95, 2.1, np.abs(aa)) * step(0.075, 0.065, sa)
        crook = arm * step(-0.45, -0.55, np.cos(aa - 0.95) * -1) * step(ELBOW[0], ELBOW[0] + 0.004, sa) * step(ELBOW[1], ELBOW[1] - 0.004, sa)
        hollow = leg * step(1.72, 1.80, np.abs(al)) * step(KNEE[0], KNEE[0] + 0.004, sl) * step(KNEE[1], KNEE[1] - 0.004, sl)
        return np.clip(np.maximum.reduce([side, pit, crook, hollow]), 0, 1)

    def soft(self, cell=0.004):
        t = time.time()
        v, f, _ = surface(self.hull, LO, HI, cell)
        v, f = make.biggest(v, f)
        q = mirror(v)
        arm, sa, _ = self.on_arm(q)
        A, Lg = self.arm, self.leg

        def grow(m, d):
            k = mirror(m)
            arm, sa, _ = self.on_arm(k)
            leg, sl, _ = self.on_leg(k)
            e = d.copy()
            e[:, 0] *= np.where(m[:, 0] < 0, -1, 1)
            ax = np.where((sa < A.len[0])[:, None], (A.p[1] - A.p[0]) / A.len[0], (A.p[2] - A.p[1]) / A.len[1])
            lx = np.where((sl < Lg.len[0])[:, None], (Lg.p[1] - Lg.p[0]) / Lg.len[0], (Lg.p[2] - Lg.p[1]) / Lg.len[1])
            ax = np.where((arm > 0.5)[:, None], ax, np.where((leg > 0.5)[:, None], lx, [[0.0, 1, 0]]))
            c = (e * ax).sum(1) ** 2
            bell = (arm > 0.5) & (sa > ELBOW[0]) & (sa < ELBOW[1]) | (leg > 0.5) & (sl > KNEE[0]) & (sl < KNEE[1])
            long = np.where(bell, 1.0, np.where(arm > 0.5, 1.045, np.where(leg > 0.5, 1.055, 1.03)))
            return np.sqrt(c * long**2 + (1 - c) * 1.012**2)

        rings = np.minimum.reduce([np.abs(q[:, 1] - WAIST) - 0.012, np.where(arm > 0.5, np.minimum(np.abs(sa - BICEP) - 0.012, WRIST - 0.012 - sa), 1.0), np.where(q[:, 1] < 0, q[:, 1] - SHIN - 0.01, 1.0), -((v - self.neck) @ self.tilt[1]) - 0.03])
        hold = step(0.008, 0.0, rings)
        d0 = self.F(v)
        x = cloth.drape(v, f, self.F, np.minimum(0.008, d0), grow=grow, hold=hold, out=d0 + 0.007, steps=70, gravity=0.8, damp=0.15, bend=0.35, quiet=False)
        n = mesh.normals(x, f)
        p = Part("soft", x, f, rest=v, n=n, look="soft", triangles=26000, label=self.soft_charts)
        rn = mesh.normals(v, f)
        p.v = x + n * self.soft_relief(v, {"rn": rn})[:, None]
        print(f"    soft {len(v)} points, {time.time() - t:.0f} s", flush=True)
        return p

    def soft_charts(self, q0, n):
        q = mirror(q0)
        arm, sa, aa = self.on_arm(q)
        leg, sl, al = self.on_leg(q)
        side = (q0[:, 0] < 0).astype(int)
        torso = 1 + (n[:, 2] < 0)
        return np.where(arm > 0.5, 10 + side * 2 + (np.cos(aa - 0.95) < 0), np.where(leg > 0.5, 20 + side * 2 + (np.abs(al - 0.1) > 1.57), torso))

    # --- hard parts ---------------------------------------------------------------------------------------------
    def hard(self, name, fn, lo, hi, cell, look, triangles, density=1.0, twin=False):
        t = time.time()
        v, f, n = surface(fn, lo, hi, cell)
        print(f"    {name} {len(v)} points, {time.time() - t:.0f} s", flush=True)
        v, n, f = make.biggest(v, f, n, least=60)
        a = mesh.adjacency(len(v), f)
        bend = mesh.spread(-((a @ v - v) * n).sum(1) / cell, a, 4) * 6
        p = Part(name, v, f, n=n, look=look, triangles=triangles, density=density, marks={"bend": np.clip(bend, -1, 1)})
        return both(p) if twin else p

    def band(self, q, field, at, half, out, thick, along, r=0.002):
        """A ring that follows the body: `at` along it, `out` from the skin."""
        x, y = np.abs(field - out) - (thick - r), np.abs(along - at) - (half - r)
        return np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - r

    PLATE = [(-0.5, 0.60), (0.098, 0.60), (0.126, 0.545), (0.112, 0.485), (0.112, 0.445), (0.142, 0.385), (0.146, 0.305), (0.118, 0.215), (0.070, 0.186), (-0.5, 0.186)]
    KEEL = [(-0.5, 0.50), (0.050, 0.505), (0.066, 0.44), (0.060, 0.33), (0.036, 0.232), (-0.5, 0.232)]

    def chest(self, p):
        q = mirror(p)
        o = outline(q[:, 0], q[:, 1], self.PLATE, 0.0)
        k = outline(q[:, 0], q[:, 1], self.KEEL, 0.0) + 0.2 * (p[:, 2] < 0.05)
        out = 0.036 + 0.007 * step(0.006, -0.008, k) + 0.004 * step(0.0, -0.03, o)
        d = np.abs(self.T(p) - out) - 0.0045
        d = smax(d, o, 0.007)
        d = smax(d, 0.108 - np.linalg.norm((p - self.neck) @ self.tilt.T * [1, 0, 1], axis=1), 0.006)
        return smax(d, (p - self.neck) @ self.tilt[1] + 0.004, 0.005)

    def chest_lines(self, q0):
        q = mirror(q0)
        k = outline(q[:, 0], q[:, 1], self.KEEL, 0.0) + 0.2 * (q[:, 2] < 0.05)
        o = np.maximum(outline(q[:, 0], q[:, 1], self.PLATE, 0.0) + 0.011, -1)
        yoke = np.where(np.abs(q[:, 0]) > 0.066, q[:, 1] - 0.508 + 0.25 * (q[:, 0] - 0.066), 1)
        return np.where(np.abs(k) < np.abs(o), k, np.where(np.abs(o) < np.abs(yoke), o, yoke))

    def front(self, x, y, out=0.047):
        """The point in front of the chest at (x, y), `out` from the skin, and the way it faces."""
        z = np.linspace(0.05, 0.30, 400)
        d = self.T(np.stack([np.full(400, x), np.full(400, y), z], 1))
        a = np.array([x, y, np.interp(out, d, z)])
        g = np.array([self.T((a + e)[None])[0] - self.T((a - e)[None])[0] for e in np.eye(3) * 0.006])
        return a, g / np.linalg.norm(g)

    def rings(self, p):
        """Bearings: neck (two halves), waist, upper arm, wrist."""
        q = mirror(p)
        arm, sa, _ = self.on_arm(q)
        n = (p - self.neck) @ self.tilt.T
        rad = np.hypot(n[:, 0], n[:, 2])
        ring = lambda r, w, y, h, k=0.0025: np.hypot(np.maximum(np.abs(rad - r) - w + k, 0), np.maximum(np.abs(n[:, 1] - y) - h + k, 0)) + np.minimum(np.maximum(np.abs(rad - r) - w + k, np.abs(n[:, 1] - y) - h + k), 0) - k
        d = union(ring(0.1215, 0.0095, 0.001, 0.0085), ring(0.1215, 0.0060, 0.0115, 0.0030, 0.001))
        t = self.S(p)
        trunk = np.where(q[:, 0] < 0.25, 0, 1.0) + np.where(np.abs(q[:, 1] - WAIST) < 0.08, 0, 1.0)
        d = union(d, self.band(q, t, WAIST + 0.0075, 0.0068, 0.0235, 0.0065, q[:, 1]) + trunk, self.band(q, t, WAIST - 0.0080, 0.0068, 0.0235, 0.0065, q[:, 1]) + trunk, self.band(q, t, WAIST, 0.003, 0.0215, 0.005, q[:, 1]) + trunk)
        off = np.where(arm > 0.3, 0, 1.0)
        d = union(d, self.band(q, t, WRIST - 0.007, 0.0062, 0.0215, 0.0060, sa) + off, self.band(q, t, WRIST + 0.007, 0.0062, 0.0215, 0.0060, sa) + off, self.band(q, t, WRIST, 0.003, 0.0195, 0.005, sa) + off)
        return d

    def arm_rings(self, p):
        arm, sa, _ = self.on_arm(p)
        near = np.where((arm > 0.3) & (self.arm(p)[1] < 0.088), 0, 1.0)
        d = self.band(p, self.S(p), BICEP, 0.0115, 0.0225, 0.0035, sa, 0.0015) + near
        a, n, u = self.on_sleeve(BICEP, 0.35, 0.0265)
        return union(d, box(p, a, (0.019, 0.0085, 0.0035), 0.0015, np.stack([np.cross(u, n), u, n])))

    def on_sleeve(self, s, angle, out, thick=None):
        """A place on the left sleeve `s` metres down and `angle` round it: point, the way out, the way down the arm."""
        A = self.arm
        i = int(s > A.len[0])
        a, b = A.p[i], A.p[i + 1]
        down = (b - a) / A.len[i]
        u = A.ahead - down * (A.ahead @ down)
        u /= np.linalg.norm(u)
        d = u * np.cos(angle) + np.cross(down, u) * np.sin(angle)
        c = a + down * (s - A.at[i])
        r = np.linspace(0.02, 0.12, 300)
        return c + d * np.interp(out, self.S(c + d * r[:, None]), r), d, down

    def cuff_unit(self, p):
        """The small display on the left forearm."""
        a, n, u = self.on_sleeve(0.372, 0.55, 0.0215)
        t = self.cuff = (a, np.stack([np.cross(u, n), u, n]))
        d = box(p, a + n * 0.002, (0.0215, 0.030, 0.0075), 0.0035, t[1])
        d = smax(d, -box(p, a + n * 0.0095, (0.0165, 0.0235, 0.0012), 0.0008, t[1]), 0.0006)
        for e in (-0.021, 0.021):
            d = union(d, np.maximum(np.abs(self.S(p) - 0.0190) - 0.0016, np.abs((p - a) @ u - e) - 0.0052) + np.where((self.arm(p)[1] < 0.088) & (p[:, 0] > 0.25), 0, 1.0))
        return d

    def around(self, centre, axis, radius, angle, out):
        """A frame on a ring: place and axes (out, along the ring, along the axis)."""
        t = clay.axes(axis)
        d = t[0] * np.sin(angle) + t[2] * np.cos(angle)
        return np.asarray(centre) + d * (radius + out), np.stack([np.cross(axis, d), np.asarray(axis, float), d])

    def latches(self, p):
        """Orange: what a glove must find. Neck, waist and wrist latches, pull tabs, the pack's handle."""
        d = np.full(len(p), 1.0)
        for a in (0.0, 1.35, -1.35):
            at, t = self.around(self.neck + self.tilt[1] * 0.001, self.tilt[1], 0.131, a, 0.003)
            d = union(d, box(p, at, (0.016, 0.0065, 0.0042), 0.0022, t), box(p, at + t[2] * 0.004, (0.007, 0.0085, 0.0025), 0.0015, t))
        for x in (-0.075, 0.075, 0.0):
            at, n = self.waist(x, 1)
            d = union(d, box(p, at, (0.017, 0.008, 0.004), 0.002, clay.axes([0, 1, 0], n)))
        for side in (1, -1):
            at, n = self.side_of(side)
            d = union(d, box(p, at, (0.012, 0.016, 0.004), 0.002, clay.axes([0, 1, 0], n)))
        d = union(d, tube(p, clay.curve([(-0.050, 0.583, -0.128), (-0.044, 0.611, -0.138), (0, 0.617, -0.141), (0.044, 0.611, -0.138), (0.050, 0.583, -0.128)]), 0.0062)[0])
        return d

    def waist(self, x, front, y=WAIST, out=0.0325, field=None):
        z = np.linspace(0.04, 0.30, 400) if front > 0 else np.linspace(0.02, -0.2, 400)
        g = field or self.S
        d = g(np.stack([np.full(400, x), np.full(400, y), z], 1))
        a = np.array([x, y, np.interp(out, d, z)])
        n = np.array([g((a + e)[None])[0] - g((a - e)[None])[0] for e in np.eye(3) * 0.006])
        return a, n / np.linalg.norm(n)

    def side_of(self, side, y=WAIST, out=0.0325):
        x = np.linspace(0.08, 0.30, 400)
        d = self.S(np.stack([x * side, np.full(400, y), np.full(400, 0.03)], 1))
        return np.array([np.interp(out, d, x) * side, y, 0.03]), np.array([side, 0, 0.0])

    PACK = np.array([0, 0.405, -0.138])

    def pack(self, p):
        q = mirror(p - self.PACK)
        w = 0.128 - 0.10 * np.maximum(q[:, 1] - 0.10, 0) - 0.16 * np.maximum(-q[:, 1] - 0.12, 0)
        o = np.abs(q * [1, 1, 1]) - np.stack([w - 0.03, np.full(len(q), 0.185 - 0.03), np.full(len(q), 0.050 - 0.016)], 1)
        m = np.maximum(o[:, :2], 0)
        side = np.hypot(m[:, 0], m[:, 1]) + np.minimum(o[:, :2].max(1), 0) - 0.030
        d = np.hypot(np.maximum(side + 0.016, 0), np.maximum(o[:, 2], 0)) + np.minimum(np.maximum(side + 0.016, o[:, 2]), 0) - 0.016
        spine = box(q, (0, -0.005, -0.050), (0.052, 0.150, 0.014), 0.010)
        d = smin(d, spine, 0.008)
        for y in (0.085, -0.075):  # its feet on the shell
            d = union(d, box(q, (0.060, y, 0.058), (0.018, 0.024, 0.026), 0.006))
        cut_ = cylinder(q, (0.082, -0.150, -0.030), (0.100, -0.215, -0.040), 0.0165)
        return smax(d, -cut_, 0.003)

    def pack_lines(self, q0):
        q = mirror(q0 - self.PACK)
        back = np.where(q[:, 2] < 0.012, 0, 1.0)
        rim = np.abs(q[:, 2] - 0.006) + 0 * back
        panel = outline(q[:, 0], q[:, 1], [(-0.5, 0.118), (0.040, 0.118), (0.040, -0.130), (-0.5, -0.130)], 0.004) + back
        side = outline(np.abs(q[:, 0] - 0.090), q[:, 1] + 0.0, [(-0.5, 0.10), (0.022, 0.10), (0.022, -0.085), (-0.5, -0.085)], 0.003) + back
        return np.minimum.reduce([rim, np.abs(panel), np.abs(side)])

    def pack_relief(self, q0):
        """Radiator slots on both sides of the spine."""
        q = mirror(q0 - self.PACK)
        on = step(0.0, -0.002, outline(np.abs(q[:, 0] - 0.090), q[:, 1] - 0.0, [(-0.5, 0.085), (0.017, 0.085), (0.017, -0.07), (-0.5, -0.07)], 0.002)) * (q[:, 2] < 0)
        return -0.0035 * on * step(0.35, 0.6, np.abs(np.sin(np.pi * q[:, 1] / 0.0125)))

    def fittings(self, p):
        """Metal: hose couplings on the chest and the pack, thrusters, buckles."""
        q = mirror(p)
        d = np.full(len(p), 1.0)
        for x, y in ((0.083, 0.428), (0.098, 0.262)):
            a, n = self.front(x, y, 0.040)
            d = union(d, cylinder(q, a, a + n * 0.016, 0.0195, 0.002, 0.0125), cylinder(q, a, a + n * 0.010, 0.0235, 0.002), cylinder(q, a, a + n * 0.011, 0.013, 0.001))
        r = self.PACK
        d = union(d, cylinder(q, r + [0.083, -0.150, -0.030], r + [0.099, -0.208, -0.040], 0.0155, 0.0015, 0.0115))
        d = union(d, cylinder(q, r + [0.118, -0.115, 0.020], r + [0.142, -0.115, 0.028], 0.0165, 0.002))
        d = union(d, cylinder(q, r + [0.068, 0.172, 0.020], r + [0.068, 0.198, 0.026], 0.014, 0.002))
        return d

    def hoses(self, p):
        q = mirror(p)
        a, n = self.front(0.098, 0.262, 0.040)
        r = self.PACK
        path = clay.curve([a + n * 0.010, a + n * 0.034 + [0.010, -0.006, 0], [0.172, 0.232, 0.135], [0.196, 0.238, 0.050], [0.186, 0.262, -0.050], r + [0.160, -0.115, 0.034], r + [0.138, -0.115, 0.027]], 70)
        d, s = tube(q, path, 0.0098)
        return d + 0.0011 * np.abs(np.sin(np.pi * s / 0.0052)) - 0.0008

    def control(self, p):
        a, n = self.front(0.0, 0.362, 0.0475)
        t = clay.axes([0, 1, 0.0], n)
        t = clay.axes(np.cross(n, [1, 0, 0]), n) if (np.cross(n, [1, 0, 0]))[1] > 0 else clay.axes(-np.cross(n, [1, 0, 0]), n)
        self.unit = (a, t)
        d = box(p, a + n * 0.006, (0.0245, 0.060, 0.0115), 0.004, t)
        glass = box(p, a + n * 0.0175, (0.0165, 0.024, 0.0022), 0.0015, t)
        d = smax(d, -box(p, a + n * 0.0175 + t[1] * 0.026, (0.0175, 0.026, 0.002), 0.001, t), 0.0008)
        return d

    def buttons(self, p):
        self.control(p[:1])
        a, t = self.unit
        d = np.full(len(p), 1.0)
        for i in range(3):
            c = a + t[1] * (-0.016 - 0.0155 * i)
            d = union(d, box(p, c + t[2] * 0.0165, (0.0115, 0.0045, 0.0045), 0.0018, t))
        return d

    def straps(self, p):
        """Webbing: over the hips from the waist ring, round the shins, holding the pack to the shell."""
        q = mirror(p)
        arm, sa, _ = self.on_arm(q)
        t = self.S(p)
        a, b = np.array([0.085, WAIST - 0.01]), np.array([0.178, -0.085])
        d2 = b - a
        l = np.hypot(*d2)
        x, y = q[:, 0] - a[0], q[:, 1] - a[1]
        s, e = (x * d2[0] + y * d2[1]) / l, (x * d2[1] - y * d2[0]) / l
        hip = np.maximum.reduce([np.abs(t - 0.0300) - 0.0013, np.abs(e) - 0.0115, -s, s - l, -(p[:, 2] - 0.02)])
        shin = np.maximum(np.abs(t - 0.0295) - 0.0014, np.abs(q[:, 1] + 0.560) - 0.0115) + np.where(q[:, 1] < -0.3, 0, 1.0)
        return union(hip, shin)

    def buckles(self, p):
        q = mirror(p)
        d = np.full(len(p), 1.0)
        for x, y, turn in ((0.108, 0.060, 0.43), (0.222, -0.560, 1.57)):
            a, n = self.waist(x, 1, y, 0.0325)
            up = np.array([np.sin(turn), -np.cos(turn), 0.0])
            d = union(d, box(q, a, (0.0165, 0.011, 0.0035), 0.0018, clay.axes(up, n)))
        return d

    # --- helmet ---------------------------------------------------------------------------------------------------
    def egg(self, p, grow=0.0):
        return clay.ellipsoid(p, self.head, np.array([0.146, 0.156, 0.158]) + grow)

    def open(self, p):
        """> 0 in front of the edge of the face opening."""
        q = p - self.head
        return q @ self.look - 0.022 + 0.10 * np.maximum(q[:, 1] - 0.06, 0) - 0.55 * np.maximum(-q[:, 1] - 0.085, 0)

    def collar(self, p):
        n = (p - self.neck) @ self.tilt.T
        return n[:, 1]

    def helmet(self, p):
        e, o, c = self.egg(p), self.open(p), self.collar(p)
        d = smax(np.abs(e) - 0.0045, o, 0.005)
        # The shell runs down into the neck ring.
        n = (p - self.neck) @ self.tilt.T
        rad = np.hypot(n[:, 0], n[:, 2])
        skirt = np.maximum(np.abs(rad - (0.122 + 0.10 * np.maximum(n[:, 1] - 0.018, 0))) - 0.0055, np.abs(n[:, 1] - 0.027) - 0.0125)
        d = smin(smax(d, 0.016 - c, 0.003), skirt, 0.010)
        # A raised frame round the opening.
        rim = np.hypot(o + 0.004, (e - 0.004)) - 0.0085
        d = smin(d, smax(rim, 0.030 - c, 0.004), 0.004)
        ridge = smax(np.abs(e - 0.006) - 0.004, np.abs(p[:, 0]) - 0.020, 0.004)
        return smin(d, smax(ridge, o + 0.030, 0.006), 0.006)

    def helmet_lines(self, q):
        o = self.open(q)
        return np.minimum.reduce([np.abs(o + 0.030), np.abs(np.abs(q[:, 0]) - 0.055) + (o > -0.03) * 1.0, np.abs(self.collar(q) - 0.0405)])

    def seal(self, p):
        e, o, c = self.egg(p), self.open(p), self.collar(p)
        return smax(np.hypot(o - 0.0035, e + 0.001) - 0.0048, 0.034 - c, 0.002)

    def glass(self, p):
        e, o, c = self.egg(p), self.open(p), self.collar(p)
        return smax(smax(np.abs(e + 0.001) - 0.0012, 0.001 - o, 0.0005), 0.030 - c, 0.001)

    def shade(self, p):
        """The sun visor, pushed up over the crown."""
        e, o = self.egg(p, 0.0135), self.open(p)
        q = p - self.head
        up = np.arctan2(q @ self.look, q @ np.cross(self.look, [1.0, 0, 0]) * -1 if np.cross(self.look, [1.0, 0, 0])[1] < 0 else q @ np.cross(self.look, [1.0, 0, 0]))
        return np.maximum.reduce([np.abs(e) - 0.0013, up - 0.86, -up - 0.02, np.abs(q[:, 0]) - 0.128])

    def shade_frame(self, p):
        e = self.egg(p, 0.0135)
        q = p - self.head
        side = np.cross(self.look, [1.0, 0, 0])
        side = side if side[1] > 0 else -side
        up = np.arctan2(q @ self.look, q @ side)
        r = np.hypot(q @ self.look, q @ side)
        edge = np.minimum(np.abs(up - 0.86), np.abs(up + 0.02)) * r
        d = np.hypot(np.maximum(edge - 0.002, 0), e) - 0.0038
        d = smax(d, np.maximum(-up - 0.06, up - 0.90) * r, 0.002)
        # arms down to the pivots
        m = mirror(q)
        a, b = np.array([0.150, 0.000, 0.004]), None
        arm = np.hypot(np.maximum(np.abs(up - 0.42) * r - 0.011 - 0.10 * np.maximum(0.128 - m[:, 0], 0), 0), e) - 0.0042
        d = union(d, np.maximum(arm, 0.116 - m[:, 0]), cylinder(m, (0.140, 0, 0), (0.1665, 0, 0), 0.0275, 0.004))
        return d

    def lamps(self, p):
        q = mirror(p)
        t = np.stack([[1, 0, 0], np.cross(self.look, [1.0, 0, 0]), self.look])
        t[1] = -t[1] if t[1][1] < 0 else t[1]
        c = self.head + [0.163, 0.062, 0.012]
        d = box(q, c, (0.0135, 0.026, 0.024), 0.006, t)
        for y in (0.0115, -0.0115):
            d = smax(d, -cylinder(q, c + t[2] * 0.020 + t[1] * y, c + t[2] * 0.03 + t[1] * y, 0.0088), 0.001)
        return smin(d, box(q, c + [-0.012, -0.03, -0.006], (0.010, 0.020, 0.012), 0.004, t), 0.006)

    def bulbs(self, p):
        q = mirror(p)
        t = np.cross(self.look, [1.0, 0, 0])
        t = -t if t[1] < 0 else t
        c = self.head + [0.163, 0.062, 0.012]
        return union(*[cylinder(q, c + self.look * 0.012 + t * y, c + self.look * 0.0215 + t * y, 0.0084, 0.002) for y in (0.0115, -0.0115)])

    def cap(self, p):
        """The cap under the helmet: holds hair, earphones and microphone."""
        face = clay.ellipsoid(p, (0, 0.722, 0.155), (0.070, 0.096, 0.098))
        d = np.abs(self.F.blurred(0.008)(p) - 0.0085) - 0.0022 if not hasattr(self, "_cap") else np.abs(self._cap(p) - 0.0085) - 0.0022
        d = smax(d, -face, 0.004)
        d = smax(d, 0.615 - p[:, 1] + 0.18 * p[:, 2], 0.004)
        q = mirror(p)
        return smin(d, clay.ellipsoid(q, (0.094, 0.735, 0.048), (0.017, 0.036, 0.030)), 0.008)

    def microphone(self, p):
        return union(tube(p, clay.curve([(0.098, 0.715, 0.062), (0.094, 0.690, 0.105), (0.070, 0.672, 0.150), (0.034, 0.666, 0.182)]), 0.0023)[0], clay.ellipsoid(p, (0.030, 0.666, 0.184), (0.010, 0.0065, 0.0065)))

    # --- gloves and boots -----------------------------------------------------------------------------------------
    def glove(self, p):
        arm, sa, _ = self.on_arm(p)
        s, r, _ = self.arm(p)
        B = self.b
        d = self._hand(p) - 0.0044
        # Shells over the knuckles and the finger bones, standing off the back of the hand.
        back = np.cross(B.head["index_01_l"] - B.head["hand_l"], B.head["pinky_01_l"] - B.head["hand_l"])
        back *= np.sign(back[1]) / np.linalg.norm(back)
        pads = np.full(len(p), 1.0)
        for f in ("index", "middle", "ring", "pinky"):
            j = [B.head[f"{f}_0{i}_l"] for i in (1, 2, 3)] + [B.tail[f"{f}_03_l"]]
            for a, b, w in ((j[0], j[1], 0.0078), (j[1], j[2], 0.0066)):
                m, u = (a + b) / 2, (b - a) / np.linalg.norm(b - a)
                n = back - u * (back @ u)
                n /= np.linalg.norm(n)
                e = box(p, m + n * 0.010, (w, np.linalg.norm(b - a) * 0.36, 0.010), 0.003, np.stack([np.cross(u, n), u, n]))
                pads = np.minimum(pads, np.maximum(e, np.abs(self._hand(p) - 0.0062) - 0.0014))
        c = (B.head["index_01_l"] + B.head["pinky_01_l"]) / 2 * 0.62 + B.head["hand_l"] * 0.38
        u = (B.head["middle_01_l"] - B.head["hand_l"]) / np.linalg.norm(B.head["middle_01_l"] - B.head["hand_l"])
        n = back - u * (back @ u)
        n /= np.linalg.norm(n)
        e = box(p, c + n * 0.014, (0.031, 0.022, 0.016), 0.008, np.stack([np.cross(u, n), u, n]))
        pads = np.minimum(pads, smax(e, np.abs(self._hand(p) - 0.0070) - 0.0018, 0.0015))
        self.back = back
        cuff = np.maximum.reduce([self.S(p) - 0.0185, s - (WRIST + 0.040), WRIST + 0.006 - s])
        d = smin(smax(d, WRIST + 0.012 - s, 0.002), cuff, 0.008)
        return smin(d, pads, 0.0012) + np.where(p[:, 0] > 0.30, 0, 1.0)

    def sole(self, p, grow, lo, hi, r=0.004):
        flat = p.copy()
        flat[:, 1] = -0.782
        o = self._foot(flat) - grow
        x, y = o + r, np.abs(p[:, 1] - (lo + hi) / 2) - (hi - lo) / 2 + r
        return np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - r

    def boot(self, p):
        d = self._foot(p) - 0.0155 - 0.006 * step(-0.70, -0.78, p[:, 1]) * step(0.08, 0.16, p[:, 2])
        d = smax(d, p[:, 1] - SHIN - 0.004, 0.004)
        d = smax(d, -0.800 - p[:, 1], 0.003)
        top = np.maximum(np.abs(self.S(p) - 0.0265) - 0.0035, np.abs(p[:, 1] - SHIN + 0.008) - 0.014)
        tongue = smax(np.abs(self._foot(p) - 0.0195) - 0.004, np.maximum(np.abs(p[:, 0] - 0.222) - 0.021, 0.045 - p[:, 2] - 0.35 * (p[:, 1] + 0.745)), 0.005)
        tongue = smax(tongue, np.maximum(p[:, 1] + 0.665, -0.764 - p[:, 1]), 0.004)
        return smin(smin(d, top, 0.006), tongue, 0.004) + np.where(p[:, 0] > 0.05, 0, 1.0)

    def boot_lines(self, q0):
        q = mirror(q0)
        toe = q[:, 2] - 0.128 + 0.5 * np.maximum(-0.755 - q[:, 1], 0)
        heel = -q[:, 2] - 0.012 - 0.35 * np.maximum(q[:, 1] + 0.76, 0) + (q[:, 1] > -0.69) * 1.0
        return np.minimum.reduce([np.abs(toe), np.abs(heel), np.abs(q[:, 1] + 0.786)])

    def soles(self, p):
        d = union(self.sole(p, 0.0235, -0.829, -0.806), self.sole(p, 0.0205, -0.808, -0.788))
        tread = 0.5 + 0.5 * np.cos(2 * np.pi * p[:, 2] / 0.021)
        o = self._foot(np.column_stack([p[:, 0], np.full(len(p), -0.782), p[:, 2]]))
        bite = np.maximum(p[:, 1] + 0.8205, (0.55 - tread) * 0.01)
        return smax(d, -np.maximum(bite, -0.004 - 0 * o), 0.0012) + np.where(p[:, 0] > 0.05, 0, 1.0)

    def boot_straps(self, p):
        """Two straps over the instep and a pull tab at the heel."""
        t = self.boot(p) + 0.0230  # they hug the boot, not the foot
        d = np.full(len(p), 1.0)
        ankle = (p[:, 1] + 0.690 + 0.10 * (p[:, 2] - 0.045)) / np.hypot(1, 0.10)
        instep = (p[:, 2] - 0.088 - 0.42 * (p[:, 1] + 0.720)) / np.hypot(1, 0.42)  # down to the sole on both sides
        for s, w in ((ankle, 0.0095), (instep, 0.0110)):
            d = np.minimum(d, np.maximum(np.abs(t - 0.0245) - 0.0016, np.abs(s) - w))
        d = np.maximum(d, -0.790 - p[:, 1])
        tab = np.maximum.reduce([np.abs(t - 0.0245) - 0.0020, np.abs(p[:, 0] - 0.221) - 0.0085, np.abs(p[:, 1] + 0.690) - 0.034, p[:, 2] + 0.02])
        return np.minimum(d, tab) + np.where(p[:, 0] > 0.05, 0, 1.0)


class Soft:
    """White outer cloth, ribbed dark stretch where it bends."""

    def __init__(self, suit):
        self.s, self.w, self.k = suit, lin(WHITE), lin(DARK)

    def relief(self, q, s):
        m = mirror(q)
        trunk = self.s.dark(m) * (1 - step(0.4, 0.6, self.s.on_arm(m)[0])) * (q[:, 1] > 0)
        return self.s.soft_relief(q, s) + 0.0012 * trunk * np.abs(np.sin(np.pi * q[:, 1] / 0.0068)) ** 0.7 + 0.00025 * fbm(q, 60.0, 3, 8)

    def colour(self, q, s, h, slope):
        m = mirror(q)
        d = self.s.dark(m)
        wide, mid, fine = fbm(q, 4.0, 3, 1), fbm(q, 22.0, 3, 2), fbm(q, 420.0, 2, 3)
        c = self.w * (1 + 0.035 * wide + 0.03 * mid + 0.05 * fine)[:, None]
        # Grey where hands, knees and seats rub; grime in the folds and down at the boots.
        knee = step(-0.25, -0.34, m[:, 1]) * step(-0.52, -0.42, m[:, 1]) * step(0.02, 0.08, s["rn"][:, 2])
        low = step(-0.44, -0.66, m[:, 1]) * 0.5
        rub = np.clip((0.35 * knee + low) * (0.6 + 0.6 * mid) + 0.10 * step(0.2, 0.8, wide), 0, 1)
        c = mix(c, lin("#8b8378"), 0.45 * rub)
        c = mix(c, lin("#6d665d"), 0.55 * np.clip(1 - s["ao"], 0, 1) ** 1.3 + 0.18 * step(0.5, 1.6, slope))
        k = self.k * (1 + 0.15 * mid + 0.1 * fine)[:, None]
        c = mix(c, k, d)
        r = 0.80 + 0.04 * mid - 0.10 * d
        return np.clip(c, 0.004, 0.88), np.clip(r, 0.3, 1), np.zeros(len(q))


class Glove:
    def __init__(self, suit):
        self.s, self.k = suit, lin("#34363a")
        b = suit.b
        names = [f"{f}_0{i}_l" for f in ("index", "middle", "ring", "pinky", "thumb") for i in (1, 2, 3)]
        self.j = np.array([b.head[n] for n in names])
        self.back = np.array([0.55, 0.62, 0.55])

    def relief(self, q0, s):
        q = mirror(q0)
        sa = self.s.arm(q)[0]
        n = s["rn"] * np.where(q0[:, :1] < 0, [[-1, 1, 1]], 1)
        u, v = frame_uv(q, n)
        d = np.linalg.norm(q[:, None] - self.j[None], axis=2).min(1)
        palm = step(0.15, 0.5, -n @ self.s.back)
        ribs = (1 - palm) * np.exp(-((d / 0.010) ** 2)) * 0.0006 * np.abs(np.sin(np.pi * d / 0.0030))
        a, b = u / 0.0040, v / 0.0040
        grip = np.cos(2 * np.pi * (a + b)) * np.cos(2 * np.pi * (a - b))
        cuff = step(WRIST + 0.045, WRIST + 0.036, sa)
        return ribs + 0.0006 * palm * step(-0.2, 0.3, grip) * (1 - cuff) + 0.0014 * cuff * np.abs(np.sin(np.pi * sa / 0.0075)) + 0.0003 * fbm(q, 120.0, 3, 4) + groove(sa - WRIST - 0.042, 0.0016, 0.001)

    def colour(self, q0, s, h, slope):
        q = mirror(q0)
        t, f = fbm(q, 40.0, 3, 5), fbm(q, 300.0, 2, 6)
        c = self.k * (1 + 0.15 * t + 0.1 * f)[:, None]
        pad = step(0.0054, 0.0066, self.s._hand(q)) * (self.s.arm(q)[0] > WRIST + 0.045)
        c = mix(c, lin("#5d6165"), pad * 0.9)
        c = mix(c, lin("#8e9396"), 0.5 * step(0.25, 0.6, s["bend"] + 0.2 * f) * pad)
        c = mix(c, lin("#141517"), 0.7 * np.clip(1 - s["ao"], 0, 1))
        return np.clip(c, 0.004, 0.9), np.clip(0.60 + 0.08 * t - 0.14 * pad, 0, 1), np.zeros(len(q))


def parts(s: Suit, want=None):
    s._cap, s._hand, s._foot = s.F.blurred(0.008), s.F.blurred(0.003), s.F.blurred(0.010)
    j = {}
    H = s.hard
    if "body" in want:
        j["body"] = [
            s.soft(),
            H("rings", s.rings, LO, HI, 0.0017, "steel", 7000, 1.2),
            H("armband", s.arm_rings, (0.15, 0.2, -0.2), (0.45, 0.6, 0.3), 0.0016, "orange", 1100, 1.0, True),
            H("cuffunit", s.cuff_unit, (0.25, 0.20, -0.05), (0.50, 0.42, 0.24), 0.0010, "cuff", 1800, 1.5),
            H("straps", s.straps, (-0.34, -0.60, -0.2), (0.34, 0.16, 0.28), 0.0013, "strap", 2200),
            H("buckles", s.buckles, (0.05, -0.60, 0.0), (0.30, 0.10, 0.26), 0.0011, "orange", 420, 1.2, True),
            H("boots", s.boot, (0.10, -0.83, -0.14), (0.35, -0.58, 0.28), 0.0022, "boot", 3200, 1.1, True),
            H("soles", s.soles, (0.10, -0.85, -0.14), (0.35, -0.76, 0.28), 0.0018, "rubber", 1800, 0.8, True),
            H("bootstraps", s.boot_straps, (0.10, -0.83, -0.14), (0.35, -0.60, 0.28), 0.0013, "orange", 1100, 1.0, True),
        ]
    if "shell" in want:
        j["shell"] = [
            H("chest", s.chest, (-0.2, 0.15, -0.16), (0.2, 0.62, 0.26), 0.0019, "shell", 9000, 1.15),
            H("pack", s.pack, (-0.16, 0.19, -0.23), (0.16, 0.62, -0.04), 0.0017, "pack", 7000),
            H("fittings", s.fittings, (0.03, 0.18, -0.22), (0.20, 0.64, 0.25), 0.0012, "steel", 2600, 1.1, True),
            H("hoses", s.hoses, (0.04, 0.18, -0.16), (0.24, 0.32, 0.27), 0.0015, "rubber", 3000, 0.9, True),
            H("control", s.control, (-0.05, 0.27, 0.12), (0.05, 0.45, 0.28), 0.0008, "control", 3600, 1.9),
            H("buttons", s.buttons, (-0.05, 0.27, 0.12), (0.05, 0.45, 0.28), 0.0006, "orange", 900, 2.0),
            H("latches", s.latches, (-0.24, 0.08, -0.17), (0.24, 0.64, 0.28), 0.0013, "orange", 3200, 1.2),
        ]
    if "gloves" in want:
        j["gloves"] = [H("glove", s.glove, (0.30, 0.08, 0.05), (0.56, 0.32, 0.38), 0.0015, "glove", 7000, 1.0, True)]
    if "helmet" in want:
        j["helmet"] = [
            H("helmet", s.helmet, (-0.19, 0.57, -0.14), (0.19, 0.94, 0.26), 0.0018, "helmet", 9000),
            H("seal", s.seal, (-0.17, 0.60, 0.0), (0.17, 0.93, 0.26), 0.0014, "rubber", 2200, 0.7),
            H("visorframe", s.shade_frame, (-0.19, 0.68, -0.05), (0.19, 0.95, 0.26), 0.0014, "helmet2", 3600),
            H("sunvisor", s.shade, (-0.15, 0.74, -0.03), (0.15, 0.94, 0.25), 0.0009, "gold", 1800, 0.7),
            H("lamps", s.lamps, (0.12, 0.74, 0.02), (0.20, 0.86, 0.13), 0.0010, "helmet2", 900, 1.1, True),
            H("bulbs", s.bulbs, (0.14, 0.76, 0.05), (0.19, 0.84, 0.12), 0.0010, "bulb", 300, 1.0, True),
        ]
    if "cap" in want:
        j["cap"] = [H("cap", s.cap, (-0.13, 0.59, -0.08), (0.13, 0.90, 0.21), 0.0017, "cap", 4200), H("microphone", s.microphone, (0.01, 0.64, 0.04), (0.12, 0.73, 0.21), 0.0009, "rubber", 500)]
    if "visor" in want:
        j["visor"] = [H("visor", s.glass, (-0.17, 0.60, 0.0), (0.17, 0.93, 0.26), 0.0008, "glass", 2400)]
    return j


def paints(s: Suit):
    bolts = [(s.front(x * sx, y, 0.045)[0], 0.0042) for x, y in ((0.060, 0.535), (0.128, 0.372), (0.128, 0.315), (0.094, 0.222), (0.040, 0.212)) for sx in (1, -1)]

    def display(q):
        """What the chest unit shows: a pressure curve and four bars."""
        a, t = s.unit
        p = (q - a) @ t.T
        x, y = p[:, 0] / 0.0155, (p[:, 1] - 0.026) / 0.0235
        on = (np.abs(x) < 1) & (np.abs(y) < 1) & (p[:, 2] > 0.010) & (p[:, 2] < 0.0165)
        curve = np.exp(-(((y - 0.55 - 0.16 * np.sin(5 * x) * np.exp(-2 * x * x)) / 0.045) ** 2))
        bars = sum(((np.abs(y + 0.12 + 0.22 * i) < 0.06) & (x > -0.82) & (x < w)).astype(float) for i, w in enumerate((0.75, 0.42, 0.66, 0.10)))
        g = np.clip(0.9 * curve * (np.abs(x) < 0.85) + 0.55 * bars, 0, 1) + 0.03
        return (on * g)[:, None] * np.array([0.45, 0.85, 0.95])

    def wrist(q):
        """Time left, as a ring of ticks, and two lines under it."""
        if not hasattr(s, "cuff"):
            return np.zeros((len(q), 3))
        a, t = s.cuff
        p = (q - a) @ t.T
        x, y = p[:, 0] / 0.0155, p[:, 1] / 0.0155
        on = (np.abs(p[:, 0]) < 0.0160) & (np.abs(p[:, 1]) < 0.0230) & (p[:, 2] > 0.0065) & (p[:, 2] < 0.0092)
        r_, w = np.hypot(x, y + 0.35), np.arctan2(y + 0.35, x)
        ring = (np.abs(r_ - 0.72) < 0.09) * (np.mod(w / (2 * np.pi) * 24, 1) < 0.6) * (w > -2.3)
        bars = ((np.abs(y - 0.85) < 0.05) & (np.abs(x) < 0.7)) | ((np.abs(y - 1.12) < 0.05) & (x > -0.7) & (x < 0.2))
        return (on * (0.03 + 0.85 * ring + 0.5 * bars))[:, None] * np.array([0.45, 0.85, 0.95])

    shell_bolts = bolts
    return {
        "soft": Soft(s), "glove": Glove(s),
        "steel": Hard(STEEL, 0.30, 1.0, wear=0.25, under="#c9ccce", under_metal=1.0, dirt=0.5),
        "orange": Hard(ORANGE, 0.48, 0.0, wear=0.55, under="#6b3a1c"),
        "strap": Webbing("#4a4c4f"),
        "boot": Hard("#3a3c3f", 0.66, 0.0, lines=s.boot_lines, grain=0.00012, wear=0.35, under="#77797a", tint=lambda q, c: mix(c, lin(SHELL), step(0.0, 0.002, mirror(q)[:, 2] - 0.128 + 0.5 * np.maximum(-0.755 - q[:, 1], 0)))),
        "rubber": Hard("#222326", 0.74, 0.0, grain=0.0001, wear=0.25, under="#4b4c4e"),
        "shell": Hard(SHELL, 0.36, 0.0, lines=s.chest_lines, bolts=shell_bolts, wear=0.45, under="#7a7f83"),
        "pack": Hard(SHELL, 0.40, 0.0, lines=s.pack_lines, extra=s.pack_relief, wear=0.45, under="#7a7f83", bolts=[(s.PACK + [x, y, -0.0655], 0.0038) for x in (-0.034, 0.034) for y in (0.110, -0.122)]),
        "control": Hard("#3b3f44", 0.42, 0.0, wear=0.4, under="#8b9094", glow=display),
        "cuff": Hard("#3b3f44", 0.42, 0.0, wear=0.4, under="#8b9094", glow=wrist),
        "helmet": Hard("#d3d6d4", 0.27, 0.0, lines=s.helmet_lines, wear=0.3, under="#8b9094"),
        "helmet2": Hard("#d9dbd8", 0.34, 0.0, wear=0.4, under="#8b9094"),
        "gold": Hard("#3a2a16", 0.09, 0.85, grain=0.0, wear=0.0, dirt=0.05),
        "bulb": Hard("#f4f6f4", 0.12, 0.0, grain=0.0, wear=0.0, dirt=0.0, glow=lambda q: np.full((len(q), 3), 0.85)),
        "glass": Hard("#eef3f5", 0.04, 0.0, grain=0.0, wear=0.0, dirt=0.0),
        "cap": Ribbed("#8f9498", lambda q: q[:, 0], 0.0062, 0.0007),
    }


SIZES = {"body": 4096, "shell": 4096, "gloves": 2048, "helmet": 2048, "cap": 1024, "visor": 256}


def build(out: Path, pack: Path, which, scale=1.0):
    s = Suit(Body(pack, out.parent))
    s.fine = scale >= 1
    for name, ps in parts(s, which).items():
        t = time.time()
        if name == "shell":
            s.control(np.zeros((1, 3)))
        make.garment(f"suit-{name}", ps, paints(s) if name != "cap" else paints(s), out, max(int(SIZES[name] * scale), 128), glow=name in ("body", "shell", "helmet"))
        print(f"  suit-{name}: {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    build(out, Path(sys.argv[2]), sys.argv[3].split(","), float(sys.argv[4]) if len(sys.argv) > 4 else 1.0)
