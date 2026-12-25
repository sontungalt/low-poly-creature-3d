"""Run with the recipe environment: python -B scripts/test_fast.py"""

from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

import build
from creature import limbs, stamps
from shapes import bone, g


class FastMode(unittest.TestCase):
    def setUp(self):
        for collection in g.values():
            collection.clear()

    def test_body_plans(self):
        for kind, counts in {
            "biped": {"arm": 3, "leg": 3},
            "amphibian": {"arm": 3, "hind": 4},
            "quadruped": {"fore": 4, "hind": 4},
            "dragon": {"fore": 4, "hind": 4, "wing": 4},
        }.items():
            with self.subTest(kind=kind):
                self.setUp()
                bone("Root", (0, 0, 0), (0, 0, 1))
                chains = {key: [(i+1, i*.2, 5-i, .3) for i in range(count)]
                          for key, count in counts.items()}
                axes = limbs(kind, chains, "ivory", scale=2, parents=dict.fromkeys(counts, "Root"))
                self.assertEqual(len(axes), 2 * sum(n-1 for n in counts.values()))
                self.assertEqual(set(g["bind"]), set(axes))
                self.assertEqual(set(g["bones"]), set(axes) | {"Root"})
                for label, (a, b, _) in axes.items():
                    if label.endswith(".L"):
                        other = axes[label[:-1] + "R"]
                        np.testing.assert_allclose([a, b], np.array(other[:2]) * [-1, 1, 1])
                self.assertTrue(np.isfinite(g["verts"]).all())

    def test_gripping_arm(self):
        arms = {"arm": [(1, 0, 3, .4), (2, 0, 2, .4), (2, -1, 3, .2)],
                "arm.R": [(-1, 0, 3, .4), (-2, 0, 2, .4), (-2, 0, 1, .2)]}
        axes = limbs("amphibian", arms, "ivory")
        self.assertEqual(axes["arm.fore.L"][1][2], 3)
        self.assertEqual(axes["arm.fore.R"][1][2], 1)
        self.assertEqual(set(g["bind"]), {None})

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            limbs("biped", {"arm": [(1, 0, 0, 1)]}, "skin")
        with self.assertRaises(ValueError):
            stamps({"eye": "bad"}, 1)
        with self.assertRaises(ValueError):
            stamps({"arm": ((0, 0, 0), (0, 0, 0), .4)}, .1)
        with self.assertRaises(ValueError):
            stamps({"body": "xz"}, 0)

    def test_relief(self):
        x = np.linspace(-1, 1, 501)
        y = -np.ones_like(x)
        z = np.zeros_like(x)
        for frame in ("xz", ((0, 0, 0), (0, 0, 1), 1)):
            surfaces = {"skin": frame}
            tag = lambda name: x > 0
            raised = stamps(surfaces, .2)(x, y, z, tag)
            inset = stamps(surfaces, .2, inset=True)(x, y, z, tag)
            self.assertTrue(raised.max() > 0)
            self.assertFalse(raised[x <= 0].any())
            np.testing.assert_allclose(raised, -inset)

    def test_studs_stay_square_on_a_cone(self):
        # Studs on a closed cone: the same size at the wide and the narrow end, one column on each middle line.
        angle, z = np.meshgrid(np.linspace(-np.pi, np.pi, 1441)[:-1], np.linspace(0, 6, 1201))
        r = 1.2-.18*z
        x, y, z, r = r*np.sin(angle), -r*np.cos(angle), z, r
        relief = stamps({"tail": ((0, 0, 0), (0, 0, 1), None)}, .4, contrast=0, lift=.2)
        top = relief(x.ravel(), y.ravel(), z.ravel(), lambda name: np.ones(x.size, bool)).reshape(x.shape) > .1
        for low, high in ((.5, 2), (3.5, 5)):
            band = (z[:, 0] > low) & (z[:, 0] < high)
            share = (top*r)[band].sum()/r[band].sum()
            self.assertAlmostEqual(share, .48**2, delta=.07)
        self.assertGreater(top[:, 720].mean(), .3)
        self.assertGreater(top[:, 0].mean(), .3)
        np.testing.assert_array_equal(top[:, 1:], top[:, :0:-1])       # Left and right match.
        # A flat end keeps square studs too.
        u, v = np.meshgrid(np.linspace(-1, 1, 401), np.linspace(-1, 1, 401))
        disc = np.hypot(u, v) < 1
        around = np.linspace(-np.pi, np.pi, 2000)
        side = np.repeat(np.linspace(-1, 0, 200), 2000)
        xs, ys = np.r_[u[disc], np.tile(np.sin(around), 200)], np.r_[v[disc], np.tile(np.cos(around), 200)]
        for lean in (0, .03):
            zs = np.r_[np.zeros(disc.sum()), side]+lean*xs
            cap = relief(xs, ys, zs, lambda name: np.ones(len(xs), bool))[:disc.sum()] > .1
            self.assertAlmostEqual(cap.mean(), .48**2, delta=.08)
        with self.assertRaises(ValueError):
            stamps({"a": "xz"}, .4, contrast=.4, lift=.2)

    def test_quiet_build(self):
        # Exercise the real recipe, UVs, ray passes, maps and log. Stub only Blender.
        def blender(command, *, stdout, **kwargs):
            tmp, out = map(Path, command[-2:])
            geometry, opts, report = json.loads((tmp / "input.json").read_text())
            self.assertTrue(opts["views"] and opts["draft"])
            self.assertEqual(len(np.load(tmp / "uv.npy")), len(geometry["faces"]))
            self.assertGreater(report["bake"]["stripes_pixels"], 0)
            self.assertGreater(report["bake"]["lit_pixels"], 0)
            with Image.open(out / "textures" / "Light.png") as texture:
                self.assertEqual(texture.getextrema(), ((0, 22), (0, 120), (0, 104)))
            report.update(bad_edges=0, degenerate_faces=0, self_intersections=[],
                          contact_islands=[2], packed_images=[], actions={})
            (out / "checks.json").write_text(json.dumps(report))
            print("verbose message", file=stdout)

        with tempfile.TemporaryDirectory() as folder:
            recipe, out = Path(folder) / "design.py", Path(folder) / "output"
            recipe.write_text("""from shapes import oval
from creature import stamps
oval("Body", (0,0,2), 2, "petrol", None)
oval("Gem", (0,-2,2), .3, "gold", None)
MARKING = ("415130", 0)
EMISSION = {"gold":"167868"}
stud_relief = stamps({"Body":((0,0,0), (0,0,4), 2)}, .4)
def markings(x,y,z,tag):
    return tag("Body") & (z>3)
""")
            argv = ["build.py", str(recipe), "--out", str(out), "--draft", "--views", "--quiet"]
            buf = StringIO()
            with patch.object(sys, "argv", argv), patch.object(build, "find_blender", return_value="blender"), \
                    patch.object(build.subprocess, "run", blender), redirect_stdout(buf), redirect_stderr(StringIO()):
                build.main()
                with self.assertRaises(SystemExit):
                    build.main()  # Refuse to overwrite existing output.
            result = json.loads(buf.getvalue())
            self.assertTrue(result["draft"])
            self.assertEqual(result["atlas"], 768)
            self.assertGreater(result["stud_pixels"], 0)
            self.assertIn("verbose message", (out / "build.log").read_text())


if __name__ == "__main__":
    unittest.main()
