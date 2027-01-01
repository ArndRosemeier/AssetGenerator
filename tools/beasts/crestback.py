"""The crestback: a browser of the Venus jungle, 9 m long and about five tonnes. Its shape and its joints.

Our own animal, not a known species. It walks on four legs like a large iguanodont: weight on the hind legs,
hoofed hands, a deep belly for fermenting leaves, a stiff deep tail. What makes it itself: a low casque over the
nose, a throat pouch it booms with, and a ridge of overlapping plates from the nape to the tail.
"""

from __future__ import annotations

import numpy as np

from tools.beasts.field import Body, unit

# --- joints (x, y, z), left side, metres ------------------------------------------------------------
HIP, KNEE, ANKLE, BALL, TOE = (0.40, 1.92, -1.00), (0.52, 1.14, -0.56), (0.47, 0.52, -1.06), (0.47, 0.13, -0.90), (0.48, 0.03, -0.50)
BLADE, SHOULDER, ELBOW, WRIST, KNUCKLE, FINGER = ((0.27, 2.16, 0.52), (0.46, 1.40, 1.10), (0.49, 1.03, 0.68), (0.43, 0.50, 0.86),
                                                (0.42, 0.16, 0.92), (0.42, 0.03, 1.12))
NECK = [(0, 1.98, 0.80), (0, 2.03, 1.18), (0, 2.16, 1.52), (0, 2.34, 1.82), (0, 2.47, 2.08)]
SPINE = [(0, 2.20, -1.15), (0, 2.26, -0.62), (0, 2.24, -0.10), (0, 2.12, 0.40), (0, 1.98, 0.80)]
TAIL = [(0, 2.16, -1.38), (0, 2.08, -1.95), (0, 1.97, -2.52), (0, 1.84, -3.08), (0, 1.71, -3.62), (0, 1.60, -4.14),
        (0, 1.53, -4.64), (0, 1.49, -5.10), (0, 1.47, -5.55)]

# --- the head's own frame: a along the skull, b up across it, x to the side ------------------------
HEAD_AT = np.array([0.0, 2.50, 2.10])
HEAD_TILT = np.radians(-21.0)
HS = 1.16  # the head's size: everything below is written for a skull one metre long
HF = np.array([0.0, np.sin(HEAD_TILT), np.cos(HEAD_TILT)])
HU = np.array([0.0, np.cos(HEAD_TILT), -np.sin(HEAD_TILT)])


def hp(a, b, x=0.0):
    p = HEAD_AT + (HF * a + HU * b) * HS
    return np.array([x * HS, p[1], p[2]])


EYE = hp(0.315, 0.072, 0.158)
EYE_R = 0.047 * HS
EYE_OUT = unit(np.array([0.90, 0.0, 0.0]) + HU * 0.16 + HF * 0.34)
JAW_HINGE = hp(0.13, -0.085)
JAW_TIP = hp(0.90, -0.165)


def toes(b: Body, name, ball, tip_z, spread, r, hoof, k):
    """Three blunt toes with a soft pad behind them."""
    bx, by, bz = ball
    for i, (dx, reach) in enumerate(((-spread, 0.86), (0.0, 1.0), (spread, 0.86))):
        end = (bx + dx * 1.18, 0.07 * r / 0.1, bz + (tip_z - bz) * reach)
        b.cone(f"{name}.toe{i}", (bx + dx * 0.5, by + 0.01, bz + 0.02), end, r * 1.05, r * 0.80, k=k, mirror=True)
        b.ellipsoid(f"{name}.knuckle{i}", (bx + dx * 0.86, by * 0.5 + 0.055, bz + (tip_z - bz) * reach * 0.52),
                    (r * 0.92, r * 0.8, r * 0.9), k=0.03, mirror=True)
        out = unit((dx * 0.42, -0.10, tip_z - bz))
        b.ellipsoid(f"{name}.nail{i}", np.add(end, out * hoof * 0.50) + [0, 0.010, 0], (r * 0.94, r * 0.84, hoof * 1.12), forward=out, k=0.006, mirror=True)


