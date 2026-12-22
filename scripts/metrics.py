"""Local usage accounting. No network, prompts, model calls or session discovery."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

from PIL import Image

FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def image_tokens(paths):
    """High-resolution vision tier for images within both native limits."""
    total = 0
    for path in paths:
        with Image.open(path) as image:
            w, h = image.size
        patches = ((w+27)//28) * ((h+27)//28)
        if max(w, h) > 2576 or patches > 4784:
            raise ValueError(f"{path.name} needs resizing. Supply the actual model-sized image.")
        total += patches
    return total


def stamp(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Include a timezone")
    return stamp


def usage(files, start=None, end=None):
    # Multiple Claude Code transcript rows may describe a single API response.
    seen = {}
    for path in files:
        with path.open(encoding="utf-8") as source:
            for line in source:
                row = json.loads(line)
                if row.get("type") != "assistant":
                    continue
                msg = row.get("message", {})
                identity = msg.get("id") or row.get("requestId")
                if not identity or "usage" not in msg or msg.get("model") == "<synthetic>":
                    continue
                if start or end:
                    t = stamp(row["timestamp"])
                    if (start and t < start) or (end and t >= end):
                        continue
                counts = {k: msg["usage"].get(k, 0) for k in FIELDS}
                seen[identity] = Counter(counts) | seen.get(identity, Counter())
    totals = Counter()
    for counts in seen.values():
        totals.update(counts)
    return dict(responses=len(seen), **{k: totals[k] for k in FIELDS})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, nargs="+", help="Explicit Claude Code JSONL files, including review logs")
    parser.add_argument("--since", type=stamp, help="Inclusive ISO timestamp with timezone")
    parser.add_argument("--until", type=stamp, help="Exclusive ISO timestamp with timezone")
    parser.add_argument("--images", type=Path, nargs="+", help="Local image input estimate only")
    parser.add_argument("--runs", type=Path, nargs="+", help="Build run.json files")
    a = parser.parse_args()
    if not (a.logs or a.images or a.runs):
        parser.error("Supply --logs, --images or --runs")
    report = {}
    if a.logs:
        report["recorded"] = usage(a.logs, a.since, a.until)
    if a.images:
        report["estimated_visual_tokens"] = image_tokens(a.images)
    if a.runs:
        runs = [json.loads(p.read_text()) for p in a.runs]
        report["builds"] = dict(seconds=round(sum(r["seconds"] for r in runs), 3),
                                stages=Counter(r["stage"] for r in runs),
                                hits=Counter(h for r in runs for h in r["cache_hits"]))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
