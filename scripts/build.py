"""Build one trusted, local creature recipe in a fresh Blender background process."""

from pathlib import Path
import argparse
import contextlib
import json
import math
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import time

from render_device import CHOICES


def find_blender(explicit):
    if explicit:
        path = Path(explicit).expanduser()
        if path.is_file():
            return path.resolve()
        raise SystemExit(f"Missing Blender executable {path}")
    found = shutil.which("blender")
    if found:
        return Path(found)
    default = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Blender Foundation"
    paths = list(default.glob("Blender */blender.exe"))
    if paths:
        return max(paths, key=lambda p: tuple(map(int, re.findall(r"\d+", p.parent.name))))
    mac = Path("/Applications/Blender.app/Contents/MacOS/Blender")
    if mac.is_file():
        return mac
    raise SystemExit("Specify the Blender executable with --blender")


def main():
    start = time.perf_counter()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path, help="Python geometry and paint recipe")
    parser.add_argument("--out", required=True, type=Path, help="New or empty output directory")
    parser.add_argument("--blender", help="Override Blender executable")
    parser.add_argument("--device", type=str.upper, choices=CHOICES, default="AUTO",
                        help="Cycles backend, default auto with CPU fallback")
    parser.add_argument("--threads", type=int, default=0, help="Blender CPU threads, 0 for automatic")
    parser.add_argument("--plan", type=Path, help="Check orthographic outlines and budgets before a full bake")
    parser.add_argument("--mode", type=str.lower, choices=("turbo", "balanced", "ultra"),
                        help="Run plan checks, cache, contacts and final verification")
    parser.add_argument("--fit", type=Path, help="Optional pin measurements for --mode")
    parser.add_argument("--bakes", type=int, default=3,
                        help="Full bakes allowed per creature with --mode. Raise only when the user agrees")
    parser.add_argument("--cache", type=Path, help="Trusted project-local cache for --mode")
    quality = parser.add_mutually_exclusive_group()
    quality.add_argument("--outline", action="store_true", help="Only check recipe geometry against --plan")
    quality.add_argument("--draft", action="store_true", help="Fast 768px bake, 640px preview")
    quality.add_argument("--clay", action="store_true", help="Neutral PNGs and measurements only, skip the bake")
    parser.add_argument("--quiet", action="store_true", help="Write verbose output to build.log and print a short summary")
    parser.add_argument("--views", action="store_true", help="Also render front, both sides, back, top and bottom")
    parser.add_argument("--glb", action="store_true", help="Export and re-import a rest-pose GLB")
    parser.add_argument("--motion", type=Path, help="Optional Blender Python hook for this skeleton")
    a = parser.parse_args()
    if a.plan and not a.mode and "fit_file" in json.loads(a.plan.expanduser().read_text(encoding="utf-8-sig")):
        parser.error("Use --mode turbo, balanced or ultra to check the linked landmarks")
    if a.mode:
        if not a.plan:
            parser.error("--mode requires --plan")
        a.views = a.quiet = True
    elif a.fit or a.cache:
        parser.error("--fit and --cache require --mode")
    if a.threads < 0:
        parser.error("--threads must be nonnegative")
    if a.outline and (not a.plan or a.motion or a.glb):
        parser.error("--outline requires --plan and does not export motion or GLB")
    if a.clay and (a.motion or a.glb):
        parser.error("--clay is a shape check only. Remove --motion and --glb.")
    out = a.out.expanduser().resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise SystemExit(f"Choose a fresh output folder. {out} already contains data.")
    sys.dont_write_bytecode = True
    import numpy as np
    from shapes import g

    recipe = runpy.run_path(str(a.recipe.expanduser().resolve(strict=True)))
    name = recipe.get("NAME", a.recipe.stem)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,44}", name) or name.strip() != name:
        raise ValueError("Give NAME a short filename with letters, digits, spaces, dash or underscore")
    if not g["components"]:
        raise ValueError("Recipe supplied no shapes")
    run = None
    if a.mode:
        from workflow import Run
        run = Run(a, out, start)
        out.mkdir(exist_ok=True, parents=True)
        if not run.check(g, recipe, a.fit):
            if run.info["failures"]:
                raise SystemExit(1)
            return
        if run.plan.get("glb") and run.stage == "final":
            a.glb = True
    elif a.plan and not (a.clay or a.draft):
        from quality import preflight, compact
        out.mkdir(exist_ok=True, parents=True)
        check = preflight(g, a.plan.expanduser().resolve(strict=True), out)
        print(compact(check), flush=True)
        if check["failures"]:
            raise SystemExit(1)
        if a.outline:
            return
    blender = find_blender(a.blender)
    if g["bones"]:
        if None in g["bind"]:
            raise ValueError("Supply a bone for every component of a skinned model")
        if sum(parent is None for _, _, parent in g["bones"].values()) != 1:
            raise ValueError("Use one root bone")
    elif a.motion:
        raise ValueError("The motion hook needs a skeleton")
    lens = float(recipe.get("LENS_MM", 56))
    if not math.isfinite(lens) or not (lens == 0 or 10 <= lens <= 500):
        parser.error("Use LENS_MM = 0 for orthographic or a lens from 10 to 500 mm.")
    landmarks = recipe.get("LANDMARKS", {})
    if not isinstance(landmarks, dict) or any(
        not isinstance(key, str) or not key or np.shape(pt) != (3,) or not np.isfinite(pt).all()
        for key, pt in landmarks.items()
    ):
        parser.error("LANDMARKS maps each feature name to a finite world-space (x, y, z).")
    focus = recipe.get("REVIEW_FOCUS")
    if focus is not None and (np.shape(focus) != (4,) or not np.isfinite(focus).all() or focus[3] <= 0):
        parser.error("REVIEW_FOCUS needs world x, y, z and positive close-up width")
    opts = dict(
        device=a.device, threads=a.threads,
        preview=run.preview if run else (768 if a.clay else 640),
        review_focus=focus,
        name=name,
        clay=a.clay,
        lens=lens,
        landmarks=landmarks,
        draft=a.draft,
        views=a.views,
        glb=a.glb,
        yaw=recipe.get("YAW", 28),
        pitch=recipe.get("PITCH", 7),
        motion=str(a.motion.expanduser().resolve(strict=True)) if a.motion else None,
    )
    report = dict(
        name=name,
        vertices=len(g["verts"]),
        triangles=len(g["faces"]),
        pieces=len(g["components"]),
        mechanical_bones=len(g["bones"]),
        skipped_fasteners=g.get("missed_bolts", []),
        draft=a.draft,
        clay=a.clay,
    )
    report["quality_status"] = "UNREVIEWED"
    out.mkdir(exist_ok=True, parents=True)
    if not a.quiet:
        print(json.dumps(report)[:850], flush=True)
        render(blender, out, recipe, opts, report)
        print(f"Rendered {name} in {out}. UNREVIEWED until quality.py passes.", flush=True)
        return

    log = out / "build.log"
    with log.open("w", encoding="utf-8") as stream, contextlib.redirect_stdout(stream):
        print(f"Build details: {log}", file=sys.stderr)
        render(blender, out, recipe, opts, report, stream, run)
    result = json.loads((out / "checks.json").read_text(encoding="utf-8"))
    if run:
        run.info.update(device=result.get("render_device"), fallback_from=result.get("fallback_from"))
        run.verify()
        if run.info["failures"] or (run.stage == "final" and not run.info["review_ready"]):
            raise SystemExit(1)
        return
    info = result.get("bake", {})
    summary = dict(
        device=result.get("render_device"), fallback_from=result.get("fallback_from"),
        name=name, quality_status="UNREVIEWED", draft=a.draft, clay=a.clay, triangles=result["triangles"], atlas=info.get("size"),
        stud_pixels=info.get("stud_bevel_pixels", 0), uv_overdraw=info.get("overdraw_pixels"),
        bad_edges=result["bad_edges"], degenerate=result["degenerate_faces"],
        intersections=len(result["self_intersections"]), islands=len(result["contact_islands"]),
        packed=len(result.get("packed_images", [])), actions=list(result["actions"]),
        checks=str(out / "checks.json"),
    )
    print(json.dumps(summary, separators=(",", ":")))


