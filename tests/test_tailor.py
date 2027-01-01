"""Clothes made from code (tools/tailor). Slow: they need numba and scipy, which the kit does not."""

from __future__ import annotations

import importlib.util
import unittest

from tests.suites import slow


def have() -> bool:
    try:
        return all(importlib.util.find_spec(m) for m in ("numba", "scipy", "PIL", "bpy"))
    except ImportError:  # the kit's own run bars Blender's modules
        return False



@slow
@unittest.skipUnless(have(), "needs numba, scipy, bpy and pillow; on its own: AG_SLOW=1 python -m unittest tests.test_tailor")
class TailorTest(unittest.TestCase):
    def test_garments_have_names_of_their_own(self) -> None:
        from tools.tailor.wardrobe import CUTS, SHOES

        names = [c.name for c in (*CUTS, *SHOES)]
        self.assertEqual(len(names), len(set(names)))

    def test_a_hem_keeps_its_lining_behind_the_cloth(self) -> None:
        import numpy as np

        from tools.tailor.bundle import ride
        from tools.tailor.make import thicken

        n = 12
        x, y = np.meshgrid(np.linspace(0, 0.11, n), np.linspace(0, 0.11, n), indexing="ij")
        v = np.stack([x.ravel(), y.ravel(), np.full(n * n, 0.02)], 1)
        i = np.arange(n * n).reshape(n, n)
        a, b, c, d = (q.ravel() for q in (i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]))
        f = np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        t, g, _ = thicken(v, f, v)
        lined = np.arange(len(t)) >= len(v)
        self.assertTrue(lined.any())
        # The skin is the plane z = 0; the lining starts out on a far-off place of it.
        at = t * [1, 1, 0] + np.where(lined, 0.05, 0.0)[:, None] * [1, 0, 0]
        new, back = ride(t, g, np.ones(len(t), bool), at)
        inside = lined & (np.abs(back).sum(1) > 0)
        self.assertGreater(inside.sum(), 0.5 * lined.sum())
        self.assertLess(np.abs(new[inside] - t[inside] * [1, 1, 0]).max(), 1e-3)
        self.assertTrue((back[inside, 2] < 0).all())


if __name__ == "__main__":
    unittest.main()
