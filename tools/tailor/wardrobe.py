"""
Everyday clothes, each one a `Cut`: how wide it is, where it ends, how it closes and what is sewn on. One pattern for
jackets, tunics, coats, vests, coveralls and trousers; the cloth simulation makes the folds.

    python -m tools.tailor.wardrobe <out> <human pack> <name,name or all> [scale]
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from tools.beasts import mesh
from tools.beasts.skin import fbm, step
from tools.tailor import cloth, make
from tools.tailor.body import Body, mirror
from tools.tailor.clay import box, smax, smin, surface, union
from tools.tailor.looks import Hard
from tools.tailor.make import Part, lin
from tools.tailor.suit import Suit
from tools.tailor.weave import frame_uv, groove, mix, seam, sew, weave

LO, HI = (-0.66, -0.84, -0.34), (0.66, 0.72, 0.46)
WAIST = 0.118


@dataclass(frozen=True)
class Bit:
    """Something sewn on. `place` is front, back, sleeve or leg; u, v its middle there in metres (x and y on the trunk,
    round the limb and down it on sleeve and leg); `side` 1 the wearer's left, -1 the right, 0 both."""

    kind: str  # patch, pocket, welt, zip, tab, lap, ring
    place: str
    u: float
    v: float
    w: float = 0.1
    h: float = 0.1
    turn: float = 0.0
    side: int = 1
    colour: str | None = None
    r: float = 0.006


@dataclass(frozen=True)
class Cut:
    name: str
    kind: str = "top"  # top, legs or all (one piece)
    colour: str = "#5d7486"
    second: str = "#3a3f46"
    panels: tuple = ()  # where the second colour goes: yoke, sides, sleeves, knees, seat, collar, cuffs
    fabric: str = "twill"  # twill, wool, shell, quilt, linen, knit
    ease: tuple = (0.016, 0.013, 0.014)  # metres off the skin: trunk, sleeve, leg
    hem: float = -0.045  # where a top ends
    ankle: float = -0.700  # where legs end
    top: float = 0.122  # where trousers begin
    sleeve: float | None = 0.438  # metres down the arm
    collar: float = 0.034  # its height up the neck; below 0 a neckline
    split: float = 0.0  # how wide the collar falls open
    fall: float = 0.0  # a turned-down collar this wide
    open: tuple | None = None  # half the gap in front at the collar and at the hem
    vee: float = 0.0  # depth of a V neckline
    flare: float | None = None  # half the width of the hem
    taper: float = 0.0  # drawn in at the waist
    long: tuple = (1.03, 1.05, 1.05)  # spare length that makes the folds
    full: float = 1.012  # spare width
    sway: float = 0.0  # more of it towards the hem of a skirt
    cuff: float = 0.0  # wider at the ankle, to fall over a boot
    pad: float = 0.0  # built-up shoulders
    bib: tuple | None = None  # an apron: half width at the chest and at the hips; only the front stays
    gather: tuple = (True, True)  # cuffs and ankles hold the cloth in
    stiff: float = 0.35
    seams: tuple = ("arm", "side", "yoke", "sleeve", "legs")
    bits: tuple = ()
    parts: tuple = ()  # belt, fleetbelt, toolbelt, kneepads, gaiters, harness
    wear: float = 0.5
    dirt: float = 0.0
    triangles: int = 9000
    size: int = 2048
    says: str = ""


