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


if __name__ == "__main__":
    unittest.main()
