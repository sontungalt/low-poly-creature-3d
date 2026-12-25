"""Part by part checks against a small synthetic exploded diagram."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

import exploded
from prepare import prepare
from quality import preflight
from shapes import box, g

SPEC = dict(image="exploded.png", background="#FFFFFF", parts={
    "body": dict(match=["Body"], views=dict(front=[10, 10, 130, 230], side=[140, 10, 260, 230])),
    "arm": dict(match=["Arm"], views=dict(front=[270, 10, 340, 130]))})
RECIPE = """from shapes import box
box("Body", (0, 0, 1), (1, 1, {height}), "steel", None, bevel=.01)
"""
ARM = 'box("Arm.L", (.8, 0, 1), (.5, .5, 1), "steel", None, bevel=.01)\n'


class ExplodedTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.draw()

    def draw(self, side_height=200, arm=(280, 20, 330, 120)):
        art = Image.new("RGB", (400, 240), "white")
        art.paste("#336655", (20, 20, 120, 220))
        art.paste("#336655", (150, 20, 250, 20+side_height))
        art.paste("#AA7733", arm)
        art.putpixel((12, 12), (0, 0, 0))
        art.save(self.root / "exploded.png")

    def model(self, height=2, arm=1):
        for values in g.values():
            values.clear()
        box("Body", (0, 0, 1), (1, 1, height), "steel", None, bevel=.01)
        if arm:
            for side, x in ((".L", .8), (".R", -.8)):
                box("Arm"+side, (x, 0, 1), (.5*arm, .5*arm, arm), "steel", None, bevel=.01)

    def score(self, **options):
        return exploded.compare(g, SPEC, self.root, self.root, **options)

    def test_matching_parts_pass_wherever_they_sit(self):
        self.model()
        result = self.score()
        self.assertEqual((result["failures"], result["warnings"]), ([], []))
        self.assertTrue((self.root / "exploded-overlay.png").is_file())

    def test_wrong_shape_names_the_part_and_direction(self):
        self.model(height=1.4)
        result = self.score(stop=True)
        self.assertEqual(list(result["parts"]), ["body"])
        self.assertIn("part body front", result["failures"][0])
        self.assertIn("width +43%", result["failures"][0])

    def test_unbuilt_part_is_next(self):
        self.model(arm=0)
        result = self.score()
        self.assertTrue(result["parts"]["body"]["ok"])
        self.assertEqual(result["failures"], ["part arm: build Arm"])

    def test_right_shape_at_the_wrong_size_warns(self):
        self.model(arm=1.5)
        result = self.score()
        self.assertEqual(result["failures"], [])
        self.assertIn("1.50x", result["warnings"][0])

    def test_views_of_one_part_must_agree(self):
        self.assertEqual(exploded.conflicts(SPEC, self.root), [])
        self.draw(side_height=150)
        self.assertIn("body is 200 px tall in front, 150 px tall in side", exploded.conflicts(SPEC, self.root)[0])

    def test_drawn_parts_must_fit_the_turnaround(self):
        # A 100 x 100 body hides the lower half of a 50 x 100 arm. The diagram is drawn at half size.
        whole, flat = (Image.new("RGB", (200, 240), "white") for _ in range(2))
        for art, arm, body in ((whole, "#AA7733", "#336655"), (flat, "#FF0000", "#0000FF")):
            art.paste(arm, (120, 30, 170, 130))
            art.paste(body, (20, 80, 170, 180))
        whole.save(self.root / "turn.png")
        flat.save(self.root / "map.png")
        parts = dict(image="map.png", background="#FFFFFF", regions=dict(
            body=dict(color="#0000FF", match=["Body"]), arm=dict(color="#FF0000", match=["Arm"])))
        views = dict(front=dict(image="turn.png", box=[10, 10, 190, 230], background="#FFFFFF"))
        spec = dict(image="half.png", background="#FFFFFF", parts=dict(
            body=dict(match=["Body"], views=dict(front=[5, 5, 90, 65])),
            arm=dict(match=["Arm"], paired=True, views=dict(front=[95, 5, 135, 65]))))
        for width, misfits in ((25, 0), (13, 1)):
            half = Image.new("RGB", (140, 70), "white")
            half.paste("#336655", (10, 10, 85, 60))
            half.paste("#AA7733", (100, 10, 100+width, 60))
            half.save(self.root / "half.png")
            placed, found = exploded.place(spec, parts, views, self.root)
            self.assertEqual(len(found), misfits, found)
            if not misfits:
                for got, want in zip(placed["arm"]["front"]["box"], (120, 30, 170, 130)):
                    self.assertAlmostEqual(got, want, delta=4)

    def test_command_walks_the_parts(self):
        (self.root / "exploded.json").write_text(json.dumps(SPEC))
        recipe = self.root / "design.py"
        for i, (source, code, following) in enumerate((
                (RECIPE.format(height=1), 1, "body"), (RECIPE.format(height=2), 1, "arm"),
                (RECIPE.format(height=2) + ARM, 0, None))):
            recipe.write_text(source)
            run = subprocess.run([sys.executable, "-B", exploded.__file__, recipe, self.root / "exploded.json",
                                  "--out", self.root / f"try{i}"], capture_output=True, text=True)
            self.assertEqual(run.returncode, code, run.stderr)
            self.assertEqual(json.loads(run.stdout)["next"], following)

    def test_plan_blocks_the_bake_on_a_wrong_part(self):
        art = Image.new("RGB", (240, 240), "#E0E0E0")
        art.paste("#336655", (20, 20, 220, 220))
        art.save(self.root / "art.png")
        (self.root / "fit.json").write_text(json.dumps(
            dict(front=dict(image="art.png", box=[18, 18, 222, 222], background="#E0E0E0"))))
        (self.root / "exploded.json").write_text(json.dumps(SPEC))
        art.save(self.root / "approved.png")
        result = prepare(self.root / "fit.json", dict(brief="Block", studs=False, features=dict(arms=2)),
                         self.root / "ref")
        self.assertEqual((result["exploded"], result["approved"]), (["body", "arm"], True))
        self.model(arm=0)
        report = preflight(g, self.root / "ref/plan.json", self.root)
        self.assertIn("part arm: build Arm", report["failures"])


if __name__ == "__main__":
    unittest.main()
