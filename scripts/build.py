"""Build one trusted, local creature recipe in a fresh Blender background process."""

from pathlib import Path
import argparse
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path, help="Python geometry and paint recipe")
    parser.add_argument("--out", required=True, type=Path, help="New or empty output directory")
    parser.add_argument("--blender", help="Override Blender executable")
    parser.add_argument("--draft", action="store_true", help="Fast 768px bake, 640px preview")
    parser.add_argument("--views", action="store_true", help="Also render front, side and back")
    parser.add_argument("--glb", action="store_true", help="Export and re-import a rest-pose GLB")
    parser.add_argument("--motion", type=Path, help="Optional Blender Python hook for this skeleton")
    a = parser.parse_args()
    out = a.out.expanduser().resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise SystemExit(f"Choose a fresh output folder. {out} already contains data.")
    blender = find_blender(a.blender)
    root = Path(__file__).resolve().parent
    sys.dont_write_bytecode = True
    import numpy as np
    from shapes import g
    from bake import bake

    recipe = runpy.run_path(str(a.recipe.expanduser().resolve(strict=True)))
    name = recipe.get("NAME", a.recipe.stem)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,44}", name) or name.strip() != name:
        raise ValueError("Give NAME a short filename with letters, digits, spaces, dash or underscore")
    if not g["components"]:
        raise ValueError("Recipe supplied no shapes")
    if g["bones"]:
        if None in g["bind"]:
            raise ValueError("Supply a bone for every component of a skinned model")
        if sum(parent is None for _, _, parent in g["bones"].values()) != 1:
            raise ValueError("Use one root bone")
    elif a.motion:
        raise ValueError("The motion hook needs a skeleton")
    opts = dict(
        name=name,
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
    )
    print(json.dumps(report)[:850], flush=True)
    out.mkdir(exist_ok=True, parents=True)
    (out / "textures").mkdir()
    uv, report["bake"] = bake(g, recipe, out / "textures", a.draft)
    with tempfile.TemporaryDirectory(prefix="creature-") as folder:
        tmp = Path(folder)
        (tmp / "input.json").write_text(
            json.dumps([g, opts, report], default=lambda x: x.tolist()), encoding="utf-8"
        )
        np.save(tmp / "uv.npy", uv)
        subprocess.run(
            [
                str(blender),
                "--background",
                "--threads",
                "4",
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
        )
    if not (out / "checks.json").is_file():
        raise RuntimeError("Blender did not finish verification")
    print(f"Completed {name} in {out}", flush=True)


if __name__ == "__main__":
    main()
