"""Turn measured sheet panels and a short brief into an inspectable draft plan."""
import argparse
import json
import os
from pathlib import Path

from PIL import Image

from contact import sheet
from fit import VIEWS, frame
from quality import DEFAULT_TRIANGLE_LIMIT, read, validate
from silhouette import mirrored, target
import exploded
import regions


def conflicts(masks):
    """List panels that no single model can satisfy together, before any geometry exists."""
    found = []
    for a, b, vertical in (("front", "back", False), ("side", "opposite", False), ("top", "bottom", False),
                           ("top_left", "bottom_left", True)):
        if a in masks and b in masks:
            score = mirrored(masks[a], masks[b], vertical)
            if score < .92:
                found.append(f"{a} and {b} should be mirrored outlines but overlap {score:.3f}")
    spans = {}
    for view, pixels in masks.items():
        ys, xs = pixels.nonzero()
        spans[view] = (int(xs.max()-xs.min()+1), int(ys.max()-ys.min()+1))
    plan = spans.get("top") or (spans["top_left"][::-1] if "top_left" in spans else None)
    if plan and "front" in spans and "side" in spans:
        # Width over length from above must equal front width over side length at one height.
        front, side = spans["front"], spans["side"]
        ratio = (plan[0]/plan[1]) / ((front[0]/front[1]) / (side[0]/side[1]))
        if abs(ratio-1) > .06:
            found.append(f"top is {abs(ratio-1):.0%} too {'wide' if ratio > 1 else 'narrow'} for front and side")
    return found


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
    parts_file = fit.parent / "parts.json"
    parts = brief.get("parts") or (read(parts_file) if parts_file.is_file() else None)
    if parts:
        drawn = parts.get("finish", "faceted")
        if brief.get("finish", drawn) != drawn:
            raise ValueError(f"The sheet is drawn {drawn} but the brief asks for {brief['finish']}. Match them first.")
        plan["finish"] = drawn
        plan["parts"] = {k: parts[k] for k in ("image", "background", "regions") if k in parts}
    plan.setdefault("finish", "faceted")
    masks, sources, groups = {}, {}, set()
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
        plan["views"][view] = dict(spec)
        for field in ("image", "mask"):
            if field in spec:
                plan["views"][view][field] = os.path.relpath(fit.parent / spec[field], out)
        sources[view] = spec
        for pin in row.get("pins", []):
            groups.update(pin[0].split("|"))
    aligned = {}
    if parts:
        aligned, problems = regions.check_map(plan["parts"], sources, fit.parent)
        if problems:
            raise ValueError("Redraw the part map. " + "; ".join(problems))
        plan["parts"]["image"] = os.path.relpath(fit.parent / parts["image"], out)
    apart, placed = fit.parent / "exploded.json", {}
    clashes = conflicts(masks) + (regions.crown(parts, sources, fit.parent) if parts else [])
    if apart.is_file():
        diagram = read(apart)
        clashes += exploded.conflicts(diagram, fit.parent)
        if parts:
            placed, misfits = exploded.place(diagram, parts, sources, fit.parent)
            clashes += misfits
        plan["exploded"] = dict(diagram, image=os.path.relpath(fit.parent / diagram["image"], out))
    validate(plan)
    # Source paths in the brief, like paths in fit.json, are relative to the sheet folder.
    plan["sources"] = [os.path.relpath((fit.parent / p).resolve(strict=True), out)
                       for p in brief.get("sources", [])]
    approved = fit.parent / "approved.png"
    if approved.is_file():
        plan["sources"].append(os.path.relpath(approved, out))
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
                triangle_limit=plan["triangle_limit"], finish=plan["finish"], part_map_overlap=aligned,
                exploded=placed or list(plan.get("exploded", {}).get("parts", [])), approved=approved.is_file(),
                conflicts=clashes, inspect="masks.png", plan="plan.json")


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