ORANGE, GREY, REFLECT = "#cf6420", "#8b9298", "#b9bec2"
HIVIS = "#e0641c"
SLEEVE_PATCH = Bit("patch", "sleeve", 0.0, 0.085, 0.058, 0.085, colour=GREY, side=0)
CUTS = [
    # On board
    Cut("flight-coverall", "all", "#8795a3", "#6f7c8a", ("collar",), ease=(0.022, 0.018, 0.020), ankle=-0.680, cuff=0.004, taper=0.010, long=(1.05, 1.07, 1.07), full=1.02, stiff=0.28,
        bits=(Bit("zip", "front", -0.022, 0.235, 0.02, 0.62, 9.0), Bit("pocket", "front", 0.085, 0.395, 0.095, 0.085), SLEEVE_PATCH, Bit("zip", "leg", -0.03, 0.235, 0.02, 0.15, 12.0, side=0), Bit("patch", "leg", 0.0, 0.420, 0.135, 0.150, side=0),
              Bit("tab", "front", -0.070, 0.512, 0.011, 0.030, 9.0, colour=ORANGE), Bit("welt", "front", -0.108, 0.030, 0.090, 0.012, 35.0, side=-1), Bit("welt", "front", 0.108, 0.030, 0.090, 0.012, -35.0)),
        parts=("belt",), triangles=15000, size=4096, says="Flight coverall of a ship's crew: pale blue, slanting zip, webbing belt."),
    Cut("work-coverall", "all", "#3d4145", "#4a4d50", ("knees",), ease=(0.025, 0.021, 0.024), ankle=-0.680, cuff=0.004, sleeve=0.375, taper=0.012, long=(1.05, 1.06, 1.08), full=1.02, stiff=0.28, split=0.5, collar=0.036,
        bits=(Bit("zip", "front", 0.0, 0.33, 0.02, 0.44), Bit("pocket", "front", 0.085, 0.390, 0.095, 0.095, side=0), Bit("tab", "front", 0.0, 0.500, 0.010, 0.026, colour=ORANGE), SLEEVE_PATCH, Bit("pocket", "leg", -0.105, 0.260, 0.110, 0.140, side=0), Bit("ring", "sleeve", 0, 0.355, 0, 0.040, colour="#85857c")),
        parts=("toolbelt", "kneepads"), triangles=17000, size=4096, wear=0.8, dirt=0.45, says="Engineer's coverall: dark, rolled sleeves, knee pads, tool belt."),
    Cut("crew-jacket", "top", "#50606e", "#414f5c", ("collar",), fabric="wool", ease=(0.021, 0.015, 0.014), hem=0.035, collar=0.040, open=(0.022, 0.085), stiff=0.6, long=(1.012, 1.035, 1.0), pad=0.005, gather=(False, False),
        bits=(Bit("pocket", "front", 0.108, 0.395, 0.080, 0.085), SLEEVE_PATCH, Bit("zip", "sleeve", 0.055, 0.385, 0.02, 0.09), Bit("tab", "front", 0.050, 0.515, 0.009, 0.050, 4.0, colour=ORANGE), Bit("tab", "sleeve", 0.03, 0.420, 0.014, 0.03, colour=ORANGE), Bit("welt", "front", -0.110, 0.300, 0.080, 0.012, 24.0, side=-1)),
        seams=("arm", "side", "yoke", "sleeve", "princess"), says="Short jacket of a captain or officer, worn open."),
    Cut("medic-tunic", "top", "#d3d4d0", "#aeb4b6", ("collar",), fabric="linen", ease=(0.019, 0.016, 0.014), hem=-0.170, sleeve=0.345, collar=0.034, split=0.25, flare=0.245, stiff=0.45, long=(1.02, 1.04, 1.0), gather=(False, False),
        bits=(Bit("lap", "front", 0.018, 0.25), Bit("patch", "front", 0.090, 0.440, 0.085, 0.016), Bit("welt", "front", 0.115, 0.040, 0.095, 0.011, -10.0, side=0), Bit("tab", "front", 0.072, 0.040, 0.008, 0.030, colour=ORANGE, side=0), SLEEVE_PATCH), seams=("arm", "side", "yoke", "sleeve", "princess"), triangles=10000, wear=0.25, says="Medic's tunic: white, hip long, three-quarter sleeves."),
    Cut("padded-vest", "top", "#44505c", "#39434d", ("collar",), fabric="quilt", ease=(0.024, 0.014, 0.014), hem=0.0, sleeve=None, collar=0.042, open=(0.022, 0.060), stiff=0.5, long=(1.02, 1.0, 1.0), gather=(False, False),
        bits=(Bit("patch", "front", -0.100, 0.430, 0.075, 0.040, colour=GREY, side=-1), Bit("zip", "front", 0.090, 0.400, 0.02, 0.10), Bit("tab", "front", 0.090, 0.345, 0.010, 0.024, colour=ORANGE)), seams=("side",), triangles=7000, says="Quilted vest, worn open over a shirt."),
    # Solar Fleet
    Cut("fleet-tunic", "top", "#a4b8a6", "#8fa593", (), fabric="wool", ease=(0.020, 0.015, 0.014), hem=-0.055, collar=0.040, split=0.45, flare=0.228, taper=0.012, pad=0.008, stiff=0.65, long=(1.012, 1.035, 1.0), gather=(False, False), seams=("arm", "side", "sleeve", "princess"),
        bits=(Bit("lap", "front", 0.010, 0.25), Bit("welt", "front", 0.108, 0.012, 0.100, 0.010, -30.0, side=0), Bit("welt", "front", 0.095, 0.410, 0.090, 0.011, 8.0), Bit("rank", "collar", 0.040, 0.016, 0.026, 0.012, side=0)), parts=("fleetbelt",), triangles=10000, says="Service tunic of the Solar Fleet: pale green, belt embroidered in gold."),
    Cut("fleet-field-jacket", "top", "#98ab98", "#879b88", (), ease=(0.023, 0.018, 0.014), hem=-0.075, collar=0.040, split=0.50, flare=0.235, taper=0.010, long=(1.035, 1.06, 1.0), full=1.018, stiff=0.3, seams=("arm", "side", "yoke", "sleeve"),
        bits=(Bit("lap", "front", 0.014, 0.25), Bit("pocket", "front", 0.090, 0.400, 0.100, 0.095, side=0), Bit("pocket", "front", 0.100, 0.022, 0.110, 0.110, side=0), Bit("pocket", "sleeve", 0.0, 0.095, 0.075, 0.090, side=0), Bit("rank", "collar", 0.040, 0.016, 0.026, 0.012, side=0)), parts=("fleetbelt",), triangles=11000, says="Field jacket of the Solar Fleet with four pockets."),
    Cut("fleet-greatcoat", "top", "#9fb3a1", "#8fa593", (), fabric="wool", ease=(0.028, 0.022, 0.014), hem=-0.480, collar=0.046, fall=0.050, flare=0.352, taper=0.016, pad=0.010, stiff=0.6, long=(1.01, 1.035, 1.0), sway=0.03, gather=(False, False), seams=("arm", "side", "sleeve", "princess", "back"),
        bits=(Bit("lap", "front", 0.030, 0.25), Bit("welt", "front", 0.125, -0.010, 0.120, 0.014, -20.0, side=0)), parts=("fleetbelt", "fall"), triangles=14000, size=4096, says="Long winter coat of the Solar Fleet."),
    Cut("fleet-trousers", "legs", "#9fb3a1", fabric="wool", ease=(0.012, 0.012, 0.017), ankle=-0.740, cuff=0.006, long=(1.0, 1.0, 1.03), gather=(False, False), stiff=0.6, seams=("legs", "crease"), triangles=6000, says="Pressed trousers of the Solar Fleet."),
    # City
    Cut("wrap-coat", "top", "#b39b7d", "#6d5a4a", (), fabric="wool", ease=(0.030, 0.027, 0.014), hem=-0.300, collar=0.018, vee=0.10, flare=0.285, taper=0.014, stiff=0.45, long=(1.03, 1.05, 1.0), sway=0.03, sleeve=0.410, gather=(False, False), seams=("arm", "side", "sleeve"),
        bits=(Bit("lap", "front", -0.020, 0.25, 0.034, 0.0, -24.0, colour="#8a4a3c"), Bit("ring", "sleeve", 0, 0.392, 0, 0.032, colour="#cdb798")), parts=("sash",), triangles=12000, size=4096, says="Wide wrapped coat with a woven trim, knee long."),
    Cut("wrap-tunic", "top", "#7f8c74", "#96493a", (), fabric="linen", ease=(0.020, 0.020, 0.014), hem=-0.240, collar=0.010, vee=0.11, flare=0.280, taper=0.012, stiff=0.3, long=(1.03, 1.05, 1.0), full=1.02, sway=0.04, sleeve=0.400, gather=(False, False), seams=("arm", "side", "sleeve"),
        bits=(Bit("lap", "front", -0.016, 0.25, 0.018, 0.0, -28.0, colour="#c8b48e"),), parts=("sash",), triangles=11000, says="Loose linen tunic, wrapped and tied with a sash."),
    Cut("collarless-jacket", "top", "#7b6755", "#5d4c3e", (), fabric="wool", ease=(0.023, 0.017, 0.014), hem=-0.045, collar=0.022, open=(0.020, 0.060), flare=0.222, stiff=0.55, long=(1.015, 1.04, 1.0), gather=(False, False), seams=("arm", "side", "sleeve"),
        bits=(Bit("patch", "front", 0.115, 0.020, 0.090, 0.100, side=0), Bit("patch", "front", 0.105, 0.400, 0.070, 0.075)), says="Plain jacket with a low stand collar, worn open."),
    Cut("shell-jacket", "top", "#6f8a72", "#566e5b", ("yoke", "cuffs"), fabric="shell", ease=(0.025, 0.021, 0.014), hem=0.015, collar=0.050, open=(0.018, 0.045), stiff=0.25, long=(1.05, 1.07, 1.0), full=1.025, taper=0.006,
        bits=(Bit("zip", "front", 0.112, 0.200, 0.02, 0.13, 12.0, side=0), Bit("ring", "sleeve", 0, 0.240, 0, 0.022, colour="#a9b3a4")), says="Light weather jacket."),
    Cut("plain-blazer", "top", "#2c3a56", "#232e45", (), fabric="wool", ease=(0.021, 0.015, 0.014), hem=-0.085, collar=0.024, vee=0.14, flare=0.228, taper=0.006, pad=0.009, stiff=0.65, long=(1.01, 1.03, 1.0), gather=(False, False), seams=("arm", "side", "sleeve", "princess"),
        bits=(Bit("lap", "front", 0.012, 0.25), Bit("welt", "front", 0.112, 0.015, 0.095, 0.014, -6.0, side=0)), triangles=10000, wear=0.2, says="Blazer without lapels for offices and officials."),
    Cut("long-dress", "top", "#70485f", "#5d3a4f", (), fabric="linen", ease=(0.011, 0.009, 0.014), hem=-0.680, sleeve=0.420, collar=-0.004, vee=0.07, flare=0.360, taper=0.004, stiff=0.2, long=(1.0, 1.04, 1.0), full=1.01, sway=0.12, seams=("arm", "side", "sleeve", "waist"), bits=(Bit("ring", "front", 0, WAIST, 0, 0.036, colour="#54334a"),), triangles=14000, size=4096, wear=0.1, says="Long dress with a full, folded skirt."),
    # Venus and the port
    Cut("jungle-jacket", "top", "#b3ab90", "#5e6146", ("yoke", "collar"), fabric="shell", ease=(0.022, 0.018, 0.014), hem=-0.030, sleeve=0.390, collar=0.044, open=(0.022, 0.060), flare=0.220, stiff=0.28, long=(1.045, 1.065, 1.0), full=1.02,
        bits=(Bit("zip", "front", 0.100, 0.400, 0.02, 0.11), Bit("pocket", "front", -0.100, 0.405, 0.080, 0.085, side=-1), Bit("patch", "front", 0.118, 0.040, 0.085, 0.100, side=0)), parts=("harness",), dirt=0.45, wear=0.7, triangles=13000, says="Airy field jacket for the jungle with a chest harness."),
    Cut("rain-shell", "top", "#5c7480", "#475a64", ("yoke",), fabric="shell", ease=(0.030, 0.026, 0.014), hem=-0.160, collar=0.052, flare=0.262, stiff=0.22, long=(1.05, 1.075, 1.0), full=1.03, sway=0.02,
        bits=(Bit("lap", "front", 0.018, 0.25), Bit("pocket", "front", 0.110, 0.000, 0.110, 0.120, side=0)), dirt=0.25, triangles=11000, says="Long rain jacket for wet worlds."),
    Cut("cargo-trousers", "legs", "#5b5a43", "#7d7352", ("knees",), ease=(0.012, 0.012, 0.020), ankle=-0.680, cuff=0.004, long=(1.0, 1.0, 1.08), full=1.02, stiff=0.27, bits=(Bit("pocket", "leg", -0.110, 0.290, 0.120, 0.140, side=0), Bit("welt", "front", 0.118, 0.040, 0.085, 0.012, -50.0, side=0)), dirt=0.45, wear=0.7, triangles=8000, says="Field trousers with leg pockets and knee patches."),
    Cut("jungle-trousers", "legs", "#5b5a43", "#7d7352", ("knees",), ease=(0.012, 0.012, 0.020), ankle=-0.435, cuff=0.0, long=(1.0, 1.0, 1.08), full=1.02, stiff=0.27, bits=(Bit("pocket", "leg", -0.110, 0.255, 0.120, 0.130, side=0), Bit("welt", "front", 0.118, 0.040, 0.085, 0.012, -50.0, side=0)), dirt=0.45, wear=0.7, triangles=8000, says="Field trousers that end inside gaiters (field-boots)."),
    Cut("slim-trousers", "legs", "#33363b", fabric="twill", ease=(0.011, 0.011, 0.012), ankle=-0.715, cuff=0.013, long=(1.0, 1.0, 1.04), gather=(False, False), stiff=0.4, bits=(Bit("welt", "front", 0.118, 0.040, 0.085, 0.012, -50.0, side=0),), triangles=6000, says="Plain narrow trousers, for nearly everything."),
    Cut("port-jacket", "top", HIVIS, "#a7adb0", ("sides", "collar"), fabric="shell", ease=(0.026, 0.021, 0.014), hem=-0.040, collar=0.046, flare=0.226, taper=0.004, stiff=0.3, long=(1.04, 1.06, 1.0), full=1.02,
        bits=(Bit("zip", "front", 0.0, 0.25, 0.02, 0.62), Bit("ring", "front", 0, 0.255, 0, 0.040, colour=REFLECT), Bit("ring", "front", 0, 0.165, 0, 0.040, colour=REFLECT), Bit("ring", "sleeve", 0, 0.215, 0, 0.036, colour=REFLECT), Bit("ring", "sleeve", 0, 0.345, 0, 0.036, colour=REFLECT), Bit("patch", "front", 0.090, 0.420, 0.080, 0.070, colour="#6d777e")), dirt=0.2, triangles=10000, says="Signal jacket of the ground crews at a spaceport."),
    Cut("craft-apron", "top", "#a5865a", "#6d5a3c", (), ease=(0.030, 0.014, 0.014), hem=-0.330, sleeve=None, collar=-0.06, flare=0.265, bib=(0.105, 0.225), taper=0.010, stiff=0.45, long=(1.02, 1.0, 1.0), gather=(False, False), seams=(), bits=(Bit("patch", "front", 0.0, -0.060, 0.260, 0.140),), parts=("apronstraps",), dirt=0.4, wear=0.7, triangles=5000, says="Apron for workshops, kitchens and gardens."),
    # Underneath
    Cut("fine-knit", "top", "#c8c3b6", "#b5b0a2", (), fabric="knit", ease=(0.0065, 0.0065, 0.014), hem=0.075, sleeve=0.445, collar=0.030, long=(1.01, 1.03, 1.0), stiff=0.3, seams=("arm",), triangles=6000, wear=0.0, says="Thin ribbed pullover with a high neck, tucked in."),
    Cut("plain-shirt", "top", "#a9a9a3", "#8d8d87", (), fabric="linen", ease=(0.0080, 0.0090, 0.014), hem=0.075, sleeve=0.365, collar=0.010, long=(1.03, 1.05, 1.0), full=1.015, stiff=0.25, seams=("arm", "sleeve"), bits=(Bit("patch", "front", 0.0, 0.460, 0.030, 0.120),), triangles=6000, wear=0.1, says="Collarless shirt with pushed-up sleeves, tucked in."),
]


