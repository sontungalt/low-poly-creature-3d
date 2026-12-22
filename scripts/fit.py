"""Compare trusted recipe geometry with sheet coordinates before UVs, baking or Blender."""

import argparse
import json
from pathlib import Path
import runpy
import time

import numpy as np
from PIL import Image

# Screen right, screen down and the ray from the camera, in model coordinates.
VIEWS = {
    "front": ((1, 0, 0), (0, 0, -1), (0, 1, 0)),
    "side": ((0, 1, 0), (0, 0, -1), (-1, 0, 0)),
    "opposite": ((0, -1, 0), (0, 0, -1), (1, 0, 0)),
    "back": ((-1, 0, 0), (0, 0, -1), (0, -1, 0)),
    "top": ((1, 0, 0), (0, -1, 0), (0, 0, -1)),
    "bottom": ((-1, 0, 0), (0, -1, 0), (0, 0, 1)),
    # Wide panels for long animals. Rotate both nose-down views clockwise.
    "top_left": ((0, 1, 0), (1, 0, 0), (0, 0, -1)),
    "bottom_left": ((0, 1, 0), (-1, 0, 0), (0, 0, 1)),
}


def frame(spec):
    box = spec["box"]
    if len(box) != 4 or not all(type(n) is int for n in box):
        raise ValueError("box needs integer left, top, right and bottom coordinates")
    x, y, r, b = box
    if min(x, y) < 0 or min(r-x, b-y) < 8:
        raise ValueError(f"Invalid subject box: {box}")
    return x, y, r-x, b-y


def project(scene, verts, view, spec, size):
    x, y, w, h = frame(spec)
    basis = np.array(VIEWS[view], dtype="f")
    points = verts @ basis.T
    lo, hi = points.min(0), points.max(0)
    extent = hi-lo
    if min(extent[:2]) <= 0:
        raise ValueError(f"No projected area in {view}")
    # One uniform scale per view, never stretch X and Y independently.
    scale = max(w, h) / max(extent[:2])
    center = (lo[:2]+hi[:2])/2
    if "anchor" in spec:
        # Pixel location of model origin, then pixels per model unit.
        u, v, scale = spec["anchor"]
        if not np.isfinite([u, v, scale]).all() or scale <= 0:
            raise ValueError("anchor needs finite u, v and positive pixels per unit")
        center = np.array([(x+w/2-u)/scale, (y+h/2-v)/scale])
    # Extend the preview to include overhangs. Keep coordinates in source pixels.
    bounds = (np.stack([lo[:2], hi[:2]])-center)*scale + [w/2, h/2]
    edges = np.rint(bounds.ravel()-[0, 0, w, h]).astype(int).tolist()
    start = np.minimum(bounds[0], 0)
    span = np.maximum(bounds[1], [w, h]) - start
    step = max(span)/size
    cols, rows = np.ceil(span/step).astype(int)
    jj, ii = np.indices((rows, cols), dtype="f")
    u, v = start[0]+(ii+.5)*step, start[1]+(jj+.5)*step
    rays = np.empty((rows*cols, 3), dtype="f")
    rays[:, 0] = ((u-w/2)/scale+center[0]).ravel()
    rays[:, 1] = ((v-h/2)/scale+center[1]).ravel()
    rays[:, 2] = lo[2]-max(extent)
    rays = np.ascontiguousarray(rays @ basis)
    dirs = np.empty_like(rays)
    dirs[:] = basis[2]
    ids = scene.run(rays, dirs).reshape(rows, cols)
    return ids, u+x, v+y, edges


