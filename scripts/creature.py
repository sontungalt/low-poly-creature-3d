"""Optional recipe helpers for measured profiles, mirrored limbs and baked square stamps."""

from math import tau

import numpy as np
from scipy.spatial import ConvexHull

from shapes import align, bone, form, g, mesh, skin, unit, vec


def sections(label, rows, material, driver=None, *, scale=1, n=12, power=.88, axis="z", skew=0, egg=0):
    """Loft one mass from increasing (z, minX, maxX, frontY, rearY) rows in H units.

    axis="y" takes (y, minX, maxX, minZ, maxZ) rows for long bodies, axis="x" takes (x, minY, maxY, minZ, maxZ).
    skew in degrees slants every section diagonally, as in a horn that leans both out and forward.
    egg from -.5 to .5 moves the widest point along the section's second axis (+ is back, or up for axis="y").
    """
    p = np.asarray(rows, dtype=float)
    if (p.ndim != 2 or p.shape[1] != 5 or len(p) < 2 or not np.isfinite(p).all()
            or not np.isfinite([scale, power]).all() or min(scale, power) <= 0
            or not isinstance(n, int) or n < 4 or n % 4):
        raise ValueError("Use two or more finite zXXYY rows, positive scale and power, and n divisible by 4")
    z, left, right, front, rear = (p * scale).T
    if np.any(np.diff(z) <= 0) or np.any(right <= left) or np.any(rear <= front):
        raise ValueError("Use ascending heights and positive cross sections")
    if abs(egg) > .5:
        raise ValueError("Use egg from -.5 to .5")
    flip = -1 if axis == "y" else 1     # Keep the turned loft right handed.
    rings = zip(z, (right-left)/2, (rear-front)/2, (left+right)/2, flip*(rear+front)/2)
    turn = {"z": np.eye(3), "y": np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]]),
            "x": np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]])}[axis]
    form(label, (0, 0, 0), rings, material, driver, n, power, R=turn, skew=np.radians(flip*skew), egg=flip*egg)


def fan(label, hub, spokes, material, driver=None, *, scale=1, thick=.05, rim=.06, nearest=-np.inf, border=None):
    """Plate of straight spokes, such as a frill, crest or sail.

    hub is (x, z). spokes are ordered (degrees, inner radius, outer radius, inner y, outer y) as seen from the front,
    0 toward the animal's left and 90 up. y is the front surface and thick the depth behind it.
    nearest trims the plate flat at that y, for a hidden inner end that would poke out forward.
    rim is the border width and border its (group, material), edge and back included.
    """
    spokes = np.asarray(spokes, float)
    if len(spokes) < 4 or spokes.shape[1:] != (5,) or np.any(spokes[:, 2] <= spokes[:, 1]) or min(thick, rim, scale) <= 0:
        raise ValueError("Use four or more spokes of five values, a positive thickness and a positive rim")
    loops = []
    for degrees, r0, r1, y0, y1 in spokes:
        a, inner = np.radians(degrees), max(r0+.3*(r1-r0), r1-rim)
        bend = r0+(nearest-y0)/(y1-y0)*(r1-r0) if y0 < nearest < y1 else r0
        steps = [r0, bend if r0 < bend < inner else r0+.5*(inner-r0), inner, r1]
        front = [vec([hub[0]+r*np.cos(a), max(nearest, y0+(y1-y0)*(r-r0)/(r1-r0)), hub[1]+r*np.sin(a)])*scale for r in steps]
        loops.append(front + [p+vec([0, thick*scale, 0]) for p in reversed(front)])
    before = len(g["faces"])
    skin(label, loops, material, driver)
    if border:
        # Each strip between two spokes has eight quads. 2 to 4 are the outer rim and 7 is the seat edge.
        sides = 2*len(loops[0])*(len(loops)-1)
        for n in range(before, len(g["faces"])):
            if n-before >= sides or (n-before)//2 % len(loops[0]) in (2, 3, 4, 7):
                g["groups"][n], g["mats"][n] = border


