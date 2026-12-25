"""Write a first recipe straight from the exploded diagram: every part sized, placed and colored. No Blender."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_erosion, distance_transform_edt, label, map_coordinates, uniform_filter
from scipy.optimize import least_squares, minimize
from scipy.spatial import ConvexHull

from exploded import MATCH, drawing, place
from regions import crown

AXES = {"front": ("z", "x"), "side": ("z", "y"), "top": ("y", "x")}   # rows and columns, both ascending after a flip
EYES = {"Eye", "Iris", "Pupil"}


def read(root, name):
    return json.loads((Path(root) / name).read_text(encoding="utf-8-sig"))


def measure(spec, parts, views, root):
    """Extents of each part in reference heights, each axis taken from the view that shows it best."""
    placed, misfits = place(spec, parts, {v: views[v] for v in AXES if v in views}, root)
    boxes = {}
    for name, row in spec["parts"].items():
        found = {axis: [] for axis in "xyz"}
        for view, data in placed.get(name, {}).items():
            (u, v, k), (left, top, right, bottom), (rows, columns) = views[view]["anchor"], data["box"], AXES[view]
            found[columns].append((data["seen"]*data["fit"], (left-u)/k, (right-u)/k))
            found[rows].append((data["seen"]*data["fit"], (v-bottom)/k, (v-top)/k))
        if not all(found.values()):
            raise ValueError(f"Part {name} is not visible enough on the turnaround to place it. Draw front, side and top.")
        box = [max(found[axis])[1:] for axis in "xyz"]
        if not row.get("paired"):
            half = (box[0][1]-box[0][0])/2
            box[0] = (-half, half)
        boxes[name] = [tuple(round(float(v), 4) for v in pair) for pair in box]
    return boxes, misfits


def upright(spec, name, root):
    """Masks and pictures of one part with ascending rows, so index 0 is the lowest or frontmost line."""
    panels = {v: drawing(spec, box, root) for v, box in spec["parts"][name]["views"].items() if v in AXES}
    return {v: m[::-1] for v, (m, _) in panels.items()}, {v: p[::-1] for v, (_, p) in panels.items()}


def span(masks, box, along, across, t):
    """Edges of one cross section in reference heights, or None where the drawings do not show it."""
    for view, (rows, columns) in AXES.items():
        if view in masks and {rows, columns} == {along, across}:
            mask = masks[view] if rows == along else masks[view].T
            line = np.flatnonzero(mask[min(len(mask)-1, int(t*len(mask)))])
            if len(line):
                lo, hi = box["xyz".index(across)]
                return lo+(hi-lo)*line[0]/mask.shape[1], lo+(hi-lo)*(line[-1]+1)/mask.shape[1]
    return None


def loft(masks, box, stations, paired):
    """sections() rows along the longest axis. Standing parts prefer z and a centered part never runs sideways."""
    axis = max("zyx" if paired else "zy", key=lambda a: np.ptp(box["xyz".index(a)])*(1.3 if a == "z" else 1))
    first, second = {"z": "xy", "y": "xz", "x": "yz"}[axis]
    lo, hi = box["xyz".index(axis)]
    rows = []
    for t in np.linspace(.012, .988, stations):
        a, b = span(masks, box, axis, first, t), span(masks, box, axis, second, t)
        if a and b:
            rows.append([lo+(hi-lo)*t, *a, *b])
    if len(rows) < 2:
        raise ValueError("A part needs two views that share its long axis")
    return axis, rows


def lean(masks, box, axis, rows, n, paired):
    """Overlap and section (skew, egg, power) that best fill the view along the loft. The other two views do not change."""
    view = {"z": "top", "y": "front", "x": "side"}[axis]
    if view not in masks:
        return 1, (0, 0, .88)
    mask = masks[view]
    # The view's rows and columns, as indexes of the section's two axes.
    first, second = {"z": "xy", "y": "xz", "x": "yz"}[axis]
    swap = [(first, second).index(a) for a in AXES[view]]
    middle, size = (np.array([f(box["xyz".index(a)]) for a in AXES[view]]) for f in (np.mean, np.ptp))
    k = np.max(mask.shape)/size[np.argmax(mask.shape)]      # One scale, as in the part check.
    mask = np.pad(mask, 9)
    around = np.arange(n)*2*np.pi/n

    def overlap(shape):
        c, s = (np.sign(v)*abs(v)**shape[2] for v in (np.cos(around), np.sin(around+np.radians(shape[0]))))
        s = s+shape[1]*(1-s*s)
        rings = [np.column_stack([(a+b)/2+(b-a)/2*c, (d+e)/2+(e-d)/2*s]) for _, a, b, d, e in rows]
        image = Image.new("1", mask.shape[::-1])
        for pair in zip(rings, rings[1:]):
            points = ((np.vstack(pair)[:, swap]-middle)*k+np.array(mask.shape)/2)[:, ::-1]
            ImageDraw.Draw(image).polygon([tuple(p) for p in points[ConvexHull(points).vertices]], fill=1)
        built = np.asarray(image)
        return np.count_nonzero(built & mask)/np.count_nonzero(built | mask)

    # A plain ellipse wins unless another shape is clearly better.
    best = max(((skew, egg/10, power) for skew in (range(-70, 71, 10) if paired else (0,))
                for egg in range(-5, 6) for power in (.88, .5, .7, 1.1, 1.4)),
               key=lambda shape: overlap(shape)-.02*(shape[2] != .88))
    return overlap(best), best


def carve(masks, box, rows, n):
    """Points (x, y, z) around the slices of the solid that all three drawings allow, for upright convex parts."""
    top, (x0, x1), (y0, y1) = masks["top"], box[0], box[1]
    y, x = np.nonzero(top)
    x, y = x0+(x1-x0)*(x+.5)/top.shape[1], y0+(y1-y0)*(y+.5)/top.shape[0]
    around, points = np.arange(n)*2*np.pi/n, []
    for z, a, b, d, e in rows:
        inside = np.column_stack([x, y])[(x >= a) & (x <= b) & (y >= d) & (y <= e)]
        if len(inside) < 9 or np.ptp(inside, axis=0).min() == 0:
            continue
        hull = ConvexHull(inside)
        c, normal, offset = inside[hull.vertices].mean(0), hull.equations[:, :2], hull.equations[:, 2]
        u = np.column_stack([(b-a)*np.cos(around), (e-d)*np.sin(around)])
        toward = u @ normal.T
        reach = np.where(toward > 1e-9, -(normal @ c+offset)/np.maximum(toward, 1e-9), np.inf).min(1)
        points += [(*p, z) for p in c+u*reach[:, None]]
    return points


def touch(parts, views, plate, solid, root):
    """(x, z, y) where a plate meets the solid part in front of it. Front gives x and z, side and top give y."""
    if not {"front", "side", "top"} <= set(views):
        return []
    with Image.open(root/parts["image"]) as source:
        picture = np.asarray(source.convert("RGB"), int)
    near, far = (abs(picture-list(bytes.fromhex(parts["regions"][n]["color"][1:]))).max(-1) < 60 for n in (solid, plate))

    def edge(view, flip):
        """Where the solid gives way to the plate, per row, or per column when flipped."""
        left, top, right, bottom = views[view]["box"]
        x0, y0, scale = views[view]["anchor"]
        a, b = (m[top:bottom, left:right] for m in (near, far))
        a, b = (m.T[:, ::-1] if flip else m for m in (a, b))        # Columns run up from the nose end.
        found = []
        for i in np.flatnonzero(a.any(1)):
            j = np.flatnonzero(a[i])[-1]
            if j+4 < a.shape[1] and b[i, j+4]:
                found.append(((i+.5+left-x0)/scale, (bottom-top-j-.5+top-y0)/-scale) if flip
                             else ((y0-top-i-.5)/scale, (j+.5+left-x0)/scale))
        return np.array(sorted(found)).reshape(-1, 2)

    side, top = edge("side", False), edge("top", True)
    if not len(side) or not len(top):
        return []
    # Rows trace the sides of the solid and columns its flat top.
    front = [(x, z) for z, x in edge("front", False)[::4]] + [tuple(q) for q in edge("front", True)[::4]]
    return [(x, z, max(np.interp(z, *side.T), np.interp(x, *top.T) if abs(x) < top[:, 0].max() else -np.inf)) for x, z in front]


def plate(masks, box, index=None, rim=0, count=41, seat=()):
    """fan() hub, spokes and thickness for a thin curved part, and what is wrong if no plate fits the drawings.

    index is drawn(), with 0 on the plate and 1 on a rim of the given width. Their border shows how thick the rim is.
    seat is touch(), the drawn line where the plate meets the part in front of it.
    """
    mask, (x0, x1), (z0, z1) = masks["front"], box[0], box[2]
    height, width = mask.shape
    lowest = np.flatnonzero(mask[:, width//2-2:width//2+3].any(1))[0]
    hub = (0, z0+(z1-z0)*max(.12, .75*lowest/height))    # Below the seat, so spokes run from the seat to the edge.
    spokes = []
    for degrees in np.linspace(-85, 265, 141):
        r = np.linspace(0, 1.5*max(x1-x0, z1-z0), 900)
        x, z = hub[0]+r*np.cos(np.radians(degrees)), hub[1]+r*np.sin(np.radians(degrees))
        i, j = np.floor((z-z0)/(z1-z0)*height).astype(int), np.floor((x-x0)/(x1-x0)*width).astype(int)
        inside = (i >= 0) & (j >= 0) & (i < height) & (j < width)
        hit = np.zeros(len(r), bool)
        hit[inside] = mask[i[inside], j[inside]]
        if hit.any() and r[hit][-1] > r[hit][0]:
            spokes.append([degrees, r[hit][0], r[hit][-1]])
    spokes = {round(row[0], 1): row for row in spokes}
    spokes = np.array([np.mean([row, [a, *spokes[round(180-a, 1)][1:]]], axis=0)       # The same on both sides.
                       for a, row in spokes.items() if round(180-a, 1) in spokes])
    outer, last = spokes[:, 2], len(spokes)-1
    # Keep scallop tips and valleys, then split the widest gaps.
    keep = {0, last} | {i for i in range(2, last-1) if outer[i] in (outer[i-2:i+3].max(), outer[i-2:i+3].min())}
    while len(keep) < count:
        order = sorted(keep)
        gap, start = max((b-a, a) for a, b in zip(order, order[1:]))
        if gap < 2:
            break
        keep |= {start+gap//2, last-start-gap//2}
    kept = spokes[sorted(keep)]
    # Straight spokes: fit both end depths and the thickness to the side and top drawings, equal on both sides.
    turn, knots = abs(90-kept[:, 0]), np.linspace(0, abs(90-kept[:, 0]).max(), 15)
    fine, q = np.linspace(*kept[[0, -1], 0], 161), np.linspace(0, 1, 25)

    def share(at, points):
        return np.stack([np.interp(at, points, row) for row in np.eye(len(points))], axis=-1)

    seats = np.linspace(0, knots[-1], 7)
    m = len(seats)
    inner, outer = share(abs(90-fine), seats), share(abs(90-fine), knots)
    terms = np.concatenate([inner[:, None]*(1-q)[:, None], outer[:, None]*q[:, None]], axis=-1).reshape(-1, m+len(knots))
    near, far = (np.interp(fine, kept[:, 0], kept[:, k])[:, None] for k in (1, 2))
    r = near+(far-near)*q
    places = {"z": (hub[1]+r*np.sin(np.radians(fine))[:, None]).ravel(), "x": (r*np.cos(np.radians(fine))[:, None]).ravel()}
    inside = (r <= far-rim).ravel()
    lines, borders = [], []     # (view, plate terms crossed by the line, drawn front edge, drawn rear edge)
    for view, across in (("side", "z"), ("top", "x")):
        if view not in masks:
            continue
        low, high = box["xyz".index(across)]
        for k in range(48):
            hit = abs(places[across]-low-(high-low)*(k+.5)/48) <= (high-low)/96
            edge = span({view: masks[view]}, box, across, "y", (k+.5)/48)
            if edge and hit.sum() > 3:
                lines.append((view, terms[hit], *edge))
            edge = rim and span({view: masks[view] & (index[view] == 0)}, box, across, "y", (k+.5)/48)
            if edge and (hit & inside).sum() > 3:
                borders.append((view, terms[hit & inside], *edge))
    # Each drawn edge is the first (-1) or last (1) depth on its line, plus the thickness on the rear outline.
    goals = [(line[1], sign, line[column], thick)
             for group, ends in ((lines, ((-1, 2, 0), (1, 3, 1))), (borders, ((1, 3, 0),)))
             for line in group for sign, column, thick in ends]
    for x, z, y in seat:
        a, r = np.degrees(np.arctan2(z-hub[1], x-hub[0])), np.hypot(x-hub[0], z-hub[1])
        low, high = (np.interp(a, kept[:, 0], kept[:, k]) for k in (1, 2))
        part = np.clip((r-low)/(high-low), 0, 1)
        goals.append((np.r_[(1-part)*share(abs(90-a), seats), part*share(abs(90-a), knots)][None], 1, y, 0))
    n, floor = terms.shape[1], box[1][0]

    def reach(v, part, sign):       # Depth and row of the outermost point of a line.
        y = np.maximum(part @ v[:n], floor)
        k = int((sign*y).argmax())
        return y[k], part[k]*(y[k] > floor)

    def fit(ends, stiff):       # ends: outer depth at the middle and the sides, as a share of the box.
        smooth = np.concatenate([.3*np.diff(np.eye(n+1)[:m], axis=0), stiff*np.diff(np.eye(n+1)[m:n], 2, axis=0)])

        def error(v):
            return np.r_[[reach(v, part, sign)[0]+thick*v[n]-value for part, sign, value, thick in goals], smooth @ v]

        def slope(v):
            return np.vstack([[np.r_[reach(v, part, sign)[1], thick] for part, sign, _, thick in goals], smooth])

        size = np.ptp(box[1])
        v = least_squares(error, np.r_[[floor]*m, floor+size*np.interp(knots, knots[[0, -1]], ends), .15*size],
                          slope, loss="soft_l1", f_scale=.02, max_nfev=40,
                          bounds=(np.r_[[floor-.26*size]*m, [floor-size]*(n-m), .02],      # No view shows the inner end.
                                  np.r_[[floor+.15*size]*m, [box[1][1]]*(n-m), .2*size+.021])).x
        match = {}
        for view, part, front, rear in lines:
            both, every = match.get(view, (0, 0))
            low, high = reach(v, part, -1)[0], reach(v, part, 1)[0]+v[n]
            match[view] = both+max(0, min(high, rear)-max(low, front)), every+max(high, rear)-min(low, front)
        return {view: float(both/every) for view, (both, every) in match.items()}, v

    # The fit has many local optima, so start from several shapes and keep the one whose worse view matches best.
    match, v = max((fit(ends, stiff) for ends in ([.1, .6], [.3, .8], [.5, .3], [.6, .6]) for stiff in (.12, .3, .6)),
                   key=lambda found: min(found[0].values()))
    problem = None
    if min(match.values()) < .85:       # Below this no repair closes the gap. Above it the part check decides.
        problem = "no single shape found for " + " and ".join(f"{view} ({m:.2f})" for view, m in match.items())
    return hub, np.column_stack([kept, share(turn, seats) @ v[:m], share(turn, knots) @ v[m:n]]), float(v[n]), problem


def swatches(parts, views, root):
    """Median drawn color of each region, measured on the turnaround."""
    from regions import reference
    best = {}
    for view in AXES:
        index = reference(parts, views[view], root)[0]
        with Image.open(root / views[view]["image"]) as image:
            picture = np.asarray(image.convert("RGB").crop(views[view]["box"]))
        for i, name in enumerate(parts["regions"]):
            shown = index == i
            if shown.sum() > best.get(name, (0,))[0]:       # The largest patch is the least shaded one.
                best[name] = (shown.sum(), np.median(picture[shown], axis=0))
    return {name: color for name, (_, color) in best.items()}


def surfaces(row, regions):
    """Regions a part can show, as {region: (group or None, material)}. The first group's region comes first."""
    found = {}
    for label in row["match"]:
        for name, region in regions.items():
            if label in region["match"]:
                found.setdefault(name, (label, name))
    for label in row.get("materials", []):      # A material such as cream crosses several parts.
        found.update({name: (None, label) for name, region in regions.items() if label in region["match"]})
    return found


