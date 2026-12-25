"""Lay each built part over its drawing in the exploded diagram, in build order. No bake or Blender."""
import argparse
import json
from pathlib import Path
import re
import runpy
from statistics import median

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion

from contact import sheet
from fit import VIEWS
from silhouette import compare_mask, target

MATCH = .85     # lowest outline overlap for one part in one view
SIZE = .15      # largest size difference from the other parts before a warning


def validate(spec):
    parts = spec.get("parts")
    if not isinstance(parts, dict) or len(parts) < 2:
        raise ValueError("An exploded diagram needs at least two named parts")
    for name, row in parts.items():
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]*", name):
            raise ValueError(f"Use letters, digits, spaces, dash or underscore in part name {name!r}")
        if not row.get("match") or not all(isinstance(m, str) and m for m in row["match"]):
            raise ValueError(f"Part {name} needs the recipe group names it covers")
        if not row.get("views") or not row["views"].keys() <= VIEWS.keys():
            raise ValueError(f"Part {name} needs a box for one or more views from {list(VIEWS)}")


def drawing(spec, box, root):
    """Foreground of one panel, trimmed to the part, and the same crop of the picture."""
    panel = {k: spec[k] for k in ("image", "background", "threshold") if k in spec}
    solid = target(dict(panel, box=box, connected=True), root)  # A stray speck must not move the bounds.
    ys, xs = solid.nonzero()
    trim = np.s_[ys.min():ys.max()+1, xs.min():xs.max()+1]
    with Image.open(root / spec["image"]) as image:
        picture = np.asarray(image.convert("RGB").crop(box))
    return solid[trim], picture[trim]


def conflicts(spec, root):
    """Views of one part must share their common dimension, or no single shape can match them all."""
    validate(spec)
    found = []
    for name, row in spec["parts"].items():
        sizes = {view: drawing(spec, box, root)[0].shape for view, box in row["views"].items()}
        for label, axis, views in (("tall", 0, ("front", "back", "side", "opposite")),
                                   ("wide", 1, ("front", "back", "top", "bottom"))):
            spans = {v: sizes[v][axis] for v in views if v in sizes}
            if spans and max(spans.values()) > 1.08*min(spans.values()):
                found.append(f"exploded {name} is " + ", ".join(f"{n} px {label} in {v}" for v, n in spans.items()))
    return found


def compare(g, spec, root, out, stop=False):
    """Score parts in listed order. stop=True ends at the first one that is missing or does not match."""
    validate(spec)
    verts = np.asarray(g["verts"], dtype=float)
    faces = np.asarray(g["faces"], dtype=int)
    groups = np.asarray(g["groups"])
    report, failures, panels, scales = {}, [], [], {}
    for name, row in spec["parts"].items():
        # A paired part is drawn once, as the animal's left one.
        hits = {label: (groups == label) | (groups == label + ".L") for label in row["match"]}
        missing = [label for label, hit in hits.items() if not hit.any()]
        wrong, views = [], {}
        if missing:
            wrong.append(f"part {name}: build {', '.join(missing)}")
        else:
            own = faces[np.any(list(hits.values()), axis=0)]
            used, local = np.unique(own, return_inverse=True)
            for view, box in row["views"].items():
                solid, picture = drawing(spec, box, root)
                points = verts[used] @ np.asarray(VIEWS[view][:2]).T
                result, overlay = compare_mask(solid, points, local.reshape(-1, 3))
                axis = int(np.argmax(solid.shape[::-1]))
                scales[name, view] = solid.shape[::-1][axis] / np.ptp(points[:, axis])
                # The picture with the model's outline drawn over it. Orange is missing, blue is extra.
                flat = np.asarray(overlay).astype(int)
                orange, blue = (np.all(flat == c, axis=-1) for c in ((255, 145, 40), (32, 172, 255)))
                built = blue | np.all(flat == (231, 236, 242), axis=-1)
                shown = np.full(flat.shape, 255)
                y, x = ((np.array(flat.shape[:2]) - solid.shape)//2)
                shown[y:y+solid.shape[0], x:x+solid.shape[1]] = picture
                for area in (orange, blue):
                    shown[area] = (shown[area] + 2*flat[area])//3
                shown[built & ~binary_erosion(built)] = (230, 20, 60)
                path = out / f"part-{name}-{view}.png"
                Image.fromarray(shown.astype(np.uint8)).save(path)
                panels.append((f"{name} {view} {result['iou']:.2f}", path))
                views[view] = dict(match=round(result["iou"], 3),
                                   width_percent=round(result["width_delta_percent"], 1),
                                   height_percent=round(result["height_delta_percent"], 1))
                if result["iou"] < MATCH:
                    wrong.append(f"part {name} {view}: overlap {result['iou']:.3f} below {MATCH}, "
                                 f"width {result['width_delta_percent']:+.0f}%, "
                                 f"height {result['height_delta_percent']:+.0f}% at equal length")
        report[name] = dict(ok=not wrong, views=views)
        failures += wrong
        if wrong and stop:
            break
    warnings = []
    if scales:
        # One drawing scale for every part, so an odd pixels-per-unit value means the wrong relative size.
        usual = median(scales.values())
        for name in dict.fromkeys(part for part, _ in scales):
            ratio = usual / median(v for (part, _), v in scales.items() if part == name)
            if abs(ratio-1) > SIZE:
                warnings.append(f"part {name}: {ratio:.2f}x its drawn size next to the other parts")
        sheet(panels, out / "exploded-overlay.png", columns=4, size=300)
    return dict(parts=report, failures=failures, warnings=warnings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path, help="Trusted local executable Python design")
    parser.add_argument("diagram", type=Path, help="exploded.json from the sheets folder")
    parser.add_argument("--out", required=True, type=Path, help="Fresh directory for the overlays")
    args = parser.parse_args()
    from shapes import g
    diagram = args.diagram.resolve(strict=True)
    spec = json.loads(diagram.read_text(encoding="utf-8-sig"))
    if args.out.exists():
        parser.error("Choose a fresh output directory")
    runpy.run_path(str(args.recipe.resolve(strict=True)))
    args.out.mkdir(parents=True)
    report = compare(g, spec, diagram.parent, args.out, stop=True)
    (args.out / "exploded.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    done = [name for name, row in report["parts"].items() if row["ok"]]
    left = [name for name in spec["parts"] if name not in done]
    print(json.dumps(dict(done=done, next=left[0] if left else None, left=len(left), fix=report["failures"],
                          warnings=report["warnings"]), separators=(",", ":")))
    return 1 if left else 0


if __name__ == "__main__":
    raise SystemExit(main())
