"""Compare production UVs and maps for a trusted local recipe, outside Blender.

This is an isolated stage benchmark. Never exports a candidate or grants a grade.
"""
import argparse
import json
from pathlib import Path
import runpy
from statistics import median
import subprocess
import sys
import tempfile
import time

from build_cache import digest


def sample(recipe, out, size, cache):
    from bake import bake
    from shapes import g
    import numpy as np
    design = runpy.run_path(str(recipe.resolve(strict=True)))
    uv, report = bake(g, design, out, False, size=size, cache=cache)
    np.save(out / "uv.npy", uv)
    (out / "stats.json").write_text(json.dumps(report, sort_keys=True))


def trial(recipe, size, cache=None):
    with tempfile.TemporaryDirectory() as directory:
        out = Path(directory)
        cmd = [sys.executable, "-B", __file__, str(recipe), "--size", str(size), "--sample", str(out)]
        if cache:
            cmd.extend(["--cache", str(cache)])
        start = time.perf_counter()
        subprocess.run(cmd, stdout=subprocess.DEVNULL, check=True)
        elapsed = time.perf_counter() - start
        return round(elapsed, 3), {p.name: digest(p) for p in out.iterdir()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path, help="Trusted Python recipe")
    parser.add_argument("--revision", type=Path, help="Optional surface-only revision")
    parser.add_argument("--size", type=int, choices=[512, 1024, 2048, 4096], default=2048)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--sample", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--cache", type=Path, help=argparse.SUPPRESS)
    a = parser.parse_args()
    if a.sample:
        return sample(a.recipe, a.sample, a.size, a.cache)
    if a.repeat < 1:
        parser.error("Choose at least one repetition")
    results = {"uncached": [], "warm": []}
    with tempfile.TemporaryDirectory() as folder:
        cache = Path(folder)
        initial, hashes = trial(a.recipe, a.size, cache)
        reference = None if a.revision else hashes
        for i in range(a.repeat):
            for label in (("uncached", "warm") if i % 2 == 0 else ("warm", "uncached")):
                seconds, actual = trial(a.revision or a.recipe, a.size, cache if label == "warm" else None)
                if reference is None:
                    reference = actual
                if actual != reference:
                    raise SystemExit("Different output: " + ", ".join(
                        k for k in actual.keys() | reference.keys() if actual.get(k) != reference.get(k)))
                results[label].append(seconds)
        if len(list((cache / "lighting").glob("*.npz"))) != 1:
            raise SystemExit("Geometry or UVs changed. This is not a surface-only revision.")
        saved = 100 * (1 - median(results["warm"]) / median(results["uncached"]))
        print(json.dumps(dict(size=a.size, cold_seconds=initial, samples_seconds=results,
                              median_saving_percent=round(saved, 1), identical=sorted(reference),
                              changed=sorted(k for k in hashes if hashes[k] != reference[k]))))


if __name__ == "__main__":
    main()
