"""assetkit.heap and assetkit.goods: what settled lies in its crate and in nothing else (no Blender)."""

from __future__ import annotations

import random
import unittest

from assetkit.goods import goods
from assetkit.heap import Hold, deepest, settle
from tests.suites import slow


class Heaps(unittest.TestCase):
    @slow
    def test_what_settled_rests_beside_the_others(self):
        rng = random.Random(4)
        things = [[(0.0, 0.0, 0.0, rng.uniform(0.02, 0.026)), (0.03, 0.0, 0.0, 0.018)] for _ in range(40)]
        rests = settle(things, Hold((0.2, 0.14), 0.1), 1)
        lying = [r for r in rests if r is not None]
        self.assertGreater(len(lying), 20)
        self.assertLess(deepest(things, rests), 0.003)
        self.assertTrue(all(r.at[2] > 0.01 for r in lying), "nothing fell through the floor")

    @slow
    def test_every_kind_fills_its_crate(self):
        for kind in ("breadfruit", "plum", "pod", "banana", "gourd", "pepper", "tuber", "mushroom"):
            with self.subTest(kind):
                self.assertGreater(len(goods(kind, "crate", [0.42, 0.3, 0.1], 12, 3, 0.25, False)), 12)

    def test_an_unknown_kind_is_refused(self):
        with self.assertRaises(Exception):
            goods("stone", "crate", [0.42, 0.3, 0.1], 3, 1, 0.3, False)


if __name__ == "__main__":
    unittest.main()