def drawn(row, shown, colors, masks, pictures):
    """Index into shown for every pixel of each drawing, filled past the outline."""
    def hue(rgb):       # Shares of red, green and blue, so highlights and shadows keep their color.
        rgb = np.asarray(rgb, float)
        return rgb/np.maximum(rgb.sum(-1, keepdims=True), 1)*600 + rgb*.1

    table = hue([colors[r] for r in shown])
    out = {}
    for view, picture in pictures.items():
        grain = max(5, round(.03*min(picture.shape[:2])))       # Evens out borders that studs and shading make ragged.
        index = np.linalg.norm(hue(picture)[:, :, None]-table, axis=-1).argmin(-1)
        index = np.argmax([uniform_filter((index == i).astype(float), grain) for i in range(len(shown))], axis=0)
        # Blended edge pixels look like another color, so read a little inside the outline.
        inside = binary_erosion(masks[view], iterations=max(2, round(.02*min(index.shape))))
        out[view] = index[tuple(distance_transform_edt(~inside, return_distances=False, return_indices=True))]
    return out


def seen(parts, views, shown, box, root, view, size=200):
    """Like drawn(), but from the front or back of the six-view color map, with -1 where another part hides the spot.
    The exploded drawings leave out the back, and their front may show the far end of a long part."""
    with Image.open(root/parts["image"]) as source:
        picture = np.asarray(source.convert("RGB"), int)
    x0, y0, scale = views[view]["anchor"]
    flip = -1 if view == "back" else 1          # From behind, the animal's left is on the left.
    x, z = (low+(high-low)*(np.arange(size)+.5)/size for low, high in (box[0], box[2]))
    rows, columns = (np.clip(np.round(v).astype(int), 0, n-1)
                     for v, n in zip((y0-z*scale, x0+flip*x*scale), picture.shape))
    sample = picture[rows][:, columns]
    out = np.full((size, size), -1)
    for i, name in enumerate(shown):
        out[abs(sample-list(bytes.fromhex(parts["regions"][name]["color"][1:]))).max(-1) < 60] = i
    if (out < 0).all():
        return out
    # Reach a little under the neighbors, since the built part never ends exactly where they start.
    away, near = distance_transform_edt(out < 0, return_indices=True)
    return np.where(away <= .08*size, out[tuple(near)], -1)


