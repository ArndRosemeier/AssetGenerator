"""Tests for manifold CSG booleans, holed extrusions, relational placement, and compact `ag.py look`.

    python tools/test.py -k test_csg_and_relational
"""

from __future__ import annotations

import contextlib
import io
import json
import math
import sys
import unittest
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from assetkit import Asset, MeshBuilder, Part  # noqa: E402
from assetkit.assembly import AssemblyError, bevelled_triangles, build_pieces  # noqa: E402
from blender.lib.spec import MaterialSpec, load_spec  # noqa: E402

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

try:
    import manifold3d  # noqa: F401

    _HAS_MANIFOLD = np is not None
except ImportError:  # pragma: no cover
    _HAS_MANIFOLD = False

from suites import slow  # noqa: E402


def _closed_outward(test: unittest.TestCase, verts: tuple | list, faces: tuple | list) -> float:
    """Assert every edge is shared by two oppositely directed faces and return signed volume."""
    directed: Counter[tuple[int, int]] = Counter()
    for face in faces:
        for k in range(len(face)):
            directed[(face[k], face[(k + 1) % len(face)])] += 1
    for (a, b), count in directed.items():
        test.assertEqual(count, 1, f"edge {a}-{b} used {count} times in the same direction")
        test.assertEqual(directed.get((b, a), 0), 1, f"edge {a}-{b} has no opposite half-edge")
    volume = 0.0
    for face in faces:
        a = verts[face[0]]
        for k in range(1, len(face) - 1):
            b, c = verts[face[k]], verts[face[k + 1]]
            volume += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6.0
    test.assertGreater(volume, 0.0, "mesh volume must be positive (outward normals)")
    return volume


def _min_face_area(verts: tuple | list, faces: tuple | list) -> float:
    smallest = float("inf")
    for face in faces:
        a = verts[face[0]]
        tot = [0.0, 0.0, 0.0]
        for k in range(1, len(face) - 1):
            b, c = verts[face[k]], verts[face[k + 1]]
            u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
            tot[0] += u[1] * v[2] - u[2] * v[1]
            tot[1] += u[2] * v[0] - u[0] * v[2]
            tot[2] += u[0] * v[1] - u[1] * v[0]
        area = 0.5 * math.sqrt(tot[0] ** 2 + tot[1] ** 2 + tot[2] ** 2)
        if area < smallest:
            smallest = area
    return smallest


def _bounds(shell: tuple) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    verts = shell[0]
    xs, ys, zs = zip(*verts, strict=True)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


