"""Bake the armor using the original two ray passes and position-based paint."""

import math
from pathlib import Path
from importlib.metadata import version

import json
import tempfile

from build_cache import key, lighting, publish, restore
import numpy as np
import xatlas
from embreex import rtcore_scene, mesh_construction as mc
from scipy.ndimage import distance_transform_edt, map_coordinates
from PIL import Image

PALETTE = {
    "ivory": ("F2DBAC", 0.12, 0.42),
    "porcelain": ("E0BB86", 0.15, 0.39),
    "petrol": ("254B55", 0.56, 0.41),
    "joint": ("192833", 0.39, 0.54),
    "steel": ("413F39", 0.66, 0.41),
    "gold": ("F5B35B", 0.70, 0.34),
    "brass": ("C08443", 0.69, 0.35),
    "rivet": ("CC9144", 0.72, 0.37),
    "eye": ("FFEA90", 0.1, 0.24),
    "light": ("FFBE46", 0.1, 0.25),
    "ember": ("FF901A", 0.03, 0.48),
    "dark": ("121F26", 0.42, 0.51),
}


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def square_studs(u, v, pitch, *, fill=0.48, contrast=0.14, lift=0, inset=False):
    """Signed color relief in surface coordinates, with +v up and +u right. lift brightens the flat top of each stud."""
    if not (np.isfinite(pitch) and pitch > 0 and 0 < fill < 1 and 0 <= min(contrast, lift) and contrast + lift <= 0.5):
        raise ValueError("Choose a positive pitch, fill in (0, 1) and contrast plus lift in [0, 0.5]")
    x = (np.asarray(u, dtype="f") / pitch + 0.5) % 1.0 - 0.5
    y = (np.asarray(v, dtype="f") / pitch + 0.5) % 1.0 - 0.5
    ax, ay = np.abs(x), np.abs(y)
    radius = fill * 0.5
    edge = np.maximum(ax, ay)
    bevel = radius * 0.35
    band = np.clip((radius - edge) / bevel, 0, 1)
    band = np.minimum(1, np.minimum(band, 1 - band) * 5)
    # Blend at the diagonal so equivalent corners on adjacent repeats shade alike.
    side = np.clip(0.5 + (ax - ay) / (0.6 * bevel), 0, 1)
    light = (1 - side) * np.sign(y) - 0.8 * side * np.sign(x)
    return (-1 if inset else 1) * (contrast * light * band + lift * np.clip((radius - edge) / bevel * 4, 0, 1))


def bake(g, recipe, out, draft, *, cache=None, size=None, hits=None):
    """Only opt in to final-map reuse for deterministic recipes with declared inputs."""
    size = size or (768 if draft else 2048)
    ss = 1 if draft else recipe.get("SUPERSAMPLE", 1)
    if type(ss) is not int or ss not in (1, 2) or size * ss > 4096:
        raise ValueError("SUPERSAMPLE must be 1 or 2 and the working atlas at most 4096")
    if cache is None or "BAKE_INPUTS" not in recipe:
        return _bake(g, recipe, out, draft, cache, size, ss, hits)

    inputs = recipe["BAKE_INPUTS"]
    if not isinstance(inputs, (tuple, list)) or not all(isinstance(p, str) for p in inputs):
        raise ValueError("BAKE_INPUTS must list filenames relative to the recipe")
    source = Path(recipe["__file__"]).resolve(strict=True)
    files = [source, *(source.parent / p for p in inputs)]
    settings = {k: recipe[k] for k in ("UV_WEIGHT", "PALETTE", "EMISSION", "MARKING",
                "MARKING_COLOR", "MARKING_METAL", "HALO_COLOR", "GLOWS", "CAST", "CONTACT", "S") if k in recipe}
    token = key(Path(__file__), Path(__file__).with_name("shapes.py"),
                [version(p) for p in ("numpy", "xatlas", "embreex", "scipy", "Pillow")],
                draft, size, ss, inputs, *files, settings, np.asarray(g["verts"], "f"),
                np.asarray(g["faces"], "I"), g["components"], g["issmooth"], g["mats"], g["groups"])
    maps = ["Color.png", "Shadow.png", "Metal.png", "Roughness.png", "Light.png"]
    names = maps + ["uv.npy", "report.json"]
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp)
        if restore(cache, "maps", token, stage, names):
            uv = np.load(stage / "uv.npy", allow_pickle=False)
            report = json.loads((stage / "report.json").read_text())
            if hits is not None:
                hits.append("maps")
        else:
            uv, report = _bake(g, recipe, stage, draft, cache, size, ss, hits)
            np.save(stage / "uv.npy", uv, allow_pickle=False)
            (stage / "report.json").write_text(json.dumps(report))
            publish(cache, "maps", token, stage, names)
        for name in maps:
            (stage / name).replace(out / name)
        return uv, report