def look_up(index, count, box, points, normals):
    """Region per point. The right side mirrors the left, and faces hidden in every view borrow the side drawing."""
    points, normals = points.copy(), normals.copy()
    right = points[:, 0] < 0
    points[right, 0] *= -1
    normals[right, 0] *= -1
    votes = np.zeros((len(points), count))
    ahead, behind = np.maximum(-normals[:, 1], 0), np.maximum(normals[:, 1], 0)
    weight = {"front": ahead, "front map": 2*ahead, "back map": 2*behind}
    weight |= dict(side=abs(normals[:, 0])+.15, top=np.maximum(normals[:, 2], 0))
    for view, area in index.items():
        at = []
        for axis, size in zip(AXES.get(view, "zx"), area.shape):
            low, high = box["xyz".index(axis)]
            at.append(np.clip((points[:, "xyz".index(axis)]-low)/(high-low)*size-.5, 0, size-1))
        read = lambda values: map_coordinates(values.astype(float), at, order=1)
        shown = area >= 0       # -1 is hidden behind another part. Fade toward it, so no border breaks there.
        known = weight[view]**2*(1 if shown.all() else read(np.minimum(distance_transform_edt(shown)/(.06*area.shape[0]), 1)))
        # Distance to each border, not just inside or outside, so borders join smoothly where two drawings disagree.
        for region in range(count):
            inside = area == region
            if inside.any():
                depth = distance_transform_edt(inside)-distance_transform_edt(~inside) if not inside.all() else np.full(area.shape, area.shape[0])
                votes[:, region] += known*read(depth)/area.shape[0]
            else:
                votes[:, region] -= known
    return votes.argmax(1)


