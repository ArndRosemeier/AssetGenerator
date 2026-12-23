"""A body that falls comes to rest on the ground. Needs numpy.

A death clip is posed by hand: the body tips over and is lowered by a guess. A stiff leg, a
wing or a raised arm then holds the whole body in the air, or nothing touches at all. A clip
with `rest: true` is finished here: from its last pose the body goes limp. It rolls over what it
stands on and every limb gives way at its joint, until no turn lets the weight sink any
further. The way there is spread over the fall, so the body arrives lying down.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace

import numpy as np

from assetkit.rig import (
    IDENTITY,
    Clip,
    Motion,
    Quat,
    Skeleton,
    Skin,
    q_axis,
    q_conj,
    q_matrix,
    q_mul,
    q_slerp,
)
from assetkit.skinning import DEEPEST, deform

#: The share of the clip over which the body is brought down.
FALL = (0.3, 0.8)
#: The share of the clip over which it stops hanging in the air: early, or it falls in flight.
LAND = (0.15, 0.45)
#: How far the whole body rolls while it settles, and how far one joint gives way: it slumps, it
#: does not tumble or break.
MAX_ROLL = math.radians(60.0)
MAX_BEND = math.radians(55.0)
#: What a joint at its limit costs, as a share of the body's size: limbs turn only for a reason.
STIFF = 0.004
#: Points the weight is felt at while settling; the ground itself is met by all of them.
SAMPLES = 1500
#: The share of its surface that a fallen body presses into the ground (a claw, a sword's tip, a
#: loose strap: nothing that could carry it), `DEEPEST` at most.
PRESS = 0.02


def _areas(points: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """Per vertex, its share of the surface: what it weighs."""
    a, b, c = (points[faces[:, k]] for k in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 3.0
    out = np.zeros(len(points))
    for k in range(3):
        np.add.at(out, faces[:, k], area)
    return out / max(float(out.sum()), 1e-12)


def _stands_at(z: np.ndarray, size: float, lowest: float | None = None) -> float:
    """The height of the ground under points at heights `z`, each as heavy as the next, on a
    body whose `lowest` point may not be among them."""
    k = int(PRESS * len(z))
    return min(float(np.partition(z, k)[k]), (float(z.min()) if lowest is None else lowest) + DEEPEST * size)


class _Limp:
    """The last pose of a clip, and how far its limbs have given way."""

    def __init__(
        self,
        points: np.ndarray,
        faces: np.ndarray,
        skin: Skin,
        skeleton: Skeleton,
        frame: Mapping[str, Motion],
    ) -> None:
        self.names = skeleton.names
        self.motion = dict(frame)
        self.turn: dict[str, Quat] = dict.fromkeys(self.names, IDENTITY)  # In the parent's rest space.
        self.parent = {b.name: b.parent for b in skeleton.bones}
        self.below = {n: [n] for n in self.names}
        for n in reversed(self.names):  # Parents come first in a skeleton.
            if (p := self.parent[n]) is not None:
                self.below[p] += self.below[n]
        weight = _areas(points, faces)
        # The lowest points decide what the body stands on: keep the outermost, then spread.
        rng = np.random.default_rng(0)
        ends = {int(i) for k in range(3) for i in (points[:, k].argmin(), points[:, k].argmax())}
        some = rng.choice(
            len(points), min(SAMPLES, len(points)), replace=False, p=(weight + 1e-9) / (weight + 1e-9).sum()
        )
        pick = np.array(sorted(ends | {int(i) for i in some}))
        self.pick = pick
        slot = {name: i for i, name in enumerate(self.names)}
        self.weights = np.zeros((len(self.names), len(pick)))
        for row, v in enumerate(pick):
            for i, w in zip(skin.indices[v], skin.weights[v], strict=True):
                self.weights[slot[skin.bones[i]], row] += w
        self.slot = slot
        moved = [np.array([*q_matrix(self.motion[n].rotation)]) for n in self.names]
        shift = [np.array(self.motion[n].translation) for n in self.names]
        # Each point as each bone would have it, times that bone's weight.
        self.held = np.stack(
            [
                (points[pick] @ m.T + t) * w[:, None]
                for m, t, w in zip(moved, shift, self.weights, strict=True)
            ]
        )
        self.size = float(np.ptp(points, axis=0).max())
        # Bones as rods as thick as the flesh round them, so a limb does not sink into the body.
        self.rods = np.array(
            [[self.motion[b.name].apply(b.head), self.motion[b.name].apply(b.tail)] for b in skeleton.bones]
        )
        rest = np.array([[b.head, b.tail] for b in skeleton.bones], dtype=float)
        owner = self.weights.argmax(axis=0)
        self.thick = np.zeros(len(self.names))
        for i, (head, tail) in enumerate(rest):
            flesh = points[pick][owner == i]
            if len(flesh) > 3:
                # No thicker than the bone is long: what a hand holds is not the hand.
                across = float(np.median(_to_rod(flesh, rest[i])))
                self.thick[i] = min(across, float(np.linalg.norm(tail - head)))
        #: Per bone, the bones its joint moves and all the others.
        everything = np.arange(len(self.names))
        self.part = {n: np.array(sorted(slot[b] for b in self.below[n])) for n in self.names}
        self.rest = {n: np.setdiff1d(everything, part) for n, part in self.part.items()}
        self.apart = self._deep(self.rods, everything, everything)

    def _pressed(self, rods: np.ndarray, part: np.ndarray, rest: np.ndarray) -> float:
        """How much deeper than in the clip's own pose the bones `part` and `rest` run into each
        other. The same whichever side moves, or two limbs would push each other round for ever."""
        there = np.maximum(self._deep(rods, part, rest) - self.apart[np.ix_(part, rest)], 0.0)
        back = np.maximum(self._deep(rods, rest, part) - self.apart[np.ix_(rest, part)], 0.0)
        return 0.5 * float(there.sum() + back.sum())

    def _deep(self, rods: np.ndarray, limb: np.ndarray, others: np.ndarray) -> np.ndarray:
        """How deep each of the bones `limb` runs into each of `others`."""
        a, b = rods[others, 0], rods[others, 1]
        at = (
            rods[limb, 0][:, None]
            + np.array([0.5, 1.0])[None, :, None] * (rods[limb, 1] - rods[limb, 0])[:, None]
        )
        along = b - a
        u = np.einsum("lsk,ok->lso", at, along) - np.einsum("ok,ok->o", a, along)
        u = np.clip(u / np.maximum(np.einsum("ok,ok->o", along, along), 1e-12), 0.0, 1.0)
        near = np.linalg.norm(at[:, :, None] - (a + u[..., None] * along), axis=3).min(axis=1)
        return np.maximum((self.thick[limb][:, None] + self.thick[others]) * 0.8 - near, 0.0)

    def settle(self) -> None:
        """Roll and bend, in ever smaller steps, until nothing lets the weight sink further."""
        joints = [
            n for n in self.names if self.parent[n] is None or self.weights[self.part[n]].sum() > 1e-6
        ]
        step = math.radians(32.0)
        while step > math.radians(0.8):
            if not sum(self._give(n, step) for n in joints):
                step *= 0.5

    def _give(self, name: str, step: float) -> bool:
        """Turn one joint by `step` about whichever level axis lets the weight sink most."""
        i, root = self.slot[name], self.parent[name] is None
        part, rest = self.part[name], self.rest[name]
        z = self.held[:, :, 2].sum(axis=0)
        limb, w = self.held[part].sum(axis=0), self.weights[part].sum(axis=0)
        joint = self.held.sum(axis=0).mean(axis=0) if root else self.rods[i, 0]
        around = limb - w[:, None] * joint
        limit = MAX_ROLL if root else MAX_BEND
        above = IDENTITY if root else self.motion[self.parent[name]].rotation

        def cost(q: Quat) -> tuple[float, Quat]:
            m = np.array(q_matrix(q))
            turned = z + around @ (m[2] - np.array([0.0, 0.0, 1.0]))
            own = q_mul(q_mul(q_conj(above), q), q_mul(above, self.turn[name]))
            bend = 2.0 * math.acos(min(1.0, abs(own[0])))
            if bend > limit:
                return math.inf, own
            deep = 0.0
            if not root and len(rest):
                rods = self.rods.copy()
                rods[part] = (rods[part] - joint) @ m.T + joint
                deep = self._pressed(rods, part, rest)
            sink = float(turned.mean()) - _stands_at(turned, self.size)
            return sink + STIFF * self.size * (bend / limit) ** 2 + deep, own

        now, _ = cost(IDENTITY)
        tries = [q_axis((math.cos(k * math.pi / 4), math.sin(k * math.pi / 4), 0.0), step) for k in range(8)]
        (low, own), q = min(((cost(t), t) for t in tries), key=lambda c: c[0][0])
        if low > now - 1e-4 * self.size:
            return False
        m, about = np.array(q_matrix(q)), Motion.about(tuple(float(v) for v in joint), q)
        self.turn[name] = own
        self.held[part] = (self.held[part] - self.weights[part][:, :, None] * joint) @ m.T + self.weights[
            part
        ][:, :, None] * joint
        self.rods[part] = (self.rods[part] - joint) @ m.T + joint
        for n in self.below[name]:
            self.motion[n] = self.motion[n].then(about)
        return True


def _eased(t: float, span: tuple[float, float]) -> float:
    x = min(max((t - span[0]) / (span[1] - span[0]), 0.0), 1.0)
    return x * x * (3.0 - 2.0 * x)


def _to_rod(points: np.ndarray, rod: np.ndarray) -> np.ndarray:
    along = rod[1] - rod[0]
    u = np.clip((points - rod[0]) @ along / max(float(along @ along), 1e-12), 0.0, 1.0)
    return np.linalg.norm(points - (rod[0] + u[:, None] * along), axis=1)


def _bent(
    skeleton: Skeleton, frame: Mapping[str, Motion], turns: Mapping[str, Quat], share: float, centre: tuple
) -> dict[str, Motion]:
    """`frame` with each joint given way by `share` of its turn, and the whole body rolled about
    `centre`."""
    out: dict[str, Motion] = {}
    for bone in skeleton.bones:
        q = q_slerp(IDENTITY, turns[bone.name], share)
        if bone.parent is None:
            out[bone.name] = frame[bone.name].then(Motion.about(centre, q))
            continue
        was, now = frame[bone.parent], out[bone.parent]
        above = was.rotation
        joint = frame[bone.name].apply(bone.head)
        give = Motion.about(joint, q_mul(q_mul(above, q), q_conj(above)))
        back = q_conj(above)
        # Undo the parent's old motion, then follow its new one.
        undo = Motion(back, Motion(back).apply(tuple(-v for v in was.translation)))
        out[bone.name] = frame[bone.name].then(give).then(undo).then(now)
    return out


def lie_down(points: np.ndarray, faces: np.ndarray, skin: Skin, skeleton: Skeleton, clip: Clip) -> Clip:
    """`clip` with its body brought to rest on the ground (z = 0) at its end."""
    limp = _Limp(points, faces, skin, skeleton, clip.frames[-1])
    limp.settle()
    weight = _areas(points, faces)
    last = len(clip.frames) - 1
    frames = []
    for f, frame in enumerate(clip.frames):
        w, landed = _eased(f / last, FALL), _eased(f / last, LAND)
        if landed <= 0.0:
            frames.append(frame)
            continue
        centre = tuple(float(v) for v in weight @ deform(points, skin, frame))
        bent = _bent(skeleton, frame, limp.turn, w, centre)
        z = deform(points, skin, bent)[:, 2]
        lowest = float(z.min())
        low = (1.0 - w) * lowest + w * _stands_at(z[limp.pick], limp.size, lowest)
        # Never standing in the ground; down onto it as the fall ends.
        down = Motion(IDENTITY, (0.0, 0.0, -low if low < 0.0 else -low * landed))
        frames.append({bone: motion.then(down) for bone, motion in bent.items()})
    return replace(clip, frames=tuple(frames))


def rested(
    clips: Sequence[Clip], points: np.ndarray, faces: np.ndarray, skin: Skin, skeleton: Skeleton
) -> tuple[Clip, ...]:
    """The rig's clips, with the bodies of those marked `rest` brought to rest."""
    return tuple(lie_down(points, faces, skin, skeleton, c) if c.rest else c for c in clips)
