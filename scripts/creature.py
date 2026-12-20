"""Optional recipe helpers for measured, mirrored limbs and baked square stamps."""

from math import tau

import numpy as np

from shapes import align, bone, form, unit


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


def stamps(surfaces, pitch, *, fill=.48, contrast=.14, inset=False):
    """Return a stud_relief callback for named planes or (start, end, radius) tubes."""
    from bake import square_studs

    options = dict(fill=fill, contrast=contrast, inset=inset)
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
                    or not np.isfinite(radius) or radius <= 0):
                raise ValueError(f"Invalid axis or radius for {label}")
            d = unit(b-a)
            # Whole repeats meet at the seam. Keep the light edge up on descending limbs.
            basis = align(-d if d[2] < 0 else d)
            repeats = max(3, round(tau * radius / pitch))
            frames[label] = (a, basis, pitch * repeats / tau)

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
                u = np.arctan2(local[:, 0], -local[:, 1]) * factor
                v = local[:, 2]
            out[mask] = square_studs(u, v, pitch, **options)
        return out

    return stud_relief
