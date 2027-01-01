"""The beast's skeleton and clips.

The bones are those of Mesh2Motion's horse (CC0; the reusable skeleton the horse and the cow in Actors share), moved
onto this animal's joints, with a longer tail, a throat pouch, lids and a rib cage added. What the trunk, neck and head
do comes from that horse's own clips, slowed for five tonnes; the legs are solved on top, so that feet stay planted.
"""

from __future__ import annotations

import json
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.spatial.transform import Rotation as R
from scipy.spatial.transform import Slerp

from tools.beasts import crestback as cb

FPS = 30


def _skeleton():
    """[(name, parent, head, tail, radius of its flesh)], parents first."""
    v = np.array
    b = []
    add = lambda name, parent, head, tail, r: b.append((name, parent, np.asarray(head, float), np.asarray(tail, float), r))
    s = [v(p) for p in cb.SPINE]
    add("root", None, (0, 0, -0.2), (0, 0.3, -0.2), 0)
    add("hips", "root", s[0], s[1], 0.62)
    add("spine_1", "hips", s[1], s[2], 0.72)
    add("spine_2", "spine_1", s[2], s[3], 0.72)
    add("spine_3", "spine_2", s[3], s[4], 0.60)
    n = [v(p) for p in cb.NECK]
    for i, name in enumerate(("spine_4", "spine_5", "spine_6")):
        add(name, ("spine_3", "spine_4", "spine_5")[i], n[i], n[i + 1], (0.48, 0.38, 0.30)[i])
    add("neck_top", "spine_6", n[3], n[4], 0.26)
    add("head", "neck_top", n[4], cb.hp(0.95, -0.03), 0.22)
    add("mouth", "head", cb.JAW_HINGE, cb.JAW_TIP, 0)
    add("pouch", "head", cb.hp(0.16, -0.22), cb.hp(0.16, -0.48), 0)
    for side, m in (("l", 1), ("r", -1)):
        f = v([m, 1, 1])
        add(f"eye_{side}", "head", cb.EYE * f, (cb.EYE + cb.EYE_OUT * 0.05) * f, 0)
        add(f"lid_{side}", "head", cb.EYE * f, (cb.EYE + cb.EYE_OUT * 0.05) * f, 0)
    add("ribcage_middle", "spine_2", (0, 1.62, 0.05), (0, 1.3, 0.05), 0)
    t = [v(p) for p in cb.TAIL]
    for i in range(len(t) - 1):
        add(f"tail_{i + 1}", "hips" if i == 0 else f"tail_{i}", t[i], t[i + 1], 0.56 - 0.055 * i)
    for side, m in (("l", 1), ("r", -1)):
        f = v([m, 1, 1])
        j = [v(p) * f for p in (cb.BLADE, cb.SHOULDER, cb.ELBOW, cb.WRIST, cb.KNUCKLE, cb.FINGER)]
        for i, (name, r) in enumerate((("front_scapula", 0.30), ("front_humerus", 0.22), ("front_leg_upper", 0.15), ("front_leg_lower", 0.125), ("front_leg_ankle", 0.13))):
            add(f"{name}_{side}", "spine_3" if i == 0 else b[-1][0], j[i], j[i + 1], r)
        j = [v(p) * f for p in ((0.24, 2.22, -0.92), cb.HIP, cb.KNEE, cb.ANKLE, cb.BALL, cb.TOE)]
        for i, (name, r) in enumerate((("back_leg_pelvis", 0.34), ("back_leg_upper", 0.36), ("back_leg_lower", 0.20), ("back_leg_ankle", 0.14), ("back_leg_foot", 0.16))):
            add(f"{name}_{side}", "hips" if i == 0 else b[-1][0], j[i], j[i + 1], r)
    return b


BONES = _skeleton()
NAMES = [b[0] for b in BONES]
INDEX = {n: i for i, n in enumerate(NAMES)}
PARENT = [INDEX[b[1]] if b[1] else -1 for b in BONES]
HEADS = np.array([b[2] for b in BONES])
TAILS = np.array([b[3] for b in BONES])


# --- skin weights --------------------------------------------------------------------------------------
def weights(v, f, pouch):
    """Four bones a vertex: by distance to each bone in units of its flesh, limbs kept to their own side, smoothed."""
    from tools.beasts import mesh
    from tools.beasts.skin import step

    w = np.zeros((len(v), len(BONES)))
    for i, (name, _, a, b, r) in enumerate(BONES):
        if r == 0:
            continue
        d = b - a
        t = np.clip(((v - a) @ d) / (d @ d), 0, 1)
        far = np.linalg.norm(v - a - t[:, None] * d, axis=1) / r
        x = 1 / np.maximum(far, 0.05) ** 7
        if name[-2:] in ("_l", "_r"):
            m = 1 if name.endswith("_l") else -1
            x *= step(-0.02, 0.16, v[:, 0] * m)
            if "scapula" in name or "pelvis" in name:
                x *= 0.55
            if "humerus" in name:
                x *= step(1.95, 1.45, v[:, 1])
            if "back_leg_upper" in name:
                x *= step(2.35, 1.70, v[:, 1])
            if name.startswith("back_leg") and "pelvis" not in name:
                x *= step(-0.16, -0.40, v[:, 2] - 0.35 * step(1.5, 1.0, v[:, 1]))  # the belly stays with the trunk
        w[:, i] = x
    w /= w.sum(1, keepdims=True)
    a = mesh.adjacency(len(v), f)
    edge = np.linalg.norm(v[f[:, 0]] - v[f[:, 1]], axis=1).mean()
    w = mesh.spread(w, a, int((0.11 / edge) ** 2 * 2) + 4)
    # Jaw, pouch and breath are laid over by hand.
    la, lb = (v - cb.HEAD_AT) @ cb.HF / cb.HS, (v - cb.HEAD_AT) @ cb.HU / cb.HS
    slit = np.interp(la, [0.34, 0.46, 0.62, 0.80, 0.95, 1.16], [-0.072, -0.096, -0.112, -0.128, -0.146, -0.168])
    lower = np.where(la > 0.34, (lb < slit).astype(float), step(-0.06, -0.16, lb)) * step(0.10, 0.42, la + 0.35 * np.maximum(-0.12 - lb, 0))
    lower *= step(-0.52, -0.34, lb)
    soft = mesh.spread(lower, a, 6)
    lower = np.where(la > 0.43, lower, soft) * (la > 0.02)
    w *= (1 - lower)[:, None]
    w[:, INDEX["mouth"]] += lower
    p = np.clip(pouch, 0, 1) * step(-0.14, -0.26, lb) * step(0.60, 0.40, la) * 0.9
    p = mesh.spread(p, a, 5)
    w *= (1 - p)[:, None]
    w[:, INDEX["pouch"]] += p
    chest = 0.55 * np.exp(-(((v[:, 2] - 0.0) / 0.55) ** 2)) * step(2.5, 1.9, v[:, 1]) * (w[:, [INDEX[n] for n in ("spine_1", "spine_2", "spine_3")]].sum(1))
    w *= (1 - chest)[:, None]
    w[:, INDEX["ribcage_middle"]] += chest
    top = np.argsort(-w, axis=1)[:, :4]
    x = np.take_along_axis(w, top, 1)
    x[x < 0.004] = 0
    return top.astype(np.uint8), (x / x.sum(1, keepdims=True)).astype(np.float32)