def compare(g, recipe, targets, out, size=384):
    from embreex import mesh_construction, rtcore_scene
    from bake import PALETTE
    if not targets or not isinstance(targets, dict) or not targets.keys() <= VIEWS.keys():
        raise ValueError(f"Choose one or more views from {list(VIEWS)}")
    verts = np.array(g["verts"], dtype="f")
    faces = np.array(g["faces"], dtype=int)
    if not len(faces):
        raise ValueError("No geometry")
    triangles = verts[faces]
    scene = rtcore_scene.EmbreeScene()
    surface = mesh_construction.TriangleMesh(scene, triangles)  # Keep alive through ray casts.
    colors = {**PALETTE, **recipe.get("PALETTE", {})}
    rgb = np.array([list(bytes.fromhex(colors[m][0])) for m in g["mats"]])
    normals = np.cross(triangles[:, 1]-triangles[:, 0], triangles[:, 2]-triangles[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
    names, group_ids = np.unique(g["groups"], return_inverse=True)
    names = list(names)
    if "background" in names:
        raise ValueError("The group name 'background' is reserved for empty space")
    indices = {name: i for i, name in enumerate(names)}
    indices["background"] = -1
    report = {}
    for view, spec in targets.items():
        ids, u, v, edges = project(scene, verts, view, spec, size)
        hit = ids >= 0
        visible = np.where(hit, group_ids[ids], -1)
        right, down, ray = np.array(VIEWS[view])
        key = -.44*right - .64*down - .63*ray
        light = .58 + .49*np.maximum(0, normals @ key)
        # A new flat-shaded render of the actual triangles. No source pixels or materials are edited.
        pixels = np.full((*ids.shape, 3), 236, dtype=np.uint8)
        pixels[hit] = np.clip(rgb[ids[hit]]*light[ids[hit], None], 0, 255)
        Image.fromarray(pixels).save(out / f"{view}.png")
        x, y, w, h = frame(spec)
        pins = spec.get("pins", [])
        checks = []
        for pin in pins:
            label, px, py, *extra = pin
            radius = extra[0] if extra else max(2, max(w, h)*.012)
            if (len(extra) > 1 or not (x <= px < x+w and y <= py < y+h)
                    or not np.isfinite(radius) or not 0 < radius <= max(w,h)/4):
                raise ValueError(f"Invalid {view} pin {pin}")
            choices = label.split("|")
            unknown = [name for name in choices if name not in indices]
            if unknown:
                raise ValueError(f"Unknown group(s) {unknown} in {view}. Match the recipe labels.")
            expected = np.isin(visible, [indices[name] for name in choices])
            dist = (u-px)**2+(v-py)**2
            nearest = np.unravel_index(dist.argmin(), dist.shape)
            seen = int(visible[nearest])
            # A sliver of a partly hidden eye or finger should not pass a broad target.
            disk = dist <= radius**2
            if not disk.any():
                raise ValueError(f"Pin {pin} is smaller than the grid. Increase --size.")
            coverage = float(expected[disk].mean())
            result = {"pin": pin, "at_point": names[seen] if seen >= 0 else "background",
                      "coverage": round(coverage, 3), "ok": coverage >= 1/3}
            if expected.any():
                idx = np.unravel_index(np.where(expected, dist, np.inf).argmin(), dist.shape)
                delta = [float(u[idx]-px), float(v[idx]-py)]
                result["nearest_px"] = [round(a, 1) for a in delta]
            else:
                result["nearest_px"] = None
            checks.append(result)
        report[view] = {"edge_delta_px": edges, "check_outline": max(map(abs, edges)) > .03*max(w, h),
                        "pins": checks}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path, help="Trusted local executable Python design")
    parser.add_argument("targets", type=Path, help="JSON data with pixel boxes and visible feature points")
    parser.add_argument("--out", required=True, type=Path, help="Fresh directory for geometry previews")
    parser.add_argument("--size", type=int, default=384, choices=range(128, 1025), metavar="128..1024")
    parser.add_argument("--quiet", action="store_true", help="Summarize misses and save pin details to fit.json")
    args = parser.parse_args()
    start = time.perf_counter()
    from shapes import g
    targets = json.loads(args.targets.read_text(encoding="utf-8"))
    if args.out.exists():
        parser.error("Choose a fresh output directory")
    recipe = runpy.run_path(str(args.recipe.resolve(strict=True)))
    args.out.mkdir(parents=True)
    report = compare(g, recipe, targets, args.out, args.size)
    (args.out / "fit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.quiet:
        print(json.dumps({view: {"misses": sum(not p["ok"] for p in info["pins"]),
                                 "pins": len(info["pins"]), "check_outline": info["check_outline"]}
                          for view, info in report.items()}, separators=(",", ":")))
        return
    for view, info in report.items():
        misses = [r for r in info["pins"] if not r["ok"]]
        print(view, "edge offsets LTRB", info["edge_delta_px"], "misses", len(misses), "/", len(info["pins"]),
              "CHECK OUTLINE" if info["check_outline"] else "")
        for r in misses[:6]:
            print(" ", r["pin"], "saw", r["at_point"], f"{r['coverage']:.0%} target", "nearest dx,dy", r["nearest_px"])
    print(f"Geometry only, {time.perf_counter()-start:.2f}s. Inspect previews and {args.out / 'fit.json'}")


if __name__ == "__main__":
    main()
