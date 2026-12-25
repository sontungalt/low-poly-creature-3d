"""Build portable, independent skill ZIPs from a clean source checkout (Python 3.11+)."""

from hashlib import sha256
from pathlib import Path
import posixpath
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "build" / "release"
BUILDER = "low-poly-creature-3d"
SHEETS = BUILDER + "-sheets"
SHEET_DIR = f".agents/skills/{SHEETS}"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def packages():
    # Include only skill resources. Work folders, release tools and repository
    # wrappers must never become part of somebody else's installation.
    guide = read("references/studded-animals.md")
    images = re.findall(r"\]\((studs/[^)]+\.png)\)", guide)
    if not images:
        raise ValueError("The stud guide has no examples")
    shared = {path: (ROOT / path).read_bytes() for path in (
        "LICENSE", "references/direction.md", "references/finish.png",
        "references/production.md", "references/orthographic-example.png",
        "references/production-example.png", "references/exploded-example.png",
        "references/turnaround.png", *("references/" + name for name in images),
    )}
    sheet = read(f"{SHEET_DIR}/SKILL.md").replace("../../../references/", "references/")
    yield SHEETS, {
        **shared,
        "SKILL.md": sheet.encode(),
        "agents/openai.yaml": (ROOT / SHEET_DIR / "agents/openai.yaml").read_bytes(),
        "references/studded-animals.md": guide.split("For a subtle stamped effect,")[0].rstrip().encode() + b"\n",
    }

    builder = read("SKILL.md").replace(f"{SHEET_DIR}/SKILL.md", "references/sheet-workflow.md")
    recipe = sheet.split("\n---\n", 1)[1].lstrip().replace("](references/", "](")
    runtime = (
        "agents/openai.yaml", "references/performance.md", "references/build.md", "references/steam.png",
        "references/studded-animals.md", "assets/guardian.py", "assets/biped_motion.py",
        "scripts/render_device.py", "scripts/test_portable.py",
        "assets/vfx_playtest.luau", "scripts/workflow.py", "scripts/test_workflow.py", "scripts/build_cache.py",
        "scripts/contact.py", "scripts/prepare.py", "scripts/metrics.py", "scripts/benchmark.py",
        "scripts/bake.py", "scripts/build.py", "scripts/creature.py", "scripts/scene.py",
        "scripts/shapes.py", "scripts/requirements.txt", "scripts/test_fast.py",
        "scripts/fit.py", "scripts/test_fit.py", "scripts/compare.py", "references/matching.md",
        "scripts/regions.py", "scripts/test_regions.py", "scripts/exploded.py", "scripts/test_exploded.py", "scripts/draft.py", "scripts/test_draft.py", "scripts/quality.py", "scripts/silhouette.py", "scripts/test_quality.py", "references/quality.md",
    )
    yield BUILDER, {
        **shared,
        "SKILL.md": builder.encode(),
        "references/sheet-workflow.md": recipe.encode(),
        **{path: (ROOT / path).read_bytes() for path in runtime},
    }


def archive(name, files):
    if f"\nname: {name}\n" not in files["SKILL.md"].decode():
        raise ValueError(f"Skill name does not match {name}")
    for path, content in files.items():
        if path.endswith(".md"):
            for link in re.findall(r"\]\(([^)]+)\)", content.decode()):
                target = link.split("#")[0]
                if target and "://" not in target:
                    dest = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
                    if dest not in files:
                        raise ValueError(f"{name}/{path} has a missing link: {link}")
    dest = OUT / (name + ".zip")
    with ZipFile(dest, "w") as z:
        for path, content in sorted(files.items()):
            entry = ZipInfo(f"{name}/{path}", date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, content, compress_type=ZIP_DEFLATED)
    with ZipFile(dest) as z:
        if z.testzip() is not None:
            raise ValueError(f"Corrupt ZIP: {dest}")
    return f"{sha256(dest.read_bytes()).hexdigest()}  {dest.name}\n"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    checksums = "".join(archive(name, files) for name, files in packages())
    (OUT / "SHA256SUMS.txt").write_text(checksums, encoding="ascii", newline="\n")
    print(checksums, end="")