def render(blender, out, recipe, opts, report, stream=None, run=None):
    import numpy as np
    from shapes import g
    root = Path(__file__).resolve().parent
    if not opts["clay"]:
        from bake import bake
        (out / "textures").mkdir()
        extra = dict(cache=run.cache, size=run.atlas, hits=run.info["cache_hits"]) if run else {}
        uv, report["bake"] = bake(g, recipe, out / "textures", opts["draft"], **extra)
    if run:
        run.mark("bake")
    with tempfile.TemporaryDirectory(prefix="creature-") as folder:
        tmp = Path(folder)
        (tmp / "input.json").write_text(
            json.dumps([g, opts, report], default=lambda x: x.tolist()), encoding="utf-8"
        )
        if not opts["clay"]:
            np.save(tmp / "uv.npy", uv)
        # A motion hook may depend on arbitrary external data. Rerun it every time.
        reusable = run and not opts["motion"]
        if reusable:
            from build_cache import key, publish, restore
            from quality import RENDERS
            binary = Path(blender).resolve()
            stat = binary.stat()
            inputs = [tmp / "input.json", root / "scene.py", root / "render_device.py"]
            if not opts["clay"]:
                inputs.extend([tmp / "uv.npy", *sorted((out / "textures").glob("*.png"))])
            token = key(str(binary), stat.st_size, stat.st_mtime_ns, *inputs)
            names = ["checks.json", "projections.npz"]
            names += [s + ".png" for s in RENDERS[:7 if opts["clay"] else 10]]
            if not opts["clay"]:
                names.append(opts["name"] + ".blend")
            if opts["glb"]:
                names.append(opts["name"] + ".glb")
            if restore(run.cache, "render", token, out, names):
                run.info["cache_hits"].append("render")
                run.mark("render")
                return
        if stream:
            stream.flush()
        subprocess.run(
            [
                str(blender),
                "--background",
                "--threads",
                str(opts["threads"]),
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python",
                str(root / "scene.py"),
                "--",
                str(tmp),
                str(out),
            ],
            check=True,
            stdout=stream,
            stderr=subprocess.STDOUT if stream else None,
        )
    if not (out / "checks.json").is_file():
        raise RuntimeError("Blender did not finish verification")
    if run:
        if reusable and all((out / name).is_file() for name in names):
            publish(run.cache, "render", token, out, names)
        run.mark("render")


if __name__ == "__main__":
    main()
