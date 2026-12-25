"""Part map, view gate, finish and bake limit checks on small synthetic shapes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

import regions
from prepare import conflicts, prepare
from quality import finish, outline
from shapes import box, g

PARTS = dict(image="parts.png", background="#FFFFFF", regions={
    "low": dict(color="#0000FF", match=["Low"]), "high": dict(color="#FF0000", match=["High"])})


class RegionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.draw(100)

    def draw(self, split, shift=0):
        """A 100 x 200 upright block. Rows above split belong to the upper part."""
        art = Image.new("RGB", (140, 240), "#E0E0E0")
        art.paste("#336655", (20, 20, 120, 220))
        art.save(self.root / "art.png")
        flat = Image.new("RGB", (140, 240), "white")
        flat.paste("#0000FF", (20+shift, 20, 120+shift, 220))
        flat.paste("#FF0000", (20+shift, 20, 120+shift, 20+split))
        flat.save(self.root / "parts.png")
        self.views = {"front": dict(image="art.png", box=[18, 18, 122, 222], background="#E0E0E0")}

    def model(self, split):
        for values in g.values():
            values.clear()
        box("Low.L", (0, 0, split/2), (1, 1, split), "steel", None, bevel=.01)
        box("High", (0, 0, 1+split/2), (1, 1, 2-split), "steel", None, bevel=.01)

    def score(self, gated=True):
        return regions.compare(g, PARTS, self.views, self.root, self.root, lambda view: gated)

    def test_same_outline_wrong_inside(self):
        self.model(1)
        self.assertEqual(self.score()["failures"], [])
        self.model(1.6)
        result = self.score()
        self.assertEqual(len(result["failures"]), 2)
        self.assertLess(result["views"]["front"]["regions"]["high"]["area"], .5)
        self.assertGreater(result["views"]["front"]["regions"]["high"]["move_percent"][1], 5)
        loose = self.score(gated=False)
        self.assertEqual((len(loose["failures"]), len(loose["warnings"])), (0, 2))

    def test_loose_panel_box_does_not_move_regions(self):
        self.model(1)
        tight = self.score()["views"]
        self.views["front"]["box"] = [0, 5, 140, 240]
        self.assertEqual(self.score()["views"], tight)

    def test_drifted_or_shaded_map_is_rejected(self):
        self.assertEqual(regions.check_map(PARTS, self.views, self.root)[1], [])
        self.draw(100, shift=8)
        self.assertIn("overlaps", regions.check_map(PARTS, self.views, self.root)[1][0])
        self.draw(100)
        with Image.open(self.root / "parts.png") as image:
            image.paste("#00AA00", (20, 40, 120, 90))
            image.save(self.root / "parts.png")
        self.assertIn("listed colors", regions.check_map(PARTS, self.views, self.root)[1][0])

    def test_top_must_show_the_highest_part_of_side(self):
        def problems(row):
            """Three 100 px panels with a crest. Side: nose left, crest at 60-80%. Top: nose down, so rows 20-40."""
            sheet = Image.new("RGB", (360, 120), "white")
            for i, (blue, red) in enumerate((((0, 30, 100, 100), (30, 0, 70, 30)), ((0, 30, 100, 100), (60, 0, 80, 30)),
                                             ((0, 0, 100, 100), (30, row, 70, row+20)))):
                for color, box_ in (("#0000FF", blue), ("#FF0000", red)):
                    sheet.paste(color, tuple(v+10+120*i*(k % 2 == 0) for k, v in enumerate(box_)))
            sheet.save(self.root / "sheet.png")
            views = {name: dict(image="sheet.png", box=[120*i, 0, 120*i+120, 120], background="#FFFFFF")
                     for i, name in enumerate(("front", "side", "top"))}
            return regions.crown(dict(PARTS, image="sheet.png"), views, self.root)

        self.assertEqual(problems(20), [])
        self.assertIn("high is the highest part in side", problems(70)[0])

    def test_every_face_needs_a_region(self):
        self.model(1)
        box("Extra", (0, 0, 1), (.2, .2, .2), "steel", None)
        with self.assertRaisesRegex(ValueError, "Extra"):
            self.score()

    def test_gates_by_view(self):
        self.assertTrue(outline("front", .89)[0])
        self.assertIsNone(outline("back", .91)[0])
        self.assertTrue(outline("back", .89)[0])
        self.assertEqual(outline("bottom", .5)[0], None)
        self.assertTrue(outline("bottom", .5)[1])

    def test_finish(self):
        self.model(1)
        self.assertEqual(finish(g, dict(finish="faceted")), [])
        self.assertTrue(finish(g, dict(finish="smooth")))
        g["issmooth"][0] = True
        self.assertIn("Low", finish(g, dict(finish="faceted"))[0])
        self.assertEqual(finish(g, dict(finish="faceted", smooth_groups=["Low"])), [])

    def test_conflicting_panels(self):
        shape = np.zeros((60, 100), bool)
        shape[20:, 10:90] = True
        shape[5:20, 10:25] = True
        self.assertEqual(conflicts(dict(front=shape, back=shape[:, ::-1])), [])
        self.assertEqual(len(conflicts(dict(front=shape, back=shape))), 1)
        square = np.ones((50, 50), bool)
        self.assertIn("wide", conflicts(dict(front=square, side=np.ones((50, 100), bool), top=square))[0])

    def test_prepare_links_map_and_finish(self):
        fit = {k: dict(v) for k, v in self.views.items()}
        (self.root / "fit.json").write_text(json.dumps(fit))
        (self.root / "parts.json").write_text(json.dumps(dict(PARTS, finish="faceted")))
        brief = dict(brief="Block", studs=False, features=dict(parts=2))
        with self.assertRaisesRegex(ValueError, "Match them first"):
            prepare(self.root / "fit.json", dict(brief, finish="smooth"), self.root / "bad")
        result = prepare(self.root / "fit.json", brief, self.root / "ref")
        self.assertGreater(result["part_map_overlap"]["front"], .99)
        plan = json.loads((self.root / "ref/plan.json").read_text())
        self.assertEqual(plan["finish"], "faceted")
        self.assertTrue((self.root / "ref" / plan["parts"]["image"]).is_file())


if __name__ == "__main__":
    unittest.main()