@unittest.skipUnless(_HAS_MANIFOLD, "CSG tests require numpy and manifold3d")
class CsgBooleanTests(unittest.TestCase):
    def _box_and_cylinder(self) -> tuple:
        b1 = MeshBuilder(["oak"])
        b1.add_box((0.0, 0.0, 0.0), (1.0, 1.0, 1.0), "oak")
        ((cyl_shell, _, _, _),) = build_pieces(
            [{"cylinder": {"a": [0, 0, -1], "b": [0, 0, 1], "radius": 0.25}, "segments": 32, "slot": "iron"}],
            {},
            "p",
        )
        b2 = MeshBuilder(["iron"])
        b2.add(cyl_shell, "iron")
        return b1.build(), b2.build()

    def test_box_minus_cylinder_cut_watertight_outward_and_exact_volume(self) -> None:
        from assetkit.csg import csg_boolean

        m_box, m_cyl = self._box_and_cylinder()
        cut = csg_boolean("cut", m_box, m_cyl)
        vol = _closed_outward(self, cut.vertices, cut.faces)
        expected = 1.0 - math.pi * 0.25**2 * 1.0
        self.assertAlmostEqual(vol, expected, delta=0.005)
        self.assertGreater(_min_face_area(cut.vertices, cut.faces), 1e-10)
        # Base outer faces keep 'oak' and inner cut cylinder faces keep 'iron'.
        self.assertEqual(set(cut.slots), {"oak", "iron"})

    def test_union_and_intersect_watertight_and_volume(self) -> None:
        from assetkit.csg import csg_boolean

        m_box, m_cyl = self._box_and_cylinder()
        vol_box = _closed_outward(self, m_box.vertices, m_box.faces)
        vol_cyl = _closed_outward(self, m_cyl.vertices, m_cyl.faces)

        uni = csg_boolean("union", m_box, m_cyl)
        inter = csg_boolean("intersect", m_box, m_cyl)
        vol_uni = _closed_outward(self, uni.vertices, uni.faces)
        vol_inter = _closed_outward(self, inter.vertices, inter.faces)

        self.assertAlmostEqual(vol_inter, math.pi * 0.25**2, delta=0.005)
        self.assertAlmostEqual(vol_uni, vol_box + vol_cyl - vol_inter, delta=1e-4)

    def test_assembly_boolean_and_inline_cut(self) -> None:
        pieces = build_pieces(
            [
                {
                    "boolean": {
                        "op": "cut",
                        "base": {"box": {"size": [0.4, 0.1, 0.4]}},
                        "tools": [{"box": {"size": [0.2, 0.2, 0.2]}}],
                    },
                    "slot": "oak",
                },
                {
                    "box": {"size": [0.4, 0.1, 0.4]},
                    "at": [1.0, 0, 0],
                    "slot": "oak",
                    "cut": [{"box": {"size": [0.2, 0.2, 0.2]}, "at": [1.0, 0, 0], "slot": "iron"}],
                },
            ],
            {},
            "p",
        )
        self.assertEqual(len(pieces), 2)
        vol_a = _closed_outward(self, *pieces[0][0])
        vol_b = _closed_outward(self, *pieces[1][0])
        expected = (0.4 * 0.4 - 0.2 * 0.2) * 0.1
        self.assertAlmostEqual(vol_a, expected, places=6)
        self.assertAlmostEqual(vol_b, expected, places=6)
        # Tool without explicit slot inherits base slot -> single string slot.
        self.assertEqual(pieces[0][1], "oak")
        # Tool with explicit slot paints inner cut faces -> per-face slot tuple with both slots.
        self.assertIsInstance(pieces[1][1], tuple)
        self.assertEqual(set(pieces[1][1]), {"oak", "iron"})

    def test_csg_empty_result_and_invalid_op_raise(self) -> None:
        with self.assertRaises(AssemblyError):
            build_pieces(
                [
                    {
                        "boolean": {
                            "op": "cut",
                            "base": {"box": {"size": [0.2, 0.2, 0.2]}},
                            "tools": [{"box": {"size": [1.0, 1.0, 1.0]}}],
                        },
                        "slot": "oak",
                    }
                ],
                {},
                "p",
            )
        with self.assertRaises(AssemblyError):
            build_pieces(
                [
                    {
                        "boolean": {
                            "op": "xor",
                            "base": {"box": {"size": [0.2, 0.2, 0.2]}},
                            "tools": [{"box": {"size": [0.1, 0.1, 0.1]}}],
                        },
                        "slot": "oak",
                    }
                ],
                {},
                "p",
            )


@unittest.skipUnless(_HAS_MANIFOLD, "Holed extrude tests require numpy and manifold3d")
class HoledExtrudeTests(unittest.TestCase):
    def test_extrude_with_single_and_multiple_holes(self) -> None:
        outer = [[-0.2, -0.1], [0.2, -0.1], [0.2, 0.1], [-0.2, 0.1]]
        # One CCW hole and one CW hole: both must cut cleanly.
        hole_a = [[-0.14, -0.04], [-0.04, -0.04], [-0.04, 0.04], [-0.14, 0.04]]
        hole_b = [[0.04, -0.04], [0.04, 0.04], [0.14, 0.04], [0.14, -0.04]]
        ((shell, slot, _, _),) = build_pieces(
            [{"extrude": {"outline": outer, "holes": [hole_a, hole_b], "height": 0.05}, "slot": "iron"}],
            {},
            "p",
        )
        self.assertEqual(slot, "iron")
        vol = _closed_outward(self, *shell)
        expected = (0.4 * 0.2 - 2 * (0.1 * 0.08)) * 0.05
        self.assertAlmostEqual(vol, expected, places=7)
        self.assertGreater(_min_face_area(*shell), 1e-10)
        # No vertex lies strictly inside either hole opening.
        for x, y, _ in shell[0]:
            self.assertFalse(-0.139 < x < -0.041 and -0.039 < y < 0.039)
            self.assertFalse(0.041 < x < 0.139 and -0.039 < y < 0.039)

    def test_extrude_with_holes_and_bevel(self) -> None:
        from assetkit.csg import extrude_with_holes

        outer = [[-0.1, -0.1], [0.1, -0.1], [0.1, 0.1], [-0.1, 0.1]]
        hole = [[-0.03, -0.03], [0.03, -0.03], [0.03, 0.03], [-0.03, 0.03]]
        plain = extrude_with_holes(outer, [hole], 0.02, bevel=0.0, slot="iron")
        chamfered = extrude_with_holes(outer, [hole], 0.02, bevel=0.003, slot="iron")
        vol_plain = _closed_outward(self, plain.vertices, plain.faces)
        vol_chamfered = _closed_outward(self, chamfered.vertices, chamfered.faces)
        self.assertLess(vol_chamfered, vol_plain)
        self.assertGreater(vol_chamfered, 0.8 * vol_plain)

    def test_oversized_hole_raises(self) -> None:
        outer = [[0, 0], [0.1, 0], [0.1, 0.1], [0, 0.1]]
        hole = [[-0.1, -0.1], [0.2, -0.1], [0.2, 0.2], [-0.1, 0.2]]
        with self.assertRaises(AssemblyError):
            build_pieces(
                [{"extrude": {"outline": outer, "holes": [hole], "height": 0.02}, "slot": "iron"}], {}, "p"
            )