# --- the horse's clips -----------------------------------------------------------------------------------
class Horse:
    """World-space turns of every bone of the source rig away from its rest, at any time of a clip."""

    def __init__(self, path: Path):
        d = path.read_bytes()
        n = struct.unpack("<I", d[12:16])[0]
        g = json.loads(d[20 : 20 + n])
        blob = d[28 + n :]
        self.g = g

        def read(i):
            a = g["accessors"][i]
            b = g["bufferViews"][a["bufferView"]]
            k = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
            o = b.get("byteOffset", 0) + a.get("byteOffset", 0)
            return np.frombuffer(blob, np.float32, a["count"] * k, o).reshape(-1, k).astype(float)

        nodes = g["nodes"]
        self.names = [x.get("name") for x in nodes]
        self.parent = [-1] * len(nodes)
        for i, x in enumerate(nodes):
            for c in x.get("children", []):
                self.parent[c] = i
        self.order = []
        todo = [i for i, p in enumerate(self.parent) if p < 0]
        while todo:
            i = todo.pop()
            self.order.append(i)
            todo += nodes[i].get("children", [])
        self.rest = [(np.array(x.get("translation", [0, 0, 0]), float), R.from_quat(x.get("rotation", [0, 0, 0, 1]))) for x in nodes]
        self.clips = {}
        for a in g["animations"]:
            ch = {}
            for c in a["channels"]:
                s = a["samplers"][c["sampler"]]
                ch[(c["target"]["node"], c["target"]["path"])] = (read(s["input"])[:, 0], read(s["output"]))
            self.clips[a["name"]] = (ch, max(t[-1] for t, _ in ch.values()))
        self.rest_pos, self.rest_rot = self.world(None, 0)
        self.hip = self.rest_pos[self.names.index("hips")][1]

    def world(self, clip, t):
        pos, rot = [None] * len(self.names), [None] * len(self.names)
        ch = self.clips[clip][0] if clip else {}
        for i in self.order:
            p, q = self.rest[i]
            if (i, "translation") in ch:
                k, x = ch[(i, "translation")]
                p = np.array([np.interp(t, k, x[:, c]) for c in range(3)])
            if (i, "rotation") in ch:
                k, x = ch[(i, "rotation")]
                q = R.from_quat(x[0]) if len(k) == 1 else Slerp(k, R.from_quat(x))(np.clip(t, k[0], k[-1]))
            j = self.parent[i]
            pos[i], rot[i] = (p, q) if j < 0 else (pos[j] + rot[j].apply(p), rot[j] * q)
        return pos, rot

    def turns(self, clip, phase):
        """{bone: its turn from rest relative to its parent's turn} and the hips' shift in hip heights, at 0..1 of the clip."""
        pos, rot = self.world(clip, phase % 1.0 * self.clips[clip][1] if phase != 1 else self.clips[clip][1])
        d = [rot[i] * self.rest_rot[i].inv() for i in range(len(rot))]
        out = {}
        for i, name in enumerate(self.names):
            j = self.parent[i]
            out[name] = (d[j].inv() * d[i]) if j >= 0 else d[i]
        h = self.names.index("hips")
        out["hips"] = d[h]
        return out, (pos[h] - self.rest_pos[h]) / self.hip


# --- posing ------------------------------------------------------------------------------------------------
def euler(pitch=0.0, yaw=0.0, roll=0.0):
    """Degrees: nose up, to the left, left side up."""
    return R.from_euler("yxz", [yaw, -pitch, roll], degrees=True)