def rect(a, b, w, h, r):
    x, y = np.abs(a) - w / 2 + r, np.abs(b) - h / 2 + r
    return np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - r


class Tailor(Suit):
    def __init__(self, body: Body, c: Cut):
        super().__init__(body)
        self.c = c
        self.skirt = c.kind == "top" and c.hem < -0.02

    # --- places ---
    def armhole(self, q):
        """How far past the armhole, out along the arm."""
        return (q[:, 0] - 0.158 - 0.5 * np.maximum(0.45 - q[:, 1], 0)) * 0.9

    def on_arm(self, q):
        s, r, a = self.arm(q)
        return step(-0.012, 0.012, self.armhole(q)) * (q[:, 1] > 0.05), s, a

    def up(self, p):
        """Height along the neck, and how far from its middle."""
        t = (p - self.neck) @ self.tilt.T
        return t[:, 1], np.hypot(t[:, 0], t[:, 2]), t[:, 2]

    # --- the cloth as it is cut ---
    def ease(self, p):
        c, q = self.c, mirror(p)
        arm, sa, _ = self.on_arm(q)
        leg = step(0.0, -0.10, q[:, 1]) if c.kind != "top" else np.zeros(len(q))
        t = c.ease[0] * (1 - arm) * (1 - leg) + c.ease[1] * arm + c.ease[2] * leg
        up, rad, _ = self.up(p)
        near = step(0.11, 0.07, rad)
        t = t - c.taper * np.exp(-(((q[:, 1] - WAIST) / 0.055) ** 2)) * (1 - arm)
        if c.kind != "top":
            t = t + c.cuff * step(-0.54, -0.64, q[:, 1])
        if c.kind == "top" and c.hem > 0.05:  # tucked in
            t = t + (0.0025 - t) * step(0.135, 0.115, q[:, 1]) * (1 - arm)
        if c.pad:
            t = t + c.pad * np.exp(-(((q - [0.158, 0.560, 0.005]) / [0.045, 0.05, 0.06]) ** 2).sum(1))
        return t + near * (step(-0.01, 0.03, up) * (0.012 - c.ease[0]) + np.clip(up, 0, 0.06) * 0.12)

    def hull(self, p):
        c = self.c
        d = self.S(p) - self.ease(p)
        if self.skirt:
            k = np.clip((0.06 - p[:, 1]) / (0.06 - c.hem), 0, 1.2)
            w = c.flare or 0.215
            a, b = 0.183 + (w - 0.183) * k, 0.108 + (w - 0.183) * 0.8 * k
            g = np.hypot(p[:, 0] / a, (p[:, 2] - 0.014 - 0.01 * k) / b)
            d = smin(d, smax((g - 1) * np.minimum(a, b), p[:, 1] - 0.05, 0.03), 0.025)
        return d if c.kind == "top" else self.inseam(p, d)

    def cuts(self, p):
        """Where the shears go: each keeps what is above 0."""
        c, q = self.c, mirror(p)
        arm, sa, _ = self.on_arm(q)
        far = (q[:, 0] > 0.27) & (arm > 0.5)
        if c.kind != "legs":
            yield (c.sleeve - sa if c.sleeve is not None else np.full(len(p), 1.0)) * np.where(far, 1, 0) + np.where(far, 0, 1.0) if c.sleeve is not None else -self.armhole(q) - 0.004
            up, rad, ahead = self.up(p)
            yield np.where(rad < 0.14, c.collar - up, 1.0)
            if c.split:
                yield np.where((ahead > 0) & (rad < 0.14), np.abs(p[:, 0]) - c.split * np.maximum(up + 0.004, -0.001), 1.0)
            if c.vee:
                yield np.where((p[:, 2] > 0.02) & (p[:, 1] > 0.2), np.abs(p[:, 0]) - 0.42 * (p[:, 1] - (0.56 - c.vee)), 1.0)
            if c.open:
                k = np.clip((0.56 - p[:, 1]) / (0.56 - c.hem), 0, 1)
                yield np.where(p[:, 2] > 0.045, np.abs(p[:, 0]) - c.open[0] - (c.open[1] - c.open[0]) * k**1.3, 1.0)
        if c.bib:
            k = step(0.30, 0.10, p[:, 1])
            yield np.where(p[:, 2] > 0.0, c.bib[0] + (c.bib[1] - c.bib[0]) * k - q[:, 0], -1.0)
            yield 0.415 - p[:, 1]
        if c.kind == "top":
            yield p[:, 1] - c.hem - 0.010 * np.clip(-p[:, 2] / 0.1, -1, 1) * (c.hem > -0.02)
        else:
            yield p[:, 1] - c.ankle
        if c.kind == "legs":
            yield c.top + 0.10 * (0.03 - p[:, 2]) - p[:, 1]

    def sewn(self, cell=0.0045):
        c, t = self.c, time.time()
        v, f, _ = surface(self.hull, LO, HI, cell)
        v, f = make.biggest(v, f)
        for i in range(len(list(self.cuts(v)))):
            v, f = make.cut(v, f, list(self.cuts(v))[i])
        v, f = make.biggest(v, f)
        q = mirror(v)
        arm, sa, _ = self.on_arm(q)
        up, rad, _ = self.up(v)
        A, Lg = self.arm, self.leg

        def grow(m, d):
            k = mirror(m)
            arm, sa, _ = self.on_arm(k)
            sl = Lg(k)[0]
            leg = (k[:, 1] < -0.02) & (c.kind != "top")
            e = d * np.where(m[:, :1] < 0, [[-1, 1, 1]], 1)
            ax = np.where((sa < A.len[0])[:, None], (A.p[1] - A.p[0]) / A.len[0], (A.p[2] - A.p[1]) / A.len[1])
            lx = np.where((sl < Lg.len[0])[:, None], (Lg.p[1] - Lg.p[0]) / Lg.len[0], (Lg.p[2] - Lg.p[1]) / Lg.len[1])
            ax = np.where((arm > 0.5)[:, None], ax, np.where(leg[:, None], lx, [[0.0, 1, 0]]))
            x = (e * ax).sum(1) ** 2
            long = np.where(arm > 0.5, c.long[1], np.where(leg, c.long[2], c.long[0]))
            wide = np.where((k[:, 1] < 0.08) & self.skirt, c.full + c.sway * np.clip((0.08 - k[:, 1]) / 0.3, 0, 1), c.full)
            return np.sqrt(x * long**2 + (1 - x) * wide**2)

        ties = [np.where(rad < 0.12, 0.004 - up, 1.0)]
        if c.gather[0] and c.sleeve and c.kind != "legs":
            ties.append(np.where(arm > 0.5, c.sleeve - 0.030 - sa, 1.0))
        if c.gather[1] and c.kind != "top":
            ties.append(v[:, 1] - c.ankle - 0.025)
        if c.kind == "legs" or c.bib or {"belt", "fleetbelt", "toolbelt", "sash"} & set(c.parts) or "waist" in c.seams:
            ties.append(np.where(arm < 0.5, np.abs(v[:, 1] - WAIST) - 0.024, 1.0))
        if c.bib:
            ties.append(0.385 - v[:, 1])
        hold = step(0.010, 0.0, np.minimum.reduce(ties))
        d0 = self.F(v)
        x = cloth.drape(v, f, self.F, np.minimum(0.65 * np.maximum(self.ease(v), 0.004), d0), grow=grow, hold=hold, out=d0 + np.clip(0.75 * self.ease(v), 0.004, 0.014), steps=80, gravity=1.0, damp=0.15, bend=c.stiff)
        x, f, rest = make.thicken(x, f, v, 0.0022, 0.022)
        print(f"    cloth {len(x)} points, {time.time() - t:.0f} s", flush=True)
        return Part("cloth", x, f, rest=rest, n=mesh.normals(x, f), look="cloth", triangles=c.triangles, label=self.charts)

    def charts(self, q0, n):
        q = mirror(q0)
        arm, _, aa = self.on_arm(q)
        al = self.leg(q)[2]
        side = (q0[:, 0] < 0).astype(int)
        leg = (q[:, 1] < -0.06) & (self.c.kind != "top")
        return np.where(arm > 0.5, 10 + side * 2 + (np.cos(aa - 0.95) < 0), np.where(leg, 20 + side * 2 + (np.abs(al) > 1.57), 1 + (n[:, 2] < 0)))

    # --- what is added ---
    def belt_band(self, p, half, thick=0.0016, at=WAIST, more=0.0):
        t = self.S(p) - self.ease(p)
        q = mirror(p)
        return self.band(q, t, at, half, 0.0035 + more, thick, p[:, 1], 0.0008) + np.where((q[:, 0] < 0.24) & (np.abs(p[:, 1] - at) < 0.1), 0, 1.0)

    def at_belt(self, x, out, at=WAIST, back=False):
        z = np.linspace(0.02, 0.30, 400) * (-1 if back else 1)
        q = np.stack([np.full(400, x), np.full(400, at), z], 1)
        d = self.S(q) - self.ease(q)
        return np.array([x, at, np.interp(out, d, z)])

    def buckle(self, p):
        a = self.at_belt(0.0, 0.0065)
        t = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1.0]])
        d = box(p, a, (0.027, 0.0185, 0.0042), 0.003, t)
        return smax(d, -box(p, a + [0, 0, 0.0042], (0.020, 0.0120, 0.0010), 0.001, t), 0.0005)

    def knees(self, p):
        q = mirror(p)
        sl, r, al = self.leg(q)
        t = self.S(p) - self.ease(p)
        o = rect(al * 0.075, sl - 0.425, 0.130, 0.190, 0.045)
        lift = 0.0185 + 0.004 * step(0.0, -0.03, o) + 0.0025 * step(0.004, -0.004, rect(al * 0.075, sl - 0.395, 0.085, 0.075, 0.02)) + 0.0025 * step(0.004, -0.004, rect(al * 0.075, sl - 0.478, 0.085, 0.045, 0.015))
        d = smax(np.abs(t - lift + 0.004) - 0.004, o, 0.004)
        for s in (0.365, 0.485):
            d = union(d, np.maximum(np.abs(t - 0.0150) - 0.0015, np.abs(sl - s) - 0.011))
        return d + np.where((q[:, 1] < -0.1) & (r < 0.14), 0, 1.0)

    def harness(self, p):
        """Webbing over the shoulders and across the chest."""
        q = mirror(p)
        t = self.S(p) - self.ease(p)
        arm = self.on_arm(q)[0]
        trunk = np.where((arm < 0.3) & (q[:, 1] > 0.10), 0, 1.0)
        down = np.maximum(np.abs(q[:, 0] - 0.085 - 0.10 * (0.45 - q[:, 1]) * (p[:, 2] < 0.03)) - 0.0125, 0.16 - q[:, 1])
        chest = np.maximum(np.abs(p[:, 1] - 0.345) - 0.0105, 0.03 - p[:, 2])
        return np.maximum(np.abs(t - 0.0055) - 0.0014, np.minimum(down, chest)) + trunk + np.where((self.up(p)[1] < 0.085) | (q[:, 1] > 0.572), 1.0, 0)

    def apron_straps(self, p):
        q = mirror(p)
        t = self.S(p) - self.ease(p)
        up, rad, ahead = self.up(p)
        over = np.maximum.reduce([np.abs(q[:, 0] - 0.090 + 0.022 * np.clip((q[:, 1] - 0.40) / 0.16, 0, 1)) - 0.011, 0.400 - q[:, 1], up - 0.004, -0.005 - p[:, 2]])
        nape = np.maximum.reduce([np.abs(up + 0.004) - 0.011, ahead - 0.012, rad - 0.11])
        d = np.maximum(np.abs(t + 0.0125) - 0.0014, np.minimum(over, nape)) + np.where(self.on_arm(q)[0] < 0.3, 0, 1.0)
        return np.minimum(d, self.belt_band(p, 0.012))

    def pouches(self, p, where):
        """Pockets that stand off the cloth: (x, y, half width, half height, depth), on the front when x is small, else the hip."""
        t = self.S(p) - self.ease(p)
        q = mirror(p)
        d = np.full(len(p), 1.0)
        for x, y, w, h, deep in where:
            if x < 0.13:
                o = np.where(p[:, 2] > 0.03, rect(q[:, 0] - x, p[:, 1] - y, 2 * w, 2 * h, 0.010), 1.0)
                lid = np.where(p[:, 2] > 0.03, rect(q[:, 0] - x, p[:, 1] - y - h * 0.55, 2 * w + 0.005, h * 0.95, 0.008), 1.0)
            else:
                o = np.where(q[:, 0] > 0.10, rect(p[:, 2] - 0.02, p[:, 1] - y, 2 * w, 2 * h, 0.010), 1.0)
                lid = np.where(q[:, 0] > 0.10, rect(p[:, 2] - 0.02, p[:, 1] - y - h * 0.55, 2 * w + 0.005, h * 0.95, 0.008), 1.0)
            d = np.minimum(d, smax(np.maximum(t - deep, -t), o, 0.008))
            d = np.minimum(d, smax(np.abs(t - deep - 0.0015) - 0.0022, lid, 0.003))
        return d + np.where(self.on_arm(q)[0] < 0.3, 0, 1.0)

    def fallen(self, p):
        """The turned-down half of a collar."""
        c = self.c
        up, rad, ahead = self.up(p)
        t = self.S(p) - self.ease(p)
        drop = np.clip((c.collar - up) / c.fall, 0, 1.3)
        d = np.abs(t - 0.004 - 0.010 * np.sin(np.minimum(drop, 1) * np.pi * 0.6)) - 0.0016
        gap = np.where(ahead > 0, 0.006 + 0.35 * np.maximum(c.collar - up, 0) - np.abs(p[:, 0]), -1.0)
        d = np.maximum.reduce([d, c.collar - c.fall - up - 0.15 * np.maximum(ahead, 0), up - c.collar, gap])
        return d + np.where(rad < 0.15, 0, 1.0)

    def hat(self, p):
        c = np.array([0, 0.768, 0.042])
        tilt = np.array([[1, 0, 0], [0, 0.99, 0.12], [0, -0.12, 0.99]])
        q = (p - c) @ tilt.T
        r = np.hypot(q[:, 0] / 0.088, q[:, 2] / 0.107)
        crown = (r - 1 + 0.10 * np.clip(q[:, 1] / 0.1, 0, 1.2)) * 0.09
        crown = smax(crown, q[:, 1] - 0.098 + 0.012 * np.exp(-((q[:, 0] / 0.02) ** 2)), 0.022)
        crown = np.maximum(np.abs(crown + 0.0015) - 0.0015, 0.018 - q[:, 1])
        wide = np.hypot(q[:, 0] / 0.165, q[:, 2] / 0.182)
        brim = np.maximum(np.abs(q[:, 1] - 0.020 + 0.022 * np.clip(wide - 0.55, 0, 1) ** 2 * 2 - 0.02 * (q[:, 0] / 0.165) ** 2) - 0.0016, np.maximum((wide - 1) * 0.165, (1 - r) * 0.09 - 0.003))
        return smin(crown, brim, 0.006)

    def hard_parts(self):
        c, H = self.c, self.hard
        lo, hi = (-0.26, 0.05, -0.2), (0.26, 0.19, 0.26)
        for p in c.parts:
            if p == "fall":
                yield H("collar", self.fallen, (-0.17, 0.50, -0.14), (0.17, 0.68, 0.20), 0.0012, "cloth", 2600, 1.0)
            if p in ("belt", "fleetbelt", "toolbelt"):
                half = 0.0165 if p != "toolbelt" else 0.021
                yield H("belt", lambda x: self.belt_band(x, half), lo, hi, 0.0013, p, 1500, 1.3)
                yield H("buckle", self.buckle, (-0.05, 0.08, 0.05), (0.05, 0.16, 0.26), 0.0008, "buckle", 500, 1.5)
            if p == "sash":
                yield H("sash", lambda x: self.belt_band(x, 0.027, 0.0022), (-0.26, 0.05, -0.2), (0.26, 0.19, 0.26), 0.0016, "sash", 1700, 1.2)
            if p == "apronstraps":
                yield H("straps", self.apron_straps, (-0.26, 0.08, -0.2), (0.26, 0.64, 0.26), 0.0014, "belt", 2600, 1.0)
            if p == "harness":
                yield H("harness", self.harness, (-0.24, 0.10, -0.14), (0.24, 0.66, 0.24), 0.0014, "belt", 2600, 1.1)
                yield H("pouches", lambda x: self.pouches(x, [(0.085, 0.235, 0.032, 0.042, 0.030)]), (0.02, 0.15, 0.04), (0.16, 0.32, 0.26), 0.0016, "pouch", 900, 1.0, True)
            if p == "toolbelt":
                yield H("tools", lambda x: self.pouches(x, [(0.2, 0.045, 0.048, 0.062, 0.034)]), (0.08, -0.06, -0.09), (0.30, 0.15, 0.13), 0.0016, "pouch", 1000, 1.0, True)
            if p == "kneepads":
                yield H("knees", self.knees, (0.05, -0.58, -0.14), (0.34, -0.24, 0.22), 0.0016, "pad", 2200, 1.0, True)


