"""The automatic first draft, from synthetic drawings to a scored recipe."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image, ImageDraw

import creature
from draft import look_up
from shapes import bone, g

SCRIPTS = Path(__file__).resolve().parent
# Ellipsoids in reference heights: center, radii, drawn color, part map color.
SOLIDS = {
    "body": ((0, .1, .4), (.28, .5, .3), "#2E9E80", "#0000FF"),
    "head": ((0, -.55, .7), (.22, .24, .3), "#3355CC", "#00FFFF"),
    "leg": ((.2, .3, .15), (.09, .1, .15), "#884422", "#FF0000"),
}
AXES = {"front": (0, 2), "side": (1, 2), "top": (0, 1)}


def ellipse(draw, solid, view, origin, k, fill, flip=1, belly=None):
    (center, radii), (u, v) = solid[:2], AXES[view]
    x, y = origin[0]+k*flip*center[u], origin[1]-k*center[v]
    draw.ellipse([x-k*radii[u], y-k*radii[v], x+k*radii[u], y+k*radii[v]], fill=fill)
    if belly and view != "top":     # Cream below z = .3.
        cut = origin[1]-k*.3
        inner = Image.new("L", draw._image.size)
        ImageDraw.Draw(inner).ellipse([x-k*radii[u], y-k*radii[v], x+k*radii[u], y+k*radii[v]], fill=255)
        ImageDraw.Draw(inner).rectangle([0, 0, inner.width, cut], fill=0)
        draw._image.paste(belly, mask=inner)


def sheets(root):
    k, origins = 200, {"front": (120, 240), "side": (400, 240), "top": (660, 160)}
    order = {"front": ("body", "leg", "head"), "side": ("body", "leg", "head"), "top": ("leg", "body", "head")}
    for file, color, cream in (("turn.png", 2, "#EEDDAA"), ("parts.png", 3, "#FFFF00")):
        image = Image.new("RGB", (800, 360), "white")
        draw = ImageDraw.Draw(image)
        for view, names in order.items():
            for name in names:
                for flip in (1, -1) if name == "leg" and view != "side" else (1,):
                    ellipse(draw, SOLIDS[name], view, origins[view], k, SOLIDS[name][color], flip, cream if name == "body" else None)
        image.save(root / file)
    boxes = {"front": [40, 20, 200, 250], "side": [230, 20, 560, 250], "top": [570, 30, 750, 330]}
    fit = {v: dict(image="turn.png", box=boxes[v], background="#FFFFFF", anchor=[*origins[v], k]) for v in AXES}
    exploded = Image.new("RGB", (1000, 900), "white")
    draw, rows = ImageDraw.Draw(exploded), {}
    for i, name in enumerate(SOLIDS):
        rows[name] = {}
        for j, view in enumerate(AXES):
            center, radii, color, _ = SOLIDS[name]
            u, v = AXES[view]
            x, y = 170+j*330, 170+i*270
            ellipse(draw, SOLIDS[name], view, (x-260*center[u], y+260*center[v]), 260, color, 1, "#EEDDAA" if name == "body" else None)
            rows[name][view] = [int(x-260*radii[u]-8), int(y-260*radii[v]-8), int(x+260*radii[u]+8), int(y+260*radii[v]+8)]
    exploded.save(root / "exploded.png")
    write = lambda name, data: (root / name).write_text(json.dumps(data), encoding="utf-8")
    write("fit.json", fit)
    write("parts.json", dict(image="parts.png", background="#FFFFFF", regions=dict(
        body=dict(color="#0000FF", match=["Torso"]), belly=dict(color="#FFFF00", match=["cream"]),
        head=dict(color="#00FFFF", match=["Head"]), legs=dict(color="#FF0000", match=["Leg"]))))
    write("exploded.json", dict(image="exploded.png", background="#FFFFFF", parts=dict(
        body=dict(match=["Torso"], materials=["cream"], views=rows["body"]),
        head=dict(match=["Head"], views=rows["head"]),
        leg=dict(match=["Leg"], paired=True, views=rows["leg"]))))


class DraftTests(unittest.TestCase):
    def setUp(self):
        for value in g.values():
            value.clear()

    def test_drawings_become_a_matching_recipe(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            sheets(root)
            run = lambda *a: subprocess.run([sys.executable, "-B", *map(str, a)], capture_output=True, text=True)
            made = run(SCRIPTS / "draft.py", root, "--name", "Blob", "--out", root / "blob.py", "--studs", ".08")
            self.assertEqual(made.returncode, 0, made.stderr)
            self.assertEqual(json.loads(made.stdout)["drawing_problems"], [])
            again = run(SCRIPTS / "draft.py", root, "--name", "Blob", "--out", root / "blob.py")
            self.assertNotEqual(again.returncode, 0)        # Never overwrite an edited recipe.
            check = json.loads(run(SCRIPTS / "exploded.py", root / "blob.py", root / "exploded.json", "--out", root / "o").stdout)
            self.assertEqual((check["done"], check["left"]), (["body", "head", "leg"], 0))

            recipe = runpy.run_path(str(root / "blob.py"))
            verts, faces = np.array(g["verts"])/recipe["S"], np.array(g["faces"])
            height = verts[faces].mean(1)[:, 2]
            cream, torso = np.array(g["mats"]) == "cream", np.array(g["groups"]) == "Torso"
            self.assertTrue(cream.any() and not cream[~torso].any())
            self.assertLess(height[cream].max(), .4)
            self.assertGreater(height[torso & ~cream].min(), .2)
            # The paint hook moves the border to the drawn line inside one face.
            P = np.array([[.27, .1, .33], [.27, .1, .27]])
            rgb = np.full((2, 3), 100.)
            recipe["paint"](dict(recipe=recipe, P=P, fn=np.array([[1., 0, 0]]*2), rgb=rgb,
                                 tag=lambda *a: np.array(["Torso" in a]*2), mat=lambda m: np.array([m == "body"]*2)))
            self.assertTrue(np.allclose(rgb[0], 100))
            self.assertGreater(rgb[1, 0], 200)

    def test_right_side_mirrors_the_left_drawing(self):
        index = dict(side=np.array([[0, 0], [1, 1]]))
        box = [(0, 1), (0, 1), (0, 1)]
        points = np.array([[.9, .5, .9], [-.9, .5, .9], [-.9, .5, .1]])
        found = look_up(index, 2, box, points, np.sign(points)*[1, 0, 0])
        self.assertEqual(found.tolist(), [1, 1, 0])

    def test_back_faces_use_the_back_view_where_it_shows_them(self):
        index = dict(side=np.array([[0], [0]]), back=np.array([[1, -1]]))        # -1 is hidden behind another part.
        points = np.array([[.2, 1, .5], [.8, 1, .5]])
        found = look_up(index, 2, [(0, 1)]*3, points, np.array([[0, 1., 0]]*2))
        self.assertEqual(found.tolist(), [1, 0])

    def test_shape_helpers(self):
        bone("Root", (0, 0, 0), (0, 0, 1))
        rows = [(0, -1, 1, -2, 2), (1, -1, 1, -2, 2)]
        spans = {"z": [2, 4, 1], "y": [2, 1, 4], "x": [1, 2, 4]}
        for axis, expected in spans.items():
            for shape in ({}, dict(skew=30, egg=.4)):
                start = len(g["verts"])
                creature.sections("A", rows, "hide", "Root", axis=axis, n=48, **shape)
                self.assertTrue(np.allclose(np.ptp(np.array(g["verts"][start:]), axis=0), expected, atol=.03), (axis, shape))
        start = len(g["faces"])
        creature.hull("Horn", [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]+[(.5, .5, .5)], "ivory", "Root")
        v, f = np.array(g["verts"]), np.array(g["faces"][start:])
        self.assertAlmostEqual(np.einsum("ij,ij->", v[f[:, 0]], np.cross(v[f[:, 1]], v[f[:, 2]]))/6, 1)
        self.assertTrue(np.allclose(creature.surface("Horn", (.5, .4, .5), (0, -1, 0)), (.5, 0, .5)))
        with self.assertRaises(ValueError):
            creature.surface("Horn", (5, 5, 5), (0, -1, 0))
        spokes = [(a, .2, 1, -1, 1) for a in range(0, 181, 30)]
        start = len(g["verts"])
        creature.fan("Frill", (0, 0), spokes, "frill", "Root", thick=.1, rim=.2, nearest=-.5, border=("Rim", "gold"))
        depth = np.array(g["verts"][start:])[:, 1]
        self.assertAlmostEqual(depth.min(), -.5)        # The hidden inner end is trimmed.
        self.assertAlmostEqual(depth.max(), 1.1)
        rim = np.array([k == "Rim" for k in g["groups"]])
        reach = np.linalg.norm(np.array(g["verts"])[np.array(g["faces"])[np.array([k == "Frill" for k in g["groups"]])]].mean(1)[:, ::2], axis=1)
        self.assertTrue(rim.any())
        self.assertLess(reach.max(), .8)
        # A buried nail moves out to the surface, one already outside stays.
        middle = (.5, .4, .5)
        self.assertTrue(np.allclose(creature.outside("Horn", middle, (.5, .3, .5), .1), (.5, .1, .5)))
        self.assertTrue(np.allclose(creature.outside("Horn", middle, (.5, -.2, .5), .1), (.5, -.2, .5)))
        # The socket goes behind the eye, so the eye keeps its drawn place.
        creature.sections("Skull", [(z, -1, 1, -1, 1) for z in np.linspace(0, 2, 9)], "hide", "Root", n=32)
        creature.eye("L", (0, -.8, 1), 0, .6, .6, "Root", seat="Skull")
        skull = np.array(g["verts"])[np.unique(np.array(g["faces"])[np.array(g["groups"]) == "Skull"])]
        near = skull[(skull[:, 1] < 0) & (np.hypot(skull[:, 0], skull[:, 2]-1) < .3)]
        self.assertTrue(len(near) and near[:, 1].min() > -.8)
        for bad in (dict(egg=.6), dict(n=5)):
            with self.assertRaises(ValueError):
                creature.sections("B", rows, "hide", "Root", **bad)


if __name__ == "__main__":
    unittest.main()
