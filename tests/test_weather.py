"""`assetkit.weather`: pattern layers painted over a generated model's own colour map."""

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
from assetkit.material import parse_pattern  # noqa: E402


@unittest.skipIf(np is None, "needs numpy")
class WeatherTests(unittest.TestCase):
    def _wall(self):
        # A 1 m square wall standing on z = 0, its UVs filling a 16 px map (v down the image).
        vertices = np.array([[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1]], dtype=np.float64)
        triangles = np.array([[0, 1, 2], [0, 2, 3]])
        uvs = np.array([[0, 1], [1, 1], [1, 0], [0, 0]], dtype=np.float64)
        return vertices, triangles, uvs

    def test_grime_lands_low_whatever_the_map_says(self) -> None:
        from assetkit import png
        from assetkit.weather import weather

        vertices, triangles, uvs = self._wall()
        white = Textures(color=png.encode(np.ones((16, 16, 3))))
        pattern = parse_pattern(
            {"layers": [{"gradient": {"color": [0, 0, 0], "axis": "z", "from": 0.0, "to": 0.5}}]}, "pattern"
        )
        out = png.decode(weather(vertices, triangles, uvs, white, pattern).color)
        # Image rows run top first; the wall's foot (v = 1) is the bottom row.
        self.assertLess(out[-1].mean(), 0.2)
        self.assertGreater(out[0].mean(), 0.95)

    def test_relief_is_refused(self) -> None:
        from assetkit import png
        from assetkit.weather import WeatherError, weather

        vertices, triangles, uvs = self._wall()
        white = Textures(color=png.encode(np.ones((16, 16, 3))))
        pattern = parse_pattern(
            {"layers": [{"mottle": {"color": [0, 0, 0], "relief": 0.002}}]}, "pattern"
        )
        with self.assertRaises(WeatherError):
            weather(vertices, triangles, uvs, white, pattern)


if __name__ == "__main__":
    unittest.main()
