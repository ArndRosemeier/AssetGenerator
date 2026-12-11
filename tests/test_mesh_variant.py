"""Variants of a rigged `mesh.source` creature (`params.base` + `mutate`) and tools/variants.py."""

from __future__ import annotations

import importlib
import json
import math
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

try:
    import numpy as np
except ImportError:  # pragma: no cover - CI installs numpy
    np = None  # type: ignore[assignment]

from blender.lib.spec import SpecError, load_spec, parse_spec  # noqa: E402

SPECS = REPO_ROOT / "assets" / "specs"
BASE = "creature_murkwatcher"

from suites import slow  # noqa: E402


def variant_spec(mutate: dict, colour=(0.8, 0.8, 0.8, 1.0)):
    base = json.loads((SPECS / f"{BASE}.json").read_text())
    slot = base["params"]["slot"]
    raw = {
        "spec_version": 1, "id": "creature_murkwatcher_test", "generator": "mesh.source",
        "materials": {slot: {"base_color": list(colour), "roughness": 1.0, "metallic": 1.0}},
        "params": {"base": BASE, "mutate": mutate},
        "qa": dict(base["qa"], max_dimension_m=10.0),
    }
    return parse_spec(raw, SPECS / "creature_murkwatcher_test.json")


@unittest.skipIf(np is None, "needs numpy")
class MeshVariantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gen = importlib.import_module("blender.generators.mesh_source")
        cls.base = cls.gen.build(load_spec(SPECS / f"{BASE}.json"))
        cls.big = cls.gen.build(variant_spec({"scale": 2.0, "bones": {"feeler_upper.L": 1.3}}))

    def test_scale_keeps_the_feet_on_the_ground_and_slows_the_clips(self) -> None:
        (x0, y0, z0), (x1, y1, z1) = self.big.parts[0].mesh.bounds()
        (_, _, _), (_, _, bz1) = self.base.parts[0].mesh.bounds()
        self.assertAlmostEqual(z0, 0.0, places=6)
        self.assertAlmostEqual(x0 + x1, 0.0, places=6)
        self.assertAlmostEqual(y0 + y1, 0.0, places=6)
        self.assertGreater(z1, 1.8 * bz1)
        for b, v in zip(self.base.clips, self.big.clips, strict=True):
            self.assertEqual(b.name, v.name)
            want = round(b.seconds * math.sqrt(2.0) * b.fps) / b.fps
            self.assertAlmostEqual(v.seconds, want, places=6)

    @slow  # 140 ms here: over the 100 ms fast-test limit
    def test_keyed_poses_keep_their_height_above_the_ground(self) -> None:
        from assetkit.skinning import deform

        bp, bs = np.asarray(self.base.parts[0].mesh.vertices), self.base.parts[0].skin
        vp, vs = np.asarray(self.big.parts[0].mesh.vertices), self.big.parts[0].skin
        for b, v in zip(self.base.clips, self.big.clips, strict=True):
            if b.name not in ("Lunge", "Recoil", "Death"):
                continue
            for t in (0.5, 1.0):
                fb, fv = min(len(b.frames) - 1, round(t * len(b.frames))), min(len(v.frames) - 1, round(t * len(v.frames)))
                base_low = max(0.0, float(deform(bp, bs, b.frames[fb])[:, 2].min()))
                low = float(deform(vp, vs, v.frames[fv])[:, 2].min())
                self.assertAlmostEqual(low, 2.0 * base_low, delta=0.06, msg=f"{b.name} at {t}")

    @slow  # 880 ms here: over the 100 ms fast-test limit
    def test_a_bone_factor_grows_that_bone_and_what_hangs_from_it(self) -> None:
        plain = self.gen.build(variant_spec({"scale": 2.0}))
        length = lambda a, n: math.dist(a.skeleton[n].head, a.skeleton[n].tail)  # noqa: E731
        self.assertAlmostEqual(length(self.big, "feeler_upper.L") / length(plain, "feeler_upper.L"), 1.3, places=2)
        self.assertAlmostEqual(length(self.big, "feeler_upper.R") / length(plain, "feeler_upper.R"), 1.3, places=2)
        self.assertAlmostEqual(length(self.big, "body") / length(plain, "body"), 1.0, places=3)

    @slow  # 620 ms here: over the 100 ms fast-test limit
    def test_bad_mutations_say_what_is_wrong(self) -> None:
        cases = (
            ({"bones": {"wing9.L": 1.2}}, "no such bone or group"),
            ({"bones": {"legs": 1.2}}, "has no legs bones"),
            ({"scale": 0}, "between 0.1 and 10"),
            ({"size": 2}, "size"),
        )
        for mutate, message in cases:
            with self.subTest(mutate=mutate), self.assertRaisesRegex(SpecError, message):
                self.gen.build(variant_spec(mutate))