class RelationalPlacementTests(unittest.TestCase):
    def test_on_all_six_sides_and_gap(self) -> None:
        cube = {"size": [0.1, 0.1, 0.1]}
        pieces = build_pieces(
            [
                {"name": "core", "box": {"size": [0.4, 0.2, 0.6]}, "at": [0.1, -0.05, 0.3], "slot": "wood"},
                {"box": cube, "on": "core", "slot": "iron"},
                {"box": cube, "on": "core", "side": "bottom", "gap": 0.02, "slot": "iron"},
                {"box": cube, "on": {"to": "core", "side": "right", "gap": 0.01}, "slot": "iron"},
                {"box": cube, "on": {"to": "core", "side": "left", "gap": -0.005}, "slot": "iron"},
                {"box": cube, "on": "core", "side": "front", "slot": "iron"},
                {"box": cube, "on": "core", "side": "back", "gap": 0.03, "slot": "iron"},
            ],
            {},
            "p",
        )
        c_lo, c_hi = _bounds(pieces[0][0])
        # top (gap=0)
        self.assertAlmostEqual(_bounds(pieces[1][0])[0][2], c_hi[2], places=9)
        # bottom (gap=0.02)
        self.assertAlmostEqual(_bounds(pieces[2][0])[1][2], c_lo[2] - 0.02, places=9)
        # right (gap=0.01)
        self.assertAlmostEqual(_bounds(pieces[3][0])[0][0], c_hi[0] + 0.01, places=9)
        # left (gap=-0.005, embedded)
        self.assertAlmostEqual(_bounds(pieces[4][0])[1][0], c_lo[0] + 0.005, places=9)
        # front (-Y, gap=0)
        self.assertAlmostEqual(_bounds(pieces[5][0])[1][1], c_lo[1], places=9)
        # back (+Y, gap=0.03)
        self.assertAlmostEqual(_bounds(pieces[6][0])[0][1], c_hi[1] + 0.03, places=9)

    def test_align_shorthand_and_per_axis_with_offset(self) -> None:
        pieces = build_pieces(
            [
                {"name": "base", "box": {"size": [1.0, 0.6, 0.2]}, "at": [0.5, -0.3, 0.1], "slot": "wood"},
                # Shorthand centers X & Y, leaves Z to `on`
                {"box": {"size": [0.2, 0.2, 0.4]}, "align": "base", "on": "base", "slot": "iron"},
                # Explicit min/max/center + offset
                {
                    "box": {"size": [0.1, 0.1, 0.1]},
                    "align": {
                        "to": "base",
                        "x": "min",
                        "y": "max",
                        "z": "center",
                        "offset": [0.05, -0.02, 0.01],
                    },
                    "slot": "iron",
                },
            ],
            {},
            "p",
        )
        b_lo, b_hi = _bounds(pieces[0][0])
        p1_lo, p1_hi = _bounds(pieces[1][0])
        self.assertAlmostEqual((p1_lo[0] + p1_hi[0]) / 2, (b_lo[0] + b_hi[0]) / 2, places=9)
        self.assertAlmostEqual((p1_lo[1] + p1_hi[1]) / 2, (b_lo[1] + b_hi[1]) / 2, places=9)
        self.assertAlmostEqual(p1_lo[2], b_hi[2], places=9)

        p2_lo, p2_hi = _bounds(pieces[2][0])
        self.assertAlmostEqual(p2_lo[0], b_lo[0] + 0.05, places=9)
        self.assertAlmostEqual(p2_hi[1], b_hi[1] - 0.02, places=9)
        self.assertAlmostEqual((p2_lo[2] + p2_hi[2]) / 2, (b_lo[2] + b_hi[2]) / 2 + 0.01, places=9)

    def test_repeat_and_mirror_with_relational_placement(self) -> None:
        pieces = build_pieces(
            [
                {"name": "plinth", "box": {"size": [1.0, 0.4, 0.1]}, "at": [0, 0, 0.05], "slot": "wood"},
                {
                    "name": "posts",
                    "box": {"size": [0.08, 0.08, 0.5]},
                    "on": "plinth",
                    "at": [0.35, 0, 0],
                    "mirror": "x",
                    "slot": "iron",
                },
                {"box": {"size": [0.9, 0.12, 0.06]}, "on": "posts", "align": "posts", "slot": "wood"},
            ],
            {},
            "p",
        )
        self.assertEqual(len(pieces), 4)
        # Lintels sit flush atop both mirrored posts at z = 0.1 + 0.5 = 0.6 and centered in X/Y.
        lintel_lo, lintel_hi = _bounds(pieces[3][0])
        self.assertAlmostEqual(lintel_lo[2], 0.6, places=9)
        self.assertAlmostEqual((lintel_lo[0] + lintel_hi[0]) / 2, 0.0, places=9)

    def test_unknown_target_duplicate_name_and_circular_ref_raise(self) -> None:
        cases = [
            (
                [{"box": {"size": [0.1, 0.1, 0.1]}, "on": "missing", "slot": "a"}],
                "unknown target 'missing'",
            ),
            (
                [{"name": "self_ref", "box": {"size": [0.1, 0.1, 0.1]}, "on": "self_ref", "slot": "a"}],
                "cannot reference itself",
            ),
            (
                [
                    {"name": "first", "box": {"size": [0.1, 0.1, 0.1]}, "align": "second", "slot": "a"},
                    {"name": "second", "box": {"size": [0.1, 0.1, 0.1]}, "slot": "a"},
                ],
                "defined later",
            ),
            (
                [
                    {"name": "dup", "box": {"size": [0.1, 0.1, 0.1]}, "slot": "a"},
                    {"name": "dup", "box": {"size": [0.1, 0.1, 0.1]}, "slot": "a"},
                ],
                "duplicate piece name 'dup'",
            ),
            (
                [{"box": {"size": [0.1, 0.1, 0.1]}, "side": "top", "slot": "a"}],
                "`side` and `gap` require `on`",
            ),
        ]
        for nodes, snippet in cases:
            with self.subTest(snippet=snippet), self.assertRaises(ValueError) as caught:
                build_pieces(nodes, {}, "p")
            self.assertIsInstance(caught.exception, AssemblyError)
            self.assertIn(snippet, str(caught.exception))

    @unittest.skipIf(np is None, "assetview needs numpy")
    def test_stacked_chain_has_zero_floating_parts(self) -> None:
        from assetview import from_asset, measure

        pieces = build_pieces(
            [
                {"name": "base", "box": {"size": [0.5, 0.5, 0.1]}, "at": [0, 0, 0.05], "slot": "wood"},
                {
                    "name": "mid",
                    "box": {"size": [0.3, 0.3, 0.2]},
                    "on": "base",
                    "align": "base",
                    "slot": "iron",
                },
                {
                    "name": "cap",
                    "box": {"size": [0.2, 0.2, 0.08]},
                    "on": "mid",
                    "align": "mid",
                    "slot": "wood",
                },
            ],
            {},
            "p",
        )
        builder = MeshBuilder(("wood", "iron"))
        for sh, sl, _, _ in pieces:
            builder.add(sh, sl)  # type: ignore[arg-type]
        mat = MaterialSpec(base_color=(0.4, 0.3, 0.2, 1.0), roughness=0.7, metallic=0.0)
        report = measure(from_asset(Asset((Part("stack", builder.build(), {"wood": mat, "iron": mat}),))))
        self.assertEqual(report["floating_parts"], [])
        self.assertEqual(report["flags"], [])
        self.assertTrue(report["watertight"])