@dataclass(frozen=True)
class Shoe:
    name: str
    shaft: float = -0.640  # where it ends, up the leg
    thick: float = 0.0085
    sole: tuple = (0.0145, 0.026)  # how far it stands out, how high it is
    laces: int = 8
    lugs: bool = True
    cap: str | None = None
    colour: str = "#3c3e41"
    under: str = "#222326"
    accent: str = "#6a6258"
    gaiter: bool = False
    rough: float = 0.6
    size: int = 2048
    says: str = ""


SHOES = [
    Shoe("crew-boots", cap="#55585b", says="Laced boots for crews and workers, lugged sole."),
    Shoe("dress-boots", shaft=-0.655, thick=0.0088, sole=(0.0115, 0.018), laces=0, lugs=False, colour="#17181a", rough=0.32, accent="#17181a", says="Plain black ankle boots of the fleet."),
    Shoe("street-shoes", shaft=-0.715, thick=0.0075, sole=(0.0140, 0.030), laces=4, lugs=False, colour="#c9c5ba", under="#e4e1d8", accent="#7f8c86", rough=0.75, says="Light street shoes."),
    Shoe("field-boots", thick=0.0095, colour="#4a4231", under="#2a2723", accent="#6b6a4c", gaiter=True, rough=0.8, says="Jungle boots with gaiters to the knee."),
]


