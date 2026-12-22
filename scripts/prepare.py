"""Turn measured sheet panels and a short brief into an inspectable draft plan."""
import argparse
import json
import os
from pathlib import Path

from PIL import Image

from contact import sheet
from fit import VIEWS, frame
from quality import DEFAULT_TRIANGLE_LIMIT, read, validate
from silhouette import target


def prepare(fit, brief, out, image=None, background=None):
    fit = fit.resolve(strict=True)
    out = out.resolve()
    panels = read(fit)
    if not panels or not panels.keys() <= VIEWS.keys():
        raise ValueError("Use measured orthographic views from fit.py")
    if "views" in brief or "fit_file" in brief:
        raise ValueError("Use an existing plan directly with build.py")
    plan = dict(brief, views={}, fit_file="fit.json")
    plan.setdefault("triangle_limit", DEFAULT_TRIANGLE_LIMIT)
    if plan.get("actions"):
        plan.setdefault("rig", True)
    validate(plan)
    masks, groups = {}, set()
    for view, row in panels.items():
        frame(row)
        spec = {k: row[k] for k in ("box", "background", "threshold", "connected", "mask", "image")
                if k in row}
        if image:
            spec.setdefault("image", str(image.resolve(strict=True)))
        if background:
            spec.setdefault("background", background)
        if not spec.get("image"):
            raise ValueError(f"Missing {view} image. Supply --image or put image paths in fit.json")
        masks[view] = target(spec, fit.parent)
        for field in ("image", "mask"):
            if field in spec:
                spec[field] = os.path.relpath(fit.parent / spec[field], out)
        plan["views"][view] = spec
        for pin in row.get("pins", []):
            groups.update(pin[0].split("|"))
    # Source paths in the brief, like paths in fit.json, are relative to the sheet folder.
    plan["sources"] = [os.path.relpath((fit.parent / p).resolve(strict=True), out)
                       for p in brief.get("sources", [])]
    out.mkdir(parents=True, exist_ok=False)
    previews = []
    for view, pixels in masks.items():
        path = out / (view + "-mask.png")
        Image.fromarray(pixels).save(path)
        previews.append((view, path))
    sheet(previews, out / "masks.png", size=240)
    pins = {v: {k: row[k] for k in ("box", "pins", "anchor") if k in row} for v, row in panels.items()}
    for name, data in (("fit", pins), ("plan", plan)):
        (out / (name + ".json")).write_text(json.dumps(data, indent=2) + "\n")
    return dict(views=list(panels), groups=sorted(groups - {"background"}),
                triangle_limit=plan["triangle_limit"], inspect="masks.png", plan="plan.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fit", type=Path)
    parser.add_argument("--brief", required=True, type=json.loads, help="Plan fields as inline JSON")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--image", type=Path, help="Fallback for older panels without an image")
    parser.add_argument("--background", help="Measured RGB hex fallback for opaque sheets")
    args = parser.parse_args()
    print(json.dumps(prepare(args.fit, args.brief, args.out, args.image, args.background)))


if __name__ == "__main__":
    main()
