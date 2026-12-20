"""Geometry checks. Run with python -B -m unittest discover -s scripts."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from creature import sections
from fit import compare
from shapes import box, g


class FitTests(unittest.TestCase):
    def setUp(self):
        for collection in g.values():
            collection.clear()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)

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
