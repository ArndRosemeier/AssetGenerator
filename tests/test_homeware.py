"""assetkit.homeware: every thing is closed in every style and keeps its size (no Blender)."""

from __future__ import annotations

import unittest
from collections import Counter

from assetkit.homeware import LINES, SHAPES, THINGS, homeware

from tests.suites import slow

SLOTS = {"wall", "other", "accent", "frame", "glass", "lamp", "throw"}


class HomewareTest(unittest.TestCase):
    def _sound(self, thing: str, shape: str, line: str) -> None:
        for (verts, faces), slot, _bevel, _bone in homeware(thing, shape, line):
            self.assertLessEqual({slot} if isinstance(slot, str) else set(slot), SLOTS)
            edges = Counter((f[i], f[(i + 1) % len(f)]) for f in faces for i in range(len(f)))
            for (a, b), n in edges.items():
                self.assertEqual((n, edges[(b, a)]), (1, 1), f"{thing} {shape} {line}: edge {a}-{b}")
            self.assertLess(max(abs(c) for v in verts for c in v), 0.33)

    def test_a_cup_is_closed_in_the_hardest_style(self) -> None:
        self._sound("cup", "wedge", "pointed")

    def test_an_unknown_thing_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            homeware("throne", "box", "straight")

    @slow
    def test_everything_is_closed_in_every_style(self) -> None:
        for thing in THINGS:
            for shape in SHAPES:
                for line in LINES:
                    with self.subTest(thing=thing, shape=shape, line=line):
                        self._sound(thing, shape, line)
