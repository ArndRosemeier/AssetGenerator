"""The big animals made from code (tools/beasts). Slow: they need numba and scipy, which the kit does not."""

from __future__ import annotations

import importlib.util
import unittest

from tests.suites import slow

HAVE = all(importlib.util.find_spec(m) for m in ("numba", "scipy"))


@slow
@unittest.skipUnless(HAVE, "needs numba and scipy (tools/beasts/README.md)")
class CrestbackTest(unittest.TestCase):
    def test_bones_come_after_their_parents_and_mirror(self) -> None:
        from tools.beasts.motion import _skeleton

        bones = _skeleton()
        at = {b[0]: i for i, b in enumerate(bones)}
        self.assertEqual(len(at), len(bones))
        for i, (name, parent, head, tail, _) in enumerate(bones):
            if parent is not None:
                self.assertLess(at[parent], i, name)
            if name.endswith("_l"):
                other = bones[at[name[:-2] + "_r"]]
                for here, there in ((head, other[2]), (tail, other[3])):
                    self.assertAlmostEqual(here[0], -there[0])
                    self.assertAlmostEqual(here[1], there[1])

    def test_a_foot_stays_down_while_the_hips_sink_and_the_heel_rises(self) -> None:
        from tools.beasts import motion

        for hips in ((0, 0, 0), (0.04, -0.06, 0.05)):
            for side in "lr":
                for kind in ("back", "front"):
                    for z, heel in ((0.0, 0.0), (0.3, 0.0), (-0.3, 25.0)):
                        pose = motion.Pose()
                        pose.shift = motion.np.array(hips, float)
                        pose.solve()
                        miss = motion.plant(pose, side, kind, z=z, heel=heel)
                        self.assertLess(miss, 0.001, (hips, side, kind, z))

    def test_a_turn_to_the_right_mirrors_the_left(self) -> None:
        from tools.beasts import motion

        pose = motion.Pose()
        pose.turn["front_humerus_l"] = motion.euler(10, 20, 30)
        pose.shift = motion.np.array([0.1, 0.2, 0.3])
        there = motion.mirrored(motion.record([pose]))
        self.assertGreater(abs(there["turn"]["front_humerus_r"][0][0]), 0.01)
        back = motion.mirrored(there)
        self.assertTrue(motion.np.allclose(back["turn"]["front_humerus_l"], motion.record([pose])["turn"]["front_humerus_l"]))
        self.assertTrue(motion.np.allclose(back["shift"], motion.record([pose])["shift"]))

    def test_a_tail_let_go_lies_on_the_ground(self) -> None:
        from tools.beasts import motion

        pose = motion.Pose()
        pose.shift = motion.np.array([0, -motion.SINK, 0.0])
        pose.solve()
        motion.lay(pose, motion.TAIL_BONES, motion.DEEP, 1.0)
        tip = pose.pos[motion.INDEX["tail_8"]][1]
        self.assertGreater(tip, 0.0)
        self.assertLess(tip, 0.25)


if __name__ == "__main__":
    unittest.main()