def hull(label, points, material, driver=None, *, scale=1):
    """Smallest convex solid around points, for horns, claws and teeth that lean in two directions."""
    points = np.asarray(points, float)*scale
    solid = ConvexHull(points)
    used, faces = np.unique(solid.simplices, return_inverse=True)
    faces, points = faces.reshape(-1, 3), points[used]
    a, b, c = points[faces].transpose(1, 0, 2)
    inward = np.einsum("ij,ij->i", np.cross(b-a, c-a), solid.equations[:, :3]) < 0
    faces[inward] = faces[inward, ::-1]
    mesh(label, points, faces, material, driver)


def surface(group, start, direction, scale=1):
    """Outermost point of a group on the line from start along direction, all in H units."""
    start, d = vec(start), unit(direction)
    tri = np.asarray(g["verts"])[np.asarray(g["faces"])[[k == group for k in g["groups"]]]]/scale
    p, e1, e2 = tri[:, 0], tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]
    h = np.cross(d, e2)
    size = np.einsum("ij,ij->i", e1, h)
    size = np.where(abs(size) < 1e-12, np.nan, size)
    q = np.cross(start-p, e1)
    u, w = np.einsum("ij,ij->i", start-p, h)/size, q @ d/size
    along = (np.einsum("ij,ij->i", e2, q)/size)[(u >= 0) & (w >= 0) & (u+w <= 1)]
    if not len(along):
        raise ValueError(f"The line misses {group}")
    return start+d*along.max()


def outside(group, center, point, sink=0, scale=1):
    """The point, moved away from center until at most sink deep in the group. For nails and spikes, in H units."""
    center, point = vec(center), vec(point)
    hit = surface(group, center, point-center, scale)-unit(point-center)*sink
    return hit if np.linalg.norm(hit-center) > np.linalg.norm(point-center) else point


def eye(side, center, yaw, width, height, driver=None, *, scale=1, look=(-.55, .08), seat=None):
    """Layered eye for side "L" or "R": dark rim, white, iris, pupil and glint, stacked so every layer shows.

    center is the left eye. yaw turns it from straight ahead (0) toward the animal's side (90 degrees).
    seat names the group, usually the head, that gets a flat socket behind the eye, so the eye stays where it was drawn.
    Materials are lash, sclera, iris, pupil and glint. look shifts iris and pupil toward the nose and up.
    """
    s = {"L": 1, "R": -1}[side]
    a = np.radians(yaw)
    out, up, face = vec([np.cos(a), np.sin(a), 0]), vec([0, 0, 1]), vec([np.sin(a), -np.cos(a), 0])
    mirror = np.diag([s, 1, 1])
    R = mirror @ np.column_stack([out, up, face])
    r = max(width, height)/2
    center, look = vec(center), np.asarray(look, float)
    if seat:
        faces = np.array([f for f, k in zip(g["faces"], g["groups"]) if k == seat])
        own, corner = np.unique(faces, return_inverse=True)
        corner = corner.reshape(faces.shape)
        d = np.asarray(g["verts"])[own]/scale @ mirror-center
        spread = np.array([(i, j, 8-i-j) for i in range(9) for j in range(9-i)])/8     # Points across each face.
        for _ in range(60):     # Press in every face that would cover the eye, not only its corners.
            points = np.einsum("pc,fcx->fpx", spread, d[corner])
            reach = np.hypot(points @ out/width, points @ up/height)*2
            depth = points @ face
            extra = np.where((reach < 1.15) & (depth > -r), depth+.1*r, 0).max(1)
            if extra.max() < .005*r:
                break
            push = np.zeros(len(own))
            np.maximum.at(push, corner, np.repeat(np.maximum(extra, 0)[:, None], 3, axis=1))
            d -= push[:, None]*face
        for v, point in zip(own, (center+d) @ mirror*scale):
            g["verts"][v] = point.tolist()
    for name, material, size, shift, low, high in (
            ("Rim eye", "lash", (1, 1), (0, 0), -.15, .07), ("Eye", "sclera", (.87, .88), (0, 0), -.13, .11),
            ("Iris", "iris", (.76, .87), look*.33, -.12, .15), ("Pupil", "pupil", (.62, .56), look*.53+[0, .02], -.10, .19),
            ("Glint", "glint", (.20, .20), look*[.42, 1]+[0, .19], .05, .23)):
        x, z = shift
        c = mirror @ (center + out*x*width/2*1.2 + up*z*height/2*1.2)
        rows = [(d*r*scale, k*size[0]*width/2*scale, k*size[1]*height/2*scale) for d, k in ((low, .96), (high-.03, 1), (high, .8))]
        form(f"{name}.{side}", c*scale, rows, material, driver, n=16, pow=1, R=R, sm=True)