def ridge(b: Body):
    """The plates down the back: [centre, normal up, along, height, length, thickness]."""
    from tools.beasts.field import distance

    pack, path = b.pack(), []
    for z in np.linspace(1.98, -4.7, 46):  # along the real top of the back
        y = np.linspace(3.4, 1.2, 1101)
        d = distance(pack, np.stack([0 * y, y, 0 * y + z], 1))
        path.append((0, y[np.argmax(d < 0)], z))
    path = np.array(path)
    path[1:-1, 1] = (path[:-2, 1] + 2 * path[1:-1, 1] + path[2:, 1]) / 4
    from scipy.interpolate import CubicSpline
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    cs = CubicSpline(t, path)
    out, s, i = [], 0.06, 0
    rng = np.random.default_rng(5)
    while s < t[-1]:
        u = s / t[-1]
        tall = 0.07 + 0.20 * np.exp(-((u - 0.30) / 0.17) ** 2) + 0.03 * np.exp(-((u - 0.62) / 0.2) ** 2)
        tall *= (1 - 0.55 * u) * rng.uniform(0.86, 1.1)
        long = 0.07 + tall * 0.52
        out.append((cs(s), unit(cs(s, 1)), tall, long, rng.uniform(-0.05, 0.05)))
        s += long * 1.32
        i += 1
    return out


