"""Profile-based mesh builders. One recipe per fresh build.py process.
Coordinates are right handed, Z up, front along -Y. Geometry is stored in g.
"""

import numpy as np
from math import sin, cos, pi, radians

__all__ = (
    "vec unit rot align I X Y Z bone points mesh skin form axis oval bolt box barrel plate ring bar".split()
)


def vec(v):
    return np.array(v, dtype=float)


def unit(v):
    if np.linalg.norm(v) < 1e-10:
        raise ValueError("An axis needs two distinct points")
    return vec(v) / np.linalg.norm(v)


I = np.eye(3)
X, Y, Z = I


def rot(axis, deg):
    x, y, z = unit(axis)
    c = cos(radians(deg))
    s = sin(radians(deg))
    t = 1 - c
    return np.array(
        [
            [t * x * x + c, t * x * y - z * s, t * x * z + y * s],
            [t * y * x + z * s, t * y * y + c, t * y * z - x * s],
            [t * z * x - y * s, t * z * y + x * s, t * z * z + c],
        ]
    )


def align(d):
    z = unit(d)
    x = unit(np.cross(Y if abs(z @ Y) < 0.9 else Z, z))
    y = np.cross(z, x)
    return np.column_stack([x, y, z])


g = dict(verts=[], faces=[], groups=[], issmooth=[], mats=[], bind=[], components=[], bones={})


def bone(n, h, t, p=None):
    if n in g["bones"] or not n or len(n.encode()) > 60:
        raise ValueError(f"Invalid or duplicate bone {n!r}")
    if p is not None and p not in g["bones"]:
        raise ValueError(f"Define parent {p} before {n}")
    if np.linalg.norm(vec(t) - vec(h)) < 0.0001:
        raise ValueError(f"Short bone {n}")
    g["bones"][n] = [list(vec(h)), list(vec(t)), p]


def points(n):
    return [vec(q) for q in g["bones"][n][:2]]


def mesh(k, V, F, m, b, sm=False):
    V = vec(V)
    F = np.array(F, dtype=int)
    if F.ndim != 2 or F.shape[1] != 3 or F.min() < 0 or F.max() >= len(V) or not np.isfinite(V).all():
        raise ValueError(f"Invalid shell {k}")
    if b is not None and b not in g["bones"]:
        raise ValueError(f"Define bone {b} before component {k}")

    A, B, C = V[F].transpose(1, 0, 2)
    if np.einsum("ij,ij->", A, np.cross(B, C)) < 0:
        F = F[:, ::-1]
    if np.linalg.norm(np.cross(B - A, C - A), axis=1).min() <= 1e-10:
        raise ValueError(f"Degenerate face on {k}. Use a small nonzero end radius and distinct rings.")
    j = len(g["verts"])
    f = len(g["faces"])
    g["verts"] += V.tolist()
    g["faces"] += (F + j).tolist()
    g["bind"] += [b] * len(V)
    g["components"].append((k, j, len(V), f, len(F)))
    g["groups"] += [k] * len(F)
    g["issmooth"] += [sm] * len(F)
    g["mats"] += [m] * len(F)


def skin(k, rings, m, b, sm=False, closed=False):
    n = len(rings[0])
    nrow = len(rings)
    if n < 3 or nrow < 2 or any(len(row) != n for row in rings):
        raise ValueError(f"Mismatched rings in {k}")
    V = [p for row in rings for p in row]
    F = []
    for j in range(nrow if closed else nrow - 1):
        for i in range(n):
            a = j * n + i
            q = j * n + (i + 1) % n
            u = (a + n) % len(V)
            v = (q + n) % len(V)
            F.extend([[a, q, u], [u, q, v]])
    if not closed:
        for j, sg in [(0, -1), (nrow - 1, 1)]:
            # fan from a new cap midpoint
            c = len(V)
            V.append(np.mean(rings[j], axis=0))
            for i in range(n):
                a = j * n + i
                q = j * n + (i + 1) % n
                F.append([c, a, q] if sg == 1 else [c, q, a])
    mesh(k, V, F, m, b, sm)