def swing(a, b):
    """The shortest turn from direction a to direction b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    c = np.cross(a, b)
    s, d = np.linalg.norm(c), np.dot(a, b)
    return R.identity() if s < 1e-9 else R.from_rotvec(c / s * np.arctan2(s, d))


class Pose:
    """Turns are relative to the parent's, in the rest pose's axes (every bone rests unturned)."""

    def __init__(self):
        self.turn = {}
        self.shift = np.zeros(3)
        self.scale = {}
        self.world_rot = [None] * len(BONES)
        self.pos = np.zeros((len(BONES), 3))

    def solve(self, upto=None):
        for i, name in enumerate(NAMES):
            p = PARENT[i]
            q = self.turn.get(name, R.identity())
            if p < 0:
                self.world_rot[i], self.pos[i] = q, HEADS[i]
                continue
            off = HEADS[i] - HEADS[p]
            self.pos[i] = self.pos[p] + self.world_rot[p].apply(off) + (self.shift if name == "hips" else 0)
            self.world_rot[i] = self.world_rot[p] * q

    def leg(self, side, kind, ball, foot_turn, toe_turn, bend=0.0):
        """Two bones to put the ball of a foot at `ball`; `foot_turn` is the turn of the long foot bone, in the world."""
        names = {"back": ("back_leg_upper", "back_leg_lower", "back_leg_ankle", "back_leg_foot"),
                 "front": ("front_humerus", "front_leg_upper", "front_leg_lower", "front_leg_ankle")}[kind]
        i = [INDEX[f"{n}_{side}"] for n in names]
        top, mid, ank, foot = (HEADS[k] for k in i)
        root = self.pos[i[0]]
        target = ball - foot_turn.apply(foot - ank)
        l1, l2 = np.linalg.norm(mid - top), np.linalg.norm(ank - mid)
        to = target - root
        d = np.linalg.norm(to)
        reach = (l1 + l2) * 0.992
        if d > reach:  # never snap straight: the foot bone gives the rest
            target, d = root + to / d * reach, reach
            to = target - root
        d = max(d, abs(l1 - l2) * 1.05)
        # The knee stays in the plane it was modelled in, carried along by the pelvis or the shoulder blade.
        carry = self.world_rot[PARENT[i[0]]]
        pole = carry.apply(mid - (top + ank) / 2)
        axis = to / np.linalg.norm(to)
        pole = pole - axis * (pole @ axis)
        pole /= np.linalg.norm(pole)
        c = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
        knee = root + axis * l1 * c + pole * l1 * np.sqrt(max(1 - c * c, 0))
        up = swing(carry.apply(mid - top), knee - root) * carry
        low = swing(up.apply(ank - mid), target - knee) * up
        want = [up, low, foot_turn, toe_turn]
        parent = carry
        for k, q in zip(i, want):
            self.turn[NAMES[k]] = parent.inv() * q
            parent = q
        self.solve()
        miss = np.linalg.norm(self.pos[i[3]] - ball)
        return miss


def gain(q, g):
    return R.from_rotvec(q.as_rotvec() * g)


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def periodic(keys):
    """A smooth looping curve through [(phase, value), ...]."""
    k = np.array(sorted(keys), float)
    return CubicSpline(np.append(k[:, 0], k[0, 0] + 1), np.append(k[:, 1], k[0, 1]), bc_type="periodic")


def over(keys):
    k = np.array(keys, float)
    return PchipInterpolator(k[:, 0], k[:, 1:] if k.shape[1] > 2 else k[:, 1])


BALLS = {"back": np.array(cb.BALL), "front": np.array(cb.KNUCKLE)}
TOES = {"back": np.array(cb.TOE), "front": np.array(cb.FINGER)}


def plant(pose, side, kind, z=0.0, y=0.0, x=0.0, heel=0.0, toes=0.0, yaw=0.0):
    """Put a foot down `z` ahead of where it rests, lifted `y`, heel raised `heel` degrees about the toes."""
    m = np.array([1 if side == "l" else -1, 1, 1])
    ball, toe = BALLS[kind] * m, TOES[kind] * m
    turn = R.from_euler("yx", [yaw, heel], degrees=True)
    place = ball + [x * m[0], y, z]
    return pose.leg(side, kind, place, turn, R.from_euler("yx", [yaw, toes], degrees=True))


def tail_wave(pose, yaw, pitch, lag, amount=1.0):
    """`yaw`, `pitch`: degrees at a time offset; each bone follows the one before it, later and a little wider."""
    for i in range(8):
        g = (0.35 + 0.13 * i) * amount
        pose.turn[f"tail_{i + 1}"] = euler(pitch(-lag * i) * g, yaw(-lag * i) * g)


TRUNK = ("spine_1", "spine_2", "spine_3")
NECKS = ("spine_4", "spine_5", "spine_6")


def from_horse(pose, horse, clip, phase, body=1.0, neck=1.0, bob=1.0, nod=0.0):
    turns, shift = horse.turns(clip, phase)
    pose.turn["hips"] = gain(turns["hips"], body)
    pose.shift = shift * cb.HIP[1] * bob
    for n in TRUNK:
        pose.turn[n] = gain(turns[n], body)
    for n in NECKS:
        pose.turn[n] = gain(turns[n], neck)
    pose.turn["head"] = gain(turns["head"], neck)
    return turns


def record(frames):
    """Poses as glTF wants them: local turns, hip shift, scales."""
    return {"turn": {n: np.array([p.turn.get(n, R.identity()).as_quat() for p in frames]) for n in NAMES},
            "shift": np.array([HEADS[INDEX["hips"]] - HEADS[0] + p.shift for p in frames]),
            "scale": {n: np.array([np.broadcast_to(p.scale.get(n, 1.0), 3) for p in frames]) for n in ("pouch", "ribcage_middle")}}


SHUT = -1.35  # degrees: the mouth is modelled a little open; this closes it


def _lid(m):
    across = np.cross(cb.HU, cb.EYE_OUT * [m, 1, 1])
    return R.from_rotvec(across / np.linalg.norm(across) * np.radians(96))


LID = {"l": _lid(1), "r": _lid(-1)}  # a lid, shut


def details(p, t, seconds, jaw=0.0, blinks=(), breath=3, gaze=(0.0, 0.0), deep=1.0):
    """What every clip carries: breath, blinks, the jaw and where the eyes rest."""
    u = (t / seconds * breath) % 1
    full = np.sin(np.pi * min(u / 0.42, 1) / 2) if u < 0.42 else np.cos(np.pi * (u - 0.42) / 0.58 / 2) ** 1.5
    p.scale["ribcage_middle"] = np.array([1 + 0.040 * full * deep, 1 + 0.022 * full * deep, 1 + 0.008 * full * deep])
    p.turn["mouth"] = euler(-(SHUT + jaw))
    shut = 0.0
    for b in blinks:
        d = (t - b) / 0.11
        shut = max(shut, 1 - abs(d) if abs(d) < 1 else 0)
    for side, m in (("l", 1), ("r", -1)):
        across = np.cross(cb.HU, cb.EYE_OUT * [m, 1, 1])
        across /= np.linalg.norm(across)
        p.turn[f"lid_{side}"] = R.from_rotvec(across * np.radians(smooth(shut) * 96))
        p.turn[f"eye_{side}"] = R.from_rotvec(cb.HU * np.radians(gaze[0]) + across * np.radians(-gaze[1]))
    return full


class Hide:
    """A light skin to feel the ground with: where the body would sink in."""

    def __init__(self, v, joints, weight):
        self.v, self.j, self.w = v, joints.astype(int), weight
        legs = np.array([n.startswith(("front_", "back_")) and "scapula" not in n and "pelvis" not in n for n in NAMES])
        self.trunk = (weight * ~legs[self.j]).sum(1) > 0.75

    def at(self, pose):
        rot = np.array([r.as_matrix() for r in pose.world_rot])
        out = np.zeros_like(self.v)
        for k in range(4):
            j = self.j[:, k]
            out += self.w[:, k : k + 1] * (np.einsum("nij,nj->ni", rot[j], self.v - HEADS[j]) + pose.pos[j])
        return out

    def lowest(self, pose, trunk=True):
        return float(self.at(pose)[self.trunk if trunk else slice(None), 1].min())

    def clear(self, pose, feet=None, floor=-0.025):
        """Lift every foot that is in the ground, its leg bending for it."""
        for kind, side in feet or [(k, s) for k in ("back", "front") for s in "lr"]:
            i = [INDEX[f"{n}_{side}"] for n in (("back_leg_ankle", "back_leg_foot") if kind == "back" else ("front_leg_lower", "front_leg_ankle"))]
            mine = (self.w * np.isin(self.j, i)).sum(1) > 0.5
            for _ in range(2):
                low = Hide.at(self, pose)[mine, 1].min()
                if low < floor:
                    pose.leg(side, kind, pose.pos[i[1]] + [0, floor - low, 0], pose.world_rot[i[0]], pose.world_rot[i[1]])


@dataclass(frozen=True)
class Gait:
    """A way to go on four feet, in place. Foot phases are (hind left, fore left, hind right, fore right)."""

    name: str
    seconds: float
    stride: float  # metres a cycle; 0 when it turns on the spot
    duty: float  # share of the cycle a foot is down
    phase: tuple
    clip: str  # of the horse, for the small play of the trunk
    low: float = 0.040  # how far the body sinks
    bounce: float = 0.026
    play: float = 0.55
    sway: float = 0.045
    roll: float = 1.0  # of hips and trunk
    rise: tuple = (0.20, 0.17)  # height of a swinging foot, hind and fore
    push: tuple = (38.0, 34.0)  # degrees of heel as a foot leaves
    fold: tuple = (16.0, 28.0)  # and how much further it folds in the air
    neck: float = 0.0  # degrees the neck is carried lower (and the head level again)
    turn: float = 0.0  # degrees to the left a cycle
    tail: float = 7.5


WALK = Gait("Walk", 1.9, 1.95, 0.655, (0.0, 0.27, 0.5, 0.77), "Walk")
RUN = Gait("Run", 0.94, 3.75, 0.43, (0.0, 0.56, 0.5, 0.06), "Trot", low=0.085, bounce=0.050, play=0.45, sway=0.020, roll=0.75, rise=(0.36, 0.30), push=(52.0, 50.0), fold=(30.0, 42.0), neck=7.0, tail=5.0)
TURN = Gait("TurnLeft", 2.3, 0.0, 0.68, (0.0, 0.27, 0.5, 0.77), "Walk", low=0.045, bounce=0.016, play=0.35, sway=0.055, roll=0.5, rise=(0.17, 0.16), push=(16.0, 14.0), fold=(16.0, 30.0), turn=46.0)
PIVOT = -0.45  # where along the body it turns: near the hips, which carry the weight


def gait(horse, hide, g: Gait):
    """One cycle of `g`. Order of feet as the horse's walk: hind, fore of one side, then the other."""
    n = round(g.seconds * FPS)
    frames, worst = [], 0.0
    duty, span = g.duty, g.stride * g.duty
    phase = {("back", "l"): g.phase[0], ("front", "l"): g.phase[1], ("back", "r"): g.phase[2], ("front", "r"): g.phase[3]}
    k_, lead = g.roll, np.sign(g.turn)
    for i in range(n + 1):
        u = i / n % 1.0
        p = Pose()
        c = lambda x: np.cos(2 * np.pi * x)
        s = lambda x: np.sin(2 * np.pi * x)
        # The horse gives the small play of the trunk; the weight and the sway of a deep body go on top.
        from_horse(p, horse, g.clip, u + 0.02, body=g.play, neck=g.play * 0.8, bob=0.0)
        mid = duty / 2
        p.shift = np.array([g.sway * c(u - mid), -g.low + g.bounce * c(2 * (u - mid)), 0.018 * s(2 * u)])
        p.turn["hips"] = euler(0.8 * s(2 * (u - 0.1)), 4.2 * k_ * c(u - 0.02), -3.0 * k_ * c(u - mid + 0.03)) * p.turn["hips"]
        for name in TRUNK:
            p.turn[name] = euler(0, -2.7 * k_ * c(u - 0.02) + 2.0 * lead, 1.3 * k_ * c(u - mid + 0.03)) * p.turn[name]
        for k, name in enumerate(NECKS):
            p.turn[name] = euler(1.5 * c(2 * (u - 0.42 - 0.03 * k)) - 1.0 - g.neck, 1.9 * c(u - 0.10 - 0.05 * k) + 7.0 * lead, 0) * p.turn[name]
        p.turn["neck_top"] = euler(-1.2 * c(2 * (u - 0.50)) + g.neck, 1.2 * c(u - 0.28) + 4.0 * lead)
        p.turn["head"] = euler(-2.2 * c(2 * (u - 0.56)) + 1.5 + g.neck, -2.0 * c(u - 0.22) + 5.0 * lead) * p.turn["head"]
        for side in "lr":
            a = (u - phase[("front", side)]) % 1
            reach = 1 - 2 * a / duty if a < duty else -1 + 2 * smooth((a - duty) / (1 - duty))
            p.turn[f"front_scapula_{side}"] = euler(9.0 * reach * (1 if g.stride else 0.2) * max(span / 1.28, 1) ** 0.7, 0, 0)
            p.turn[f"back_leg_pelvis_{side}"] = R.identity()
        p.solve()
        for (kind, side), ph in phase.items():
            a, hind = (u - ph) % 1, kind == "back"
            push = g.push[0 if hind else 1]
            if a < duty:
                t = a / duty
                go = 0.5 - t
                heel = push * np.clip((t - 0.70) / 0.30, 0, 1) ** 1.6
                y, toes = 0.0, -9 * np.clip(1 - t / 0.07, 0, 1)
            else:
                t = (a - duty) / (1 - duty)
                go = -0.5 + t - np.sin(2 * np.pi * t) / (2 * np.pi)
                y = g.rise[0 if hind else 1] * np.sin(np.pi * t ** 0.82) ** 1.15
                heel = np.interp(t, [0, 0.22, 0.5, 0.8, 1.0], [push, push + g.fold[0 if hind else 1], push * 0.6, -4, 0])
                toes = np.interp(t, [0, 0.25, 0.55, 0.85, 1.0], [0, 46, 26, -10, -9])
            z, x, yaw = span * go, -0.085 if hind else -0.07, 0.0
            if g.turn:  # a planted foot goes round the pivot, against the turn
                yaw = g.turn * duty * go
                m = 1 if side == "l" else -1
                at = BALLS[kind] * [m, 0, 1] - [0, 0, PIVOT]
                to = R.from_euler("y", yaw, degrees=True).apply(at) - at
                x, z = to[0] * m - 0.03, to[2]
            else:
                z += 0.06 if hind else 0.03
            # While the heel rises the ball pivots over the toes.
            lift = np.sin(np.radians(heel)) * 0.02 if a < duty else 0.0
            worst = max(worst, plant(p, side, kind, z=z, y=y + lift, x=x, heel=heel, toes=toes, yaw=yaw))
        hide.clear(p)
        pit = lambda d: 1.6 * c(2 * (u - 0.2 + d)) + 0.5 + (2.0 if g.neck else 0.0)
        tail_wave(p, lambda d: g.tail * c(u - 0.10 + d) - 5.0 * lead, pit, 0.055)
        details(p, i / FPS, g.seconds, breath=1, deep=0.7, blinks=(0.9,) if g.seconds > 1.5 else ())
        frames.append(p)
    went = f"{g.stride / g.seconds:.2f} m/s" if g.stride else f"{g.turn / g.seconds:.0f} degrees a second"
    print(f"  {g.name}: feet off their mark by at most {worst * 1000:.0f} mm, {went}")
    return record(frames)


