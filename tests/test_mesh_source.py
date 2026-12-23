"""`mesh.source`: a generated model read without Blender, placed in the kit's frame and rigged."""

from __future__ import annotations

import importlib
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

try:
    import numpy as np
except ImportError:  # pragma: no cover - CI installs numpy
    np = None  # type: ignore[assignment]

from assetkit import Asset, Textures  # noqa: E402
from assetkit.asset import textures_of  # noqa: E402
from blender.lib.spec import load_spec  # noqa: E402

SPEC = REPO_ROOT / "assets" / "specs" / "creature_murkwatcher.json"
PNG = b"\x89PNG\r\n\x1a\n"

from suites import slow  # noqa: E402


@unittest.skipIf(np is None, "needs numpy")
class MeshSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.spec = load_spec(SPEC)
        cls.asset = importlib.import_module("blender.generators.mesh_source").build(cls.spec)

    def test_placed_in_the_kit_frame(self) -> None:
        asset: Asset = self.asset
        (x0, y0, z0), (x1, y1, z1) = asset.parts[0].mesh.bounds()
        self.assertAlmostEqual(z0, 0.0, places=9)
        self.assertAlmostEqual(z1, self.spec.params["height"], places=6)
        self.assertAlmostEqual(x0 + x1, 0.0, places=9)
        self.assertAlmostEqual(y0 + y1, 0.0, places=9)

    def test_shift_moves_the_body_off_the_footprint_centre(self) -> None:
        mod = importlib.import_module("blender.generators.mesh_source")
        v = np.array([[0.0, 0.0, 0.0], [2.0, 1.0, 1.0]])
        p = mod._placed(v, 1.0, 0.0, (0.25, -0.5))
        self.assertAlmostEqual(p[:, 0].min() + p[:, 0].max(), 0.5)
        self.assertAlmostEqual(p[:, 1].min() + p[:, 1].max(), -1.0)
        self.assertAlmostEqual(p[:, 2].min(), 0.0)

    def test_keeps_its_uvs_and_textures(self) -> None:
        part = self.asset.parts[0]
        self.assertEqual(len(part.mesh.uvs), len(part.mesh.vertices))
        uv = np.asarray(part.mesh.uvs)
        self.assertTrue(((uv >= 0.0) & (uv <= 1.0)).all())
        textures = textures_of(part.materials[part.mesh.slots[0]])
        self.assertIsInstance(textures, Textures)
        for image in (textures.color, textures.metallic_roughness, textures.normal):
            self.assertTrue(image is not None and image.startswith(PNG))

    def test_a_baked_source_brings_its_occlusion(self) -> None:
        read_source = importlib.import_module("blender.generators.mesh_source").read_source
        sources = REPO_ROOT / "assets" / "sources"
        self.assertTrue(read_source(sources / "creature_wharf_rat" / "mesh.glb").textures.occlusion)
        self.assertFalse(self.asset.parts[0].materials["hide"].textures.occlusion)

    def test_seams_move_as_one(self) -> None:
        """glTF splits vertices along UV seams; both copies must get the same weights, or the
        seam opens as the body moves."""
        part = self.asset.parts[0]
        points = np.round(np.asarray(part.mesh.vertices) / 1e-6).astype(np.int64)
        _, inverse, counts = np.unique(points, axis=0, return_inverse=True, return_counts=True)
        inverse = inverse.reshape(-1)
        seen: dict[int, tuple] = {}
        split = 0
        for v, key in enumerate(inverse):
            if counts[key] < 2:
                continue
            split += 1
            here = (part.skin.indices[v], part.skin.weights[v])
            self.assertEqual(seen.setdefault(int(key), here), here)
        self.assertGreater(split, 0, "the source has no seams to test")

    def test_thinned_seams_move_as_one(self) -> None:
        """A reduced model's seams can be thinned apart on each side, so their vertices no longer
        meet; open-edge vertices that close together share one skin weight, or the seam opens
        into a crack when the body bends. Never across bones that do not touch (an `apart` cut)."""
        from types import SimpleNamespace

        weld = importlib.import_module("blender.generators.mesh_source")._seam_weld
        gap = 0.01  # of an edge 1 long: the two sides of a thinned seam
        # Two strips of quads, one each side of x = 0, their facing edges `gap` apart.
        pts, tris = [], []
        for side in (-1, 1):
            base = len(pts)
            for k in range(4):
                pts += [(side * gap / 2, float(k), 0.0), (side * (gap / 2 + 1.0), float(k), 0.0)]
            for k in range(3):
                a, b, c, d = base + 2 * k, base + 2 * k + 1, base + 2 * k + 2, base + 2 * k + 3
                tris += [(a, b, d), (a, d, c)] if side > 0 else [(a, d, b), (a, c, d)]
        points, triangles = np.array(pts), np.array(tris)

        def rig(left: str, right: str, parent: str | None) -> SimpleNamespace:
            bones = [SimpleNamespace(name=left, parent=None), SimpleNamespace(name=right, parent=parent)]
            carriers = {left: [lambda q: q[:, 0] + 1.0], right: [lambda q: 1.0 - q[:, 0]]}
            if left == right:
                carriers = {left: [lambda q: np.abs(q[:, 0])]}
            return SimpleNamespace(carriers=carriers, skeleton=SimpleNamespace(bones=bones))

        inner = [2 * k for k in range(4)]  # left strip's seam side; the right's is 8 + these
        for left, right, parent, joined in (("a", "a", None, True), ("a", "b", "a", True), ("a", "b", None, False)):
            _, inverse = weld(points, triangles, rig(left, right, parent))
            together = [inverse[v] == inverse[v + 8] for v in inner]
            self.assertEqual(all(together) if joined else any(together), joined, (left, right, parent))
        self.assertEqual(len(set(inverse.tolist())), len(points), "far vertices stay apart")

    def test_rig_and_clips(self) -> None:
        asset = self.asset
        self.assertEqual(len(asset.parts[0].skin.indices), len(asset.parts[0].mesh.vertices))
        self.assertEqual(
            [c.name for c in asset.clips], ["Idle", "Drift", "Lunge", "Recoil", "Death"]
        )
        self.assertIn("feeler_upper.R", asset.skeleton)

    @slow  # 340 ms here: over the 100 ms fast-test limit
    def test_apart_cuts_the_faces_between_two_bones(self) -> None:
        """`apart` cuts the triangles that join two bones' flesh (a hand fused to a thigh), so
        they move apart without a sheet of stretched skin; the rest of the mesh stays."""
        from dataclasses import replace

        generator = importlib.import_module("blender.generators.mesh_source")
        cut = generator.build(replace(self.spec, params=dict(self.spec.params, apart=[["body", "skirt1"]])))
        whole = len(self.asset.parts[0].mesh.faces)
        kept = len(cut.parts[0].mesh.faces)
        self.assertLess(kept, whole)
        self.assertGreater(kept, 0.9 * whole)
        used = {v for face in cut.parts[0].mesh.faces for v in face}
        self.assertEqual(len(cut.parts[0].mesh.vertices), len(used), "a vertex of no face counts in the size")

    def test_apart_pairs_take_their_mirror_image(self) -> None:
        """A `.L` pair also cuts its `.R` twin; a pair across the middle (the two thighs of
        fused trousers) is its own mirror image and stays one pair."""
        generator = importlib.import_module("blender.generators.mesh_source")
        rig = self.asset
        pairs = generator._apart_pairs([["feeler_upper.L", "body"], ["feeler_upper.L", "feeler_upper.R"]], rig)
        self.assertIn(frozenset(["feeler_upper.R", "body"]), pairs)
        self.assertIn(frozenset(["feeler_upper.L", "feeler_upper.R"]), pairs)
        self.assertTrue(all(len(p) == 2 for p in pairs))
        self.assertEqual(len(pairs), 3)

    @slow  # 340 ms here: over the 100 ms fast-test limit
    def test_drop_removes_a_stray_piece(self) -> None:
        """`drop` takes out the triangles inside a box, and the vertices only they used."""
        from dataclasses import replace

        from blender.lib.spec import SpecError

        generator = importlib.import_module("blender.generators.mesh_source")
        whole = self.asset.parts[0].mesh
        (x0, y0, z0), (x1, y1, z1) = whole.bounds()
        box = [[x0 - 1, y0 - 1, z1 - 0.1 * (z1 - z0)], [x1 + 1, y1 + 1, z1 + 1]]  # the top tenth
        cut = generator.build(replace(self.spec, params=dict(self.spec.params, drop=[box]))).parts[0].mesh
        self.assertLess(len(cut.faces), len(whole.faces))
        self.assertLess(len(cut.vertices), len(whole.vertices))
        self.assertLess(cut.bounds()[1][2], z1)
        self.assertEqual(len(cut.uvs), len(cut.vertices))
        self.assertLess(max(max(f) for f in cut.faces), len(cut.vertices))
        with self.assertRaisesRegex(SpecError, "no triangle"):
            generator.build(replace(self.spec, params=dict(self.spec.params, drop=[[[5, 5, 5], [6, 6, 6]]])))

    def test_rejoin_stretches_only_the_loose_piece(self) -> None:
        """The piece nearest `at` grows about it and moves; what it is not joined to stays."""
        import numpy as np

        from blender.lib.spec import SpecError

        generator = importlib.import_module("blender.generators.mesh_source")
        leg = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1.0]])  # a seam between
        points = np.concatenate([leg, leg + 5.0])
        faces = np.array([[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]])
        node = {"at": [0, 0, 0], "scale": [1, 1, 2], "move": [0.5, 0, 0]}
        out = generator._rejoin(points, faces, [node])
        np.testing.assert_allclose(out[:6], leg * [1, 1, 2] + [0.5, 0, 0])
        np.testing.assert_allclose(out[6:], points[6:])
        with self.assertRaisesRegex(SpecError, "one piece"):
            generator._rejoin(leg, faces[:2], [node])

    @slow  # up to 110 ms here: too close to the 100 ms fast-test limit
    def test_apart_names_real_bones(self) -> None:
        from dataclasses import replace

        from blender.lib.spec import SpecError

        generator = importlib.import_module("blender.generators.mesh_source")
        cases = (([["body", "tail"]], "no bone 'tail'"), ([["body"]], "pair"), ([["body", "body"]], "itself"))
        for apart, message in cases:
            with self.subTest(apart=apart), self.assertRaisesRegex(SpecError, message):
                generator.build(replace(self.spec, params=dict(self.spec.params, apart=apart)))

    def test_missing_source_names_the_tool(self) -> None:
        from dataclasses import replace

        from blender.lib.spec import SpecError

        params = dict(self.spec.params, source="assets/sources/nowhere/mesh.glb")
        with self.assertRaisesRegex(SpecError, "tools/fal3d.py"):
            importlib.import_module("blender.generators.mesh_source").build(replace(self.spec, params=params))


if __name__ == "__main__":
    unittest.main()