class Cobbler(Suit):
    def __init__(self, body, c: Shoe):
        super().__init__(body)
        self.c = c
        self._foot = self.F.blurred(0.008)

    def upper(self, p):
        c = self.c
        t = self._foot(p)
        y = p[:, 1]
        d = t - c.thick - 0.003 * step(-0.72, -0.78, y)
        d = smax(d, y - c.shaft - 0.10 * (0.0 - p[:, 2]) * (c.shaft < -0.70), 0.004)
        d = smax(d, -np.maximum(t - c.thick + 0.0042, c.shaft - 0.035 - y), 0.0015)
        d = smax(d, -0.806 - y, 0.003)
        pad = np.maximum(np.abs(t - c.thick - 0.0010) - 0.0028, np.abs(y - c.shaft + 0.016) - 0.013)
        d = smin(d, pad, 0.004)
        if c.laces:  # the two flaps with the eyelets
            d = smin(d, smax(np.abs(t - c.thick - 0.0012) - 0.0016, self.flaps(p), 0.002), 0.001)
        return d + np.where(p[:, 0] > 0.05, 0, 1.0)

    def climb(self, p):
        """Metres up the instep and the shin, from the toe cap."""
        return ((p[:, 1] + 0.772) + np.maximum(0.118 - p[:, 2], 0) * 0.75) * 0.8

    def middle(self, p):
        return p[:, 0] - 0.222 + 0.02 * (p[:, 1] + 0.745)

    def flaps(self, p):
        x = np.abs(self.middle(p))
        return np.maximum.reduce([np.abs(x - 0.0235) - 0.0095, 0.012 - self.climb(p), 0.035 - p[:, 2] - 0.2 * (p[:, 1] + 0.745), p[:, 1] - self.c.shaft + 0.008])

    def laces(self, p):
        t, s, x = self._foot(p) - self.c.thick, self.climb(p), self.middle(p)
        top = self.climb(np.array([[0.222, self.c.shaft - 0.022, 0.05]]))[0]
        d = np.full(len(p), 1.0)
        for i in range(self.c.laces):
            a = 0.022 + (top - 0.022) * i / max(self.c.laces - 1, 1)
            for turn in (-1, 1):
                off = s - a - turn * 0.16 * x
                d = np.minimum(d, np.hypot(t - 0.0042 - 0.0006 * turn, off) - 0.0015)
        d = np.maximum(d, np.abs(x) - 0.0215)
        eye = np.full(len(p), 1.0)
        for i in range(self.c.laces):
            a = 0.022 + (top - 0.022) * i / max(self.c.laces - 1, 1)
            eye = np.minimum(eye, np.hypot(np.hypot(s - a, np.abs(x) - 0.0215) - 0.0021, t - 0.0032) - 0.0008)
        return np.minimum(d, eye) + np.where((p[:, 0] > 0.05) & (p[:, 2] > 0.02), 0, 1.0)

    def bottom(self, p):
        c = self.c
        o, h = c.sole
        d = self.sole(p, o, -0.829, -0.829 + h)
        if c.lugs:
            d = union(d, self.sole(p, o - 0.003, -0.806, -0.789))
            tread = 0.5 + 0.5 * np.cos(2 * np.pi * p[:, 2] / 0.021)
            d = smax(d, -np.maximum(p[:, 1] + 0.8215, (0.55 - tread) * 0.01), 0.0012)
        else:
            d = smax(d, -(np.maximum(np.abs(p[:, 1] + 0.829 - h * 0.62) - 0.0010, -self.sole(p, o - 0.0015, -0.84, -0.76))), 0.0005)
            d = smax(d, -np.maximum(np.abs(p[:, 2] + 0.008) - 0.012, p[:, 1] + 0.8235), 0.002)
        return d + np.where(p[:, 0] > 0.05, 0, 1.0)

    def gaiter(self, p):
        q, t = p, self.S(p)
        d = smax(np.abs(t - 0.0215 + 0.003 * step(-0.62, -0.72, p[:, 1])) - 0.0015, np.maximum(p[:, 1] + 0.415, -0.752 - 0.25 * np.maximum(p[:, 2] - 0.04, 0) - p[:, 1]), 0.002)
        for y in (-0.430, -0.540, -0.655):
            d = np.minimum(d, np.maximum(np.abs(t - 0.0245 + 0.003 * step(-0.62, -0.72, p[:, 1])) - 0.0016, np.abs(q[:, 1] - y) - 0.010))
        return d + np.where((p[:, 0] > 0.05) & (p[:, 2] < 0.115), 0, 1.0)

    def seams_of(self, q0):
        q = mirror(q0)
        toe, heel = q[:, 2] - 0.120 + 0.5 * np.maximum(-0.755 - q[:, 1], 0), -q[:, 2] - 0.005 - 0.35 * np.maximum(q[:, 1] + 0.76, 0) + (q[:, 1] > -0.69) * 1.0
        return np.where(np.abs(toe) < np.abs(heel), toe, heel)

    def parts(self):
        c, H = self.c, self.hard
        lo, hi = (0.10, -0.84, -0.14), (0.36, min(c.shaft + 0.02, -0.58), 0.28)
        yield H("upper", self.upper, lo, hi, 0.0016, "upper", 2600, 1.2, True)
        yield H("sole", self.bottom, (0.10, -0.85, -0.14), (0.36, -0.76, 0.28), 0.0017, "sole", 1300, 0.8, True)
        if c.laces:
            yield H("laces", self.laces, lo, hi, 0.0009, "lace", 1500, 0.8, True)
        if c.gaiter:
            yield H("gaiter", self.gaiter, (0.06, -0.80, -0.16), (0.36, -0.40, 0.20), 0.0018, "gaiter", 1800, 1.0, True)

    def paints(self):
        c = self.c
        cap = (lambda q, a: mix(a, lin(c.cap), step(0.0, 0.002, mirror(q)[:, 2] - 0.120 + 0.5 * np.maximum(-0.755 - q[:, 1], 0)))) if c.cap else None
        return {"upper": Hard(c.colour, c.rough, 0.0, lines=self.seams_of, grain=0.00016, wear=0.4, under="#8b8a86", tint=cap), "sole": Hard(c.under, 0.75, 0.0, grain=0.0001, wear=0.3, under="#6a6a68"),
                "lace": Hard(c.accent, 0.8, 0.0, grain=0.0001, wear=0.0), "gaiter": Hard("#4f5238", 0.85, 0.0, grain=0.0003, wear=0.4, under="#8b8a6a")}