def mirrored(c):
    """The same clip for the other side."""
    other = lambda n: n[:-1] + {"l": "r", "r": "l"}[n[-1]] if n[-2:] in ("_l", "_r") else n
    return {"turn": {n: c["turn"][other(n)] * [1, -1, -1, 1] for n in c["turn"]}, "shift": c["shift"] * [-1, 1, 1], "scale": c["scale"]}


# --- down and up -----------------------------------------------------------------------------------------
TAIL_BONES = [f"tail_{i}" for i in range(1, 9)]
DEEP = (0.47, 0.40, 0.33, 0.265, 0.205, 0.155, 0.115, 0.075, 0.035)  # from the tail's joints to its underside
WIDE = (0.34, 0.27, 0.21, 0.165, 0.128, 0.098, 0.074, 0.050, 0.025)  # and to its side


def lay(pose, bones, radii, amount, most=16.0, ease=2.0):
    """Let a chain of bones sink to the ground, each bending `most` degrees at the most. `ease`: over how many
    bones it comes down."""
    for k, name in enumerate(bones):
        i = INDEX[name]
        tip = pose.pos[i] + pose.world_rot[i].apply(TAILS[i] - HEADS[i])
        d = tip - pose.pos[i]
        long = np.linalg.norm(d)
        want = np.clip((radii[k + 1] - pose.pos[i][1]) / (long * ease), -0.95, 0.35)
        flat = np.array([d[0], 0, d[2]])
        to = flat / np.linalg.norm(flat) * np.sqrt(1 - want**2) + [0, want, 0]
        q = swing(d, to).as_rotvec()
        size = np.degrees(np.linalg.norm(q))
        q = R.from_rotvec(q * min(1, most / max(size, 1e-6)) * amount)
        pose.turn[name] = pose.world_rot[PARENT[i]].inv() * q * pose.world_rot[i]
        pose.solve()