def form(k, c, P, m, b, n=12, pow=1, R=I, sm=False, closed=False, offset=0, skew=0, egg=0):
    # skew (radians) slants a section diagonally, egg moves its widest point back. Both keep its width and depth.
    def pw(x):
        return np.sign(x) * abs(x) ** pow

    rings = []
    for row in P:
        h, u, v, *rest = row
        dx, dy = (rest + [0, 0])[:2]
        pts = []
        for i in range(n):
            a = (i + offset) * 2 * pi / n - pi / 2
            s = pw(sin(a + skew))
            pts.append(vec(c) + R @ vec([dx + u * pw(cos(a)), dy + v * (s + egg * (1 - s * s)), h]))
        rings.append(pts)
    skin(k, rings, m, b, sm, closed)


def axis(k, c, p, m, b, n=12, d=Z, sm=False, closed=False):
    form(k, c, [(z, r, r) for z, r in p], m, b, n, R=align(d), sm=sm, closed=closed)


def oval(k, c, r, m, b, n=10, lines=6, R=I, sm=False):
    if np.ndim(r) == 0:
        r = [r] * 3
    a = np.linspace(-1.31, 1.31, lines)
    form(k, c, [(r[2] * sin(u), r[0] * cos(u), r[1] * cos(u)) for u in a], m, b, n, R=R, sm=sm)


def bolt(c, r, b, d=-Y, m="rivet"):
    c = vec(c)
    d = unit(d)
    # project fastener into the outer skin it belongs to
    faceids = [(i, n) for name, j, _, i, n in g["components"] if name != "Rivet" and g["bind"][j] == b]
    if faceids:
        tri = np.array(g["verts"])[np.concatenate([g["faces"][i : i + n] for i, n in faceids])]
        v0 = tri[:, 0]
        e1 = tri[:, 1] - v0
        e2 = tri[:, 2] - v0
        u = np.cross(d, e2)
        dot = lambda x, y: np.sum(x * y, axis=1)
        det = dot(e1, u)
        dr = 1.0 / np.where(abs(det) < 1e-12, 1.0, det)
        a = dot(c - v0, u) * dr
        v = np.cross(c - v0, e1)
        bb = dot(v, d) * dr
        dist = dot(v, e2) * dr
        mask = (a >= 0) & (bb >= 0) & (a + bb <= 1) & (det < -1e-9) & (abs(dist) < 0.281)
        if not mask.any():
            g.setdefault("missed_bolts", []).append(c.tolist())
            return False
        c = c + d * (dist[mask].max() - 0.235 * r)
    axis("Rivet", c, [(0, r), (0.38 * r, r), (0.72 * r, 0.68 * r)], m, b, 7, d, True)
    return True


def box(k, c, sz, m, b, R=I, bevel=0.16):
    x, y, z = vec(sz) * 0.5
    h = min(x, y, z) * bevel
    form(k, c, [(-z, x - h, y - h), (-z + h, x, y), (z - h, x, y), (z, x - h, y - h)], m, b, 8, 0.3, R)


def barrel(k, p, q, r, m, b, n=10, be=0.07, sm=False):
    l = np.linalg.norm(q - p)
    h = min(be, 0.32 * l, 0.29 * r)
    axis(k, p, [(0, r - h), (h, r), (l - h, r), (l, r - h)], m, b, n, unit(q - p), sm)


def plate(k, poly, thick, m, b, inset=0.85, depth=0.0, norm=-Y):
    P = vec(poly)
    C = P.mean(axis=0)
    D = vec(norm)
    skin(k, [P - thick * D, P - 0.038 * D, C + (P - C) * inset], m, b)


def ring(k, c, r, t, h, m, b, d=-Y, n=18):
    # aligned brass collar with a rounded outer lip
    axis(
        k,
        c,
        [
            (-h, r - t),
            (-h, r - t * 0.175),
            (-h * 0.55, r),
            (h * 0.6, r),
            (h, r - t * 0.21),
            (h, r - t + t * 0.24),
            (h * 0.58, r - t),
        ],
        m,
        b,
        n,
        d,
        False,
        True,
    )


def bar(p, q, r, m, b):
    barrel("Pipe", vec(p), vec(q), r, m, b, 8, 0.024, True)