def outward(points, box):
    """Smooth directions for choosing between drawings, so a color border does not jump from face to face."""
    low, high = np.array(box, float).T
    points = points.copy()
    side = np.where(points[:, 0] < 0, -1, 1) if low[0] > 0 else 1        # Boxes of paired parts are the left one.
    points[:, 0] *= side
    smooth = (points-(low+high)/2)/((high-low)/2)**2
    smooth[:, 0] *= side
    return smooth/np.maximum(np.linalg.norm(smooth, axis=1, keepdims=True), 1e-9)


def dress(sheets, scale, boxes):
    """Give each drafted face the region drawn at its place, and return a paint hook with the exact drawn borders.

    Runs after all geometry. Remove a part from boxes to color it by hand.
    """
    from shapes import g
    root = Path(sheets)
    spec, parts, views = (read(root, n) for n in ("exploded.json", "parts.json", "fit.json"))
    colors = swatches(parts, views, root)
    corners = (np.asarray(g["verts"])/scale)[np.asarray(g["faces"])]
    names, jobs = np.asarray(g["groups"]), []
    for part, box in boxes.items():
        row = spec["parts"][part]
        # Only materials cross a surface. Other groups, such as nails, are solids of their own.
        shown = {r: v[1] for r, v in surfaces(row, parts["regions"]).items() if r in colors
                 and (v[0] is None or v[0] == row["match"][0])}
        if len(shown) < 2:
            continue
        main = [row["match"][0]+side for side in ("", ".L", ".R")]
        index = drawn(row, shown, colors, *upright(spec, part, root))
        for view in ("front", "back"):
            if "anchor" in views.get(view, {}):
                index[view+" map"] = seen(parts, views, shown, box, root, view)
        own = np.flatnonzero(np.isin(names, main))
        materials = list(shown.values())
        middle = corners[own].mean(1)
        for n, i in zip(own, look_up(index, len(shown), box, middle, outward(middle, box))):
            g["mats"][n] = materials[i]
        jobs.append((main, materials, index, box))

    def paint(ctx):
        palette = {m: np.array(list(bytes.fromhex(c[0])), float) for m, c in ctx["recipe"]["PALETTE"].items()}
        for main, materials, index, box in jobs:
            for old in materials:
                own = np.flatnonzero(ctx["tag"](*main) & ctx["mat"](old))
                if len(own):
                    P = ctx["P"][own].astype(float)
                    want = look_up(index, len(materials), box, P, outward(P, box))
                    ctx["rgb"][own] *= np.array([palette[m]/np.maximum(palette[old], 1) for m in materials])[want]

    return paint