SINK = 0.88  # how far the body goes down to lie on its belly


def crouch(p, hide, back, front, left, right, tuck):
    """Down on folded legs. `back`, `front`: how far each end is down; `left`, `right`: each hand put forward;
    `tuck`: the hind feet drawn in."""
    p.shift = p.shift + [0, -SINK * back, 0.05 * back]
    p.turn["hips"] = euler(-np.degrees(np.arctan((front - back) * SINK / 2.0))) * p.turn.get("hips", R.identity())
    p.solve()
    under = hide.lowest(p)
    if under < -0.02:
        p.shift = p.shift + [0, -0.02 - under, 0]
        p.solve()
    worst = 0.0
    for side, hand in (("l", left), ("r", right)):
        z0 = {"l": 0.0, "r": 0.10}[side]
        worst = max(worst, plant(p, side, "back", z=z0 * (1 - tuck) + 0.30 * tuck, y=-0.015 * back, x=0.10 * back, heel=-64 * back, toes=0, yaw=(9 if side == "l" else -9) * back))
        z1 = {"l": -0.07, "r": 0.0}[side]
        step = np.sin(np.pi * np.clip(hand, 0, 1)) * 0.16
        worst = max(worst, plant(p, side, "front", z=z1 * (1 - hand) + 0.66 * hand, y=step - 0.045 * front, x=0.02 * front, heel=-78 * front * hand, toes=0))
    return worst


