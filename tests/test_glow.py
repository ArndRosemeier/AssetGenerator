"""`assetkit.glow`: the parts of a generated model that give light, picked by colour and height."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

try:
    import numpy as np
except ImportError:  # pragma: no cover - CI installs numpy
    np = None  # type: ignore[assignment]

from assetkit.asset import Textures  # noqa: E402


@unittest.skipIf(np is None, "needs numpy")
class GlowTests(unittest.TestCase):
    def _lamp(self):
        # A 1 m wall on z = 0: its left half blue glass, its right half rusty iron.
        from assetkit import png

        vertices = np.array([[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1]], dtype=np.float64)
        triangles = np.array([[0, 1, 2], [0, 2, 3]])
        uvs = np.array([[0, 1], [1, 1], [1, 0], [0, 0]], dtype=np.float64)
        image = np.zeros((16, 16, 3))
        image[:, :8] = (0.5, 0.7, 1.0)
        image[:, 8:] = (0.5, 0.25, 0.1)
        return vertices, triangles, uvs, Textures(color=png.encode(image))

    def test_only_the_glass_above_the_mark_glows_in_its_own_colour(self) -> None:
        from assetkit import png
        from assetkit.glow import glow

        out = glow(*self._lamp(), hue=(200, 230), above=0.5, strength=3.0)
        lit = png.decode(out.emissive)
        self.assertEqual(out.emissive_strength, 3.0)
        np.testing.assert_allclose(lit[2, 3], (0.5, 0.7, 1.0), atol=0.01)
        self.assertEqual(lit[:, 9:].max(), 0.0)  # the iron
        self.assertEqual(lit[10:].max(), 0.0)  # below the mark

    def test_a_glow_that_finds_nothing_is_an_error(self) -> None:
        from assetkit.glow import GlowError, glow

        with self.assertRaises(GlowError):
            glow(*self._lamp(), hue=(100, 130), strength=1.0)


if __name__ == "__main__":
    unittest.main()
