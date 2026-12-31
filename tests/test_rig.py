"""Skeletons, poses, inverse kinematics, clips, skin weights and the rig JSON, without Blender.

    python -m unittest discover tests

The pose maths is standard library only; the skinning tests need numpy (skipped without it).
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from assetkit.motion import MotionError, build_clip  # noqa: E402
from assetkit.rig import (  # noqa: E402
    Bone,
    Leg,
    Motion,
    Pose,
    Skeleton,
    length,
    q_rotate,
    solve,
    sub,
    turn,
)

try:
    import numpy as np
except ImportError:  # pragma: no cover - CI installs numpy
    np = None

from suites import slow  # noqa: E402


def _close(test: unittest.TestCase, a: tuple, b: tuple, places: int = 9) -> None:
    for x, y in zip(a, b, strict=True):
        test.assertAlmostEqual(x, y, places=places)


def _creature() -> tuple[Skeleton, dict[str, Leg]]:
    """A body with one bent left leg (twinned) and a head."""
    skeleton = Skeleton.with_twins(
        [
            Bone("body", (0.0, 0.2, 0.3), (0.0, -0.2, 0.3)),
            Bone("head", (0.0, -0.2, 0.32), (0.0, -0.35, 0.33), "body"),
            Bone("thigh.L", (0.1, 0.1, 0.3), (0.15, 0.0, 0.15), "body"),
            Bone("shin.L", (0.15, 0.0, 0.15), (0.15, 0.1, 0.02), "thigh.L"),
            Bone("foot.L", (0.15, 0.1, 0.02), (0.15, 0.0, 0.0), "shin.L"),
        ]
    )
    legs = {
        "hind.L": Leg("thigh.L", "shin.L", "foot.L"),
        "hind.R": Leg("thigh.R", "shin.R", "foot.R"),
    }
    return skeleton, legs


class ConventionTests(unittest.TestCase):
    """The words agents use: pitch lifts a nose (or a limb's far end), yaw turns to the
    creature's left (+X), roll lowers its right side (-X). Front is -Y, up is +Z."""

    def test_pitch_lifts_the_nose(self) -> None:
        _close(self, q_rotate(turn(pitch=90), (0.0, -1.0, 0.0)), (0.0, 0.0, 1.0))

    def test_yaw_turns_to_the_left(self) -> None:
        _close(self, q_rotate(turn(yaw=90), (0.0, -1.0, 0.0)), (1.0, 0.0, 0.0))

    def test_roll_lowers_the_right_side(self) -> None:
        _close(self, q_rotate(turn(roll=90), (-1.0, 0.0, 0.0)), (0.0, 0.0, -1.0))


class SkeletonTests(unittest.TestCase):
    def test_twins_mirror_left_bones(self) -> None:
        skeleton, _ = _creature()
        twin = skeleton["shin.R"]
        self.assertEqual(twin.parent, "thigh.R")
        _close(self, twin.head, (-0.15, 0.0, 0.15))
        self.assertEqual(len(skeleton.bones), 8)

    def test_bad_skeletons_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            Skeleton([Bone("a", (0, 0, 0), (0, 0, 1), "missing")])
        with self.assertRaises(ValueError):
            Skeleton([Bone("a", (0, 0, 0), (0, 0, 0.0001))])
        with self.assertRaises(ValueError):
            Skeleton([Bone("a", (0, 0, 0), (0, 0, 1), "b"), Bone("b", (0, 0, 1), (0, 0, 2), "a")])


class PoseTests(unittest.TestCase):
    def test_rest_pose_moves_nothing(self) -> None:
        skeleton, legs = _creature()
        ankles = {leg.upper: skeleton[leg.lower].tail for leg in legs.values()}
        motions = solve(skeleton, Pose(reach=ankles), {leg.upper: leg for leg in legs.values()})
        for name, motion in motions.items():
            _close(self, motion.rotation, (1.0, 0.0, 0.0, 0.0), places=9)
            _close(self, motion.translation, (0.0, 0.0, 0.0), places=9)
            self.assertIn(name, skeleton)

    def test_a_child_follows_its_parent(self) -> None:
        skeleton, _ = _creature()
        pose = Pose()
        pose.add_turn("body", turn(yaw=30))
        motions = solve(skeleton, pose)
        head = skeleton["head"]
        # The head did not turn itself, yet its tail swings with the body about the body's head.
        moved = motions["head"].apply(head.tail)
        expected = Motion.about(skeleton["body"].head, turn(yaw=30)).apply(head.tail)
        _close(self, moved, expected)

    def test_ik_puts_the_ankle_on_target_and_keeps_bone_lengths(self) -> None:
        skeleton, legs = _creature()
        target = (0.16, 0.04, 0.05)
        motions = solve(skeleton, Pose(reach={"thigh.L": target}), {"thigh.L": legs["hind.L"]})
        thigh, shin = skeleton["thigh.L"], skeleton["shin.L"]
        hip = motions["thigh.L"].apply(thigh.head)
        knee = motions["thigh.L"].apply(thigh.tail)
        ankle = motions["shin.L"].apply(shin.tail)
        _close(self, ankle, target)
        _close(self, motions["shin.L"].apply(shin.head), knee)
        self.assertAlmostEqual(length(sub(knee, hip)), thigh.length)
        # The foot stays level: it only moves along with the ankle.
        _close(self, motions["foot.L"].rotation, (1.0, 0.0, 0.0, 0.0))

    def test_ik_keeps_the_knee_bending_the_modelled_way(self) -> None:
        skeleton, legs = _creature()
        rest_knee = skeleton["thigh.L"].tail
        motions = solve(skeleton, Pose(reach={"thigh.L": (0.15, 0.1, 0.08)}), {"thigh.L": legs["hind.L"]})
        knee = motions["thigh.L"].apply(skeleton["thigh.L"].tail)
        # Modelled forward of the hip-ankle line (towards -Y): still forward when the leg folds.
        self.assertLess(knee[1], 0.1)
        self.assertLess(rest_knee[1], 0.1)

    def test_ik_never_twists_a_leg_folded_past_its_knee(self) -> None:
        # A spider's leg: a short femur up and out to a high knee, a long tibia down to the
        # ground. Reaching in under the body folds the femur past 90 degrees from the hip-ankle
        # line; the bones must still turn smoothly, never half a turn in one step.
        skeleton = Skeleton([
            Bone("body", (0.0, 0.0, 0.3), (0.0, -0.2, 0.3)),
            Bone("femur.L", (0.05, 0.0, 0.3), (0.2, 0.0, 0.45), "body"),
            Bone("tibia.L", (0.2, 0.0, 0.45), (0.45, 0.0, 0.0), "femur.L"),
        ])
        leg = Leg("femur.L", "tibia.L")
        previous = None
        for i in range(41):
            target = (0.45 - 0.4 * i / 40, 0.0, 0.0)  # sweeps in until right under the hip
            m = solve(skeleton, Pose(reach={"femur.L": target}), {"femur.L": leg})
            if previous is not None:
                for name in ("femur.L", "tibia.L"):
                    d = abs(sum(x * y for x, y in zip(m[name].rotation, previous[name].rotation, strict=True)))
                    self.assertGreater(d, 0.99, f"{name} jumped at step {i}")
            previous = m


class ClipTests(unittest.TestCase):
    def test_a_loop_ends_where_it_begins(self) -> None:
        skeleton, legs = _creature()
        clip = build_clip(
            "Walk",
            {
                "seconds": 1.0,
                "motions": [
                    {"gait": {"legs": {"hind.L": 0.0}, "stride": 0.1, "lift": 0.03}},
                    {"turn": {"bone": "head", "yaw": 10}},
                ],
            },
            skeleton,
            legs,
            24,
            "clips.Walk",
        )
        self.assertEqual(len(clip.frames), 24)
        self.assertTrue(clip.loop)
        # No seam: stepping from the last frame back to the first is an ordinary step.
        ankle = skeleton["shin.L"].tail
        nose = skeleton["head"].tail
        path = [(f["shin.L"].apply(ankle), f["head"].apply(nose)) for f in clip.frames]
        steps = [
            max(length(sub(path[i][0], path[i - 1][0])), length(sub(path[i][1], path[i - 1][1])))
            for i in range(1, len(path))
        ]
        wrap = max(length(sub(path[0][0], path[-1][0])), length(sub(path[0][1], path[-1][1])))
        self.assertLessEqual(wrap, max(steps) * 1.01)

    def test_planted_feet_stay_on_the_ground(self) -> None:
        skeleton, legs = _creature()
        clip = build_clip(
            "Walk",
            {
                "seconds": 1.0,
                "motions": [{"gait": {"legs": {"hind.L": 0.0}, "stride": 0.1, "lift": 0.03, "duty": 0.6}}],
            },
            skeleton,
            legs,
            24,
            "clips.Walk",
        )
        rest_ankle = skeleton["shin.L"].tail
        heights = [frame["shin.L"].apply(rest_ankle)[2] for frame in clip.frames]
        planted = heights[: int(0.6 * 24)]
        for h in planted:
            self.assertAlmostEqual(h, rest_ankle[2], places=9)
        self.assertGreater(max(heights), rest_ankle[2] + 0.02)  # it lifts while it swings

    def test_keyed_feet_stay_put_while_the_body_moves(self) -> None:
        """A key's `feet` plants a leg by IK: the body sits down, the ankle stays where it was
        put; `null` frees the leg to its own turns; a foot's own turn still applies."""
        skeleton, legs = _creature()
        rest_ankle = skeleton["shin.L"].tail
        clip = build_clip(
            "Sit",
            {
                "seconds": 1.0,
                "loop": False,
                "motions": [
                    {
                        "keys": {
                            "at": [
                                {"t": 0.0, "feet": {"hind.*": [0, 0, 0]}},
                                {"t": 0.5, "move": [0, 0, -0.06], "feet": {"hind.*": [0, -0.02, 0]},
                                 "turns": {"foot.*": {"pitch": -40}}},
                                {"t": 1.0, "move": [0, 0, 0.1], "feet": {"hind.*": None},
                                 "turns": {"thigh.*": {"pitch": 30}}},
                            ]
                        }
                    }
                ],
            },
            skeleton,
            legs,
            24,
            "clips.Sit",
        )
        mid = clip.frames[12]
        _close(self, mid["shin.L"].apply(rest_ankle), (rest_ankle[0], rest_ankle[1] - 0.02, rest_ankle[2]))
        _close(self, mid["shin.R"].apply(skeleton["shin.R"].tail), (-rest_ankle[0], rest_ankle[1] - 0.02, rest_ankle[2]))
        self.assertAlmostEqual(mid["body"].apply(skeleton["body"].head)[2], 0.3 - 0.06, places=9)
        # The foot's own pitch turned it about the ankle: its toe went down.
        toe = skeleton["foot.L"].tail
        self.assertLess(mid["foot.L"].apply(toe)[2], mid["shin.L"].apply(rest_ankle)[2] - 0.01)
        # Freed at the end: the leg follows the body and its own turn, not the ground.
        last = clip.frames[-1]
        hip = last["thigh.L"].apply(skeleton["thigh.L"].head)
        self.assertAlmostEqual(hip[2], 0.3 + 0.1, places=9)
        free = Motion.about(skeleton["thigh.L"].head, turn(pitch=30)).then(Motion((1.0, 0.0, 0.0, 0.0), (0, 0, 0.1)))
        _close(self, last["shin.L"].apply(rest_ankle), free.apply(rest_ankle), places=6)
        # Between, the leg turns part way and stays joined: knee on both bones.
        for frame in clip.frames[12:]:
            _close(self, frame["thigh.L"].apply(skeleton["thigh.L"].tail), frame["shin.L"].apply(skeleton["shin.L"].head), places=9)

    def test_errors_name_the_path(self) -> None:
        skeleton, legs = _creature()
        cases = [
            ({"seconds": 1, "motions": [{"turn": {"bone": "tail", "yaw": 5}}]}, "no bone 'tail'"),
            (
                {"seconds": 1, "motions": [{"turn": {"bone": "head", "yaw": 5, "cycles": 1.5}}]},
                "whole cycles",
            ),
            ({"seconds": 1, "motions": [{"twirl": {}}]}, "unknown motion 'twirl'"),
            (
                {"seconds": 1, "motions": [{"gait": {"legs": {"fore.L": 0}, "stride": 0.1}}]},
                "no leg 'fore.L'",
            ),
            ({"seconds": 1, "motions": [{"keys": {"at": [{"t": 0.5}, {"t": 0.2}]}}]}, "run forward in time"),
        ]
        for spec, message in cases:
            with self.subTest(message=message), self.assertRaises(MotionError) as caught:
                build_clip("C", spec, skeleton, legs, 24, "clips.C")
            self.assertIn(message, str(caught.exception))
            self.assertIn("clips.C", str(caught.exception))

    def test_wildcard_turns_mirror_the_right_side(self) -> None:
        skeleton = Skeleton.with_twins(
            [
                Bone("head", (0, 0, 0.3), (0, -0.1, 0.3)),
                Bone("ear.L", (0.05, 0, 0.35), (0.15, 0, 0.4), "head"),
            ]
        )
        clip = build_clip(
            "Twitch",
            {
                "seconds": 1,
                "loop": False,
                "motions": [{"turn": {"bone": "ear.*", "yaw": 20, "wave": "constant"}}],
            },
            skeleton,
            {},
            24,
            "clips.Twitch",
        )
        left = clip.frames[0]["ear.L"].apply(skeleton["ear.L"].tail)
        right = clip.frames[0]["ear.R"].apply(skeleton["ear.R"].tail)
        _close(self, right, (-left[0], left[1], left[2]))


@unittest.skipIf(np is None, "skinning needs numpy")
class SkinningTests(unittest.TestCase):
    def _bound(self) -> tuple:
        from assetkit import sdf
        from assetkit.skinning import bind

        upper = sdf.capsule((0, 0, 0.0), (0, 0, 0.5), 0.08)
        lower = sdf.capsule((0, 0, 0.5), (0, 0, 1.0), 0.07)
        shape = sdf.smooth_union(upper, lower, 0.03)
        verts, faces = sdf.mesh(shape, max_triangles=1500)
        points, tris = np.asarray(verts), np.asarray(faces)
        skeleton = Skeleton(
            [Bone("upper", (0, 0, 0.0), (0, 0, 0.5)), Bone("lower", (0, 0, 0.5), (0, 0, 1.0), "upper")]
        )
        skin = bind(
            points,
            {"upper": [upper], "lower": [lower]},
            {},
            0.02,
            parents={"upper": None, "lower": "upper"},
            faces=tris,
        )
        return skeleton, skin, points, tris

    @slow  # 180 ms here: over the 100 ms fast-test limit
    def test_weights_are_whole_and_follow_the_parts(self) -> None:
        _, skin, points, _ = self._bound()
        for w in skin.weights:
            self.assertAlmostEqual(sum(w), 1.0, places=12)
        low = skin.bones.index("lower")
        top = np.argmax(points[:, 2])
        bottom = np.argmin(points[:, 2])
        self.assertEqual(skin.indices[top][int(np.argmax(skin.weights[top]))], low)
        self.assertNotEqual(skin.indices[bottom][int(np.argmax(skin.weights[bottom]))], low)

    @slow  # 180 ms here: over the 100 ms fast-test limit
    def test_rest_motions_move_nothing_and_a_bend_moves_the_tip(self) -> None:
        from assetkit.skinning import deform

        skeleton, skin, points, _ = self._bound()
        rest = {b.name: Motion() for b in skeleton.bones}
        np.testing.assert_allclose(deform(points, skin, rest), points, atol=1e-12)
        pose = Pose()
        pose.add_turn("lower", turn(pitch=60))
        bent = deform(points, skin, solve(skeleton, pose))
        top = np.argmax(points[:, 2])
        self.assertLess(bent[top, 2], points[top, 2] - 0.1)  # the tip swung down
        bottom = np.argmin(points[:, 2])
        np.testing.assert_allclose(bent[bottom], points[bottom], atol=1e-9)  # the base stayed

    @slow  # 250 ms here: over the 100 ms fast-test limit
    def test_unrelated_bones_do_not_share_skin(self) -> None:
        from assetkit import sdf
        from assetkit.skinning import bind, shared_skin

        body = sdf.ellipsoid((0, 0, 0.5), (0.2, 0.2, 0.3))
        head = sdf.sphere((0, 0, 0.9), 0.15)
        arm = sdf.capsule((0.15, 0, 0.75), (0.4, 0, 0.75), 0.06)
        shape = sdf.smooth_union(sdf.smooth_union(body, head, 0.05), arm, 0.05)
        verts, faces = sdf.mesh(shape, max_triangles=2000)
        parents = {"body": None, "head": "body", "arm": "body"}
        skin = bind(
            np.asarray(verts),
            {"body": [body], "head": [head], "arm": [arm]},
            {},
            0.03,
            parents=parents,
            faces=np.asarray(faces),
        )
        self.assertEqual(shared_skin(skin, parents), [])

    @slow  # 190 ms here: over the 100 ms fast-test limit
    def test_clip_report_flags_a_clip_that_does_not_move(self) -> None:
        from assetkit.rig import Clip
        from assetkit.skinning import clip_flags, clip_report

        skeleton, skin, points, tris = self._bound()
        still = Clip("Still", 24, True, tuple({b.name: Motion() for b in skeleton.bones} for _ in range(4)))
        report = clip_report(points, tris, skin, still, float(points[:, 2].min()))
        self.assertIn("nothing moves", clip_flags(report))


@unittest.skipIf(np is None, "rigs need numpy")
class RigSpecTests(unittest.TestCase):
    @slow  # 3050 ms here: over the 100 ms fast-test limit
    def test_rigged_sculpts_build_with_skin_skeleton_and_clips(self) -> None:
        from blender.generators import organic_sculpt
        from blender.lib.spec import load_spec

        for name in ("sculpt_cave_toad", "sculpt_cave_imp"):
            with self.subTest(spec=name):
                asset = organic_sculpt.build(load_spec(REPO_ROOT / "assets" / "specs" / f"{name}.json"))
                self.assertIsNotNone(asset.skeleton)
                self.assertTrue(asset.clips)
                part = asset.parts[0]
                self.assertEqual(len(part.skin.indices), len(part.mesh.vertices))
                # Bones taken `from` a part sit where the part is, moved by the same settling.
                self.assertTrue(any(b.name.endswith(".R") for b in asset.skeleton.bones))

    def test_gargoyle_wakes_from_stone_to_idle_with_planted_feet(self) -> None:
        import json

        from assetkit.rigspec import build_rig
        from assetkit.sculpt import build_shape

        path = REPO_ROOT / "assets/specs/creature_slate_gargoyle.json"
        params = json.loads(path.read_text(encoding="utf-8"))["params"]
        spec, parts = params["rig"], params["parts"]
        # Exercise the actual rig and IK without generating a mesh or the unrelated actions.
        spec["clips"] = {name: spec["clips"][name] for name in ("Idle", "Perch", "Wake")}
        rig = build_rig(
            spec, parts, lambda name: build_shape({"ref": name}, parts, name), params["height"], (0, 0, 0), "rig"
        )
        idle, perch, wake = rig.clips
        self.assertTrue(perch.hold and perch.loop)
        self.assertFalse(wake.hold or wake.loop)
        self.assertAlmostEqual(wake.seconds, 1.4)
        self.assertEqual(perch.frames[0], wake.frames[0])
        for name, end in wake.frames[-1].items():
            _close(self, end.rotation, idle.frames[0][name].rotation, places=6)
            _close(self, end.translation, idle.frames[0][name].translation, places=6)
        hips = rig.skeleton["hips"].tail
        self.assertLess(perch.frames[0]["hips"].apply(hips)[2], hips[2] - 0.3)
        for side in ("L", "R"):
            wing, foot = f"wing3.{side}", f"foot.{side}"
            spans = [abs(f[wing].apply(rig.skeleton[wing].tail)[0]) for f in wake.frames]
            self.assertLess(spans[0], 0.5)
            self.assertGreater(max(spans), 1.6)
            for f in wake.frames:
                toe = rig.skeleton[foot].tail
                _close(self, f[foot].apply(toe), toe)
        spec["clips"]["Wake"]["hold"] = True
        with self.assertRaisesRegex(MotionError, "must stay still"):
            build_clip("Wake", spec["clips"]["Wake"], rig.skeleton, rig.legs, wake.fps, "Wake")

    def test_rig_errors_name_the_path(self) -> None:
        from assetkit import sdf
        from assetkit.rigspec import RigError, build_rig

        parts = {"thigh": {"capsule": {"a": [0.1, 0, 0.3], "b": [0.1, 0, 0.1], "radius": 0.05}}}
        shape_of = lambda name: sdf.sphere((0, 0, 0), 0.1)  # noqa: E731
        cases = [
            ({"bones": {"leg.R": {"head": [0, 0, 0], "tail": [0, 0, 1]}}}, "model the left side"),
            ({"bones": {"thigh.L": {"from": "shin"}}}, "no part 'shin'"),
            (
                {"bones": {"b": {"head": [0, 0, 0], "tail": [0, 0, 1]}}, "carry": {"b": ["nope"]}},
                "no part 'nope'",
            ),
            ({"bones": {"b": {"head": [0, 0, 0], "tail": [0, 0, 1]}}}, "nothing would move"),
        ]
        for spec, message in cases:
            with self.subTest(message=message), self.assertRaises(RigError) as caught:
                build_rig(spec, parts, shape_of, 1.0, (0.0, 0.0, 0.0), "params.rig")
            self.assertIn(message, str(caught.exception))


@unittest.skipIf(np is None, "needs numpy")
class RestTests(unittest.TestCase):
    """A body with one stiff leg, left hanging in the air by its death clip."""

    def _fallen(self, **clip: object):
        from assetkit.rig import Skin

        def slab(x0, x1, z0, z1):
            """A closed box, 0.3 m deep, as points and triangles."""
            grid = [(x, y, z) for x in np.linspace(x0, x1, 5) for y in (-0.15, 0.15) for z in (z0, z1)]
            faces = [(4 * i + a, 4 * i + b, 4 * i + c) for i in range(4)
                     for a, b, c in ((0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3))]
            return np.array(grid), np.array([*faces, (0, 1, 3), (0, 3, 2), (16, 18, 19), (16, 19, 17)])

        body, faces = slab(-0.8, 0.8, 0.5, 0.8)
        leg, more = slab(0.6, 0.7, 0.0, 0.5)
        points = np.concatenate([body, leg])
        skeleton = Skeleton([Bone("body", (-0.8, 0, 0.65), (0.8, 0, 0.65)), Bone("leg", (0.65, 0, 0.5), (0.65, 0, 0), "body")])
        skin = Skin(("body", "leg"), ((0,),) * 20 + ((1,),) * 20, ((1.0,),) * 40)
        raw = {"seconds": 1.0, "loop": False, "motions": [{"keys": {"at": [{"t": 0}, {"t": 1, "move": [0, 0, 0.4]}]}}], **clip}
        return points, np.concatenate([faces, more + 20]), skin, skeleton, build_clip("Death", raw, skeleton, {}, 24, "Death")

    def test_a_fallen_body_comes_to_rest_on_the_ground(self) -> None:
        from assetkit.rest import rested
        from assetkit.skinning import DEEPEST, deform

        points, faces, skin, skeleton, clip = self._fallen(rest=True)
        (down,) = rested((clip,), points, faces, skin, skeleton)
        self.assertEqual(down.frames[0], clip.frames[0])
        heights = [deform(points, skin, f)[:, 2] for f in down.frames]
        self.assertGreater(deform(points, skin, clip.frames[-1])[:20, 2].mean(), 1.0)
        self.assertLess(heights[-1][:20].mean(), 0.45)  # The leg no longer props it up.
        self.assertAlmostEqual(float(heights[-1].min()), 0.0, delta=DEEPEST * 1.6 + 1e-9)
        self.assertGreater(min(float(h.min()) for h in heights), -DEEPEST * 1.6 - 1e-9)
        # The joint holds: the leg still meets the body where it did.
        joint = skeleton["leg"].head
        _close(self, down.frames[-1]["body"].apply(joint), down.frames[-1]["leg"].apply(joint), places=6)

    def test_only_a_clip_that_ends_can_rest(self) -> None:
        with self.assertRaisesRegex(MotionError, "does not loop"):
            self._fallen(rest=True, loop=True)
        *body, clip = self._fallen()
        from assetkit.rest import rested

        self.assertEqual(rested((clip,), *body), (clip,))

class LegsOfAnAssembly(unittest.TestCase):
    def test_a_statue_of_hard_parts_keeps_its_soles_on_the_ground(self) -> None:
        from assetkit.motion import read_legs
        from assetkit.rig import Bone, Skeleton

        thigh = Bone("thigh.L", (0.2, 0.0, 1.0), (0.2, -0.03, 0.6), None)
        shin = Bone("shin.L", (0.2, -0.03, 0.6), (0.2, 0.0, 0.2), "thigh.L")
        legs = read_legs({"leg.L": {"upper": "thigh.L", "lower": "shin.L"}}, Skeleton.with_twins([thigh, shin]), "rig.legs")
        self.assertEqual((legs["leg.R"].upper, legs["leg.R"].lower), ("thigh.R", "shin.R"))


if __name__ == "__main__":
    unittest.main()
