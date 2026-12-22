"""Synthetic decision records and geometric fixtures. Never use test ballots for actual work."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from quality import evaluate, geometry, grade, template, validate, RENDERS
from silhouette import compare_mask, target, STEMS

FACES = np.array([[0, 1, 2], [2, 3, 0]])
RECT = np.array([[0, 0], [60, 0], [60, 30], [0, 30]])
PLAN = dict(brief="Test plate", features={"tabs": 2}, studs=False,
            views={"side": {"image": "test.png", "box": [0, 0, 60, 30]}})


def ballots(token, plan=PLAN):
    review = template(plan, token)
    review["features"] = plan["features"].copy()
    for row in review["inspections"].values():
        row.update({"pass": True, "evidence": "unit fixture"})
    for n, item in enumerate(review["reviews"]):
        item.update(reviewer=f"test-{n}", scores=dict.fromkeys(item["scores"], 2),
                    evidence=dict.fromkeys(item["evidence"], "fixture"))
    return review


def clean():
    return dict(name="Test", bad_edges=0, degenerate_faces=0, loose_vertices=0, inward_shells=[],
                self_intersections=[], inspect_shells=[], pieces=1, contact_islands=[1],
                triangles=2, draft=False, clay=False, uv_in_bounds=True, material_count=1,
                uv_layers=1, scale_applied=True, packed_images=["A","B","C","D"],
                bake={"covered_pixels": 6})


class ReviewTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_unclipped_overhang_and_holes(self):
        mask = np.ones((30, 60), dtype=bool)
        tall = RECT * [1, 2]
        score, _ = compare_mask(mask, tall, FACES)
        self.assertAlmostEqual(score["iou"], .5, delta=.02)
        mask[5:25, 12:48] = False
        self.assertLess(compare_mask(mask, RECT, FACES)[0]["iou"], .65)

    def test_wide_projection(self):
        mask = np.ones((30, 60), dtype=bool)
        xy = RECT[:, ::-1] * [1, -1]
        self.assertGreater(compare_mask(mask, xy, FACES, True)[0]["iou"], .96)
        self.assertLess(compare_mask(mask, xy, FACES, False)[0]["iou"], .35)

    def test_reject_empty_or_bad_foreground(self):
        pic = Image.new("RGB", (60, 30), "white")
        pic.save(self.root/"test.png")
        for extra in ({}, {"background":"FFFFFF"}, {"mask":"test.png"}):
            with self.assertRaises(ValueError):
                target({**PLAN["views"]["side"], **extra}, self.root)
        with self.assertRaises(ValueError):
            validate(dict(PLAN, views={"unknown": {}}))

    def test_connected_mode_excludes_only_isolated_marks(self):
        pic = Image.new("RGB", (60,30), "white")
        pic.paste("black", (2,2,20,20))
        pic.paste("black", (35,4,40,9))
        pic.save(self.root/"test.png")
        spec = dict(PLAN["views"]["side"], background="FFFFFF")
        self.assertEqual(target(spec, self.root).sum(), 18*18+25)
        self.assertEqual(target(dict(spec, connected=True), self.root).sum(), 18*18)

    def test_defects_and_missing_actions(self):
        self.assertFalse(geometry(clean(), PLAN))
        for defect in (dict(inspect_shells=["6 Tooth"]), dict(self_intersections=[[53,"Fin"]]),
                       dict(draft=True), dict(uv_in_bounds=False), dict(inward_shells=[[0,"Jaw"]]),
                       dict(contact_islands=[1,1]), dict(degenerate_faces=1), dict(triangles=20001)):
            self.assertTrue(geometry({**clean(), **defect}, PLAN))
        for change in (dict(studs=True), dict(glb=True), dict(actions=["Swim"]), dict(part_counts={"Gill":6})):
            self.assertTrue(geometry(clean(), {**PLAN, **change}))

    def test_triangle_limits(self):
        for limit, cap in ((None, 9000), (4000, 4000), (14000, 14000), (30000, 20000)):
            plan = PLAN if limit is None else dict(PLAN, triangle_limit=limit)
            with self.subTest(limit=limit):
                self.assertFalse(geometry(dict(clean(), triangles=cap), plan))
                failures = geometry(dict(clean(), triangles=cap + 1), plan)
                self.assertEqual(failures, [f"{cap + 1} triangles exceed {cap} by 1"])
                self.assertTrue(geometry(dict(clean(), triangles=0), plan))

    def test_invalid_triangle_limits(self):
        for limit in (True, 0, -1, 0.5, "9000", None):
            with self.subTest(limit=limit), self.assertRaisesRegex(ValueError, "triangle_limit"):
                validate(dict(PLAN, triangle_limit=limit))

    def test_medians_and_disagreement(self):
        review = ballots("a")
        review["reviews"][0]["scores"]["V1"] = 0
        with self.assertRaisesRegex(ValueError, "disputed"):
            grade(review, PLAN, "a")
        review["rechecks"]["V1"] = "fixture checked"
        self.assertEqual(grade(review, PLAN, "a")[0], 10)
        review["reviews"][1]["scores"]["V1"] = 0
        self.assertLess(grade(review, PLAN, "a")[0], 8.5)
        extended = dict(PLAN, studio=True)
        self.assertIn("V9", grade(ballots("a", extended), extended, "a")[1])

    def test_unverified_or_changed_record(self):
        for cause in ("identity", "missing", "duplicate", "count", "failed", "evidence", "grade"):
            record = ballots("a")
            if cause == "identity":
                record["evidence_id"] = "b"
            elif cause == "missing":
                record["reviews"].pop()
            elif cause == "duplicate":
                record["reviews"][1]["reviewer"] = " TEST-0 "
            elif cause == "count":
                record["features"]["tabs"] = 3
            elif cause == "failed":
                record["inspections"]["mouth_and_contacts"]["pass"] = False
            elif cause == "evidence":
                record["reviews"][1]["evidence"]["V1"] = ""
            else:
                record["reviews"][1]["scores"]["V1"] = True
            with self.assertRaises(ValueError, msg=cause):
                grade(record, PLAN, "a")

    def test_whole_decision(self):
        root = self.root
        pic = Image.new("RGBA", (60,30), "black")
        pic.putpixel((0,0), (0,0,0,0))
        for stem in (*RENDERS, "test"):
            pic.save(root/(stem+".png"))
        (root/"Test.blend").write_bytes(b"test candidate")
        (root/"checks.json").write_text(json.dumps(clean()))
        (root/"plan.json").write_text(json.dumps(PLAN))
        np.savez(root/"projections.npz", faces=FACES, **dict.fromkeys(STEMS.values(), RECT))
        def run(record=None):
            doc = root/"votes.json"
            if record:
                doc.write_text(json.dumps(record))
            return evaluate(root, root/"plan.json", root, doc if record else None)
        (root/"plan.json").write_text(json.dumps(dict(PLAN, views={})))
        missing = run()
        self.assertIn("No measurable reference", missing["pending"][0])
        self.assertEqual(run(ballots(missing["evidence_id"]))["status"], "DRAFT")
        self.assertTrue((root/"Bottom-64.png").is_file())
        (root/"plan.json").write_text(json.dumps(PLAN))
        pending = run()
        self.assertEqual(pending["status"], "DRAFT")
        record = ballots(pending["evidence_id"])
        self.assertEqual(run(record)["status"], "PASS")
        for j in record["reviews"]:
            j["scores"]["V1"] = j["scores"]["V2"] = 1
        self.assertEqual(run(record)["status"], "DRAFT")
        (root/"Test.blend").write_bytes(b"modified")
        self.assertIn("Stale review", run(ballots(pending["evidence_id"]))["pending"][0])
        np.savez(root/"projections.npz", faces=FACES, Side=RECT*[1,2])
        failure = run(ballots(run()["evidence_id"]))
        self.assertEqual(failure["visual_score"], 10)
        self.assertEqual(failure["status"], "DRAFT")
        self.assertTrue(any("overlap" in s for s in failure["failures"]))
        (root/"Face.png").unlink()
        self.assertIn("Missing Face.png", run()["pending"])


if __name__ == "__main__":
    unittest.main()