def beads(index, wanted, box, view="front"):
    """(across, z, radius) of small solids such as nails, from their area in the front or side drawing."""
    pieces, count = label(index[view] == wanted)
    (x0, x1), (z0, z1) = box["xyz".index(AXES[view][1])], box[2]
    height, width = index[view].shape
    out = []
    for i in range(1, count+1):
        rows, columns = np.nonzero(pieces == i)
        if len(rows) < .004*height*width:
            continue
        heights = np.bincount(columns)
        tall, wide = np.percentile(heights[heights > 0], 75), np.ptp(columns)+1
        n = max(1, round(wide/tall))        # Touching nails form one wide patch.
        for k in range(n):
            out.append((x0+(x1-x0)*(columns.min()+(k+.5)*wide/n)/width, z0+(z1-z0)*(rows.min()+tall/2)/height,
                        max(tall*(z1-z0)/height, wide/n*(x1-x0)/width)/2))
    return out


def under(parts, views, region, box, root):
    """(x, y) of small solids such as nails from the bottom view, which shows them all. Outermost first."""
    spec = views.get("bottom", {})
    if "anchor" not in spec:
        return []
    (left, top, right, bottom), (x0, y0, scale) = spec["box"], spec["anchor"]
    with Image.open(root/parts["image"]) as source:
        picture = np.asarray(source.convert("RGB").crop(spec["box"]), int)
    pieces, count = label(abs(picture-list(bytes.fromhex(parts["regions"][region]["color"][1:]))).max(-1) < 60)
    spots = []
    for i in range(1, count+1):
        rows, columns = np.nonzero(pieces == i)
        x, y = (x0-left-columns.mean()-.5)/scale, (rows.mean()+.5+top-y0)/-scale       # The animal's left is on the left.
        if len(rows) > .0003*scale**2 and all(low-.03 < v < high+.03 for v, (low, high) in zip((x, y), box)):
            spots.append((x, y))
    return sorted(spots, reverse=True)