@unittest.skipIf(np is None, "assetview needs numpy")
class CompactLookDiagnosticsTests(unittest.TestCase):
    def test_clean_summary_has_zero_noise_and_flagged_surfaces_actionables(self) -> None:
        from assetview import from_asset, measure, summary

        mat = MaterialSpec(base_color=(0.4, 0.3, 0.2, 1.0), roughness=0.7, metallic=0.0)
        clean_b = MeshBuilder(("wood",))
        clean_b.add_box_bounds((-0.3, -0.3, 0.0), (0.3, 0.3, 0.5), "wood")
        clean_report = measure(from_asset(Asset((Part("clean", clean_b.build(), {"wood": mat}),))))
        self.assertTrue(clean_report["watertight"])
        self.assertEqual(clean_report["flags"], [])
        self.assertIn("bounds_m", clean_report)
        self.assertEqual(len(clean_report["part_list"]), 1)  # type: ignore[arg-type]
        clean_lines = summary(clean_report)
        self.assertEqual(len(clean_lines), 1)
        self.assertIn("watertight", clean_lines[0])

        bad_b = MeshBuilder(("wood",))
        bad_b.add_box_bounds((-0.3, -0.3, 0.0), (0.3, 0.3, 0.2), "wood")
        bad_b.add_box_bounds((-0.1, -0.1, 0.6), (0.1, 0.1, 0.7), "wood")  # floating
        bad_report = measure(from_asset(Asset((Part("bad", bad_b.build(), {"wood": mat}),))))
        self.assertTrue(bad_report["flags"])
        bad_lines = summary(bad_report)
        self.assertGreater(len(bad_lines), 1)
        self.assertTrue(any("floating part" in line for line in bad_lines[1:]))

    @slow  # 140 ms here: over the 100 ms fast-test limit
    @unittest.skipUnless(_HAS_MANIFOLD, "showcase door requires manifold3d")
    def test_showcase_door_builds_cleanly_within_budget(self) -> None:
        from assetview import from_asset, measure
        from blender.generators import prop_assembly

        spec = load_spec(REPO_ROOT / "assets" / "specs" / "prop_arched_iron_door.json")
        asset = prop_assembly.build(spec)
        mesh = asset.parts[0].mesh
        self.assertEqual(set(mesh.slots), {"oak", "iron", "bronze"})
        lower, upper = mesh.bounds()
        self.assertTrue(1.10 <= upper[0] - lower[0] <= 1.25)
        self.assertTrue(2.10 <= upper[2] - lower[2] <= 2.20)
        expected = mesh.triangle_count() + bevelled_triangles(mesh, mesh.point_attributes["bevel"])
        self.assertLessEqual(expected, spec.qa.max_triangles)

        report = measure(from_asset(asset))
        self.assertTrue(report["watertight"])
        self.assertEqual(report["flags"], [])
        self.assertEqual(report["floating_parts"], [])
        self.assertIsNone(report["coplanar_overlap"])

    @slow  # 190 ms here: over the 100 ms fast-test limit
    def test_ag_look_json_cli_subcommand(self) -> None:
        import tempfile

        from tools import ag

        mini_spec = {
            "spec_version": 1,
            "id": "mini_look_test",
            "generator": "prop.assembly",
            "params": {
                "pieces": [
                    {"name": "base", "box": {"size": [0.4, 0.4, 0.2]}, "slot": "wood"},
                    {"box": {"size": [0.2, 0.2, 0.3]}, "on": "base", "align": "base", "slot": "wood"},
                ]
            },
            "materials": {
                "wood": {"base_color": [0.4, 0.25, 0.12, 1.0], "roughness": 0.8, "metallic": 0.0}
            },
            "qa": {
                "max_triangles": 500,
                "require_uvs": True,
                "require_manifold": True,
                "require_origin_at_base": True,
                "max_dimension_m": 2.0,
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / "mini_look_test.json"
            spec_path.write_text(json.dumps(mini_spec), encoding="utf-8")
            old_out = ag.OUT_DIR
            ag.OUT_DIR = Path(tmp) / "out"
            try:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = ag.main(["look", str(spec_path), "--json"])
            finally:
                ag.OUT_DIR = old_out
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["asset_id"], "mini_look_test")
        self.assertTrue(payload["watertight"])
        self.assertEqual(payload["flags"], [])
        self.assertIn("bounds_m", payload)
        self.assertEqual(len(payload["part_list"]), payload["parts"])
        self.assertEqual(len(payload["summary"]), 1)


if __name__ == "__main__":
    unittest.main()