def lying(p, hide, t, seconds, amount, u):
    """What an animal on its belly does with neck and tail."""
    for k, g in zip((*NECKS, "neck_top"), (-7, -6, -2, 3)):
        p.turn[k] = euler(g * amount, 2.0 * amount * np.sin(2 * np.pi * u)) * p.turn.get(k, R.identity())
    p.turn["head"] = euler(7 * amount, 3.0 * amount * np.sin(2 * np.pi * u - 0.5)) * p.turn.get("head", R.identity())


def rest(horse, hide, seconds=10.0):
    n = round(seconds * FPS)
    chew = lambda t: 2.8 * max(np.sin(2 * np.pi * 1.1 * t), 0) * smooth((t - 1.0) / 0.5) * smooth((6.4 - t) / 0.5)
    frames = []
    for i in range(n + 1):
        t = i / FPS
        p = Pose()
        from_horse(p, horse, "Idle", t / seconds % 1, body=0.25, neck=0.3, bob=0.0)
        lying(p, hide, t, seconds, 1.0, t / seconds)
        crouch(p, hide, 1, 1, 1, 1, 1)
        lay(p, TAIL_BONES, DEEP, 1.0)
        details(p, t, seconds, jaw=chew(t), blinks=(1.2, 3.9, 7.0, 8.6), breath=2, deep=1.3)
        frames.append(p)
    return record(frames)


def lie_down(horse, hide, seconds=5.5, up=False):
    """Hands first, as cattle do; getting up goes the other way, hind legs first."""
    n = round(seconds * FPS)
    if not up:
        right = over([(0, 0), (0.5, 0), (1.3, 1), (9, 1)])
        left = over([(0, 0), (1.2, 0), (2.0, 1), (9, 1)])
        front = over([(0, 0), (0.5, 0), (1.3, 0.22), (2.0, 0.50), (2.9, 0.97), (4.6, 1.0), (9, 1)])
        back = over([(0, 0), (1.6, 0.04), (2.6, 0.20), (3.3, 0.55), (4.2, 1.0), (9, 1)])
        tuck = over([(0, 0), (1.9, 0), (3.8, 1), (9, 1)])
        rest_ = over([(0, 0), (3.6, 0), (5.2, 1), (9, 1)])
        nod = over([(0, 0), (0.7, 1), (2.2, 0.9), (3.6, 0), (9, 0)])
    else:
        back = over([(0, 1), (0.5, 1), (0.9, 0.93), (1.9, 0.22), (2.5, 0.05), (3.4, 0), (9, 0)])
        front = over([(0, 1), (1.3, 1), (1.9, 0.90), (2.6, 0.55), (3.3, 0.18), (4.0, 0), (9, 0)])
        tuck = over([(0, 1), (0.9, 1), (2.3, 0), (9, 0)])
        left = over([(0, 1), (2.2, 1), (2.9, 0), (9, 0)])
        right = over([(0, 1), (2.9, 1), (3.6, 0), (9, 0)])
        rest_ = over([(0, 1), (0.2, 1), (1.5, 0), (9, 0)])
        nod = over([(0, 0), (0.35, 0), (1.1, 1), (2.0, 0.5), (3.0, -0.3), (4.0, 0), (9, 0)])
    frames, worst = [], 0.0
    for i in range(n + 1):
        t = i / FPS
        p = Pose()
        d, r = float(nod(t)), float(rest_(t))
        from_horse(p, horse, "Idle", 0.0, body=0.5 - 0.25 * r, neck=0.35 - 0.05 * r, bob=0.3 * (1 - r))
        for k, g in zip((*NECKS, "neck_top"), (-7, -7, -5, -2)):
            p.turn[k] = euler(g * d) * p.turn.get(k, R.identity())
        p.turn["head"] = euler(6 * d) * p.turn["head"]
        lying(p, hide, t, seconds, r, 0.0)
        sides = 0.04 * np.sin(np.pi * np.clip(float(right(t)) - float(left(t)), 0, 1)) * (1 if not up else -1)
        p.shift = p.shift + [sides, 0, 0]
        b = float(back(t))
        worst = max(worst, crouch(p, hide, b, float(front(t)), float(left(t)), float(right(t)), float(tuck(t))))
        if b > 0.05:
            lay(p, TAIL_BONES, DEEP, smooth(b) if up else smooth((b - 0.1) / 0.9))
        else:
            p.solve()
        details(p, t, seconds, blinks=(1.0, 3.2), breath=2, deep=1.0 + 0.3 * r)
        frames.append(p)
    print(f"  {'GetUp' if up else 'LieDown'}: feet off their mark by at most {worst * 1000:.0f} mm")
    return record(frames)


