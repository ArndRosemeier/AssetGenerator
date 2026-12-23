"""`assetkit.baked`: maps baked from a full-detail model, averaged, spread and put in the UV frame."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]


@unittest.skipIf(np is None, "needs numpy")
class BakedTests(unittest.TestCase):
    def test_what_was_not_baked_counts_for_nothing_and_is_filled(self) -> None:
        from assetkit.baked import fill, shrink, widen

        baked = np.zeros((8, 8, 4))
        baked[:, 1] = (0.5, 0.25, 1.0, 1.0)  # one column of paint, the rest empty and black
        small = shrink(baked, 2)
        np.testing.assert_allclose(small[:, 0], [(0.5, 0.25, 1.0, 1.0)] * 4)
        self.assertEqual(small[:, 1:].max(), 0.0)
        self.assertEqual(widen(small, 1)[..., 3].sum(axis=1).tolist(), [2.0] * 4)
        np.testing.assert_allclose(fill(small)[..., :3], np.broadcast_to((0.5, 0.25, 1.0), (4, 4, 3)))

    def test_a_renderer_gets_the_full_models_normal_back(self) -> None:
        """Drawn the way Engine does it: the frame from the face's own UVs, a smooth normal bent
        away from the face, UVs turned and squeezed."""
        from assetkit.baked import in_uv_frame

        points = np.array([[0.0, 0.0, 0.0], [2.0, 0.0, 0.3], [0.2, 1.0, 0.1]])
        normals = np.array([[0.3, 0.0, 1.0], [-0.2, 0.4, 1.0], [0.0, -0.3, 1.0]])
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        uv = np.array([[[0.1, 0.9], [0.2, 0.1], [0.9, 0.8]]])
        wanted = np.array([0.35, -0.2, 0.9]) / np.linalg.norm([0.35, -0.2, 0.9])
        world = np.ones((16, 16, 4))
        world[..., :3] = wanted * 0.5 + 0.5
        baked = in_uv_frame(points, normals, np.array([[0, 1, 2]]), uv, world)

        row, column = 9, 6  # a texel well inside the triangle
        self.assertEqual(baked[row, column, 3], 1.0)
        one, two = points[1] - points[0], points[2] - points[0]
        by_one, by_two = uv[0, 1] - uv[0, 0], uv[0, 2] - uv[0, 0]
        at = np.array([(column + 0.5) / 16, (row + 0.5) / 16]) - uv[0, 0]
        b, c = np.linalg.solve(np.stack([by_one, by_two], axis=1), at)
        n = normals[0] * (1 - b - c) + normals[1] * b + normals[2] * c
        n /= np.linalg.norm(n)
        facing = np.sign(np.cross(one, two) @ n)
        frame = [(np.cross(two, n) * by_one[k] + np.cross(n, one) * by_two[k]) * facing for k in (0, 1)]
        scale = max(np.linalg.norm(frame[0]), np.linalg.norm(frame[1]))
        x, y, z = baked[row, column, :3] * 2.0 - 1.0
        drawn = frame[0] / scale * x + frame[1] / scale * y + n * z
        np.testing.assert_allclose(drawn / np.linalg.norm(drawn), wanted, atol=1e-6)


if __name__ == "__main__":
    unittest.main()