class Cloth:
    def __init__(self, t: Tailor):
        self.t, self.c = t, t.c
        self.a, self.b = lin(t.c.colour), lin(t.c.second)

    def places(self, q0, s):
        t, q = self.t, mirror(q0)
        arm, sa, aa = t.on_arm(q)
        sl, _, al = t.leg(q)
        leg = (q[:, 1] < -0.06) & (self.c.kind != "top")
        up, rad, ahead = t.up(q0)
        nz = s["rn"][:, 2]
        arm = arm > 0.5
        return dict(q0=q0, q=q, arm=arm, sa=sa, aa=aa, leg=leg, sl=sl, al=al, up=up, neck=(rad < 0.10) & (up > 0.002), trunk=~arm & ~leg, front=q0[:, 2] > 0.030, nz=nz, left=q0[:, 0] > 0, ahead=ahead)

    def local(self, b: Bit, k):
        side = np.ones(len(k["left"]), bool) if b.side == 0 else k["left"] == (b.side > 0)
        if b.place in ("front", "back"):
            x = k["q"][:, 0] if b.side == 0 else k["q0"][:, 0]
            on = ~k["arm"] & (k["front"] == (b.place == "front")) & ~k["neck"]
            x, y = x - b.u, k["q0"][:, 1] - b.v
            if b.side != 0:
                side = on
        elif b.place == "collar":
            on, x, y = k["neck"] & (k["ahead"] > 0), k["q"][:, 0] - b.u, k["up"] - b.v
        elif b.place == "sleeve":
            on, x, y = k["arm"], k["aa"] * 0.055 - b.u, b.v - k["sa"]
        else:
            on, x, y = k["leg"], k["al"] * 0.075 - b.u, b.v - k["sl"]
        t = np.radians(b.turn)
        return x * np.cos(t) + y * np.sin(t), -x * np.sin(t) + y * np.cos(t), on & side

    def ringed(self, b, k):
        """A band sewn right round a sleeve, a leg or the trunk."""
        along, on = {"sleeve": (k["sa"], k["arm"]), "leg": (k["sl"], k["leg"]), "front": (k["q0"][:, 1], k["trunk"])}[b.place]
        return np.where(on, np.abs(along - b.v) - b.h / 2, 1.0)

    def lines(self, k):
        """Seams: distance, metres along, where."""
        q, c, sa, aa = k["q"], self.c, k["sa"], k["aa"]
        w = c.seams
        y = q[:, 1]
        sleeved = c.sleeve is not None and c.kind != "legs"
        if c.kind != "legs":
            if "arm" in w and sleeved:
                yield self.t.armhole(q), y, (q[:, 1] > 0.30) * 1.0
            if "sleeve" in w and sleeved:
                yield (np.abs(aa) - 1.9) * 0.05, sa, k["arm"] * 1.0
                yield sa - (c.sleeve - 0.042), aa * 0.04, k["arm"] * 1.0
            if "side" in w:
                yield q[:, 2] - 0.030, y, k["trunk"] * (q[:, 0] > 0.10) * (y < 0.44)
            if "yoke" in w:
                yield np.where(k["front"], y - 0.478, y - 0.455 - 0.1 * q[:, 0]), q[:, 0], k["trunk"] * (~k["neck"])
            if "princess" in w:
                x = np.interp(y, [-0.9, -0.1, 0.12, 0.30, 0.40, 0.46], [0.125, 0.105, 0.078, 0.090, 0.118, 0.160])
                yield (q[:, 0] - x) * 0.9, y, k["trunk"] * (y < 0.46)
            yield k["up"] - 0.002, q[:, 0], (np.abs(k["up"]) < 0.02) * (self.t.up(k["q0"])[1] < 0.11) * (c.collar > 0)
            if not k["front"].all() and "back" in w:
                yield q[:, 0], y, k["trunk"] * (~k["front"])
        if c.kind != "top":
            if "legs" in w:
                yield (np.abs(k["al"]) - 1.57) * 0.08, k["sl"], k["leg"] * 1.0
                yield q[:, 0], y, (y < 0.10) * (y > -0.10)
            yield y - WAIST, q[:, 0], k["trunk"] * (c.kind == "all")
            if c.kind == "legs":
                yield y - (c.top - 0.040), q[:, 0], k["trunk"] * 1.0
            yield y - c.ankle - 0.035, q[:, 0], k["leg"] * (1.0 if c.gather[1] else 0.4)
        else:
            yield y - c.hem - 0.022, q[:, 0], k["trunk"] * 0.5

    def relief(self, q0, s):
        c, k = self.c, self.places(q0, s)
        u, v = frame_uv(q0, s["rn"])
        pitch = {"knit": 0.0030, "twill": 0.0024, "wool": 0.0030, "shell": 0.0026, "quilt": 0.0026, "linen": 0.0030}[c.fabric]
        h = weave(u, v, pitch, 0.00012, twill=c.fabric == "twill") if c.size * self.t.scale >= 4096 else 0.00010 * fbm(q0, 420.0, 2, 9)
        if c.fabric == "knit":  # ribs down the trunk and the sleeves, a welt at hem, cuffs and neck
            x = np.where(k["arm"], k["aa"] * 0.05, q0[:, 0] * (1 + 0.4 * (np.abs(s["rn"][:, 2]) < 0.5)) + (np.abs(s["rn"][:, 2]) < 0.5) * q0[:, 2])
            h = h + 0.0011 * np.abs(np.cos(np.pi * x / 0.0075)) ** 0.7
        h = h + {"wool": 0.00022, "linen": 0.00025}.get(c.fabric, 0.00012) * fbm(q0, 160.0, 3, 8)
        if c.fabric == "quilt":
            at = np.where(k["arm"], k["sa"], q0[:, 1])
            h = h + 0.0042 * np.sqrt(np.clip(1 - (2 * np.mod(at / 0.036, 1.0) - 1) ** 2, 0, 1)) * ~k["neck"]
        if "crease" in c.seams:  # pressed in, front and back of the leg
            d = np.minimum(np.abs(k["al"]), np.pi - np.abs(k["al"])) * 0.075
            h = h + k["leg"] * step(0.10, 0.2, k["sl"]) * 0.0022 * np.exp(-d / 0.004)
        for d, along, on in self.lines(k):
            h = h + on * seam(d, 0.0032, 0.0010, 0.0005)
            for e in (-0.0045, 0.0045):
                h, _ = sew(h, np.where(on > 0.3, d - e, 1.0), along, pitch=0.0042, width=0.0009)
        for b in c.bits:
            x, y, on = self.local(b, k)
            if b.kind == "lap":  # one edge over the other, down the front
                on = on | (k["neck"] & (k["ahead"] > 0))
                h = h + on * 0.0026 * step(-0.0008, 0.0008, -x) * step(-0.09, -0.03, x) + on * groove(x - 0.0012, 0.0025, 0.0016)
                h, _ = sew(h, np.where(on, x + (b.w if b.colour else 0.028), 1.0), y, pitch=0.0042, width=0.0009)
                continue
            if b.kind == "ring":
                d = self.ringed(b, k)
                h = h + 0.0008 * step(0.0008, -0.0008, d) + 0.00025 * (d < 0) * np.cos(2 * np.pi * (x + y) / 0.005)
                h, _ = sew(h, d + 0.003, x, pitch=0.0042, width=0.0009)
                continue
            d = np.where(on, rect(x, y, b.w, b.h, min(b.r, b.w / 2, b.h / 2)), 1.0)
            if b.kind in ("patch", "pocket", "tab", "rank"):
                thick = {"patch": 0.0014, "pocket": 0.0022, "tab": 0.0030, "rank": 0.0020}[b.kind]
                h = h + thick * step(0.0008, -0.0008, d) + groove(np.maximum(d, 0), 0.004, 0.0009) * (d < 0.1)
                if b.kind != "rank":
                    h, _ = sew(h, np.where(d < 0.5, d + (0.0045 if b.kind != "tab" else 0.002), 1.0), x + y, pitch=0.0042, width=0.0009)
                if b.kind == "pocket":
                    flap = np.where(on, rect(x, y - b.h * 0.33, b.w + 0.006, b.h * 0.34, 0.005), 1.0)
                    h = h + 0.0024 * step(0.0008, -0.0008, flap) + groove(np.maximum(flap, 0), 0.004, 0.0014) * (flap < 0.1)
                    h, _ = sew(h, np.where(flap < 0.5, flap + 0.0045, 1.0), x + y, pitch=0.0042, width=0.0009)
            elif b.kind == "welt":
                h = h + 0.0018 * step(0.0008, -0.0008, d) + np.where(on, groove(np.where(np.abs(x) < b.w / 2, y - b.h / 2, 1.0), 0.0022, 0.0030), 0)
            elif b.kind == "zip":
                tape = np.where(on, rect(x, y, 0.020, b.h, 0.002), 1.0)
                teeth = np.where(on & (np.abs(y) < b.h / 2), np.abs(x), 1.0)
                h = h - 0.0012 * step(0.0008, -0.0008, tape) + 0.0022 * step(0.0036, 0.0026, teeth) * (0.55 + 0.45 * np.cos(2 * np.pi * y / 0.0042))
                h, _ = sew(h, np.where(on & (np.abs(y) < b.h / 2), np.abs(x) - 0.0145, 1.0), y, pitch=0.0042, width=0.0009)
        return h

    def second(self, k, q0):
        c, q, y = self.c, k["q"], k["q"][:, 1]
        m = np.zeros(len(q))
        on = {
            "collar": lambda: k["neck"], "yoke": lambda: k["trunk"] & np.where(k["front"], y > 0.478, y > 0.455 + 0.1 * q[:, 0]) & ~k["neck"],
            "sides": lambda: k["trunk"] & (q[:, 0] > np.interp(y, [-0.9, -0.1, 0.12, 0.30, 0.40, 0.46], [0.125, 0.105, 0.078, 0.090, 0.118, 0.160])) & (y < 0.46),
            "sleeves": lambda: k["arm"] & (np.abs(k["aa"]) > 1.9), "cuffs": lambda: k["arm"] & (k["sa"] > (c.sleeve or 9) - 0.042),
            "knees": lambda: k["leg"] & (np.abs(k["al"]) < 0.95) & (np.abs(k["sl"] - 0.43) < 0.095), "seat": lambda: ~k["front"] & (y < 0.06) & (y > -0.12),
        }
        for p in c.panels:
            m = np.maximum(m, on[p]())
        return m

    def colour(self, q0, s, h, slope):
        c, k = self.c, self.places(q0, s)
        wide, mid, fine = fbm(q0, 4.0, 3, 1), fbm(q0, 24.0, 3, 2), fbm(q0, 420.0, 2, 3)
        a = mix(np.broadcast_to(self.a, (len(q0), 3)).copy(), self.b, self.second(k, q0))
        rough = np.full(len(q0), {"wool": 0.92, "knit": 0.93, "shell": 0.55, "quilt": 0.62, "linen": 0.90}.get(c.fabric, 0.84))
        metal = np.zeros(len(q0))
        speck = {"wool": 0.07, "linen": 0.09, "knit": 0.06}.get(c.fabric, 0.07)
        a = a * (1 + 0.05 * wide + 0.04 * mid + speck * fine)[:, None]
        # Seams and edges rub pale; folds and hems hold the dust.
        a = mix(a, np.minimum(a * 1.7 + 0.03, 0.85), c.wear * 0.35 * step(0.15, 0.6, 0.35 * slope - 0.2 + 0.5 * mid))
        for d, _, on in self.lines(k):
            a = mix(a, a * 0.55, 0.7 * (on > 0.3) * np.exp(-((d / 0.0014) ** 2)))
            a = mix(a, a * 1.25, c.wear * 0.4 * (on > 0.3) * np.exp(-(((np.abs(d) - 0.0035) / 0.0018) ** 2)) * step(-0.3, 0.4, mid))
        for b in c.bits:
            x, y, on = self.local(b, k)
            if b.kind == "lap":
                on = on | (k["neck"] & (k["ahead"] > 0))
                if b.colour:
                    trim = on & (x < 0) & (x > -b.w)
                    knot = 0.5 + 0.5 * np.sign(np.cos(2 * np.pi * y / 0.022) + np.cos(2 * np.pi * x / 0.011))
                    a = mix(a, mix(np.broadcast_to(lin(b.colour), a.shape).copy(), self.b, knot * 0.6), trim * 1.0)
                continue
            d = self.ringed(b, k) if b.kind == "ring" else np.where(on, rect(x, y, b.w, b.h, min(b.r, b.w / 2, b.h / 2)), 1.0)
            inside = step(0.0006, -0.0006, d)
            if b.kind == "rank":
                bar = inside * (np.abs(np.abs(y) - 0.0035) < 0.0024)
                a, rough, metal = mix(a, lin("#c9ccce"), bar), np.where(bar > 0.5, 0.3, rough), np.maximum(metal, bar)
            elif b.kind == "zip":
                teeth = on & (np.abs(y) < b.h / 2) & (np.abs(x) < 0.0032)
                tape = on & (np.abs(y) < b.h / 2) & (np.abs(x) < 0.0100)
                a = mix(mix(a, a * 0.45, tape * 1.0), lin("#8f9397"), teeth * 0.9)
                rough, metal = np.where(teeth, 0.35, rough), np.where(teeth, 0.9, metal)
            elif b.colour:
                a = mix(a, lin(b.colour) * (1 + 0.06 * mid + 0.05 * fine)[:, None], inside)
                rough = np.where(inside > 0.5, 0.35 if b.colour == REFLECT else 0.6, rough)
            a = mix(a, a * 0.5, 0.6 * np.exp(-((d / 0.0012) ** 2)))
        if c.dirt:
            low = step(0.0, -0.75, q0[:, 1]) * 0.7 + 0.3 * step(0.30, 0.44, k["sa"]) * k["arm"] + 0.2
            a = mix(a, lin("#4b4032"), c.dirt * np.clip(low * (0.5 + 0.9 * mid + 0.4 * wide), 0, 1))
        a = mix(a, a * 0.35, 0.75 * np.clip(1 - s["ao"], 0, 1) ** 1.2)
        return np.clip(a, 0.003, 0.88), np.clip(rough + 0.05 * mid, 0.2, 1), metal


