"""Make one labelled inspection sheet from a build, stills or a recorded Studio playtest."""
import argparse
import json
import math
from io import BytesIO
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageOps


def sheet(items, out, size=320, columns=3):
    """Keep originals intact. Every cell uses the same scale limit and shows its full frame."""
    if not items:
        raise ValueError("No frames")
    columns = min(columns, len(items))
    height = size + 24
    board = Image.new("RGB", (columns*size, height*((len(items)+columns-1)//columns)), "#151820")
    draw = ImageDraw.Draw(board)
    for i, (name, source) in enumerate(items):
        x, y = (i % columns)*size, (i // columns)*height
        with Image.open(source) as original:
            thumb = ImageOps.contain(original.convert("RGBA"), (size, size), Image.Resampling.LANCZOS)
            board.paste(thumb, (x+(size-thumb.width)//2, y+(size-thumb.height)//2), thumb)
        draw.text((x+8, y+size+3), name, fill="white")
    board.save(out)


def build_sheet(folder, evidence=None):
    from quality import RENDERS
    views = [(s, folder / (s + ".png")) for s in RENDERS if (folder / (s + ".png")).is_file()]
    if views:
        sheet(views, folder / "contact.png", size=288, columns=5 if len(views) == 10 else 4)
    if evidence:
        panels = [(p.stem, p) for p in sorted(evidence.glob("*-overlap.png"))]
        if panels:
            sheet(panels, evidence / "overlays.png")


def frame(clip, seconds):
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Expected a non-negative timestamp")
    data = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(seconds), "-i",
                           str(clip.resolve()), "-frames:v", "1", "-f", "image2pipe",
                           "-vcodec", "png", "-"], check=True, stdout=subprocess.PIPE).stdout
    if not data:
        raise ValueError(f"No frame at {seconds}s")
    return BytesIO(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", nargs="*", type=Path)
    parser.add_argument("--video", type=Path, help="Local recording. Requires ffmpeg on PATH")
    parser.add_argument("--times", type=float, nargs="+", help="Timestamps in seconds")
    parser.add_argument("--timeline", type=Path, help="JSON from the Studio playtest adapter")
    parser.add_argument("--offset", type=float, default=0, help="Seconds from recording start to test start")
    parser.add_argument("--out", required=True, type=Path)
    a = parser.parse_args()
    if a.out.exists() or a.out.suffix.lower() != ".png":
        parser.error("Use a fresh PNG path")
    if a.timeline:
        if a.images or a.times or not a.video:
            parser.error("Use --timeline with only --video and optional --offset")
        data = json.loads(a.timeline.read_text(encoding="utf-8"))
        frames = [(row["label"], frame(a.video, a.offset + row["seconds"])) for row in data["frames"]]
        print(json.dumps({"frames": len(frames), "errors": data["errors"]}))
    elif a.video and a.times and not a.images and all(t >= 0 for t in a.times):
        frames = [(f"{t:.2f}s", frame(a.video, t)) for t in a.times]
    elif a.images and not a.video and not a.times:
        frames = [(p.stem, p) for p in a.images]
    else:
        parser.error("Give stills or --video CLIP --times SECONDS ...")
    sheet(frames, a.out, size=420)


if __name__ == "__main__":
    main()