def _bake(g, recipe, out, draft, cache, size, ss, hits):
    N = size * ss
    nsun, nsky = (4, 8) if draft else ((6, 12) if ss == 2 else (12, 36))
    report = {"size": size, "ambient_rays": nsky, "directional_rays": nsun}
    if ss > 1:
        report["supersample"] = ss
    cols = {**PALETTE, **recipe.get("PALETTE", {})}
    missing = set(g["mats"]) - cols.keys()
    if missing:
        raise ValueError(f"Unknown material names {missing}")
    # Let a recipe change the paint and glow without forking the baker.
    paint, paint_metal = recipe.get("MARKING", ("CF5B17", 0.25))
    paint = recipe.get("MARKING_COLOR", paint)
    paint_metal = recipe.get("MARKING_METAL", paint_metal)
    emission = recipe.get("EMISSION", {})
    if set(emission) - set(g["mats"]):
        raise ValueError("EMISSION keys must be materials used in this mesh")
    for color in (paint, recipe.get("HALO_COLOR", "FFFFFF"), *emission.values()):
        if not isinstance(color, str) or len(color) != 6 or len(bytes.fromhex(color)) != 3:
            raise ValueError("Use six hex digits for paint and emission colors")
    if not 0 <= paint_metal <= 1:
        raise ValueError("MARKING metalness must be in [0, 1]")
    v = np.asarray(g["verts"], np.float32)
    face = np.array(g["faces"], np.uint32)
    f = v[face]

    def atlasgen():
        a = xatlas.Atlas()
        parts, split, num = [], np.empty_like(face), 0
        mats = np.asarray(g["mats"])
        for name, j, n, ii, nf in g["components"]:
            k = 1.0
            if name in [
                "Rivet",
                "Lens rim",
                "Fresnel lens",
                "Furnace glass",
                "Furnace rim",
                "Diving helm",
                "Crest",
                "Digit",
            ]:
                k = 1.38
            if name in ["Shoulder joint", "Gasket", "Hip socket"]:
                k = 0.65
            k = recipe.get("UV_WEIGHT", {}).get(name, k)
            # Each colour gets its own charts, so a colour border is a model edge and not a row of stepped pixels.
            for mat in dict.fromkeys(mats[ii : ii + nf]):
                rows = ii + np.flatnonzero(mats[ii : ii + nf] == mat)
                split[rows] = face[rows] - j + sum(map(len, parts))
                grid = np.array([num % 7, num // 7 % 7, num // 49], dtype="f") * 9.0
                parts.append((v[j : j + n] - v[j]) * np.float32(k) + v[j] + grid)
                num += 1
        a.add_mesh(np.concatenate(parts).astype("f") * 8.0, split)
        opts = xatlas.PackOptions()
        opts.padding = 4 * ss
        opts.resolution = N
        opts.bilinear = True
        opts.blockAlign = False
        chart = xatlas.ChartOptions()
        chart.max_iterations = 1
        chart.fix_winding = True
        a.generate(chart_options=chart, pack_options=opts)
        ix, F, uv = a[0]
        print("charts", a.chart_count, a.width, a.height, a.utilization, len(ix), len(F), flush=True)
        if not (ix[F] == split).all() or not np.isfinite(uv).all():
            raise ValueError("Invalid atlas mapping")
        report["charts"] = int(a.chart_count)
        return uv[F].copy()

    def rast(uv):
        ids = np.full((N, N), -1, "i")
        bary = np.zeros((N, N, 3), "f")
        ol = 0
        for i, tri in enumerate(uv * N):
            l, b = np.maximum(0, np.floor(np.amin(tri, axis=0))).astype(int)
            r, t = np.minimum(N, np.ceil(np.amax(tri, axis=0))).astype(int)
            if r - l < 1 or t - b < 1:
                continue
            x, y = tri[0]
            (a, c), (d, e) = tri[1:] - tri[0]
            div = a * e - c * d
            if abs(div) < 0.0001:
                print("tiny", i, g["groups"][i], div)
                continue
            xx = (np.arange(l, r, dtype="f") + 0.5 - x)[None, :]
            yy = (np.arange(b, t, dtype="f") + 0.5 - y)[:, None]
            B = (e * xx - d * yy) / div
            C = (a * yy - c * xx) / div
            A = 1 - B - C
            m = (A >= 0) & (B >= 0) & (C >= 0)
            ol += np.sum(ids[b:t, l:r][m] >= 0)
            ids[b:t, l:r][m] = i
            bary[b:t, l:r][m] = np.stack([A[m], B[m], C[m]], axis=1)
        print(
            "UV occupancy",
            np.mean(ids >= 0),
            "overlaps raster",
            ol,
            "subpixel",
            len(f) - len(np.unique(ids)) + 1,
            flush=True,
        )
        report.update(
            covered_pixels=int((ids >= 0).sum()),
            overdraw_pixels=int(ol),
            subpixel_triangles=int(len(f) - len(np.unique(ids[ids >= 0]))),
        )
        return ids, bary

    def normals():
        fn = unit(np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0]))
        na = np.zeros_like(v)
        for i in range(3):
            edges = [unit(f[:, j] - f[:, i]) for j in range(3) if j != i]
            ang = np.arccos(np.clip(np.sum(edges[0] * edges[1], axis=1), -1, 1))
            np.add.at(na, face[:, i], ang[:, None] * fn)
        na = unit(na)
        ns = na[face]
        sm = np.array(g["issmooth"])
        ns[~sm] = fn[~sm, None, :]
        return fn, ns

    def occlusion(pts, nrm, facen, nr):
        scene = rtcore_scene.EmbreeScene()
        surface = mc.TriangleMesh(scene, f)
        rng = np.random.default_rng(913)
        out = []
        for l in range(0, len(pts), 240000):
            p = pts[l : l + 240000]
            n = nrm[l : l + 240000]
            ng = facen[l : l + 240000]
            origin = np.ascontiguousarray(p + ng * 0.005 + n * 0.0018, dtype="f")
            up = np.cross(n, [0.12, 0.73, 0.32]).astype("f")
            b = unit(up)
            a = np.cross(b, n)
            rotation = rng.random(len(p), dtype="f") * np.float32(2 * math.pi)
            ao = np.zeros(len(p), "f")
            shadow = ao.copy()
            for j in range(nr):
                u = (j + 0.5) / nr
                ang = rotation + j * 2.399963
                rr = n * math.sqrt(1 - u) + math.sqrt(u) * (
                    a * np.cos(ang)[:, None] + b * np.sin(ang)[:, None]
                )
                d = scene.run(origin, np.ascontiguousarray(rr, "f"), query="DISTANCE", dists=1.365)
                ao += np.maximum(0, 1 - d / 1.365) ** 1.55
            for j in range(nsun):
                rad = math.sqrt((j + 0.5) / nsun) * 0.51
                ang = rotation + j * 2.399963
                rr = unit(
                    np.stack(
                        [-0.42 + rad * np.cos(ang), -0.36 + rad * np.sin(ang), np.ones_like(rotation)], axis=1
                    )
                )
                d = scene.run(origin, np.ascontiguousarray(rr, "f"), query="DISTANCE", dists=3.2)
                shadow += np.maximum(0, 1 - d / 3.2) ** 0.52
            print("lighting", l + len(p), len(pts), flush=True)
            out.append(np.stack([ao / nr, shadow / nsun], axis=1))
        return np.concatenate(out)

    def compute():
        uv = atlasgen()
        ids, bary = rast(uv)
        idx = ids[ids >= 0]
        fn, ns = normals()
        pts = np.einsum("ij,ijk->ik", bary[ids >= 0], f[idx])
        nrm = unit(np.einsum("ij,ijk->ik", bary[ids >= 0], ns[idx]))
        del bary, ns
        return uv, ids, pts, nrm, occlusion(pts, nrm, fn[idx], nsky), report.copy()

    # Key evaluated geometry, including sidecar-driven coordinates, rather than recipe text.
    token = None if cache is None else key(
        Path(__file__), np.__version__, version("xatlas"), version("embreex"),
        v, face, g["components"], g["issmooth"], recipe.get("UV_WEIGHT", {}), report)
    uv, ids, pts, nrm, rays, meta = lighting(cache, token, compute, hits)
    report.update(meta)
    idx = ids[ids >= 0]
    ao, cast = rays.T
    pt, n = pts, nrm
    x, y, z = pt.T
    rgb = np.array([list(bytes.fromhex(cols[m][0])) for m in g["mats"]], "f")[idx]
    metal = np.array([cols[m][1] for m in g["mats"]], "f")[idx]
    rough = np.array([cols[m][2] for m in g["mats"]], "f")[idx]

    def mat(*args):
        return np.isin(g["mats"], args)[idx]

    def tag(*args):
        return np.isin(g["groups"], args)[idx]

    rng = np.random.default_rng(817)

    def noise(k):
        f = rng.normal(size=[82, 82, 93]).astype("f")
        return map_coordinates(f, pt.T * k + 52, order=1, mode="wrap")

    grain = rng.normal(size=len(x)).astype("f")
    cloud = noise(2.9)
    dust = noise(18)
    wave = noise(8.3)
    pit = noise(95.0)
    worn = noise(6.33) + pit * 0.32 + grain * 0.034

    stripes = np.zeros(len(x), dtype=bool)
    if "markings" in recipe:
        stripes = np.asarray(recipe["markings"](x, y, z, tag), bool)
        if stripes.shape != x.shape:
            raise ValueError("markings must return a Boolean array with the same shape as x")
    rgb[stripes] = list(bytes.fromhex(paint))
    metal[stripes] = paint_metal
    M = mat("ivory", "porcelain")
    grit = recipe.get("GRAIN", 1)     # 0 keeps every plane one clean tone
    scuff = (M | stripes) & (worn > 1.88) & (dust > 0.19) & (grit > 0)
    if any(key in recipe for key in ("MARKING", "MARKING_COLOR", "MARKING_METAL")):
        scuff &= ~stripes
    rgb[scuff] = [153, 102, 55]
    rough += grit * (0.023 * cloud + 0.054 * pit + 0.019 * grain + 0.047 * dust)
    rgb *= (1 + grit * (0.028 * cloud + 0.024 * grain + 0.023 * dust + 0.009 * pit + 0.018 * wave))[:, None]
    shadow = np.clip((1 - recipe.get("CONTACT", 0.60) * ao**1.32) * (1 - recipe.get("CAST", 0.216) * cast), 0.272, 1.0)
    shadow *= 0.975 + 0.040 * n[:, 2] + 0.038 * (z / 10)
    # Recipes with explicit emitters own the full set, including an empty set.
    # Otherwise retain the original Guardian lighting for existing designs.
    custom = "EMISSION" in recipe
    G = mat(*emission) if custom else mat("eye", "light", "ember")
    if "stud_relief" in recipe:
        relief = np.asarray(recipe["stud_relief"](x, y, z, tag), dtype="f")
        if relief.shape != x.shape or not np.isfinite(relief).all() or np.any(np.abs(relief) > 0.5):
            raise ValueError("stud_relief must return one finite offset in [-0.5, 0.5] per sample")
        protected = G | mat("eye", "light", "ember")
        relief = np.where(protected, 0, relief)
        rgb *= (1 + relief)[:, None]
        report["stud_bevel_pixels"] = int(np.count_nonzero(relief))
    shadow[G] = 1
    rgb *= shadow[:, None]
    emit = np.zeros_like(rgb)
    if not custom:
        r = recipe["glass"](x, y, z) if "glass" in recipe else np.zeros_like(x)
        m = mat("light")
        if "light" not in recipe.get("PALETTE", {}):
            rgb[m] = [255, 177, 51]
        emit[m] = np.array([255, 156, 24]) * np.clip(
            1.45 - 1.22 * r[m, None] + 0.08 * cloud[m, None] + 0.025 * dust[m, None], 0.32, 1
        )
        emit[mat("eye")] = [255, 190, 60]
        emit[mat("ember")] = [246, 81, 14]
    # Local reflected color around glow sources.
    halo = np.zeros_like(x)
    for center, radius, rate in recipe.get("GLOWS", []):
        halo += np.exp(-rate * (np.linalg.norm(pt - np.asarray(center, dtype="f"), axis=1) - radius).clip(0))
    if "halos" in recipe:
        halo += recipe["halos"](x, y, z)
    if "HALO_COLOR" in recipe:
        rgb[~G] += halo[~G, None] * np.array(list(bytes.fromhex(recipe["HALO_COLOR"]))) * 0.16
    else:
        rgb[~G] += halo[~G, None] * [38, 15, 0]
        if not custom:
            emit[~G] += halo[~G, None] * [52, 23, 3]
    for material, color in emission.items():
        emit[mat(material)] = list(bytes.fromhex(color))
    if callable(recipe.get("paint")):
        fn = unit(np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0]))
        ctx = dict(P=pt / recipe.get("S", 1), n=n, fn=fn[idx], tag=tag, mat=mat,
                   rgb=rgb, emit=emit, rough=rough, ao=ao, recipe=recipe)
        details = recipe["paint"](ctx) or {}
        if "stud_bevel_pixels" in details:
            count = int(details["stud_bevel_pixels"])
            if not 0 <= count <= len(idx):
                raise ValueError("Invalid painted stud count")
            report["stud_bevel_pixels"] = count
        if not all(np.isfinite(a).all() for a in (rgb, emit, rough)):
            raise ValueError("Non-finite paint values")
    near = distance_transform_edt(ids < 0, return_distances=False, return_indices=True)

    def tex(v):
        ar = np.zeros(ids.shape + v.shape[1:], v.dtype)
        ar[ids >= 0] = v
        return ar[tuple(near)]

    def save(name, v):
        im = tex(v)[::-1]
        if ss > 1:
            im = im.reshape(size, ss, size, ss, *im.shape[2:]).mean((1, 3))
        Image.fromarray(np.clip(im, 0, 255).astype("uint8")).save(
            out / (name + ".png"), compress_level=4
        )

    save("Color", rgb)
    save("Shadow", shadow * 255)
    save("Metal", metal * 255)
    save("Roughness", rough * 255)
    save("Light", emit)
    report["stripes_pixels"] = int(stripes.sum())
    report["lit_pixels"] = int(np.any(emit, axis=1).sum()) if custom else int(G.sum())
    report["shadow_range"] = [float(shadow.min()), float(shadow.max())]
    print("Maps ready", flush=True)
    return uv, report
