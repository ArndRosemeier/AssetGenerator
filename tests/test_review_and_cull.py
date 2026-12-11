"""Clean review pictures, the review round's files, and the hidden-face cull.

    python -m unittest discover tests

Needs numpy (skipped without it); no Blender.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

try:
    import numpy as np
except ImportError:  # pragma: no cover - CI installs numpy
    np = None

from assetkit import Asset, MeshBuilder, Part  # noqa: E402
from blender.lib.spec import MaterialSpec  # noqa: E402

GREY = MaterialSpec(base_color=(0.5, 0.5, 0.5, 1.0), roughness=0.8, metallic=0.0)

from suites import slow  # noqa: E402


def _boxes(*boxes: tuple[tuple, tuple]) -> object:
    from assetview import from_asset

    builder = MeshBuilder(("grey",))
    for lower, upper in boxes:
        builder.add_box_bounds(lower, upper, "grey")
    return from_asset(Asset((Part("test", builder.build(), {"grey": GREY}),)))


@unittest.skipIf(np is None, "assetview needs numpy")
class CullTest(unittest.TestCase):
    @slow  # up to 70 ms here: too close to the 100 ms fast-test limit
    def test_a_box_inside_a_box_is_never_seen(self) -> None:
        from assetview.cull import seen_faces

        model = _boxes(((-1, -1, 0), (1, 1, 2)), ((-0.3, -0.3, 0.7), (0.3, 0.3, 1.3)))
        seen = seen_faces(model, count=24, size=128)
        corners = model.positions[model.triangles]
        outer = np.abs(corners[:, :, :2]).max(axis=(1, 2)) > 0.5  # a face of the outer box
        self.assertTrue(seen[outer].all(), "every outer face is seen")
        self.assertFalse(seen[~outer].any(), "no inner face is seen")

    @slow  # 730 ms here: over the 100 ms fast-test limit
    def test_a_small_part_on_top_stays_and_only_its_hidden_side_goes(self) -> None:
        from assetview.cull import proof, seen_faces

        # Sunk a little into the plate, as assembly pieces are (a face lying exactly on another is kept).
        model = _boxes(((-1, -1, 0), (1, 1, 0.2)), ((-0.02, -0.02, 0.19), (0.02, 0.02, 0.24)))
        seen = seen_faces(model, count=48, size=512)  # the knob is about 7 pixels wide here
        centres = model.positions[model.triangles].mean(axis=1)
        knob = (np.abs(centres[:, 0]) <= 0.02) & (np.abs(centres[:, 1]) <= 0.02) & (centres[:, 2] > 0.18)
        knob_bottom = knob & np.isclose(centres[:, 2], 0.19)
        self.assertTrue(seen[knob & ~knob_bottom].all(), "the knob's top and sides are kept")
        self.assertFalse(seen[knob_bottom].any(), "the knob's bottom, inside the plate, goes")
        _, differ = proof(model, seen, size=96)
        self.assertEqual(differ, 0)

    @slow  # up to 80 ms here: too close to the 100 ms fast-test limit
    def test_upper_only_drops_the_bottom(self) -> None:
        from assetview.cull import seen_faces

        model = _boxes(((-1, -1, 0), (1, 1, 1)))
        bottom = np.isclose(model.positions[model.triangles][:, :, 2], 0).all(axis=1)
        self.assertTrue(seen_faces(model, count=24, size=64)[bottom].all())
        self.assertFalse(seen_faces(model, count=24, size=64, upper_only=True)[bottom].any())


@unittest.skipIf(np is None, "assetview needs numpy")
class ReviewTest(unittest.TestCase):
    def test_clean_views_show_only_the_asset(self) -> None:
        from assetview.views import PLAIN, clean_views

        images = clean_views(_boxes(((-1, -1, 0), (1, 1, 1))), size=64)
        self.assertEqual(set(images), {"hero", "back", "low"})
        for image in images.values():
            self.assertEqual(image.shape, (64, 64, 3))
            self.assertTrue(np.allclose(image[0, 0], PLAIN), "corners are plain background")
            self.assertTrue((np.abs(image - PLAIN).max(axis=2) > 0.05).any(), "the asset is drawn")

    def test_a_round_needs_a_filled_in_brief_and_writes_only_what_the_judge_may_open(self) -> None:
        from tools import review

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            briefs, out = root / "reviews", root / "out"
            fake = {"hero": np.zeros((8, 8, 3)), "back": np.ones((8, 8, 3))}
            with (
                mock.patch.object(review, "BRIEF_DIR", briefs),
                mock.patch.object(review, "REPO_ROOT", root),
                mock.patch.object(review, "candidate_images", return_value=fake),
            ):
                with self.assertRaises(review.ReviewError):
                    review.make_round("thing", out, None, False, 8)
                review.init_brief("thing")
                with self.assertRaises(review.ReviewError):  # the feel is still TODO
                    review.make_round("thing", out, None, False, 8)
                brief = json.loads((briefs / "thing.json").read_text())
                brief["feel"] = "A thing."
                brief["reference"] = ["reviews/thing/ref.png"]
                (briefs / "thing.json").write_text(json.dumps(brief))
                (briefs / "thing").mkdir()
                (briefs / "thing" / "ref.png").write_bytes(b"not really a png")

                first = review.make_round("thing", out, None, False, 8)
                names = sorted(Path(f).name for f in first["files"])
                self.assertEqual(names, ["candidate_back.png", "candidate_hero.png", "reference_1.png"])
                self.assertIn("A thing.", Path(first["prompt"]).read_text())

                review.snapshot("thing", "before", out, False, 8)
                second = review.make_round("thing", out, "before", False, 8)
                self.assertEqual(second["round"], 2)
                folder = Path(second["folder"])
                self.assertEqual(
                    sorted(p.name for p in folder.iterdir()),
                    ["A_back.png", "A_hero.png", "B_back.png", "B_hero.png", "prompt.md"],
                )
                key = json.loads(Path(second["key"]).read_text())
                self.assertEqual(sorted(key.values()), ["before", "now"])
                self.assertNotEqual(
                    Path(second["key"]).parent, folder, "the key is not where the judge looks"
                )


if __name__ == "__main__":
    unittest.main()
