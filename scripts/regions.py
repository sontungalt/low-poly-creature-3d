"""Compare where each part sits inside the outline with a flat part map. No bake or Blender."""
import re

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, binary_dilation

from fit import VIEWS, project
from silhouette import target

DRIFT = .95     # lowest outline overlap between the part map and its turnaround
MATCH = .90     # lowest score for one region in one gated view
SMALL = .02     # regions below this share of a view are left to pins and the eye
UNKNOWN = (90, 90, 100)


def rgb(value):
    color = bytes.fromhex(value.lstrip("#"))
    if len(color) != 3:
        raise ValueError(f"Expected an RGB hex color, got {value}")
    return np.array(list(color), dtype=float)


def validate(parts):
    regions = parts.get("regions")
    if not isinstance(regions, dict) or len(regions) < 2:
        raise ValueError("A part map needs at least two named regions")
    for name, row in regions.items():
        rgb(row["color"])
        if not row.get("match") or not all(isinstance(m, str) and m for m in row["match"]):
            raise ValueError(f"Region {name} needs the group or material names it covers")
    colors = [rgb(r["color"]) for r in regions.values()] + [rgb(parts.get("background", "#FFFFFF"))]
    gaps = [np.linalg.norm(a-b) for i, a in enumerate(colors) for b in colors[i+1:]]
    if min(gaps) < 60:
        raise ValueError("Part map colors are too close together to tell apart")


def crop(parts, box, size, root):
    """Region index per pixel, -1 for background and -2 for a color outside the list."""
    with Image.open(root / parts["image"]) as image:
        if image.size != size:
            raise ValueError(f"The part map is {image.size}, its turnaround is {size}. Use one pixel grid.")
        px = np.asarray(image.convert("RGB").crop(box)).astype(float)
    colors = np.array([rgb(parts.get("background", "#FFFFFF"))] + [rgb(r["color"]) for r in parts["regions"].values()])
    away = np.linalg.norm(px[:, :, None]-colors, axis=-1)
    index = away.argmin(-1) - 1
    index[away.min(-1) > 60] = -2
    return index


def reference(parts, spec, root):
    """Part map for one panel, its overlap with the drawing and the share of off-list pixels."""
    solid = target(spec, root)
    with Image.open(root / spec["image"]) as image:
        size = image.size
    index = crop(parts, spec["box"], size, root)
    drawn = index != -1
    overlap = np.count_nonzero(drawn & solid) / np.count_nonzero(drawn | solid)
    unknown = np.count_nonzero(index == -2) / max(1, np.count_nonzero(drawn))
    # The drawing owns the outline. Blended edge pixels and small gaps take the nearest region.
    known = index >= 0
    if not known.any():
        raise ValueError("The part map panel is empty")
    nearest = distance_transform_edt(~known, return_distances=False, return_indices=True)
    return np.where(solid, index[tuple(nearest)], -1), overlap, unknown


def check_map(parts, views, root):
    """Reject a map that drifted off its turnaround or is not flat."""
    validate(parts)
    overlaps, failures = {}, []
    for view, spec in views.items():
        if view not in VIEWS:
            continue
        _, overlap, unknown = reference(parts, spec, root)
        overlaps[view] = round(overlap, 4)
        if overlap < DRIFT:
            failures.append(f"{view}: part map overlaps its turnaround by {overlap:.3f}, below {DRIFT}")
        if unknown > .08:
            failures.append(f"{view}: {unknown:.0%} of the part map is not one of the listed colors")
    return overlaps, failures


def crown(parts, views, root):
    """Problems where LEFT and TOP cannot show the same object. Nothing hides the highest parts from above, so a color
    that fills the top of LEFT at some length must appear in TOP at that length, inside the width FRONT shows that high."""
    if not {"front", "side", "top"} <= set(views):
        return []
    front, side, top = (reference(parts, views[v], root)[0] for v in ("front", "side", "top"))
    front, side, top = (m[np.ix_((m >= 0).any(1), (m >= 0).any(0))] for m in (front, side, top))
    high = [m[:max(3, round(.04*len(m)))] for m in (front, side)]
    across = np.flatnonzero((high[0] >= 0).any(0))/front.shape[1]*top.shape[1]
    reach = max(abs(across-top.shape[1]/2))+1
    middle = top[:, max(0, round(top.shape[1]/2-reach)):round(top.shape[1]/2+reach)+1]
    slack, found = max(1, round(.01*len(top))), {}
    for column in np.flatnonzero((high[1] >= 0).any(0)):
        shown = np.unique(high[1][:, column][high[1][:, column] >= 0])
        if len(shown) == 1:         # The nose points left in LEFT and down in TOP.
            row = round((1-(column+.5)/side.shape[1])*len(top))
            found.setdefault(shown[0], []).append((middle[max(0, row-slack):row+slack+1] == shown[0]).any())
    return [f"side and top disagree: {list(parts['regions'])[region]} is the highest part in side, but top does not show it "
            f"over {1-np.mean(rows):.0%} of that length. Redraw one from the other"
            for region, rows in found.items() if len(rows) >= .03*side.shape[1] and np.mean(rows) < .75]


