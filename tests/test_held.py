"""Held items: the `blade` and `loft` shapes, a blade's ground edges as their own material, and
marks (the frames a game's hand or sheath attaches to) as glTF nodes.

    python -m unittest tests.test_held

Standard library only.
"""

from __future__ import annotations

import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from assetkit.assembly import AssemblyError, build_pieces  # noqa: E402
from assetkit.marks import Mark, MarkError, handle_width, parse_marks  # noqa: E402
from blender.lib.glb import add_nodes, marks  # noqa: E402
from tests.test_assembly import _closed_outward  # noqa: E402

BLADE = {
    "stations": [[0.0, 0.025, 0.025, 0.007], [0.4, 0.018, 0.018, 0.005], [0.47, 0, 0, 0.002]],
    "fuller": {"from": 0.01, "to": 0.3, "width": 0.012, "depth": 0.0015},
    "grind": 0.4,
}


def _volume(shell: tuple) -> float:
    verts, faces = shell
    v = 0.0
    for f in faces:
        a = verts[f[0]]
        for k in range(1, len(f) - 1):
            b, c = verts[f[k]], verts[f[k + 1]]
            v += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6
    return v


class HeldTest(unittest.TestCase):
    def test_blades_and_lofts_are_closed_and_outward(self) -> None:
        cases = [
            {"blade": BLADE},
            {"blade": {**BLADE, "back": "spine", "round": True}},
            {
                "blade": {
                    "stations": [[0, 0.1, 0.1, 0.01], [0.3, 0.12, 0.12, 0.01]],
                    "curl": 0.4,
                    "grind": 0.06,
                }
            },
            {
                "loft": {
                    "sections": [[0, 0, 0], [0.01, 0.02, 0.015], [0.1, 0.017, 0.014, 0.003], [0.11, 0, 0]]
                }
            },
            {"loft": {"sections": [[0, 0.02, 0.02], [0.05, 0.03, 0.02]], "power": 6}},
            {"loft": {"sections": [[0, 0.03, 0.05], [0.1, 0.15, 0.15], [0.2, 0.03, 0.03]], "flat": "front"}},
            {"loft": {"sections": [[0, 0.02, 0.03], [0.1, 0.02, 0.025]], "flat": "back"}},
        ]
        for case in cases:
            ((shell, _, _, _),) = build_pieces([{**case, "slot": "s"}], {}, "p")
            self.assertGreater(_closed_outward(self, shell), 0, case)

    def test_a_blade_is_as_thick_and_wide_as_its_stations(self) -> None:
        ((shell, _, _, _),) = build_pieces([{"blade": {"stations": BLADE["stations"]}, "slot": "s"}], {}, "p")
        near_base = [v for v in shell[0] if abs(v[2]) < 1e-9]
        self.assertAlmostEqual(max(v[1] for v in near_base) - min(v[1] for v in near_base), 0.05, places=6)
        self.assertAlmostEqual(max(v[0] for v in near_base) - min(v[0] for v in near_base), 0.007, places=6)
        self.assertAlmostEqual(max(v[2] for v in shell[0]), 0.47)
        # A diamond section 5 cm by 7 mm holds half its box; the taper to the point trims more.
        box = 0.05 * 0.007 * 0.47
        self.assertTrue(0.3 * box < _volume(shell) < 0.5 * box, _volume(shell) / box)

    def test_the_ground_edges_take_their_own_material(self) -> None:
        ((shell, slots, _, _),) = build_pieces(
            [{"blade": {**BLADE, "edge_slot": "edge"}, "slot": "steel"}], {}, "p"
        )
        self.assertEqual(len(slots), len(shell[1]))
        verts = shell[0]

        def half_width(z: float) -> float:
            st = BLADE["stations"]
            for a, b in zip(st, st[1:], strict=False):
                if a[0] <= z <= b[0]:
                    return a[1] + (b[1] - a[1]) * (z - a[0]) / (b[0] - a[0])
            return 0.0

        for face, slot in zip(shell[1], slots, strict=True):
            if slot != "edge":
                continue
            for i in face:  # out on the ground bevel: beyond the flat's 60% of each half width
                x, y, z = verts[i]
                if half_width(z) > 1e-6:
                    self.assertGreater(abs(y) / half_width(z), 0.6 - 1e-6)
        self.assertGreater(slots.count("edge"), len(slots) // 5)
        self.assertGreater(slots.count("steel"), len(slots) // 5)
        # Placing, repeating and mirroring keep one slot per face.
        pieces = build_pieces(
            [{"blade": {**BLADE, "edge_slot": "edge"}, "slot": "steel", "rotate": [0, 0, 90], "mirror": "x"}],
            {},
            "p",
        )
        for shell, slots, _, _ in pieces:
            self.assertEqual(len(slots), len(shell[1]))

    def test_mistakes_name_their_place(self) -> None:
        for bad in (
            {"stations": [[0, 0.1, 0.1, 0.01]]},
            {"stations": [[0, 0.1, 0.1]] * 2},
            {**BLADE, "back": "both"},
            {**BLADE, "fuller": {"from": 0}},
            {"stations": [[0, 0.1, 0.1, 0.01], [0.1, 0, 0, 0.01], [0.2, 0.1, 0.1, 0.01]]},
        ):
            with self.assertRaises(AssemblyError) as ctx:
                build_pieces([{"blade": bad, "slot": "s"}], {}, "p")
            self.assertIn("p[0].blade", str(ctx.exception))
        with self.assertRaises(AssemblyError):
            build_pieces(
                [{"loft": {"sections": [[0.1, 0.02, 0.02], [0.0, 0.02, 0.02]]}, "slot": "s"}], {}, "p"
            )

    def test_marks_become_gltf_nodes_with_y_up(self) -> None:
        (grip, tip, side) = parse_marks(
            {
                "grip": {"at": [0, 0, 0], "thickness": 0.031},
                "tip": {"at": [0, 0, 0.5]},
                "strap": {"at": [0.2, 0.01, 0], "along": [0, -1, 0], "edge": [0, 0, 1]},
            },
            "params.marks",
        )
        node = grip.gltf_node()
        self.assertEqual(node["rotation"], [0.0, 0.0, 0.0, 1.0])
        self.assertEqual(node["extras"], {"thickness": 0.031})
        self.assertEqual(tip.gltf_node()["translation"], [0.0, 0.5, 0.0])
        # Spec +Z up and front -Y are glTF +Y and +Z; `along` -Y is glTF +Z, `edge` +Z glTF +Y.
        n = side.gltf_node()
        self.assertEqual(n["translation"], [0.2, 0.0, -0.01])
        x, y, z, w = n["rotation"]

        def rot(v: tuple) -> tuple:
            q = (x, y, z)
            t = tuple(
                2 * c
                for c in (q[1] * v[2] - q[2] * v[1], q[2] * v[0] - q[0] * v[2], q[0] * v[1] - q[1] * v[0])
            )
            c2 = (q[1] * t[2] - q[2] * t[1], q[2] * t[0] - q[0] * t[2], q[0] * t[1] - q[1] * t[0])
            return tuple(v[i] + w * t[i] + c2[i] for i in range(3))

        for got, want in ((rot((0, 1, 0)), (0, 0, 1)), (rot((0, 0, 1)), (0, 1, 0))):
            for a, b in zip(got, want, strict=True):
                self.assertAlmostEqual(a, b, places=6)
        for bad in (
            {"g": {}},
            {"g": {"at": [0, 0]}},
            {"g": {"at": [0, 0, 0], "edge": [0, 0, 1]}},
            {"g": {"at": [0, 0, 0], "thickness": 2}},
            {"g": {"at": [0, 0, 0], "measure": False}},
        ):
            with self.assertRaises(MarkError):
                parse_marks(bad, "params.marks")

    def test_a_handle_is_measured_across_its_narrow_side(self) -> None:
        ((shell, _, _, _),) = build_pieces(
            [{"loft": {"sections": [[-0.05, 0.017, 0.015], [0.05, 0.017, 0.015]], "power": 2}, "slot": "s"}],
            {},
            "p",
        )
        width = handle_width(shell[0], shell[1], Mark("grip", (0.0, 0.0, 0.0)))
        self.assertAlmostEqual(width, 0.03, delta=0.001)
        self.assertIsNone(handle_width(shell[0], shell[1], Mark("grip", (0.0, 0.0, 0.2))))

    def test_nodes_are_added_to_a_glb_and_read_back(self) -> None:
        doc = {
            "asset": {"version": "2.0"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"name": "sword", "mesh": 0}],
            "meshes": [{"primitives": []}],
        }
        chunk = json.dumps(doc).encode()
        chunk += b" " * (-len(chunk) % 4)
        binary = b"\0\0\0\0"
        body = (
            struct.pack("<II", len(chunk), 0x4E4F534A)
            + chunk
            + struct.pack("<II", len(binary), 0x004E4942)
            + binary
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.glb"
            path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body)
            add_nodes(path, [Mark("grip", (0.0, 0.0, 0.0), extras={"thickness": 0.03}).gltf_node()])
            data = path.read_bytes()
            self.assertEqual(struct.unpack_from("<I", data, 8)[0], len(data))
            got = marks(path)
            self.assertEqual(list(got), ["grip"])
            self.assertEqual(got["grip"]["extras"]["thickness"], 0.03)
            self.assertTrue(data.endswith(binary))
            with self.assertRaises(ValueError):
                add_nodes(path, [Mark("grip", (0.0, 0.0, 0.0)).gltf_node()])

    def test_a_flat_loft_stays_on_one_side(self) -> None:
        sections = [[0, 0.03, 0.05], [0.1, 0.15, 0.15], [0.2, 0.03, 0.03]]
        for flat, sign in (("front", 1), ("back", -1)):
            ((shell, _, _, _),) = build_pieces(
                [{"loft": {"sections": sections, "flat": flat}, "slot": "s"}], {}, "p"
            )
            ys = [v[1] * sign for v in shell[0]]
            self.assertGreaterEqual(min(ys), -1e-9, flat)
            self.assertAlmostEqual(max(ys), 0.15, places=3)
        with self.assertRaisesRegex(AssemblyError, "flat"):
            build_pieces([{"loft": {"sections": sections, "flat": "left"}, "slot": "s"}], {}, "p")


class HeldSpecTests(unittest.TestCase):
    def test_a_bow_string_is_its_own_node_between_tip_and_tip2(self) -> None:
        from blender.generators import prop_assembly
        from blender.lib.spec import load_spec

        asset = prop_assembly.build(load_spec(REPO_ROOT / "assets" / "specs" / "weapon_longbow_t1.json"))
        self.assertEqual([p.name for p in asset.parts], ["weapon_longbow_t1", "string"])
        self.assertEqual(set(asset.parts[1].mesh.slots), {"string"})
        self.assertNotIn("string", asset.parts[0].mesh.slots)
        at = {m.name: m.at for m in asset.marks}
        lower, upper = asset.parts[1].mesh.bounds()
        self.assertAlmostEqual(at["tip"][2], upper[2], delta=0.02)
        self.assertAlmostEqual(at["tip2"][2], lower[2], delta=0.02)
        grip = next(m for m in asset.marks if m.name == "grip")
        self.assertGreater(grip.extras["thickness"], 0.02)

    def test_parts_a_hand_takes_away_are_one_node_with_their_slots(self) -> None:
        from blender.generators import prop_assembly
        from blender.lib.spec import load_spec

        for name, node, slots in (
            ("instrument_drum_t1", "beater", {"beater_stick", "beater_head"}),
            ("instrument_fiddle_t2", "bow", {"bow_stick", "bow_hair"}),
        ):
            asset = prop_assembly.build(load_spec(REPO_ROOT / "assets" / "specs" / f"{name}.json"))
            self.assertEqual([p.name for p in asset.parts], [name, node])
            self.assertEqual(set(asset.parts[1].mesh.slots), slots)
            self.assertFalse(slots & set(asset.parts[0].mesh.slots))
            self.assertEqual(set(asset.parts[1].materials), slots)
            # The hand's grip on the taken part sits on it.
            grip = next(m for m in asset.marks if m.name == "grip")
            lower, upper = asset.parts[1].mesh.bounds()
            for k in range(3):
                self.assertTrue(lower[k] - 0.01 <= grip.at[k] <= upper[k] + 0.01, (name, k))

    def test_wind_instruments_carry_a_mouth_frame(self) -> None:
        from blender.generators import prop_assembly
        from blender.lib.spec import load_spec

        for name in ("instrument_wind_flute_t1", "instrument_brass_horn_t1"):
            asset = prop_assembly.build(load_spec(REPO_ROOT / "assets" / "specs" / f"{name}.json"))
            names = {m.name for m in asset.marks}
            self.assertTrue({"grip", "mouth", "sheath"} <= names, name)


if __name__ == "__main__":
    unittest.main()
