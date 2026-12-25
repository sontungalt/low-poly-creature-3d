"""Offline mode, invalidation and evidence tests. Optional real Blender via TEST_BLENDER."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

import build
import build_cache
import metrics
from quality import RENDERS, read
from shapes import g


DESIGN = """from shapes import box
NAME = 'Test'
REVIEW_FOCUS = (0, 0, 1, 3)
box('Body', (0,0,1), (2,2,2), 'steel', None, bevel=.05)
"""


class Workflow(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.recipe = self.root / "design.py"
        self.recipe.write_text(DESIGN)
        self.plan = self.root / "plan.json"
        self.data = dict(brief="Check cube", studs=False, features=dict(body=1), glb=True,
                         views=dict(front=dict(image="mask.png", box=[0,0,128,128])))
        self.plan.write_text(json.dumps(self.data))
        mask = Image.new("RGBA", (128,128), "white")
        mask.paste((0,0,0,0), (0,0,7,7))
        mask.save(self.root / "mask.png")
        self.blender = Path(os.environ.get("TEST_BLENDER", sys.executable))
        self.cache = self.root / ".creature-cache"

    def invoke(self, name, *flags, fail=False, mode="balanced"):
        for values in g.values():
            values.clear()
        out = self.root / name
        argv = ["build.py", str(self.recipe), "--mode", mode, "--blender", str(self.blender),
                "--plan", str(self.plan), "--out", str(out), *flags]
        with patch.object(sys, "argv", argv), redirect_stdout(StringIO()) as buf, redirect_stderr(StringIO()):
            if fail:
                with self.assertRaises(SystemExit) as stopped:
                    build.main()
                self.assertEqual(stopped.exception.code, 1)
            else:
                build.main()
        message = json.loads(buf.getvalue())
        self.assertEqual(message["status"], "DRAFT")
        self.assertNotIn("evidence_id", message)
        return read(out / "run.json")

    def test_repeat_and_changed_mask(self):
        self.assertFalse(self.invoke("one", "--outline")["failures"])
        self.assertEqual(self.invoke("two", "--outline")["cache_hits"], ["outline", "pins"])
        with Image.open(self.root / "two" / "overlays.png") as im:
            self.assertEqual(im.size, (480, 264))
        self.assertEqual(read(self.root / "two" / "pins" / "fit.json")["front"]["pins"], [])
        pic = Image.new("RGBA", (128,128), "white")
        pic.paste((0,0,0,0), (0,0,70,110))
        pic.save(self.root / "mask.png")
        with patch.object(build, "render") as render:
            blocked = self.invoke("three", fail=True)
            self.assertFalse(blocked["cache_hits"])
            self.assertFalse(blocked["review_ready"])
            self.assertEqual(blocked["next"], "fix_geometry")
            self.assertTrue((self.root/"three"/"overlays.png").exists())
            again = self.invoke("four", fail=True)
            self.assertEqual(again["next"], "inspect_blockers_before_retry")
            render.assert_not_called()

    def test_missed_pin_blocks_even_when_mask_matches(self):
        targets = self.root / "fit.json"
        targets.write_text(json.dumps(dict(front=dict(box=[0,0,128,128],pins=[["background",64,64,4]]))))
        result = self.invoke("pin", "--fit", str(targets), fail=True)
        self.assertIn("front: 1 missed pins", result["failures"])
        repeat = self.invoke("pin2", "--fit", str(targets), fail=True)
        self.assertIn("pins", repeat["cache_hits"])
        targets.write_text(targets.read_text().replace("background", "Body"))
        fixed = self.invoke("pin3", "--outline", "--fit", str(targets))
        self.assertNotIn("pins", fixed["cache_hits"])

    def test_prepare_and_automatic_pins(self):
        from prepare import prepare
        fit = self.root / "measured.json"
        panel = dict(self.data["views"]["front"], pins=[["background", 64, 64, 5]])
        fit.write_text(json.dumps(dict(front=panel)))
        out = self.root / "ref"
        spec = dict(brief="Test", features={"body": 1}, studs=False, actions=["Idle"])
        prepare(fit, spec, out)
        self.plan = out / "plan.json"
        self.assertTrue(read(self.plan)["rig"])
        self.assertTrue((out / "masks.png").exists())
        with self.assertRaises(FileExistsError):
            prepare(fit, spec, out)
        result = self.invoke("prepared", "--outline", fail=True)
        self.assertIn("front: 1 missed pins", result["failures"])

    def test_complete_bake_cache_and_paint(self):
        from bake import bake
        from shapes import box
        box("Body", (0,0,1), (2,2,2), "steel", None, bevel=.05)
        sidecar = self.root / "ink.txt"
        sidecar.write_text("55")
        calls = []

        def paint(ctx):
            calls.append(1)
            ctx["rgb"][:] = int(sidecar.read_text())
            return dict(stud_bevel_pixels=1)

        recipe = dict(__file__=str(self.recipe), BAKE_INPUTS=["ink.txt"], paint=paint, SUPERSAMPLE=2)
        def check(name, hits):
            folder = self.root / name
            folder.mkdir()
            found = []
            uv, meta = bake(g, recipe, folder, False, cache=self.cache, size=128, hits=found)
            self.assertEqual(found, hits)
            self.assertEqual(meta["stud_bevel_pixels"], 1)
            self.assertEqual(meta["supersample"], 2)
            with Image.open(folder / "Color.png") as image:
                self.assertEqual(image.size, (128,128))
                self.assertEqual(image.getpixel((64,64))[0], int(sidecar.read_text()))
            return uv

        np.testing.assert_array_equal(check("a", []), check("b", ["maps"]))
        self.assertEqual(len(calls), 1)
        sidecar.write_text("88")
        check("c", ["lighting"])
        self.recipe.write_text(DESIGN + "# new paint")
        check("d", ["lighting"])
        self.assertEqual(len(calls), 3)
        recipe["SUPERSAMPLE"] = 3
        with self.assertRaises(ValueError):
            check("e", [])

    def test_grain_setting(self):
        from bake import bake
        from shapes import box
        box("Body", (0,0,1), (2,2,2), "steel", None, bevel=.05)
        spread = {}
        for grain in (0, 1):
            (self.root / str(grain)).mkdir()
            recipe = dict(__file__=str(self.recipe), GRAIN=grain, paint=lambda ctx: spread.update({grain: float(np.ptp(ctx["rough"]))}))
            bake(g, recipe, self.root / str(grain), False, size=128)
        self.assertLess(spread[0], 1e-6)
        self.assertGreater(spread[1], .05)

    def test_bake_limit_stops_before_another_bake(self):
        self.cache.mkdir()
        row = json.dumps(dict(stage="final", timings=dict(bake=20.0)))
        (self.cache / "history.jsonl").write_text((row + "\n") * 3)
        with patch("bake.bake", side_effect=AssertionError("baked past the limit")):
            info = self.invoke("fourth", fail=True)
        self.assertEqual(info["next"], "stop_and_report")

    def test_corrupt_entry(self):
        self.invoke("one", "--outline")
        next(self.cache.glob("outline/*/outline.json")).write_text("{}")
        result = self.invoke("two", "--outline")
        self.assertEqual(result["cache_hits"], ["pins"])
        self.assertGreater(result["iou"]["front"], .9)

    @staticmethod
    def fake_blender(command, **kwargs):
        tmp, out = map(Path, command[-2:])
        geom, opts, report = read(tmp / "input.json")
        for stem in RENDERS:
            Image.new("RGB", (48,48), "blue").save(out / (stem + ".png"))
        (out / "Test.blend").write_bytes(b"fixture")
        (out / "checks.json").write_text(json.dumps(report))
        np.savez(out / "projections.npz", faces=np.array(geom["faces"]))

    def test_paint_camera_and_mesh_invalidation(self):
        with patch.object(build.subprocess, "run", side_effect=self.fake_blender) as renderer:
            self.invoke("one", "--draft", mode="turbo")
            self.assertEqual(read(self.root/"one"/"checks.json")["bake"]["size"], 512)
            info = self.invoke("two", "--draft", mode="turbo")
            self.assertEqual(info["cache_hits"], ["outline","lighting","render"])
            self.assertFalse(info["review_ready"])
            self.assertEqual(renderer.call_count, 1)
            self.recipe.write_text(DESIGN + "PALETTE={'steel':('FF0011',.2,.5)}\n")
            info = self.invoke("paint", "--draft", mode="turbo")
            self.assertEqual(info["cache_hits"], ["outline", "lighting"])
            self.assertNotEqual(build_cache.digest(self.root/"paint"/"textures"/"Color.png"),
                                build_cache.digest(self.root/"one"/"textures"/"Color.png"))
            self.recipe.write_text(DESIGN + "YAW=10\n")
            self.assertEqual(self.invoke("yaw", "--draft", mode="turbo")["cache_hits"],
                             ["outline", "lighting"])
            self.recipe.write_text(DESIGN.replace("(2,2,2)", "(2,3,2)"))
            self.assertEqual(self.invoke("mesh", "--draft", mode="turbo")["cache_hits"], [])
            self.recipe.write_text(DESIGN + "UV_WEIGHT={'Body':.91}\n")
            self.assertEqual(self.invoke("uv", "--draft", mode="turbo")["cache_hits"], ["outline"])
            self.assertEqual(self.invoke("size", "--draft", mode="ultra")["cache_hits"], ["outline"])
            self.assertEqual(read(self.root/"size"/"checks.json")["bake"]["size"], 1024)

    def test_incomplete_render_cannot_invite_review(self):
        self.data["texture_size"] = 512
        self.plan.write_text(json.dumps(self.data))
        with patch.object(build.subprocess, "run", side_effect=self.fake_blender):
            info = self.invoke("incomplete", fail=True)
            self.assertFalse(info["review_ready"])
            self.assertFalse((self.root/"incomplete"/"evidence"/"blind.json").exists())

    def test_complete_evidence_and_recheck_after_cache_hit(self):
        from fit import VIEWS
        from silhouette import STEMS

        def fixture(command, **kwargs):
            self.fake_blender(command, **kwargs)
            tmp, out = map(Path, command[-2:])
            mesh, opts, report = read(tmp / "input.json")
            report.update(bad_edges=0, degenerate_faces=0, loose_vertices=0,
                          self_intersections=[], inward_shells=[], inspect_shells=[],
                          contact_islands=[1], uv_layers=1, uv_in_bounds=True, material_count=1,
                          scale_applied=True, packed_images=list("ABCD"), glb_rest_pose_reimport=True)
            (out / "checks.json").write_text(json.dumps(report))
            (out / "Test.glb").write_bytes(b"fixture")
            coords = np.asarray(mesh["verts"])
            views = {stem: coords @ np.array(VIEWS[view][:2]).T
                     for view,stem in STEMS.items() if view in VIEWS}
            views["Preview"] = views["Front"]
            np.savez(out / "projections.npz", faces=np.array(mesh["faces"]), **views)

        self.data["texture_size"] = 512
        self.plan.write_text(json.dumps(self.data))
        self.data["fit_file"] = "fit.json"
        (self.root / "fit.json").write_text(json.dumps(dict(front=dict(box=[0,0,128,128],
                                                                    pins=[["Body",64,64,5]]))))
        self.plan.write_text(json.dumps(self.data))
        with patch.object(build.subprocess, "run", side_effect=fixture) as renderer:
            info = self.invoke("accepted")
            self.assertTrue(info["review_ready"])
            first = read(self.root/"accepted"/"evidence"/"blind.json")
            self.assertEqual(first["ballot"]["reviewer"], "")
            self.data["brief"] = "Updated brief"
            self.plan.write_text(json.dumps(self.data))
            new = self.invoke("rechecked")
            second = read(self.root/"rechecked"/"evidence"/"blind.json")
            self.assertNotEqual(first["evidence_id"], second["evidence_id"])
            self.assertIn("render", new["cache_hits"])
            self.assertEqual(renderer.call_count, 1)
            self.assertEqual(new["pending"], ["Independent review required"])
            self.assertEqual(new["status"], "DRAFT")

    @unittest.skipUnless(os.environ.get("TEST_BLENDER"), "set TEST_BLENDER for real Cycles")
    def test_cycles_reopen_and_repeat(self):
        info = self.invoke("real", "--device", "CPU")
        self.assertTrue(info["review_ready"])
        self.assertTrue((self.root/"real"/"evidence"/"blind.json").is_file())
        self.assertTrue((self.root/"real"/"Test.glb").is_file())
        new = self.invoke("repeat", "--device", "CPU")
        self.assertIn("render", new["cache_hits"])
        self.assertEqual(new["status"], "DRAFT")
        for folder in ("real","repeat"):
            self.assertEqual(read(self.root/folder/"evidence"/"quality.json")["pending"],
                             ["Independent review required"])

    def test_metrics_dedupe_and_scope(self):
        log = self.root / "log.jsonl"
        row = dict(type="assistant",timestamp="2026-01-01T00:00:00Z",message=dict(
            id="m1",usage=dict(input_tokens=8,output_tokens=1,cache_read_input_tokens=7)))
        log.write_text((json.dumps(row)+"\n")*2)
        result = metrics.usage([log,log])
        self.assertEqual(result["responses"], 1)
        self.assertEqual(result["output_tokens"], 1)
        self.assertEqual(metrics.usage([log],end=metrics.stamp(row["timestamp"]))["responses"],0)
        self.assertEqual(metrics.image_tokens([self.root/"mask.png"]),25)


if __name__ == "__main__":
    unittest.main()