def assign(groups, mats, regions):
    """Region per face. Later regions win. Names ignore a trailing .L or .R."""
    plain = np.array([re.sub(r"\.[LR]$", "", name) for name in groups])
    mats = np.asarray(mats)
    index = np.full(len(plain), -2)
    for i, (name, row) in enumerate(regions.items()):
        hit = np.isin(plain, row["match"]) | np.isin(mats, row["match"])
        if not hit.any():
            raise ValueError(f"Region {name} names {', '.join(row['match'])}, which the recipe does not use")
        index[hit] = i
    if (index == -2).any():
        raise ValueError(f"No region covers {sorted(set(plain[index == -2]))}")
    return index


def compare(g, parts, views, root, out, gated, size=384):
    """Score each region per view. gated(view) says whether a miss fails or only warns."""
    from embreex import mesh_construction, rtcore_scene
    validate(parts)
    regions = parts["regions"]
    names = list(regions)
    face = assign(g["groups"], g["mats"], regions)
    verts = np.asarray(g["verts"], dtype="f")
    triangles = verts[np.asarray(g["faces"], dtype=int)]
    scene = rtcore_scene.EmbreeScene()
    surface = mesh_construction.TriangleMesh(scene, triangles)  # noqa: F841  keep alive for the rays
    swatch = np.array([rgb(r["color"]) for r in regions.values()] + [UNKNOWN, (24, 26, 32)], dtype=np.uint8)
    report, failures, warnings = {}, [], []
    for view, spec in views.items():
        if view not in VIEWS:
            continue
        drawn, _, _ = reference(parts, spec, root)
        # Align to the drawing itself. A loose panel box must not shift or shrink the model.
        ys, xs = np.nonzero(drawn >= 0)
        drawn = drawn[ys.min():ys.max()+1, xs.min():xs.max()+1]
        ids, u, v, _ = project(scene, verts, view, {"box": [0, 0, *drawn.shape[::-1]]}, size)
        built = np.where(ids >= 0, face[ids], -1)
        x, y = np.floor(u).astype(int), np.floor(v).astype(int)
        inside = (x >= 0) & (y >= 0) & (x < drawn.shape[1]) & (y < drawn.shape[0])
        want = np.full(built.shape, -1)
        want[inside] = drawn[y[inside], x[inside]]
        both = (want >= 0) & (built >= 0)
        # Outline errors are scored separately. A shift under 1% of the span is not a misplaced part.
        near = max(1, round(size*.01))
        rows, good = {}, np.zeros(both.shape, bool)
        for i, name in enumerate(names):
            a, b = (want == i) & both, (built == i) & both
            total = np.count_nonzero(a) + np.count_nonzero(b)
            if not total:
                continue
            ok_a = a & binary_dilation(b, iterations=near)
            ok_b = b & binary_dilation(a, iterations=near)
            good |= ok_b
            if max(a.sum(), b.sum()) < SMALL*both.sum():
                continue
            row = dict(match=round((np.count_nonzero(ok_a)+np.count_nonzero(ok_b))/total, 3),
                       area=round(float(b.sum()/a.sum()), 2) if a.any() else None)
            if a.any() and b.any():
                shift = [np.argwhere(m).mean(0) for m in (a, b)]
                row["move_percent"] = [round(float(100*(p-q)/size), 1) for p, q in zip(shift[0], shift[1])][::-1]
            rows[name] = row
            if row["match"] < MATCH:
                note = f"{view} {name}: region match {row['match']:.2f} below {MATCH}"
                if row["area"] is not None:
                    note += f", {row['area']}x the drawn area"
                (failures if gated(view) else warnings).append(note)
        report[view] = dict(agreement=round(np.count_nonzero(good)/max(1, both.sum()), 3), regions=rows)
        wrong = both & ~good
        shown = swatch[built]
        shown[wrong] = shown[wrong]//3
        shown[wrong & ((np.indices(wrong.shape).sum(0) % 6) < 2)] = (255, 40, 40)
        gap = np.full((built.shape[0], 6, 3), 24, dtype=np.uint8)
        Image.fromarray(np.hstack([swatch[want], gap, shown])).save(out / f"{view}-regions.png")
    return dict(views=report, failures=failures, warnings=warnings)