# Each entry names the segments between successive measured joint centers.
_ARM = ("upper", "fore")
_LEG = ("thigh", "shin")
_FOUR = {"fore": ("upper", "fore", "pastern"), "hind": ("thigh", "shin", "hock")}
PLANS = {
    "biped": {"arm": _ARM, "leg": _LEG},
    "amphibian": {"arm": _ARM, "hind": ("thigh", "shin", "tarsus")},
    "quadruped": _FOUR,
    "dragon": {**_FOUR, "wing": ("upper", "fore", "spar")},
}


def limbs(kind, chains, material, *, scale=1, parents=None, n=10):
    """Build selected pairs from left-side (x,y,z,radius) rows. Return stamp axes.

    A key like 'arm.R' replaces the mirrored rows with actual right-side rows.
    Pass a parent bone per chain for rigid articulation. Add hands, paws, wing
    membranes and other species-specific shapes separately.
    """
    plan = PLANS[kind]
    keys = [key for key in chains if key in plan]
    if not keys or set(chains) - set(keys) - {key + ".R" for key in keys}:
        raise ValueError(f"Choose chains from {list(plan)} with optional .R overrides")
    if parents is not None and set(keys) != set(parents):
        raise ValueError("Supply one parent per chain, or omit parents for a static mesh")
    if not np.isfinite(scale) or scale <= 0 or n < 3:
        raise ValueError("Use a positive scale and at least three sides")
    axes = {}
    for key in keys:
        for side in (".L", ".R"):
            rows = np.array(chains.get(key + side, chains[key]), dtype=float) * scale
            if (rows.shape != (len(plan[key]) + 1, 4) or not np.isfinite(rows).all()
                    or np.any(rows[:, 3] <= 0)):
                raise ValueError(f"{key}{side} needs {len(plan[key])+1} finite xyzr rows with positive radii")
            if side == ".R" and key + side not in chains:
                rows[:, 0] *= -1
            driver = parents[key] if parents is not None else None
            for part, start, end in zip(plan[key], rows, rows[1:]):
                label = f"{key}.{part}{side}"
                a, b = start[:3], end[:3]
                r, s = start[3], end[3]
                length = np.linalg.norm(b - a)
                basis = align(b - a)
                if parents is not None:
                    bone(label, a, b, driver)
                    driver = label
                # Recess the beveled ends into neighboring shells at the pivot.
                lo, hi = min(0.23*r, 0.15*length), min(0.23*s, 0.15*length)
                profile = [(-lo, .8*r, .8*r), (0, r, r),
                           (length, s, s), (length+hi, .8*s, .8*s)]
                form(label, a, profile, material, driver, n=n, R=basis)
                axes[label] = (a, b, (r+s)/2)
    return axes