class Vine:
    """The Solar Fleet's belt: dark leather, a vine embroidered in gold thread between two cords."""

    def __init__(self):
        self.a, self.g = lin("#1f1d1c"), lin("#c79a3c")

    def thread(self, q):
        x = np.arctan2(q[:, 0], q[:, 2] - 0.02) * 0.155
        y = q[:, 1] - WAIST
        w = 2 * np.pi / 0.046
        stem = np.abs(y - 0.0052 * np.sin(w * x)) / np.hypot(1, 0.0052 * w * np.cos(w * x)) - 0.0009
        d = stem
        for sign in (1, -1):  # a curled shoot and two leaves at every bend
            u = np.mod(x + (0 if sign > 0 else 0.023), 0.046) - 0.0115
            a, b = u, y * sign
            r = np.hypot(a - 0.001, b + 0.0015)
            curl = np.where(np.arctan2(b + 0.0015, a - 0.001) > -2.2, np.abs(r - 0.0036) - 0.0007, 1)
            leaf = lambda cx, cy, t: np.hypot(((a - cx) * np.cos(t) + (b - cy) * np.sin(t)) / 2.4, -(a - cx) * np.sin(t) + (b - cy) * np.cos(t)) - 0.0011
            d = np.minimum.reduce([d, curl, leaf(0.0085, 0.0062, 0.7), leaf(-0.0080, 0.0070, -0.7)])
        return np.minimum(d, np.abs(np.abs(y) - 0.0122) - 0.0008), x, y

    def relief(self, q, s):
        d, x, y = self.thread(q)
        on = step(0.0006, -0.0004, d)
        return 0.0009 * on + on * 0.0002 * np.sin(2 * np.pi * (x + y) / 0.0016) + 0.00008 * fbm(q, 300.0, 3, 2)

    def colour(self, q, s, h, slope):
        d, x, y = self.thread(q)
        on = step(0.0005, -0.0005, d) * (s["rn"] @ [0, 1, 0] < 0.5)
        m = fbm(q, 60.0, 3, 4)
        a = mix(self.a * (1 + 0.2 * m)[:, None], self.g * (1 + 0.15 * m)[:, None], on)
        return np.clip(a, 0.003, 0.9), np.where(on > 0.5, 0.38, 0.5), 0.75 * on


