"""assetkit.furnishing: every piece is closed, keeps its size and has a level top (no Blender)."""

from __future__ import annotations

import unittest
from collections import Counter

from assetkit.furnishing import SIZES, THINGS, bearings, furnishing
from assetkit.homeware import LINES, SHAPES

from tests.suites import slow

SLOTS = {"body", "other", "accent", "frame", "glass", "cloth", "throw", "soil", "wall", "water", "lamp"}
# Where things can be put down on it, if that is not its very top. Nobody puts anything on the others.
LEVEL = {"stall": 0.84}
NO_TOP = {"shrine", "machine", "basin", "instrument", "perch", "leaner", "holdfast"}


class FurnishingTest(unittest.TestCase):
    def _sound(self, thing: str, bearing: str, shape: str, line: str) -> None:
        hx, hy, high = SIZES[thing]
        what = f"{thing} {bearing} {shape} {line}"
        level = 0.0
        for (verts, faces), slot, _bevel, _bone in furnishing(thing, bearing, shape, line):
            self.assertLessEqual({slot} if isinstance(slot, str) else set(slot), SLOTS)
            edges = Counter((f[i], f[(i + 1) % len(f)]) for f in faces for i in range(len(f)))
            for (a, b), n in edges.items():
                self.assertEqual((n, edges[(b, a)]), (1, 1), f"{what}: edge {a}-{b}")
            self.assertLess(max(abs(v[0]) for v in verts), hx * 1.2 + 0.05, what)
            self.assertLess(max(abs(v[1]) for v in verts), hy * 1.2 + 0.05, what)
            self.assertGreater(min(v[2] for v in verts), -0.001, what)
            top = [v for v in verts if abs(v[2] - LEVEL.get(thing, high)) < 1e-6]
            level = max([level, *(abs(v[0]) for v in top)])
            self.assertLess(max(v[2] for v in verts), high + 0.25, what)
        # What is put down on it finds a top at the height that was asked for.
        if thing not in NO_TOP:
            self.assertGreater(level, hx * 0.6, what)

    def test_a_seat_is_sound(self) -> None:
        self._sound("seat", "frame", "wedge", "pointed")

    def test_an_unknown_thing_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            furnishing("chest", "hung", "box", "straight")

    @slow
    def test_everything_is_sound_in_every_style(self) -> None:
        for thing in THINGS:
            for bearing in bearings(thing):
                for shape in SHAPES:
                    for line in LINES:
                        with self.subTest(thing=thing, bearing=bearing, shape=shape, line=line):
                            self._sound(thing, bearing, shape, line)