def die(horse, hide, seconds=5.0):
    """The forelegs give way, the body goes down and over on its right side; neck and tail follow, later."""
    n = round(seconds * FPS)
    jolt = over([(0, 0), (0.18, 1), (0.55, 0.55), (1.1, 0), (9, 0)])
    front = over([(0, 0), (0.35, 0.05), (0.85, 0.45), (1.35, 0.85), (1.7, 0.95), (9, 1)])
    back = over([(0, 0), (0.7, 0.06), (1.3, 0.35), (1.9, 0.80), (2.3, 0.95), (9, 1)])
    roll = over([(0, 0), (0.9, -2), (1.5, 6), (1.95, 24), (2.45, 72), (2.72, 92), (2.88, 88), (3.08, 90), (9, 90)])
    limp = over([(0, 0), (1.5, 0), (2.6, 1), (9, 1)])
    fall = over([(0, 0), (1.9, 0), (2.85, 0.9), (3.1, 1), (9, 1)])
    jaw = over([(0, 0), (0.2, 11), (0.9, 7), (1.6, 3), (3.0, 7), (3.8, 4.5), (9, 4.5)])
    shut = over([(0, 0), (2.9, 0), (3.9, 0.72), (9, 0.72)])
    frames = []
    for i in range(n + 1):
        t = i / FPS
        p = Pose()
        j, a, k, f = float(jolt(t)), float(roll(t)), float(limp(t)), float(fall(t))
        b, fr = float(back(t)), float(front(t))
        from_horse(p, horse, "Idle", 0.0, body=0.5 * (1 - k), neck=0.35 * (1 - k), bob=0.0)
        for bone, g in zip((*NECKS, "neck_top"), (5, 7, 6, 3)):
            p.turn[bone] = euler(g * j - 4 * fr * (1 - f) + 2.5 * f, -7 * j) * p.turn.get(bone, R.identity())
        p.turn["head"] = euler(-9 * j + 6 * fr * (1 - f) - 8 * f, -4 * j, 7 * j) * p.turn["head"]
        over_ = np.clip(a / 90, 0, 1)
        p.turn["hips"] = euler(0, 7 * over_, a) * p.turn["hips"]
        p.turn["spine_2"] = euler(0, -3 * over_, -5 * np.sin(np.pi * over_)) * p.turn.get("spine_2", R.identity())
        p.shift = p.shift + [-0.05 * j - 1.30 * over_, 0, 0.04 * j]
        crouch(p, hide, b * (1 - 0.0 * k), fr, fr * 0.35, fr * 0.5, 0.25 * b)
        planted = {q: p.turn[q] for q in NAMES if q.startswith(("front_", "back_")) and q in p.turn}
        # Loose legs: near their resting bend, the upper ones sunk onto the lower.
        twitch = 5 * np.exp(-(((t - 3.55) / 0.10) ** 2)) + 3 * np.exp(-(((t - 3.85) / 0.08) ** 2))
        for side, drop in (("l", -24), ("r", 9)):
            loose = {f"front_scapula_{side}": euler(4), f"front_humerus_{side}": euler(-6 + (9 if side == "l" else 0), 0, drop), f"front_leg_upper_{side}": euler(-16 - twitch), f"front_leg_lower_{side}": euler(-30),
                     f"front_leg_ankle_{side}": euler(-16), f"back_leg_pelvis_{side}": R.identity(), f"back_leg_upper_{side}": euler((6 if side == "l" else -5), 0, drop * 0.9), f"back_leg_lower_{side}": euler(-10 + twitch),
                     f"back_leg_ankle_{side}": euler(12), f"back_leg_foot_{side}": euler(-24 - 2 * twitch)}
            for q, turn in loose.items():
                was = planted.get(q, R.identity())
                p.turn[q] = was * gain(was.inv() * turn, smooth(k))
        p.solve()
        low = hide.lowest(p)  # the trunk on the ground, whichever part of it is under it now
        want = -0.045 * over_
        if low < want or over_ > 0.3:
            p.shift = p.shift + [0, (want - low) * (1 if low < want else smooth((over_ - 0.3) / 0.4)), 0]
            p.solve()
        hide.clear(p)
        lay(p, TAIL_BONES, np.array(DEEP) * (1 - over_) + np.array(WIDE) * over_, max(smooth(b), f), most=18)
        if f > 0:
            lay(p, (*NECKS, "neck_top"), (0.33, 0.27, 0.24, 0.215, 0.20), smooth(f), most=15, ease=1.5)
            lay(p, ("head",), (0.20, 0.135), smooth(f), most=30, ease=1.0)
        details(p, t, seconds, jaw=float(jaw(t)), breath=1, deep=1.2 * max(1 - t / 3.5, 0))
        for side in "lr":  # the lids come half down and stay
            p.turn[f"lid_{side}"] = gain(LID[side], float(shut(t)))
        frames.append(p)
    return record(frames)


def standing(p, lean=0.0):
    p.solve()
    return max(plant(p, s, k, **({"z": 0.10} if (k, s) == ("back", "r") else {"z": -0.07} if (k, s) == ("front", "l") else {})) for k in ("back", "front") for s in ("l", "r"))


def idle(horse, seconds=12.0):
    n = round(seconds * FPS)
    look = over([(0, 0), (1.6, 0), (2.9, 24), (5.0, 26), (6.3, -4), (7.3, -20), (9.2, -18), (10.8, 0), (12, 0)])
    lift = over([(0, 0), (1.6, 0), (3.0, 7), (5.0, 6), (6.6, -5), (9.0, -3), (11, 0), (12, 0)])
    weight = periodic([(0, 0), (0.2, 0.1), (0.38, 1), (0.6, 0.8), (0.8, -0.3)])
    chew = lambda t: 2.6 * max(np.sin(2 * np.pi * 1.25 * t), 0) * (smooth((t - 6.6) / 0.5) * smooth((10.6 - t) / 0.5))
    frames, worst = [], 0
    for i in range(n + 1):
        t = i / FPS
        u = t / seconds % 1
        p = Pose()
        from_horse(p, horse, "Idle", (u * 2) % 1, body=0.5, neck=0.35, bob=0.3)
        w = float(weight(u))
        p.shift = p.shift + np.array([0.045 * w, -0.012 * abs(w) - 0.01, 0.0])
        p.turn["hips"] = euler(0, 0.8 * w, -1.6 * w) * p.turn["hips"]
        p.turn["spine_2"] = euler(0, -0.6 * w, 0.9 * w) * p.turn["spine_2"]
        a, b = float(look(t)), float(lift(t))
        early = float(look(min(t + 0.25, seconds)))
        for k, g in zip((*NECKS, "neck_top"), (0.14, 0.20, 0.22, 0.20)):
            p.turn[k] = euler(b * 0.30 + 0.4 * np.sin(2 * np.pi * u * 3), a * g) * p.turn.get(k, R.identity())
        p.turn["head"] = euler(-b * 0.5, a * 0.34, -a * 0.10) * p.turn["head"]
        worst = max(worst, standing(p))
        sway = lambda d: 9 * np.sin(2 * np.pi * (u * 2 + d)) + 4 * np.sin(2 * np.pi * (u * 3 + 1.3 * d) + 1)
        tail_wave(p, sway, lambda d: 1.2 * np.sin(2 * np.pi * (u + d)), 0.05)
        details(p, t, seconds, jaw=chew(t), blinks=(1.75, 4.1, 6.1, 9.6), breath=3, gaze=(np.clip((early - a) * 1.4, -16, 16), 0))
        frames.append(p)
    print(f"  Idle: feet off their mark by at most {worst * 1000:.0f} mm")
    return record(frames)