def paints(t: Tailor):
    return {"cloth": Cloth(t), "sash": Hard(t.c.second, 0.88, 0.0, grain=0.0005, wear=0.0, lines=lambda q: np.minimum(np.abs(q[:, 1] - WAIST - 0.009 - 0.004 * np.sin(9 * q[:, 0])), np.abs(q[:, 1] - WAIST + 0.010 - 0.004 * np.sin(7 * q[:, 0] + 1)))), "belt": Hard("#26282b", 0.75, 0.0, grain=0.0002, wear=0.3, under="#55585b"), "toolbelt": Hard("#1f2022", 0.7, 0.0, grain=0.0002, wear=0.4, under="#4c4b48"), "fleetbelt": Vine(),
            "buckle": Hard("#4a4c4f", 0.35, 0.9, wear=0.5, under="#a9acb0", under_metal=1.0), "pouch": Hard("#33352f" if t.c.dirt else "#2a2c2f", 0.85, 0.0, grain=0.0004, wear=0.45, under="#77776c"), "pad": Hard("#1e2022", 0.62, 0.0, grain=0.0002, wear=0.6, under="#56585a")}


def build(out, pack, names, scale=1.0):
    b = Body(pack, Path(out).parent)
    for c in CUTS:
        if c.name not in names and names != ["all"]:
            continue
        t0 = time.time()
        t = Tailor(b, c)
        t.scale = scale
        make.garment(c.name, [t.sewn(), *t.hard_parts()], paints(t), out, int(c.size * scale))
        print(f"  {c.name}: {time.time() - t0:.0f} s", flush=True)
    for c in SHOES:
        if c.name in names or names == ["all"]:
            t = Cobbler(b, c)
            make.garment(c.name, list(t.parts()), t.paints(), out, int(c.size * max(scale, 0.5)))
    if "field-hat" in names or names == ["all"]:
        t = Suit(b)
        felt = Hard("#6f6a4c", 0.9, 0.0, lines=lambda q: q[:, 1] - 0.806 - 0.12 * (q[:, 2] - 0.042), grain=0.0005, wear=0.35, under="#a39f80", tint=lambda q, a: mix(a, lin("#3b3a2b"), ((q[:, 1] - 0.768 + 0.12 * (q[:, 2] - 0.042) > 0.0235) & (q[:, 1] - 0.768 + 0.12 * (q[:, 2] - 0.042) < 0.042) & (np.hypot(q[:, 0] / 0.088, (q[:, 2] - 0.042) / 0.107) < 1.12)) * 1.0))
        make.garment("field-hat", [t.hard("hat", lambda p: Tailor.hat(t, p), (-0.20, 0.72, -0.18), (0.20, 0.90, 0.26), 0.0016, "felt", 3200)], {"felt": felt}, out, int(1024 * max(scale, 0.5)))


if __name__ == "__main__":
    o = Path(sys.argv[1])
    o.mkdir(parents=True, exist_ok=True)
    build(o, Path(sys.argv[2]), sys.argv[3].split(","), float(sys.argv[4]) if len(sys.argv) > 4 else 1.0)