@unittest.skipIf(np is None, "needs numpy")
class RecolourTests(unittest.TestCase):
    def picture(self):
        # orange, a darker orange, grey, blue
        return np.array([[[0.8, 0.4, 0.1], [0.4, 0.2, 0.05], [0.5, 0.5, 0.5], [0.1, 0.2, 0.8]]])

    def test_a_range_takes_the_new_colour_and_keeps_its_shading(self) -> None:
        from assetkit.recolour import check_rules, recolour, rgb_to_hsv

        out = recolour(self.picture(), check_rules([{"hue": [15, 45], "to": "#2050c0"}]))
        h, s, v = rgb_to_hsv(out)
        self.assertTrue(200 < h[0, 0] < 240 and 200 < h[0, 1] < 240, h)
        self.assertGreater(v[0, 0], v[0, 1])  # the darker one stays darker
        np.testing.assert_allclose(out[0, 2:], self.picture()[0, 2:])  # grey and blue untouched

    def test_a_brightness_range_narrows_the_pick(self) -> None:
        from assetkit.recolour import check_rules, recolour

        out = recolour(self.picture(), check_rules([{"hue": [15, 45], "shift": 180, "val_range": [0.0, 0.5]}]))
        np.testing.assert_allclose(out[0, 0], self.picture()[0, 0])  # the bright orange stays
        self.assertGreater(out[0, 1, 2], out[0, 1, 0])  # the dark one turned blue

    def test_bad_rules_say_what_is_wrong(self) -> None:
        from assetkit.recolour import RecolourError, check_rules

        cases = (([{"hue": [10, 20]}], "one of them"), ([{"hue": [10], "to": "#000000"}], "hue"),
                 ([{"hue": [10, 20], "to": "blue"}], "colour like"), ([{"hue": [1, 2], "shift": 9, "tint": 1}], "unknown"))
        for rules, message in cases:
            with self.subTest(rules=rules), self.assertRaisesRegex(RecolourError, message):
                check_rules(rules)

    def test_png_round_trip(self) -> None:
        from assetkit import png

        image = np.random.default_rng(1).random((5, 7, 3))
        np.testing.assert_allclose(png.decode(png.encode(image)), np.round(image * 255) / 255, atol=1e-9)

    @slow  # 2200 ms here: over the 100 ms fast-test limit
    def test_a_variant_recolours_its_texture(self) -> None:
        from assetkit import png
        from assetkit.asset import textures_of

        gen = importlib.import_module("blender.generators.mesh_source")
        base = gen.build(load_spec(SPECS / f"{BASE}.json")).parts[0]
        red = gen.build(variant_spec({"recolour": [{"hue": [0, 360], "shift": 120}]})).parts[0]
        a = png.decode(textures_of(base.materials[base.mesh.slots[0]]).color)
        b = png.decode(textures_of(red.materials[red.mesh.slots[0]]).color)
        self.assertEqual(a.shape, b.shape)
        self.assertGreater(float(np.abs(a - b).mean()), 0.01)


class VariantToolTests(unittest.TestCase):
    def test_same_seed_same_variant(self) -> None:
        from tools.variants import make_variant

        a = make_variant("creature_wharf_rat", 7, write=False)
        self.assertEqual(a, make_variant("creature_wharf_rat", 7, write=False))
        self.assertNotEqual(a["params"], make_variant("creature_wharf_rat", 8, write=False)["params"])
        self.assertEqual(a["params"]["base"], "creature_wharf_rat")
        self.assertIn("legs", a["params"]["mutate"]["bones"])
        self.assertNotIn("wings", a["params"]["mutate"]["bones"])  # a rat has none

    def test_strength_zero_is_the_base(self) -> None:
        from tools.variants import make_variant

        base = json.loads((SPECS / "creature_wharf_rat.json").read_text())
        v = make_variant("creature_wharf_rat", 3, strength=0.0, write=False)
        self.assertEqual(v["params"]["mutate"], {"scale": 1.0, "bulk": 1.0})
        slot = base["params"]["slot"]
        self.assertEqual(v["materials"][slot]["base_color"], [round(c, 3) for c in base["materials"][slot]["base_color"]])

    def test_recolour_from_the_command_line(self) -> None:
        from tools.variants import parse_recolour

        self.assertEqual(parse_recolour("20-40=#4a5a78,val=0-0.35"),
                         {"hue": [20.0, 40.0], "to": "#4a5a78", "val_range": [0.0, 0.35]})
        self.assertEqual(parse_recolour("340-20=+180"), {"hue": [340.0, 20.0], "shift": 180.0})

    def test_catalogue_is_up_to_date(self) -> None:
        from tools.variants import CATALOGUE, catalogue

        self.assertEqual(
            json.loads(CATALOGUE.read_text()), catalogue(),
            "assets/catalogue/creatures.json is stale: run `python tools/ag.py catalogue`",
        )


if __name__ == "__main__":
    unittest.main()