def eat(horse, seconds=10.0):
    """Head down to the ferns, three pulls, up again to chew."""
    n = round(seconds * FPS)
    down = over([(0, 0), (0.3, 0), (2.0, 1.0), (2.6, 0.96), (2.9, 1.02), (3.3, 0.90), (3.9, 1.03), (4.3, 0.90), (4.9, 1.0), (5.3, 0.88), (7.0, 0.0), (10, 0)])
    jaw = over([(0, 0), (1.5, 0), (1.95, 15), (2.25, 13), (2.5, 0), (3.5, 0), (3.8, 15), (4.05, 0), (4.5, 0), (4.8, 15), (5.05, 0), (10, 0)])
    yaw = over([(0, 0), (2.0, -5), (3.3, -4), (3.9, 9), (4.4, 8), (4.9, 1), (5.3, 0), (10, 0)])
    frames, worst = [], 0
    for i in range(n + 1):
        t = i / FPS
        u = t / seconds % 1
        p = Pose()
        d, y = float(down(t)), float(yaw(t))
        from_horse(p, horse, "Idle", (u * 2) % 1, body=0.4, neck=0.3 * (1 - d), bob=0.3)
        p.shift = p.shift + np.array([0, -0.05 * d, 0.03 * d])
        p.turn["hips"] = euler(-2.0 * d) * p.turn["hips"]
        p.turn["spine_3"] = euler(-5.0 * d, y * 0.1) * p.turn["spine_3"]
        for k, g in zip((*NECKS, "neck_top"), (22, 24, 20, 12)):
            p.turn[k] = euler(-g * d, y * 0.3) * p.turn.get(k, R.identity())
        tug = 4 * np.exp(-(((t - 3.2) / 0.16) ** 2)) + 4 * np.exp(-(((t - 4.2) / 0.16) ** 2)) + 4 * np.exp(-(((t - 5.2) / 0.16) ** 2))
        p.turn["head"] = euler(34 * d + tug, y * 0.3, y * 0.5) * p.turn["head"]
        p.turn["front_scapula_l"] = p.turn["front_scapula_r"] = euler(-3 * d)
        worst = max(worst, standing(p))
        chew = 3.4 * max(np.sin(2 * np.pi * 1.3 * (t - 5.6)), 0) * smooth((t - 5.6) / 0.6) * smooth((9.7 - t) / 0.4)
        sway = lambda o: 8 * np.sin(2 * np.pi * (u * 2 + o)) + 3 * np.sin(2 * np.pi * (u * 3 + 1.3 * o) + 1)
        tail_wave(p, sway, lambda o: 1.5 * np.sin(2 * np.pi * (u + o)) + 3 * d, 0.05)
        details(p, t, seconds, jaw=float(jaw(t)) + chew, blinks=(1.0, 3.3, 6.4, 8.8), breath=3, gaze=(0, -8 * d))
        frames.append(p)
    print(f"  Eat: feet off their mark by at most {worst * 1000:.0f} mm")
    return record(frames)


def bellow(horse, seconds=6.0):
    """The call: a breath in, the neck rises, the pouch fills and the whole front of the animal shakes."""
    n = round(seconds * FPS)
    rise = over([(0, 0), (0.25, 0), (0.9, -0.35), (1.7, 1.0), (4.1, 0.92), (5.3, 0), (6, 0)])
    fill = over([(0, 0), (0.5, 0), (1.6, 1.0), (1.9, 0.75), (2.6, 1.0), (3.9, 0.85), (4.5, 0.15), (5.2, 0), (6, 0)])
    open_ = over([(0, 0), (1.45, 0), (1.95, 19), (3.7, 16), (4.3, 2), (4.6, 0), (6, 0)])
    frames, worst = [], 0
    for i in range(n + 1):
        t = i / FPS
        u = t / seconds % 1
        p = Pose()
        r, f, o = float(rise(t)), float(fill(t)), float(open_(t))
        call = smooth((t - 1.9) / 0.3) * smooth((4.0 - t) / 0.4)
        shake = call * np.sin(2 * np.pi * 9 * t)
        from_horse(p, horse, "Idle", u, body=0.4, neck=0.3, bob=0.3)
        p.shift = p.shift + np.array([0, -0.035 * max(r, 0), -0.05 * max(r, 0)])
        p.turn["hips"] = euler(1.5 * r) * p.turn["hips"]
        p.turn["spine_3"] = euler(3.5 * r + 0.15 * shake) * p.turn["spine_3"]
        for k, g in zip((*NECKS, "neck_top"), (9, 10, 7, 2)):
            p.turn[k] = euler(g * r + 0.25 * shake, 1.5 * call * np.sin(2 * np.pi * 0.7 * t)) * p.turn.get(k, R.identity())
        p.turn["head"] = euler(-7 * r + 9 * call, 0, 0.5 * shake) * p.turn["head"]
        worst = max(worst, standing(p))
        p.scale["pouch"] = np.array([1 + 0.75 * f, 1 + 0.55 * f, 1 + 0.30 * f]) * (1 + 0.02 * shake)
        tail_wave(p, lambda d: 7 * np.sin(2 * np.pi * (u * 2 + d)), lambda d: 4.5 * float(rise(np.clip(t + d * seconds, 0, seconds))), 0.03)
        details(p, t, seconds, jaw=o + 0.5 * shake, blinks=(0.8, 4.9), breath=1, deep=2.0)
        frames.append(p)
    print(f"  Bellow: feet off their mark by at most {worst * 1000:.0f} mm")
    return record(frames)


def clips(horse_glb: Path, hide: Hide):
    h = Horse(horse_glb)
    left = gait(h, hide, TURN)
    return {"Idle": idle(h), "Walk": gait(h, hide, WALK), "Run": gait(h, hide, RUN), "TurnLeft": left, "TurnRight": mirrored(left), "Eat": eat(h), "Bellow": bellow(h),
            "LieDown": lie_down(h, hide), "Rest": rest(h, hide), "GetUp": lie_down(h, hide, 4.5, up=True), "Die": die(h, hide)}
