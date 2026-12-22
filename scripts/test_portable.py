"""Portable render selection and pre-bake checks without GPU hardware."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from PIL import Image

import build
from quality import compact, preflight
from render_device import BACKENDS, render_still, select_device
from shapes import g


def context(*backends):
    cpu = NS(type="CPU", use=True)
    gpu = NS(type=backends[-1] if backends else "CPU", use=False)
    prefs = NS(get_device_types=lambda ctx: [(b,) for b in backends],
               get_devices_for_type=Mock(return_value=[cpu, gpu]))
    return NS(scene=NS(cycles=NS()), preferences=NS(addons={"cycles": NS(preferences=prefs)})), prefs


class Devices(unittest.TestCase):
    def test_each_backend_and_cpu_exclusion(self):
        for name in BACKENDS:
            with self.subTest(name=name):
                ctx, prefs = context(name)
                self.assertEqual(select_device(ctx), name)
                self.assertEqual(prefs.compute_device_type, name)
                self.assertEqual(ctx.scene.cycles.device, "GPU")
                cpu, gpu = prefs.get_devices_for_type.return_value
                self.assertTrue(gpu.use)
                self.assertFalse(cpu.use)

    def test_unavailable_and_explicit(self):
        ctx, prefs = context("CUDA", "OPTIX")
        self.assertEqual(select_device(ctx, "CPU"), "CPU")
        prefs.get_devices_for_type.assert_not_called()
        self.assertEqual(select_device(ctx), "OPTIX")
        with self.assertRaises(RuntimeError):
            select_device(ctx, "HIP")
        prefs.get_devices_for_type.return_value = [NS(type="CPU")]
        self.assertEqual(select_device(ctx), "CPU")
        self.assertEqual(ctx.scene.cycles.device, "CPU")

    def test_broken_driver(self):
        ctx, prefs = context("OPTIX", "CUDA")
        prefs.get_devices_for_type.side_effect = [RuntimeError("driver"), [NS(type="CUDA")]]
        with redirect_stdout(StringIO()):
            self.assertEqual(select_device(ctx), "CUDA")
            self.assertEqual(select_device(NS(scene=ctx.scene)), "CPU")

    def test_one_retry_only(self):
        ctx, _ = context("METAL")
        report = dict(requested_device="AUTO", render_device=select_device(ctx))
        render = Mock(side_effect=[RuntimeError("memory"), {"FINISHED"}, {"CANCELLED"}])
        with redirect_stdout(StringIO()):
            render_still(render, ctx.scene, report)
        self.assertEqual(report["fallback_from"], "METAL")
        self.assertEqual(report["render_device"], "CPU")
        self.assertEqual(ctx.scene.cycles.device, "CPU")
        with self.assertRaises(RuntimeError):
            render_still(render, ctx.scene, report)
        self.assertEqual(render.call_count, 3)

    def test_forced_failure_is_visible(self):
        ctx, _ = context("HIP")
        render = Mock(return_value={"CANCELLED"})
        with self.assertRaises(RuntimeError):
            render_still(render, ctx.scene, dict(requested_device="HIP", render_device="HIP"))
        render.assert_called_once()


class Outline(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.plan = self.root / "plan.json"
        self.spec = dict(brief="test", studs=False, features={"wings": 2}, views={})

    def test_wide_plan_and_portrait(self):
        # Asymmetric shape catches reversed axes and double rotation.
        from PIL import ImageDraw
        mask = Image.new("RGBA", (100, 60))
        ImageDraw.Draw(mask).polygon([(0, 0), (100, 0), (0, 60)], fill="white")
        mask.save(self.root / "mask.png")
        self.spec["views"] = dict(top_left=dict(image="mask.png", box=[0, 0, 100, 60]),
                                  preview=dict(image="mask.png", box=[0, 0, 100, 60]))
        self.plan.write_text(json.dumps(self.spec))
        geo = dict(verts=[[0, 0, 0], [0, 100, 0], [60, 0, 0]], faces=[[0, 1, 2]], components=[])
        report = preflight(geo, self.plan, self.root)
        self.assertEqual(report["failures"], [])
        self.assertGreater(report["views"]["top_left"]["iou"], .95)
        self.assertEqual(report["deferred"], ["preview"])
        self.assertEqual(json.loads(compact(report))["status"], "OUTLINE_ONLY")

    def test_outline_identifies_expensive_parts_only_when_over_budget(self):
        self.plan.write_text(json.dumps(self.spec))
        geo = dict(verts=[[0, 0, 0], [0, 100, 0], [60, 0, 0]], faces=[[0, 1, 2]] * 9000,
                   components=[("Tail", 0, 3, 0, 3000), ("Tail", 0, 3, 3000, 3000),
                               ("Body", 0, 3, 6000, 3000)])
        self.assertEqual(preflight(geo, self.plan, self.root)["failures"], [])
        geo["faces"].append([0, 1, 2])
        geo["components"].append(("Nose", 0, 3, 9000, 1))
        report = preflight(geo, self.plan, self.root)
        self.assertIn("9001 triangles exceed 9000 by 1", compact(report))
        self.assertIn("Tail 6000, Body 3000, Nose 1", compact(report))

    def test_failed_plan_stops_before_blender_or_bake(self):
        recipe = self.root / "test.py"
        recipe.write_text('from shapes import oval\noval("Body", (0,0,2), 2, "petrol", None)')
        mask = Image.new("RGBA", (100, 20), "white")
        mask.putpixel((0, 0), (0, 0, 0, 0))
        mask.save(self.root / "mask.png")
        self.spec.update(views=dict(front=dict(image="mask.png", box=[0, 0, 100, 20])),
                         triangle_limit=1, part_counts={"Wing": 2})
        self.plan.write_text(json.dumps(self.spec))
        for mode in ([], ["--outline"]):
            for collection in g.values():
                collection.clear()
            out = self.root / ("shape" if mode else "full")
            argv = ["build.py", str(recipe), "--plan", str(self.plan), "--out", str(out), *mode]
            with patch.object(sys, "argv", argv), patch.object(build, "find_blender") as find, \
                    patch.object(build, "render") as render, redirect_stdout(StringIO()) as buf:
                with self.assertRaises(SystemExit) as result:
                    build.main()
                self.assertEqual(result.exception.code, 1)
                self.assertEqual(len(json.loads(buf.getvalue())["failures"]), 3)
                find.assert_not_called()
                render.assert_not_called()
            self.assertTrue((out / "front-overlap.png").exists())
            self.assertFalse((out / "textures").exists())

    def test_quiet_retains_blockers(self):
        info = dict(status="DRAFT", views=dict(side=dict(iou=.89999, intersection=55)),
                    pending=["review"], failures=["side"], visual_score=0, inspect={"overdraw_pixels": 1})
        brief = json.loads(compact(info))
        self.assertEqual(brief, dict(status="DRAFT", iou={"side": .89999}, pending=["review"], failures=["side"],
                                     visual_score=0, inspect={"overdraw_pixels": 1}))


if __name__ == "__main__":
    unittest.main()
