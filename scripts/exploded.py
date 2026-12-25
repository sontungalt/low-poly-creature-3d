"""Lay each built part over its drawing in the exploded diagram, in build order. No bake or Blender."""
import argparse
import json
from pathlib import Path
import re
import runpy
from statistics import median

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, label
from scipy.signal import fftconvolve

from contact import sheet
from fit import VIEWS
from silhouette import compare_mask, target

MATCH = .90     # lowest outline overlap for one part in one view
FIT = .90       # lowest agreement between a drawn part and the visible part of the turnaround
LARGE = 4096    # longest allowed side of the diagram in pixels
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
    with Image.open(root / spec["image"]) as image:
        if max(image.size) > LARGE:
            raise ValueError(f"The exploded diagram is {image.size}. Save it at {LARGE} px or less, with matching boxes.")
        picture = np.asarray(image.crop(box).convert("RGB"))
    solid = target(dict(panel, box=box, connected=True), root)  # A stray speck must not move the bounds.
    ys, xs = solid.nonzero()
    trim = np.s_[ys.min():ys.max()+1, xs.min():xs.max()+1]
    return solid[trim], picture[trim]


def conflicts(spec, root):
    """Views of one part must share their common dimension, or no single shape can match them all."""
    validate(spec)
    found = []
    for name, row in spec["parts"].items():
        sizes = {view: drawing(spec, box, root)[0].shape for view, box in row["views"].items()}
        for word, axis, views in (("tall", 0, ("front", "back", "side", "opposite")),
                                   ("wide", 1, ("front", "back", "top", "bottom")),
                                   ("long", None, ("side", "opposite", "top", "bottom"))):
            # Length runs across a profile and down a plan view.
            spans = {v: sizes[v][axis if axis is not None else int(v in ("side", "opposite"))]
                     for v in views if v in sizes}
            if spans and max(spans.values()) > 1.08*min(spans.values()):
                found.append(f"exploded {name} is " + ", ".join(f"{n} px {word} in {v}" for v, n in spans.items()))
    return found


def place(spec, parts, views, root):
    """Slide each drawn part over the turnaround. Hidden areas are free, visible ones must agree.

    Returns the box [left, top, right, bottom] each whole part fills on the turnaround and how well it fits.
    """
    from regions import reference
    placed, found = {}, []
    for view, panel in views.items():
        if not any(view in row["views"] for row in spec["parts"].values()):
            continue
        index = reference(parts, panel, root)[0]
        shrink = max(1, max(index.shape)/260)
        small = lambda mask, k: np.asarray(Image.fromarray(mask).resize(
            [max(1, round(n*k)) for n in mask.shape[::-1]], Image.Resampling.BOX).convert("L")) >= 128
        empty = small((index < 0).astype(np.uint8)*255, 1/shrink)
        middle = (np.ptp(np.nonzero((~empty).any(0))[0])/2 + np.nonzero((~empty).any(0))[0].min())
        jobs = {}
        for name, row in spec["parts"].items():
            if view not in row["views"]:
                continue
            # A region shared with another part, such as all horns, only counts when nothing else shows this part.
            others = {m for n, r in spec["parts"].items() if n != name for m in r["match"]}
            touching = [(i, r) for i, r in enumerate(parts["regions"].values()) if set(r["match"]) & set(row["match"])]
            own = [i for i, r in touching if not set(r["match"]) & others]
            mine = small(np.isin(index, own or [i for i, _ in touching]).astype(np.uint8)*255, 1/shrink)
            if row.get("paired") and view in ("front", "top"):
                mine[:, :int(middle)] = False   # The animal's left copy is on screen right.
            if not own:
                pieces, count = label(mine, np.ones((3, 3)))
                masks = [pieces == i+1 for i in range(count)]
            else:
                masks = [mine]
            masks = [m for m in masks if m.sum() >= 12]
            if masks:
                jobs[name] = (drawing(spec, row["views"][view], root)[0], masks)

        def slide(solid, masks, k):
            shape = small(solid.astype(np.uint8)*255, k/shrink).astype(float)
            pad = max(shape.shape)
            weight = np.pad(empty.astype(float), pad, constant_values=1)
            flip = shape[::-1, ::-1]
            off = np.maximum(fftconvolve(weight, flip, "valid"), 0)
            tries = []
            for mine in masks:
                on = fftconvolve(np.pad(mine.astype(float), pad), flip, "valid")
                fit = on / (mine.sum() + off)
                y, x = np.unravel_index(fit.argmax(), fit.shape)
                tries.append((on[y, x]*fit[y, x], float(fit[y, x]), (x-pad)*shrink, (y-pad)*shrink))
            return max(tries)[1:]  # Of several shared pieces take the one that shows the most of this part.

        if not jobs:
            continue
        # All parts share one drawing scale, so the big visible ones settle it together.
        sizes = {n: m[0].sum() for n, (_, m) in jobs.items()}
        whole = max(np.ptp(axis) for axis in np.nonzero(~empty))*shrink / max(max(s.shape) for s, _ in jobs.values())
        sizes = {n: sizes[n] for n in sorted(sizes, key=sizes.get)[-3:]}
        ratios = {k: sum(sizes[n]*slide(*jobs[n], k)[0] for n in sizes)
                  for k in np.geomspace(.3, 1.3, 30)*whole}
        best = max(ratios, key=ratios.get)
        ratios = {k: sum(sizes[n]*slide(*jobs[n], k)[0] for n in sizes)
                  for k in best*np.linspace(.96, 1.04, 9)}
        best = max(ratios, key=ratios.get)
        for name, (solid, masks) in jobs.items():
            fit, x, y = slide(solid, masks, best)
            left, top = panel["box"][0]+x, panel["box"][1]+y
            placed.setdefault(name, {})[view] = dict(
                fit=round(fit, 3), seen=round(min(1, max(m.sum() for m in masks)*(shrink/best)**2/solid.sum()), 2),
                box=[round(v) for v in (left, top, left+solid.shape[1]*best, top+solid.shape[0]*best)])
            if fit < FIT and masks[0].sum() > .02*(~empty).sum():
                found.append(f"exploded {name} fits the turnaround's {view} view by {fit:.2f}, below {FIT}")
    return placed, found


def compare(g, spec, root, out, stop=False):
    """Score parts in listed order. stop=True ends at the first one that is missing or does not match."""
    validate(spec)
    verts = np.asarray(g["verts"], dtype=float)
    faces = np.asarray(g["faces"], dtype=int)
    groups = np.asarray(g["groups"])
    report, failures, panels, scales = {}, [], [], {}
    for name, row in spec["parts"].items():
        # A paired part is drawn once, as the animal's left one.
        hits = {group: (groups == group) | (groups == group + ".L") for group in row["match"]}
        missing = [group for group, hit in hits.items() if not hit.any()]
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