def listing(rows):
    text = [", ".join(f"{v:.3f}".rstrip("0").rstrip(".") for v in row) for row in rows]
    return "[" + ",\n    ".join(f"({row})" for row in text) + "]"


def write(sheets, name, studs=None):
    """Return editable recipe text, the drawing problems found and model units per reference height."""
    root = Path(sheets).resolve(strict=True)
    spec, parts, views = (read(root, n) for n in ("exploded.json", "parts.json", "fit.json"))
    for view in AXES:
        if "anchor" not in views.get(view, {}):
            raise ValueError(f"fit.json needs an anchor [originX, originY, pixels per height] for the {view} view")
    boxes, misfits = measure(spec, parts, views, root)
    misfits += crown(parts, views, root)
    corners = np.array(list(boxes.values()))
    scale = round(10/float((corners[:, :, 1].max(0)-corners[:, :, 0].min(0)).max()), 2)
    center = {n: np.mean(box, axis=1) for n, box in boxes.items()}
    group = {n: row["match"][0] for n, row in spec["parts"].items()}
    first = next(iter(boxes))
    head = next((n for n in boxes if "head" in n.lower()), first)
    colors, palette = swatches(parts, views, root), {}
    for row in spec["parts"].values():
        if not EYES & set(row["match"]):
            for region, (_, material) in surfaces(row, parts["regions"]).items():
                if region in colors:
                    palette.setdefault(material, "%02X%02X%02X" % tuple(int(c) for c in colors[region]))

    def parent(part):
        if part == first:
            return "Root"
        away = {n: np.linalg.norm(np.maximum(0, np.abs(center[part]-center[n])-np.ptp(boxes[n], axis=1)/2))
                for n in (first, head)}
        return group[first] if part == head or away[first] < away[head] else group[head]

    body, tubes = [], {}
    for part, row in spec["parts"].items():
        box, main, c = np.array(boxes[part]), group[part], center[part]
        size = np.ptp(box, axis=1)
        if EYES & set(row["match"]):
            yaw, deep = np.arctan2(size[1], size[0]), .11*size[2]     # eye() is .22 of half its height deep.
            wide = np.mean([(size[0]-deep*np.sin(yaw))/np.cos(yaw), (size[1]-deep*np.cos(yaw))/np.sin(yaw)])
            body += ["", f"# {part}. Adjust look to turn the gaze.", 'for side in "LR":',
                     f"    eye(side, ({c[0]:.3f}, {c[1]:.3f}, {c[2]:.3f}), {np.degrees(yaw):.0f}, "
                     f'{wide:.3f}, {size[2]:.3f}, "{parent(part)}", scale=S, seat="{group[head]}")']
            continue
        found = surfaces(row, parts["regions"])
        if not found:
            raise ValueError(f"No region in parts.json covers {main}")
        material = next(iter(found.values()))[1]
        masks, pictures = upright(spec, part, root)
        extra = {r: v for r, v in found.items() if v[0] not in (None, main) and r in colors}
        shown = [next(iter(found)), *extra]
        index = drawn(row, shown, colors, masks, pictures) if extra else {}
        body += ["", f"# {part}"]
        thin = row.get("shape") == "plate"
        if thin:
            edge, rim = "", 0
            if extra:
                region, (other, _) = next(iter(extra.items()))
                border = distance_transform_edt(np.pad(masks["front"], 1))[1:-1, 1:-1][(index["front"] == 1) & masks["front"]]
                rim = 2*np.median(border)*size[0]/masks["front"].shape[1]
                edge = f', rim={rim:.3f}, border=("{other}", "{region}")'
            solid = next(iter(surfaces(spec["parts"][head], parts["regions"])))
            hub, spokes, thick, problem = plate(masks, box, index, rim, seat=touch(parts, views, shown[0], solid, root))
            if problem:
                misfits.append(f"{part}: {problem}")
            body.append(f"spokes = {listing(spokes)}")
            if not row.get("plain"):
                tubes[main] = '"xz"'
        else:
            axis, rows = loft(masks, box, 13 if part == first else 11 if part == head else 9, row.get("paired"))
            n = 16 if part in (first, head) else 12
            fills, (skew, egg, power) = lean(masks, box, axis, rows, n, row.get("paired"))
            carved = carve(masks, box, rows, 10) if axis == "z" and fills < MATCH else None
            if carved:
                body[-1] = f"points = {listing(carved)}"
            for region in extra if row.get("paired") and axis == "z" else ():
                # The outline includes the nails, so the foot behind them is narrower.
                for x, z, r in beads(index, shown.index(region), box)[:1]:
                    rows = [(t, a, b, d+r, e) if t < z+.7*r else (t, a, b, d, e) for t, a, b, d, e in rows]
            body.append(f"rows = {listing(rows)}")
        for side in (".L", ".R") if row.get("paired") else ("",):
            flip = -1 if side == ".R" else 1
            x, y, z = c*[flip, 1, 1]
            body.append(f'bone("{main}{side}", vec([{x:.3f}, {y:.3f}, {z:.3f}])*S, vec([{x:.3f}, {y:.3f}, {z+.08:.3f}])*S, '
                        f'"{parent(part)}")')
            if thin:
                body.append(f'fan("{main}", ({hub[0]:.3f}, {hub[1]:.3f}), spokes, "{material}", "{main}", '
                            f"scale=S, thick={thick:.3f}, nearest={box[1][0]:.3f}{edge})")
                continue
            if carved:
                body.append(f'hull("{main}{side}", {"points" if flip > 0 else "[(-x, y, z) for x, y, z in points]"}, '
                            f'"{material}", "{main}{side}", scale=S)')
            used = "rows" if flip > 0 else ("[(-x, *q) for x, *q in reversed(rows)]" if axis == "x"
                                            else "[(t, -b, -a, *q) for t, a, b, *q in rows]")
            slant = f", skew={skew if axis == 'x' else flip*skew}" if skew else ""
            slant += f", egg={egg}" if egg else ""
            slant += f", power={power}" if power != .88 else ""
            if not carved:
                body.append(f'sections("{main}{side}", {used}, "{material}", "{main}{side}", scale=S, '
                            f'n={n}, axis="{axis}"{slant})')
            for region, (other, _) in extra.items():
                # Outer nails sit further back. The side drawing shows how far, and hidden ones follow the surface.
                depths = sorted((y for y, _, _ in beads(index, shown.index(region), box, "side")), reverse=True)
                fronts = sorted(beads(index, shown.index(region), box), reverse=True)
                spots = under(parts, views, region, box, root)
                if len(spots) == len(fronts):
                    fronts = [(min(x, box[0][1]-r), z, r) for (x, _), (_, z, r) in zip(spots, fronts)]
                    lowest = [max(y, box[1][0]+r) for (_, y), (_, _, r) in zip(spots, fronts)]
                    lowest[0] = (lowest[0]+depths[0])/2 if depths else lowest[0]      # Side shows the outer one best.
                    depths = lowest
                for i, (x, z, r) in enumerate(fronts):
                    x *= flip
                    if i < len(depths):
                        body.append(f'oval("{other}{side}", outside("{main}{side}", ({flip*c[0]:.3f}, {c[1]:.3f}, {z:.3f}), '
                                    f'({x:.3f}, {depths[i]:.3f}, {z:.3f}), {.35*r:.3f}, S)*S, {r:.3f}*S, "{region}", '
                                    f'"{main}{side}", n=8)')
                        continue
                    body.append(f'oval("{other}{side}", surface("{main}{side}", ({x:.3f}, {c[1]:.3f}, {z:.3f}), (0, -1, 0), S)*S+vec([0, {.4*r:.3f}*S, 0]), '
                                f'{r:.3f}*S, "{region}", "{main}{side}", n=8)')
            ends = []
            for t, a, b, d, e in (rows[0], rows[-1]):
                u, v = (a+b)/2, (d+e)/2
                point = {"z": (u, v, t), "y": (u, t, v), "x": (t, u, v)}[axis]
                ends.append(f"({flip*point[0]:.3f}*S, {point[1]:.3f}*S, {point[2]:.3f}*S)")
            if not row.get("plain"):
                tubes[main+side] = f"({ends[0]}, {ends[1]}, None)"
    c, width = center[head], 2*np.ptp(boxes[head][0])
    lines = [f'"""{name}. First draft measured from the exploded diagram. Rows are in H (floor to crown = 1), scaled by S."""',
             "from creature import eye, fan, hull, outside, sections, stamps, surface", "from draft import dress", "from shapes import bone, oval, vec", "",
             f'NAME = "{name}"', f"S = {scale}", f"SHEETS = {str(root)!r}",
             "# Whole parts as (x, y, z) extents, hidden ends included.", "BOXES = {"]
    lines += [f"    {part!r}: {box}," for part, box in boxes.items()]
    lines += ["}", "PALETTE = {"] + [f'    "{m}": ("{color}", 0, .78),' for m, color in palette.items()]
    lines += ['    "lash": ("21140F", 0, .5), "sclera": ("F4EBDD", 0, .3), "iris": ("8A4A16", 0, .28),',
              '    "pupil": ("0C0602", 0, .2), "glint": ("FFFFFF", 0, .2),', "}", 'EMISSION = {"glint": "C8C8C8"}', "GRAIN, CAST, CONTACT = 0, .05, .15     # Clean flat tones, like the drawings.",
              f"REVIEW_FOCUS = ({c[0]:.3f}*S, {c[1]:.3f}*S, {c[2]:.3f}*S, {width:.3f}*S)",
              'bone("Root", (0, 0, 0), (0, 0, .08*S))', *body, "",
              "paint = dress(SHEETS, S, BOXES)   # colors and their borders, read from the drawings"]
    if studs:
        lines += ["", "# Baked studs. Remove a group to keep it clean.", "stud_relief = stamps({"]
        lines += [f'    "{main}": {value},' for main, value in tubes.items()]
        lines.append(f"}}, pitch={studs}*S, contrast=.22, lift=.14)")
    return "\n".join(lines)+"\n", misfits, scale


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheets", type=Path, help="Folder with exploded.json, parts.json, fit.json and their images")
    parser.add_argument("--name", required=True)
    parser.add_argument("--out", required=True, type=Path, help="New recipe file")
    parser.add_argument("--studs", type=float, help="Stud pitch in reference heights, only when the art has studs")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new recipe file")
    text, misfits, scale = write(args.sheets, args.name, args.studs)
    args.out.write_text(text, encoding="utf-8")
    print(json.dumps(dict(recipe=str(args.out), scale=scale, drawing_problems=misfits), separators=(",", ":")))


if __name__ == "__main__":
    main()