def sculpt() -> Body:
    b = Body()
    # --- trunk: top line, under line, width, all in one skin ---
    def sec(z, top, bottom, half, n=2.1, mid=0.46):
        y = bottom + (top - bottom) * mid
        return [0, y, z, top - y, y - bottom, half, n]

    b.loft("trunk", [
        sec(-2.15, 2.30, 1.90, 0.100, 2.0), sec(-1.90, 2.42, 1.72, 0.220, 2.0), sec(-1.55, 2.58, 1.54, 0.350, 2.0), sec(-1.20, 2.72, 1.36, 0.414, 2.05), sec(-0.80, 2.79, 1.17, 0.495, 2.1),
        sec(-0.35, 2.79, 1.00, 0.590, 2.1), sec(0.10, 2.73, 0.93, 0.630, 2.1), sec(0.50, 2.61, 0.98, 0.576, 2.1), sec(0.85, 2.48, 1.13, 0.450, 2.1),
        sec(1.15, 2.38, 1.34, 0.340, 2.05), sec(1.40, 2.28, 1.60, 0.180, 2.0), sec(1.55, 2.16, 1.80, 0.080, 2.0)], up=(0, 1, 0))
    # Belly hangs a little behind the ribs; the breast is a keel between the forelegs.
    b.ellipsoid("belly", (0, 1.34, -0.12), (0.545, 0.46, 0.84), k=0.30)
    b.ellipsoid("breast", (0, 1.42, 1.02), (0.27, 0.30, 0.42), forward=(0, 0.45, 1), k=0.20)
    # Hip bones under the skin, and the long muscles either side of the spine.
    b.ellipsoid("hook", (0.30, 2.50, -0.72), (0.15, 0.17, 0.36), forward=(0.05, -0.12, 1), k=0.20, mirror=True)
    b.ellipsoid("loin", (0.19, 2.60, -0.12), (0.17, 0.16, 0.80), forward=(0, -0.02, 1), k=0.18, mirror=True)
    b.ellipsoid("behind blade", (0.70, 1.92, 0.36), (0.085, 0.42, 0.15), forward=(0, 0.5, 1), up=(0, 1, -0.5), k=0.22, mirror=True, carve=True)
    for i in range(8):  # ribs, barely there
        z, w = 0.26 - i * 0.125, 0.545 - 0.008 * abs(i - 2)
        b.loft(f"rib{i}", [[w - 0.15, 2.38, z + 0.10, 0.02, 0.02, 0.02, 2], [w + 0.005, 2.12, z + 0.02, 0.032, 0.032, 0.034, 2], [w + 0.040, 1.82, z - 0.07, 0.034, 0.034, 0.036, 2],
                           [w + 0.01, 1.48, z - 0.20, 0.02, 0.02, 0.02, 2]], k=0.085, mirror=True, up=(0, 0, 1))
    # --- tail ---
    keys = []
    for (x, y, z), (up, down, half) in zip([(0, 2.14, -1.25), *TAIL], [(0.58, 0.62, 0.44), (0.52, 0.56, 0.37), (0.43, 0.47, 0.275), (0.345, 0.38, 0.215), (0.275, 0.30, 0.168),
                                                         (0.215, 0.235, 0.130), (0.165, 0.18, 0.100), (0.122, 0.132, 0.076), (0.085, 0.09, 0.054), (0.03, 0.032, 0.022)]):
        keys.append([x, y, z, up, down, half, 1.95])
    b.loft("tail", keys, k=0.22)
    b.ellipsoid("tail.root", (0.25, 2.00, -1.55), (0.20, 0.28, 0.62), forward=(-0.22, -0.02, -1), k=0.22, mirror=True)
    # --- neck ---
    b.loft("neck", [[0, 1.94, 0.35, 0.1, 0.1, 0.1, 2], [0, 1.96, 0.55, 0.42, 0.45, 0.30, 2.1], [0, 1.98, 0.75, 0.56, 0.60, 0.40, 2.1], [0, 2.02, 1.05, 0.47, 0.57, 0.325, 2.1], [0, 2.10, 1.38, 0.40, 0.50, 0.262, 2.1],
                    [0, 2.24, 1.68, 0.325, 0.42, 0.222, 2.1], [0, 2.38, 1.92, 0.275, 0.35, 0.200, 2.1], [0, 2.47, 2.12, 0.215, 0.27, 0.185, 2.1],
                    [0, 2.48, 2.26, 0.12, 0.16, 0.12, 2.1], [0, 2.48, 2.36, 0.04, 0.05, 0.04, 2.1]], k=0.20)
    b.ellipsoid("neck.muscle", (0.155, 2.20, 1.46), (0.10, 0.17, 0.44), forward=(-0.10, 0.45, 1), k=0.14, mirror=True)
    b.cone("neck.cord", (0.20, 1.62, 1.22), hp(0.10, -0.10, 0.12), 0.075, 0.055, k=0.12, mirror=True)
    # --- hind leg ---
    b.ellipsoid("thigh", (0.42, 1.66, -0.84), (0.235, 0.60, 0.44), forward=(0, 0.42, 1), up=(0, 1, -0.42), k=0.18, mirror=True)
    b.ellipsoid("thigh.front", (0.46, 1.48, -0.62), (0.175, 0.44, 0.22), forward=(0, 0.45, 1), up=(0, 1, -0.5), k=0.14, mirror=True)
    b.loft("ham", [[0.36, 2.10, -1.34, 0.10, 0.10, 0.10, 2], [0.39, 1.82, -1.26, 0.20, 0.20, 0.165, 2], [0.42, 1.50, -1.13, 0.20, 0.20, 0.160, 2], [0.455, 1.22, -0.99, 0.15, 0.16, 0.125, 2],
                   [0.48, 1.00, -0.90, 0.10, 0.11, 0.095, 2], [0.49, 0.84, -0.90, 0.05, 0.05, 0.05, 2]], k=0.14, mirror=True, up=(0, 0, 1))
    b.cone("knee", (0.505, 1.22, -0.64), np.add(KNEE, (0.0, -0.03, -0.01)), 0.185, 0.150, k=0.12, mirror=True)
    b.ellipsoid("kneecap", np.add(KNEE, (0.012, 0.03, 0.10)), (0.085, 0.115, 0.07), k=0.07, mirror=True)
    b.loft("shank", [[0.50, 1.42, -0.66, 0.086, 0.086, 0.086, 2.0], [0.505, 1.28, -0.68, 0.182, 0.193, 0.161, 2.0], [0.51, 1.08, -0.70, 0.198, 0.251, 0.184, 2.0], [0.50, 0.86, -0.83, 0.161, 0.214, 0.163, 2.0],
                     [0.485, 0.66, -0.97, 0.116, 0.144, 0.124, 2.0], [0.47, 0.50, -1.045, 0.112, 0.116, 0.118, 2.0], [0.47, 0.40, -1.05, 0.054, 0.054, 0.054, 2]], k=0.11, mirror=True, up=(0, 0, 1))
    b.cone("achilles", (0.495, 0.92, -0.98), (0.47, 0.54, -1.135), 0.075, 0.048, k=0.10, mirror=True)
    b.ellipsoid("heel", (0.47, 0.50, -1.10), (0.092, 0.11, 0.095), k=0.07, mirror=True)
    b.loft("meta", [[0.47, 0.56, -1.05, 0.105, 0.116, 0.110, 2.0], [0.47, 0.40, -1.015, 0.110, 0.116, 0.118, 2.1], [0.472, 0.24, -0.945, 0.131, 0.142, 0.152, 2.2], [0.474, 0.13, -0.88, 0.137, 0.168, 0.179, 2.3]],
           k=0.07, mirror=True, up=(0, 0, 1))
    b.ellipsoid("pad", (0.474, 0.075, -0.88), (0.175, 0.085, 0.20), k=0.06, mirror=True)
    toes(b, "hind", (0.474, 0.135, -0.84), -0.46, 0.135, 0.092, 0.115, 0.055)
    # --- foreleg ---
    b.ellipsoid("blade", (0.375, 1.90, 0.70), (0.13, 0.50, 0.25), forward=(0, 0.55, 1), up=(0, 1, -0.62), k=0.16, mirror=True)
    b.ellipsoid("shoulder", (0.435, 1.50, 1.00), (0.155, 0.25, 0.20), up=(0, 1, -0.3), k=0.13, mirror=True)
    b.ellipsoid("triceps", (0.44, 1.42, 0.72), (0.140, 0.36, 0.19), up=(0, 1, 0.12), k=0.13, mirror=True)
    b.cone("upper arm", np.add(SHOULDER, (-0.01, -0.02, -0.04)), np.add(ELBOW, (0, 0.03, 0.05)), 0.165, 0.135, k=0.10, mirror=True)
    b.ellipsoid("elbow", np.add(ELBOW, (0.01, 0.03, -0.055)), (0.082, 0.10, 0.085), k=0.07, mirror=True)
    b.loft("forearm", [[0.475, 1.30, 0.82, 0.054, 0.054, 0.054, 2.0], [0.48, 1.18, 0.78, 0.135, 0.135, 0.124, 2.0], [0.487, 1.00, 0.745, 0.157, 0.146, 0.143, 2.0], [0.472, 0.82, 0.775, 0.135, 0.124, 0.127, 2.0],
                       [0.448, 0.62, 0.825, 0.103, 0.099, 0.105, 2.0], [0.43, 0.48, 0.865, 0.103, 0.099, 0.108, 2.0], [0.43, 0.40, 0.88, 0.054, 0.054, 0.054, 2.0]], k=0.08, mirror=True, up=(0, 0, 1))
    b.ellipsoid("wrist", np.add(WRIST, (0, -0.01, 0.012)), (0.097, 0.11, 0.095), k=0.09, mirror=True)
    b.loft("hand", [[0.43, 0.50, 0.865, 0.094, 0.096, 0.102, 2.1], [0.425, 0.33, 0.895, 0.091, 0.094, 0.105, 2.2], [0.42, 0.17, 0.93, 0.107, 0.112, 0.131, 2.3], [0.42, 0.09, 0.95, 0.107, 0.123, 0.139, 2.3]],
           k=0.06, mirror=True, up=(0, 0, 1))
    b.ellipsoid("hand.pad", (0.42, 0.06, 0.93), (0.135, 0.068, 0.135), k=0.05, mirror=True)
    toes(b, "fore", (0.42, 0.115, 0.965), 1.155, 0.092, 0.066, 0.072, 0.04)
    # --- head ---
    b.scale = HS
    def hk(a, mid, up, down, half, n=2.2):
        return [*hp(a, mid), up, down, half, n]

    b.loft("skull", [hk(-0.24, 0.0, 0.04, 0.05, 0.04, 2.1), hk(-0.17, 0.0, 0.11, 0.13, 0.10, 2.1), hk(-0.08, 0.0, 0.15, 0.17, 0.135, 2.1), hk(0.03, 0.0, 0.165, 0.19, 0.172, 2.2), hk(0.17, 0.0, 0.165, 0.195, 0.190, 2.3), hk(0.32, 0.0, 0.158, 0.185, 0.166, 2.3),
                     hk(0.47, -0.01, 0.132, 0.165, 0.132, 2.3), hk(0.62, -0.03, 0.108, 0.140, 0.113, 2.3), hk(0.77, -0.045, 0.092, 0.120, 0.116, 2.4), hk(0.90, -0.06, 0.080, 0.112, 0.140, 2.5),
                     hk(0.99, -0.085, 0.066, 0.085, 0.142, 2.4), hk(1.045, -0.115, 0.045, 0.045, 0.105, 2.2)], k=0.11)
    b.ellipsoid("cheek", hp(0.17, -0.065, 0.135), (0.072, 0.115, 0.14), forward=HF, up=HU, k=0.08, mirror=True)
    b.ellipsoid("jowl", hp(0.36, -0.125, 0.092), (0.052, 0.068, 0.17), forward=HF, up=HU, k=0.07, mirror=True)
    b.ellipsoid("jaw", hp(0.50, -0.165, 0.050), (0.062, 0.052, 0.36), forward=HF * 1.0 + HU * 0.02, up=HU, k=0.07, mirror=True)
    # Casque: a blade of bone over the nose, its back edge overhanging.
    b.loft("casque", [hk(0.80, 0.03, 0.03, 0.05, 0.040, 1.9), hk(0.68, 0.06, 0.080, 0.06, 0.046, 1.9), hk(0.55, 0.09, 0.160, 0.07, 0.052, 1.9), hk(0.42, 0.12, 0.222, 0.08, 0.056, 1.9),
                      hk(0.30, 0.15, 0.248, 0.07, 0.053, 1.9), hk(0.19, 0.185, 0.218, 0.07, 0.046, 1.9), hk(0.10, 0.22, 0.155, 0.06, 0.036, 1.9), hk(0.03, 0.25, 0.085, 0.045, 0.024, 1.9),
                      hk(-0.02, 0.265, 0.03, 0.025, 0.012, 1.9)], k=0.055)
    # Brow: a shelf of bone over the eye, and the ridge that runs from it to the nostril.
    b.cone("brow", EYE + HF * 0.075 + HU * 0.045 + [0.0, 0, 0], EYE - HF * 0.085 + HU * 0.052 + [0.004, 0, 0], 0.030, 0.034, k=0.035, mirror=True)
    b.cone("brow.ridge", EYE + HF * 0.10 + HU * 0.03 + [-0.012, 0, 0], hp(0.76, 0.025, 0.085), 0.030, 0.022, k=0.06, mirror=True)
    b.ellipsoid("under eye", EYE - HU * 0.062 + HF * 0.01 + [-0.006, 0, 0], (0.030, 0.026, 0.075), forward=HF, up=HU, k=0.035, mirror=True)
    b.ellipsoid("temple", hp(0.13, 0.085, 0.120), (0.05, 0.06, 0.09), forward=HF, up=HU, k=0.06, mirror=True)
    # Cheek boss: two blunt horns behind the jaw.
    b.cone("boss.a", hp(0.10, -0.075, 0.185), hp(0.02, -0.11, 0.300), 0.056, 0.012, k=0.04, mirror=True)
    b.cone("boss.b", hp(0.03, 0.015, 0.165), hp(-0.065, 0.02, 0.262), 0.045, 0.010, k=0.035, mirror=True)
    # Throat pouch.
    b.ellipsoid("pouch", hp(0.18, -0.345, 0), (0.125, 0.165, 0.27), forward=HF + HU * 0.30, up=HU, k=0.13)
    # The beak: a hard rim round the mouth.
    b.ellipsoid("beak.top", hp(0.955, -0.105), (0.136, 0.060, 0.105), forward=HF - HU * 0.35, up=HU, k=0.03)
    b.ellipsoid("beak.low", hp(0.90, -0.172), (0.108, 0.036, 0.095), forward=HF + HU * 0.05, up=HU, k=0.025)
    # Mouth: one slit from beak to cheek, and the hollow behind it.
    b.loft("mouth", [hk(1.16, -0.168, 0.009, 0.009, 0.30, 6), hk(0.95, -0.146, 0.008, 0.008, 0.30, 6), hk(0.80, -0.128, 0.0075, 0.0075, 0.30, 6), hk(0.62, -0.112, 0.0075, 0.0075, 0.30, 6),
                     hk(0.46, -0.096, 0.007, 0.007, 0.30, 6), hk(0.34, -0.072, 0.006, 0.006, 0.28, 6)], k=0.006, carve=True)
    b.ellipsoid("gullet", hp(0.60, -0.118), (0.074, 0.040, 0.32), forward=HF - HU * 0.06, up=HU, k=0.012, carve=True)
    # Nostrils: long, set in a hollow.
    b.ellipsoid("nose hollow", hp(0.80, 0.005, 0.118), (0.032, 0.036, 0.085), forward=HF + HU * 0.05, up=HU, k=0.04, mirror=True, carve=True)
    b.ellipsoid("nostril", hp(0.805, -0.002, 0.100), (0.040, 0.017, 0.042), forward=HF + HU * 0.25, up=HU, k=0.014, mirror=True, carve=True)
    b.cone("nostril.rim", hp(0.765, 0.026, 0.094), hp(0.835, 0.024, 0.098), 0.012, 0.011, k=0.026, mirror=True)
    # Ear opening.
    b.ellipsoid("ear", hp(0.055, 0.03, 0.190), (0.03, 0.020, 0.013), forward=HF, up=HU, k=0.02, mirror=True, carve=True)
    # Eye: a shaped opening between two lids.
    b.ellipsoid("lid", EYE - EYE_OUT * 0.004, (EYE_R * 1.28,) * 3, k=0.022, mirror=True)
    b.ellipsoid("lid.slit", EYE + EYE_OUT * 0.056, (0.040, 0.0265, 0.043), forward=HF + HU * 0.16 - EYE_OUT * 0.36, up=HU, k=0.010, mirror=True, carve=True)
    b.ellipsoid("socket", EYE, (EYE_R * 1.03,) * 3, k=0.004, mirror=True, carve=True)
    b.scale = 1.0
    # --- plates down the back ---
    for i, (at, along, tall, long, lean) in enumerate(ridge(b)):
        up = unit(np.cross(along, (1, 0, 0)) * (1 if np.cross(along, (1, 0, 0))[1] > 0 else -1))
        back = -along if along[2] > 0 else along
        tip = at + up * tall + back * long * 0.55 + [lean * tall, 0, 0]
        mid = at + up * tall * 0.34 + back * long * 0.10
        b.ellipsoid(f"plate{i}", mid, (0.013 + tall * 0.10, tall * 0.72, long * 0.80), forward=unit(-back + up * 0.25), up=up + back * 0.35 + [lean, 0, 0], k=0.030)
        b.cone(f"plate{i}.tip", mid + back * long * 0.18, at + up * tall * 1.08 + back * long * 0.62 + [lean * tall, 0, 0], long * 0.40, 0.012, k=0.02, flat=0.26)
    return b
