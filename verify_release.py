"""Verify the checkout and both skill archives. Set TEST_BLENDER to add a Cycles round trip."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from package_release import ROOT, OUT, BUILDER, SHEETS


def run(*args, cwd=ROOT):
    subprocess.run([sys.executable, "-B", *args], cwd=cwd, check=True)


def main():
    run("-m", "unittest", "discover", "-s", "scripts")
    run("package_release.py")
    entries = {filename: expected for expected, filename in
               (line.split() for line in (OUT / "SHA256SUMS.txt").read_text().splitlines())}
    if set(entries) != {BUILDER + ".zip", SHEETS + ".zip"}:
        raise ValueError("Expected the builder and sheets packages")
    with tempfile.TemporaryDirectory() as tmp:
        for filename, expected in entries.items():
            path = OUT / filename
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError(f"Checksum mismatch for {filename}")
            with zipfile.ZipFile(path) as archive:
                if any(not name.startswith(path.stem + "/") or ".." in Path(name).parts
                       for name in archive.namelist()):
                    raise ValueError(f"Unexpected file in {filename}")
                archive.extractall(tmp)
            if not (Path(tmp) / path.stem / "SKILL.md").is_file():
                raise ValueError(f"Missing SKILL.md for {filename}")
        run("-m", "unittest", "discover", "-s", "scripts", cwd=Path(tmp) / BUILDER)
    if not os.environ.get("TEST_BLENDER"):
        print("Optional real Blender test skipped. Set TEST_BLENDER to the absolute executable path.")


if __name__ == "__main__":
    main()