def unroll(local, pitch):
    """Stud coordinates around and along a round part whose axis is local z, measured on the part itself.

    Each row gets its own stud count, so studs stay square where the part narrows or closes. One column follows each
    middle line.
    """
    angle, r, v = np.arctan2(local[:, 0], -local[:, 1]), np.hypot(local[:, 0], local[:, 1]), local[:, 2]
    low, high = v.min(), v.max()
    # A flat end may lean a little, so it is whatever lies well inside the widest ring near that end.
    ends = [zone & (r < .93*r[zone].max()) for zone in (v < low+.06*(high-low), v > high-.06*(high-low))]
    side = ~(ends[0] | ends[1])
    if not side.any():
        side = np.ones(len(v), bool)

    def mean(slot, count, chosen):      # Mean radius per slot, with empty slots left out.
        hits = np.bincount(slot[chosen], minlength=count)
        return np.flatnonzero(hits), np.bincount(slot[chosen], r[chosen], count)[hits > 0]/hits[hits > 0]

    steps = 48
    at, radius = mean(np.clip(((v-low)/max(high-low, 1e-9)*steps).astype(int), 0, steps-1), steps, side)
    at = low+(high-low)*(at+.5)/steps
    along = np.interp(v, at, np.r_[0, np.cumsum(np.hypot(np.diff(at), np.diff(radius)))])
    along = np.where(ends[0], np.minimum(r-radius[0], 0), np.where(ends[1], along+np.maximum(radius[-1]-r, 0), along))
    around, corners = np.zeros(len(v)), np.linspace(-np.pi, np.pi, 37)
    row = np.round(along/pitch).astype(int)
    for k in np.unique(row):
        own = np.flatnonzero(row == k)
        slot, reach = mean(np.clip(((angle+np.pi)/tau*36).astype(int), 0, 35), 36, own)
        reach = np.interp(corners, corners[slot]+np.pi/36, reach, period=tau)
        length = np.r_[0, np.cumsum(np.hypot((reach[1:]+reach[:-1])/2*tau/36, np.diff(reach)))]
        count = 2*round(length[-1]/pitch/2)
        step = length[-1]/max(count, 1)
        u = np.interp(angle[own], corners, length)/step
        nearest = np.round(u)
        around[own] = (nearest+np.clip((u-nearest)*step/pitch, -.5, .5))*pitch if count else pitch/2
    return around, along


def stamps(surfaces, pitch, *, fill=.48, contrast=.14, lift=0, inset=False):
    """Return a stud_relief callback for named planes or (start, end, radius) tubes.

    A radius of None follows the real shape of the part. lift brightens the top of each stud.
    """
    from bake import square_studs

    options = dict(fill=fill, contrast=contrast, lift=lift, inset=inset)
    square_studs(0, 0, pitch, **options)  # Validate before an expensive bake.
    if not surfaces:
        raise ValueError("Specify the skin groups that should receive studs")
    frames = {}
    for label, spec in surfaces.items():
        if isinstance(spec, str):
            if spec not in ("xy", "xz", "yz"):
                raise ValueError(f"Unknown plane for {label}")
            frames[label] = tuple("xyz".index(axis) for axis in spec)
        else:
            a, b, radius = spec
            a, b = np.asarray(a, float), np.asarray(b, float)
            if (a.shape != (3,) or b.shape != (3,) or not np.isfinite([a, b]).all()
                    or radius is not None and not (np.isfinite(radius) and radius > 0)):
                raise ValueError(f"Invalid axis or radius for {label}")
            d = unit(b-a)
            # Whole repeats meet at the seam. Keep the light edge up on descending limbs.
            basis = align(-d if d[2] < 0 else d)
            frames[label] = (a, basis, radius and pitch * max(3, round(tau * radius / pitch)) / tau)

    def stud_relief(x, y, z, tag):
        out = np.zeros_like(x, dtype="f")
        for label, frame in frames.items():
            mask = tag(label)
            if not np.any(mask):
                continue
            if len(frame) == 2:
                u, v = ((x, y, z)[i][mask] for i in frame)
            else:
                a, basis, factor = frame
                local = (np.column_stack((x[mask], y[mask], z[mask])) - a) @ basis
                u, v = ((np.arctan2(local[:, 0], -local[:, 1]) * factor, local[:, 2]) if factor
                        else unroll(local, pitch))
            out[mask] = square_studs(u, v, pitch, **options)
        return out

    return stud_relief
