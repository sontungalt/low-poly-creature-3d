"""Geometry checks. Run with python -B -m unittest discover -s scripts."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from creature import sections
from compare import compare as compare_render, nose_left, page, read_view
from fit import compare
from shapes import box, g


class FitTests(unittest.TestCase):
    def setUp(self):
        for collection in g.values():
            collection.clear()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)

    def test_portrait_offset_and_width(self):
        ref = dict(center=(90, 140), span=(100, 200), points={"nose": (90, 60)})
        model = dict(center=(150, 300), span=(220, 400), points={"nose": (158, 120)})
        result = compare_render(ref, model)
        self.assertEqual(result["aligned_axis"], "height")
        self.assertEqual(result["span_change_percent"], 10)
        point = result["offsets"][0]
        self.assertEqual((point["dx"], point["dy"]), (2, -5))

    def test_profile_uniform_scale(self):
        ref = dict(center=(240, 90), span=(400, 100), points={"snout": (48, 85)})
        model = dict(center=(110, 50), span=(200, 50), points={"snout": (14, 47.5)})
        result = compare_render(ref, model)
        self.assertEqual(result["aligned_axis"], "width")
        self.assertEqual(result["offsets"][0]["distance"], 0)
        with self.assertRaisesRegex(ValueError, "snout"):
            compare_render(ref, {**model, "points": {}})

    def test_wide_plan_overlay_preserves_landmark_side(self):
        image = self.out / "bottom.png"
        Image.new("RGB", (80, 120)).save(image)
        view = read_view(image, {"bounds": [4, 15, 74, 115], "points": {"tip": (64, 105)}})
        model = nose_left(view)
        self.assertEqual(model["bounds"], (5, 4, 105, 74))
        ref = dict(view, center=(110, 78), span=(200, 140), points={"tip": (30, 128)})
        result = compare_render(ref, model)
        self.assertEqual(result["span_change_percent"], 0)
        self.assertEqual(result["offsets"][0]["distance"], 0)
        self.assertIn('translate(120 0) rotate(90)', page(ref, model, result))
        self.assertEqual(view["points"]["tip"], (64, 105))

    def test_bad_panel_bounds(self):
        image = self.out / "panel.png"
        Image.new("RGB", (20, 30)).save(image)
        with self.assertRaises(ValueError):
            read_view(image, {"bounds": [0, 0, 21, 30]})

    def test_asymmetric_sections(self):
        sections("Jaw", [(0, -1, 2, -2, 1), (1, 0, 1, -1, 1)], "ivory", scale=2)
        points = np.array(g["verts"])
        np.testing.assert_allclose(points.min(0), [-2, -4, 0])
        np.testing.assert_allclose(points.max(0), [4, 2, 2])
        with self.assertRaises(ValueError):
            sections("Jaw", [(0, 1, -1, 0, 1)]*2, "ivory")

    def test_first_visible_surface_and_orientation(self):
        box("Cape", (0, 1, 1), (4, .3, 2), "ivory", None)
        box("Grip.L", (1, -1, 1), (1, .5, 1), "ivory", None)
        box("Grip.R", (-1, -1, 1), (1, .5, 1), "ivory", None)
        spec = {"box": [10, 20, 210, 220], "anchor": [110, 170, 40]}
        views = {
            "front": dict(spec, pins=[["Grip.L", 150, 130], ["Grip.R", 70, 130],
                                      ["background", 110, 55], ["Cape|Grip.L", 150, 130]]),
            "back": dict(spec, pins=[["Grip.L", 70, 130]]),
            "side": dict(spec, pins=[["Grip.L", 70, 130]]),
            "opposite": dict(spec, pins=[["Grip.R", 150, 130]]),
            "top": dict(spec, pins=[["Grip.L", 150, 210]]),
        }
        result = compare(g, {}, views, self.out, 200)
        for name, info in result.items():
            with Image.open(self.out / (name + ".png")) as img:
                img.verify()
            for p in info["pins"]:
                self.assertEqual(p["ok"], name != "back", (name, p))
        hidden = result["back"]["pins"][0]
        self.assertEqual(hidden["at_point"], "Cape")
        self.assertIsNone(hidden["nearest_px"])

    def test_shell_and_belly_from_both_panel_orientations(self):
        # An off-center stack catches a wrong camera side, a mirror and a roll.
        box("Shell.L", (1, -2, 2), (.5, .5, .5), "ivory", None)
        box("Belly.L", (1, -2, 1), (.5, .5, .5), "ivory", None)
        spec = {"box": [0, 0, 200, 200], "anchor": [100, 100, 30]}
        pins = {
            "top": ["Shell.L", 130, 160],
            "bottom": ["Belly.L", 70, 160],
            "top_left": ["Shell.L", 40, 130],
            "bottom_left": ["Belly.L", 40, 70],
        }
        views = {key: dict(spec, pins=[pin]) for key, pin in pins.items()}
        report = compare(g, {}, views, self.out, 200)
        for key, pin in pins.items():
            self.assertEqual(report[key]["pins"][0]["at_point"], pin[0], key)

    def test_occluded_sliver_and_bounds(self):
        box("Eye", (0, 0, 1), (2, 1, 2), "ivory", None)
        box("Lid", (0, -1, 1.4), (2, .2, 1.9), "ivory", None)
        spec = {"box": [0, 0, 100, 100], "pins": [["Eye", 50, 66, 10]], "anchor": [50, 100, 60]}
        report = compare(g, {}, {"front": spec}, self.out, 256)["front"]
        self.assertTrue(report["check_outline"])
        self.assertEqual(report["edge_delta_px"], [-10, -41, 10, 0])
        pin = report["pins"][0]
        self.assertFalse(pin["ok"])
        self.assertGreater(pin["coverage"], 0)
        self.assertEqual(pin["at_point"], "Lid")
        self.assertGreater(pin["nearest_px"][1], 0)

    def test_pin_finer_than_the_grid_tests_the_nearest_sample(self):
        box("Glint", (0, 0, 1), (2, 1, 2), "ivory", None)
        spec = {"box": [0, 0, 200, 200], "pins": [["Glint", 100, 100, .01], ["background", 5, 100, .01]], "anchor": [100, 200, 60]}
        pins = compare(g, {}, {"front": spec}, self.out, 64)["front"]["pins"]
        self.assertEqual([p["ok"] for p in pins], [True, True])

    def test_autoframe_and_bad_inputs(self):
        box("Fin", (3, 0, 1), (4, 1, 2), "ivory", None)
        spec = {"box": [10, 10, 210, 210]}
        report = compare(g, {}, {"front": spec}, self.out, 128)["front"]
        self.assertEqual(report["edge_delta_px"], [0, 50, 0, -50])
        for invalid in ({"pins": [["Eye", 40, 40]]}, {"pins": [["Fin", 400, 40]]},
                        {"box": [0, 1, 3, 4]}, {"anchor": [20, 20, -1]}):
            with self.assertRaises(ValueError):
                compare(g, {}, {"front": {**spec, **invalid}}, self.out, 128)


if __name__ == "__main__":
    unittest.main()
